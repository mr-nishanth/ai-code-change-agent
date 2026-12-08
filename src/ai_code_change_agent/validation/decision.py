"""PR eligibility: the only place that turns checks into PASSED, FAILED or BLOCKED. The agent's own
report is never an input."""

from collections.abc import Sequence

from ai_code_change_agent.validation.classification import ReasonCode
from ai_code_change_agent.validation.schemas import (
    DETAIL_MAX,
    CheckKind,
    CheckRecord,
    CheckStatus,
    CommandRecord,
    Decision,
)


def command_outcome(command: CommandRecord) -> CheckStatus:
    """The record's classified outcome. A record without one (stored before outcomes existed, or
    built by a fake) is judged as before: anything but PASSED is FAILED."""
    if command.outcome is not None:
        return command.outcome
    return CheckStatus.PASSED if command.status == "PASSED" else CheckStatus.FAILED


def _aggregate(commands: Sequence[CommandRecord]) -> tuple[CheckStatus, str | None]:
    """FAILED if any required command FAILED; else BLOCKED (first blocking reason code) if any
    required command did not pass; else PASSED."""
    required = [c for c in commands if c.required]
    failed = [c for c in required if command_outcome(c) is CheckStatus.FAILED]
    blocked = [
        c for c in required if command_outcome(c) not in (CheckStatus.PASSED, CheckStatus.FAILED)
    ]
    if failed:
        return CheckStatus.FAILED, failed[0].reason_code
    if blocked:
        return CheckStatus.BLOCKED, blocked[0].reason_code or ReasonCode.COMMAND_BLOCKED.value
    return CheckStatus.PASSED, None


def _label(c: CommandRecord) -> str:
    if c.outcome is None:
        return f"{c.command_id}={c.status}"
    return f"{c.command_id}={c.status} ({c.outcome.value} {c.reason_code or '-'})"


def required_tests(commands: Sequence[CommandRecord]) -> CheckRecord:
    tests = [c for c in commands if c.kind == "test"]
    if not tests:  # a code change cannot add a test command: the profile must
        none = ReasonCode.PROFILE_DEFINES_NO_TEST_COMMAND.value
        return CheckRecord(
            kind=CheckKind.REQUIRED_TESTS, status=CheckStatus.BLOCKED, detail=none, reason_code=none
        )
    if not any(c.required for c in tests):  # optional test commands alone never pass vacuously
        none = ReasonCode.NO_REQUIRED_TEST_COMMAND.value
        return CheckRecord(
            kind=CheckKind.REQUIRED_TESTS, status=CheckStatus.BLOCKED, detail=none, reason_code=none
        )
    status, code = _aggregate(tests)
    failed = [c.command_id for c in tests if command_outcome(c) is CheckStatus.FAILED]
    blocked = [
        f"{c.command_id} ({c.reason_code or c.status})"
        for c in tests
        if command_outcome(c) not in (CheckStatus.PASSED, CheckStatus.FAILED)
    ]
    parts = []
    if failed:
        parts.append(f"tests did not pass: {', '.join(failed)}")
    if blocked:
        parts.append(f"tests could not run: {', '.join(blocked)}")
    return CheckRecord(
        kind=CheckKind.REQUIRED_TESTS,
        status=status,
        detail="; ".join(parts)[:DETAIL_MAX] if parts else None,
        reason_code=code,
    )


def commands_check(commands: Sequence[CommandRecord], policy: str) -> CheckRecord:
    """Every configured validation command must pass. A command that failed is FAILED; one that
    could not run to a verdict (blocked, error, killed, nothing collected) is BLOCKED. A timeout
    stays FAILED (classification). The policy (standard or strict) only appears in the detail:
    both treat a command that did not run as not passed, because a check that did not run proves
    nothing."""
    status, code = _aggregate(commands)
    bad = [_label(c) for c in commands if command_outcome(c) is not CheckStatus.PASSED]
    return CheckRecord(
        kind=CheckKind.COMMANDS,
        status=status,
        detail=("; ".join(bad) + f" (policy {policy})")[:DETAIL_MAX] if bad else None,
        reason_code=code,
    )


def blocking_reason(checks: Sequence[CheckRecord]) -> str:
    """The reason code of a BLOCKED report (the attempt's failure code): the first mandatory
    BLOCKED check's code, else the first mandatory SKIPPED one's; no checks at all:
    no_checks_recorded."""
    if not checks:
        return ReasonCode.NO_CHECKS_RECORDED.value
    for status in (CheckStatus.BLOCKED, CheckStatus.SKIPPED):
        for c in checks:
            if c.mandatory and c.status is status and c.reason_code:
                return c.reason_code
    return "validation_blocked"


def decide(checks: Sequence[CheckRecord]) -> tuple[Decision, list[str]]:
    """Any mandatory FAILED: FAILED. Else any mandatory BLOCKED or SKIPPED: BLOCKED (a mandatory
    check is never silently skipped), except when every one of them is SKIPPED because the Story
    opted out of validation: NOT_VALIDATED (never a pass). Else PASSED; no checks at all: BLOCKED.
    The reasons list every mandatory check that did not pass."""
    if not checks:
        return Decision.BLOCKED, [f"validation: {ReasonCode.NO_CHECKS_RECORDED.value}"]
    open_ = [
        c
        for c in checks
        if c.mandatory
        and c.status in (CheckStatus.FAILED, CheckStatus.BLOCKED, CheckStatus.SKIPPED)
    ]
    reasons = [
        f"{c.kind.value}: {c.detail or c.reason_code or c.status.value.lower()}" for c in open_
    ]
    if any(c.status is CheckStatus.FAILED for c in open_):
        return Decision.FAILED, reasons
    opted_out = ReasonCode.VALIDATION_OPTED_OUT.value
    if open_ and all(c.status is CheckStatus.SKIPPED and c.reason_code == opted_out for c in open_):
        return Decision.NOT_VALIDATED, reasons
    if open_:
        return Decision.BLOCKED, reasons
    return Decision.PASSED, reasons
