"""Bounded agent self-correction (ruling R1, R3): the failure fingerprint behind the no-progress
guard, the one-line why-another-cycle note, and the repair feedback the next implementation cycle
receives.

Pure functions over the stored validation report; the workflow step decides. Only a FAILED
validation reaches these: a BLOCKED one (infrastructure, workspace limits, a missing tool, runner or
plugin, nothing collected) ends the attempt BLOCKED without a cycle (`CodeChangeSteps.validate`),
and provider, credential and approval failures keep the job's transient/permanent path. Even in a
FAILED report only FAILED checks and commands whose outcome is FAILED are evidence: BLOCKED and
SKIPPED results never enter the feedback, the note or the fingerprint (the agent cannot repair
them by changing the repository).
"""

import hashlib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass

from ai_code_change_agent.application.artifacts.redaction import redact_text
from ai_code_change_agent.domain.changes.models import REASON_MAX, RepairEvidence
from ai_code_change_agent.validation.decision import command_outcome
from ai_code_change_agent.validation.schemas import (
    CheckKind,
    CheckRecord,
    CheckStatus,
    ValidationReport,
)

REPAIR_NO_PROGRESS = "repair_no_progress"
FEEDBACK_MAX_CHARS = 8000  # the implementation prompt caps the framed feedback at the same size
_OUTPUT_PER_COMMAND = 1500
_SUMMARY_MAX = 600
_MAX_TESTS = 20
_NOTE_MAX = 300

# pytest's summary ("FAILED tests/x.py::test_a - AssertionError", "ERROR tests/x.py") and verbose
# ("tests/x.py::test_a FAILED") lines; the test id is the evidence, never the message.
_TEST_SUMMARY = re.compile(r"^(?:FAILED|ERROR)\s+(\S+?\.py(?:::\S+)?)(?:\s|$)", re.MULTILINE)
_TEST_VERBOSE = re.compile(r"^(\S+?\.py::\S+)\s+(?:FAILED|ERROR)\b", re.MULTILINE)
_ERROR_LINE = re.compile(r"error|fail|exception|traceback|assert", re.IGNORECASE)
_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_HEX = re.compile(r"0x[0-9a-fA-F]+")
_SPACE = re.compile(r"\s+")
# Characters a stored one-line note never carries (controls, bidi and zero-width marks).
_UNSAFE = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2028\u2029\u2066-\u2069\ufeff]"
)


def failing_tests(output: str) -> list[str]:
    """The failing test ids a pytest output names, in order, without repeats (at most 20)."""
    found: list[str] = []
    for pattern in (_TEST_SUMMARY, _TEST_VERBOSE):
        for match in pattern.finditer(output):
            test = match.group(1)
            if test not in found:
                found.append(test)
    return found[:_MAX_TESTS]


def _normalized(line: str) -> str:
    """A line without the parts that differ between identical failures (durations, counts,
    addresses, spacing)."""
    return _SPACE.sub(" ", _NUMBER.sub("N", _HEX.sub("0x", line))).strip()[:200]


def error_head(output: str, lines: int = 3) -> list[str]:
    """The first few error-looking lines of a command's output, normalised."""
    heads = [_normalized(x) for x in output.splitlines() if _ERROR_LINE.search(x)]
    if not heads:
        heads = [_normalized(x) for x in output.splitlines() if x.strip()][-lines:]
    return heads[:lines]


def _failed_commands(report: ValidationReport) -> list[tuple[str, str, list[str], str]]:
    """(command id, status, failing tests, output tail) of every command whose outcome is FAILED
    (a record without an outcome: any status but PASSED, as before)."""
    return [
        (c.command_id, c.status, failing_tests(c.output_tail), c.output_tail)
        for c in report.commands
        if command_outcome(c) is CheckStatus.FAILED
    ]


# Checks that aggregate the commands: their detail also names commands that were BLOCKED, so the
# evidence is the FAILED commands instead (listed with their own evidence below).
_COMMAND_CHECKS = frozenset({CheckKind.REQUIRED_TESTS, CheckKind.COMMANDS})


def _check_detail(check: CheckRecord, report: ValidationReport) -> str:
    """A FAILED check's evidence: its fixed detail, or for an aggregate of commands the ids of
    the commands whose outcome is FAILED (a BLOCKED command's label never reaches the agent)."""
    if check.kind not in _COMMAND_CHECKS:
        return check.detail or check.status.value
    kinds = {"test"} if check.kind is CheckKind.REQUIRED_TESTS else None
    failed = [
        c.command_id
        for c in report.commands
        if command_outcome(c) is CheckStatus.FAILED and (kinds is None or c.kind in kinds)
    ]
    return f"did not pass: {', '.join(failed)}" if failed else check.status.value


def failure_fingerprint(report: ValidationReport) -> str:
    """sha256 of what failed: the failed checks (kind and fixed detail) and, per failed command,
    its id, status and failing test ids (or its normalised error head when no test is named).
    Two cycles with the same fingerprint failed the same way."""
    checks = sorted(
        (c.kind.value, _normalized(_check_detail(c, report)))
        for c in report.checks
        if c.status is CheckStatus.FAILED
    )
    commands = sorted(
        (cid, status, tests or error_head(tail))
        for cid, status, tests, tail in _failed_commands(report)
    )
    body = json.dumps({"checks": checks, "commands": commands}, sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()


def is_actionable(report: ValidationReport) -> bool:
    """A failed report the agent can act on: a FAILED check or a command whose outcome is FAILED
    (BLOCKED and SKIPPED results are never actionable)."""
    return bool(
        any(c.status is CheckStatus.FAILED for c in report.checks) or _failed_commands(report)
    )


def no_progress(
    previous_fingerprint: str | None,
    previous_changeset_sha256: str | None,
    fingerprint: str,
    changeset_sha256: str,
) -> bool:
    """The last repair cycle changed nothing and failed exactly as the one before it."""
    return previous_fingerprint == fingerprint and previous_changeset_sha256 == changeset_sha256


def _one_line(text: str, limit: int) -> str:
    return _SPACE.sub(" ", _UNSAFE.sub(" ", text)).strip()[:limit] or "-"


def _names(items: Iterable[str], limit: int = 3) -> str:
    items = list(items)
    more = f" (+{len(items) - limit} more)" if len(items) > limit else ""
    return ", ".join(items[:limit]) + more


@dataclass(frozen=True)
class RepairCycle:
    """Where the attempt stands: the cycle that just failed (1-based) and the total allowed."""

    failed_cycle: int
    max_cycles: int

    @property
    def next_cycle(self) -> int:
        return self.failed_cycle + 1

    @property
    def remaining_after_next(self) -> int:
        return max(self.max_cycles - self.next_cycle, 0)


def repair_note(report: ValidationReport, cycle: RepairCycle) -> str:
    """One line on why another cycle runs (stored on the attempt and logged; never a secret:
    only check kinds, command ids and test ids)."""
    checks = [c.kind.value for c in report.checks if c.status is CheckStatus.FAILED]
    commands = _failed_commands(report)
    tests = [t for _, _, ts, _ in commands for t in ts]
    parts = [f"cycle {cycle.next_cycle}/{cycle.max_cycles}"]
    if checks:
        parts.append(f"failed checks: {_names(checks)}")
    if commands:
        parts.append(f"failed commands: {_names(c[0] for c in commands)}")
    if tests:
        parts.append(f"failing tests: {_names(tests)}")
    text, _ = redact_text("; ".join(parts))
    return _one_line(text, min(_NOTE_MAX, REASON_MAX))


def repair_evidence(
    report: ValidationReport, changeset_sha256: str, cycle: RepairCycle
) -> RepairEvidence:
    return RepairEvidence(failure_fingerprint(report), changeset_sha256, repair_note(report, cycle))


def repair_feedback(
    report: ValidationReport,
    cycle: RepairCycle,
    *,
    previous_summary: str | None = None,
    previous_fingerprint: str | None = None,
) -> str:
    """The feedback text of the next implementation cycle (framed as untrusted by the prompt):
    the budget, the failed checks, the commands that did not pass with their failing tests, the
    files the failed cycle changed, the agent's own previous summary and the trimmed, redacted
    output. At most FEEDBACK_MAX_CHARS; the budget and evidence come before the output, so a cut
    only shortens the output."""
    lines = [
        f"Repair cycle {cycle.next_cycle} of {cycle.max_cycles} "
        f"({cycle.remaining_after_next} more after this one if it fails validation again).",
    ]
    if previous_fingerprint is not None and previous_fingerprint == failure_fingerprint(report):
        lines.append(
            "The previous correction failed in exactly the same way: change your approach; "
            "an identical result ends the attempt (repair_no_progress)."
        )
    checks = [c for c in report.checks if c.status is CheckStatus.FAILED]
    if checks:
        lines.append("Failed checks:")
        lines += [f"- {c.kind.value}: {_check_detail(c, report)}" for c in checks]
    commands = _failed_commands(report)
    if commands:
        lines.append("Commands that did not pass:")
        for cid, status, tests, _ in commands:
            record = next(c for c in report.commands if c.command_id == cid)
            exit_text = "" if record.exit_code is None else f", exit {record.exit_code}"
            reason = f", {record.reason}" if record.reason else ""
            lines.append(f"- {cid} ({status}{exit_text}{reason})")
            if tests:
                lines.append(f"  failing tests: {', '.join(tests)}")
    if report.changed_files:
        lines.append(
            "Files the failed cycle changed: "
            + ", ".join(f"{f.path} ({f.operation})" for f in report.changed_files[:50])
        )
    if previous_summary:
        summary = _one_line(previous_summary, _SUMMARY_MAX)
        lines.append(f"Your summary of the failed cycle: {summary}")
    output = [
        f"command {cid} output (last {_OUTPUT_PER_COMMAND} characters):\n"
        f"{tail[-_OUTPUT_PER_COMMAND:]}"
        for cid, _, _, tail in commands
        if tail.strip()
    ]
    if output:
        lines.append("Relevant output (trimmed):")
        lines += output
    text, _ = redact_text("\n".join(lines))
    return text[:FEEDBACK_MAX_CHARS]
