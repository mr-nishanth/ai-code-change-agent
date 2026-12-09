"""Delivery eligibility (R6): the ONE function every path to a delivery manifest, the FINAL gate
and the publisher uses (orchestration/steps.py: validate, the automatic FINAL policy, publish;
revisions and multi-repository children run the same steps).

A stored report's PASSED decision is not trusted on its own: the report must be internally
consistent (its decision is what its checks decide, every mandatory check is present and passed,
every command that claims PASSED really exited 0), at least one required test command must exist,
and every required test command must carry VERIFIED platform evidence bound to this attempt and
to this exact changeset. Reports written before platform evidence existed (evidence_version 0)
stay readable for reporting but are never deliverable; so do reports written before the
source-coverage check existed (the check is mandatory: they are refused as inconsistent). Kept
out of the model validators so that historical reports always load.

One explicit branch delivers a NOT_VALIDATED report (the Story's "Skip validation" task option,
docs/SECURITY.md "Unvalidated delivery"): only when the worker's ALLOW_UNVALIDATED_DELIVERY setting
(read at worker start) is on, the attempt's own task-option snapshot asks for it, the report says
so consistently (every static mandatory check PASSED, exactly the validation checks SKIPPED as
opted out, no command claiming PASSED) and the report is bound to this attempt, base commit and
changeset."""

import hashlib
import json
import uuid
from collections.abc import Sequence

from ai_code_change_agent.application.jira.task_options import TaskOptions
from ai_code_change_agent.application.workspaces.models import FileChange
from ai_code_change_agent.domain.changes.models import TaskOption
from ai_code_change_agent.domain.repositories.command_policy import CommandKind
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.validation.classification import ReasonCode
from ai_code_change_agent.validation.decision import command_outcome, decide
from ai_code_change_agent.validation.git_inspector import changeset_sha256
from ai_code_change_agent.validation.schemas import (
    REPORT_EVIDENCE_VERSION,
    CheckKind,
    CheckStatus,
    CommandRecord,
    Decision,
    ResultEvidence,
    ValidationReport,
)

VALIDATION_NOT_PASSED = "validation_not_passed"
REPORT_INCONSISTENT = "validation_report_inconsistent"
EVIDENCE_MISSING = "validation_evidence_missing"
EVIDENCE_MISMATCH = "validation_evidence_mismatch"
REFUSAL_CODES = frozenset(
    {VALIDATION_NOT_PASSED, REPORT_INCONSISTENT, EVIDENCE_MISSING, EVIDENCE_MISMATCH}
)
# The opt-out branch's own refusals: the operator's switch is off (now), or this attempt's
# snapshot never asked for it.
VALIDATION_OPT_OUT_NOT_ENABLED = "validation_opt_out_not_enabled"
VALIDATION_OPT_OUT_NOT_REQUESTED = "validation_opt_out_not_requested"
OPT_OUT_REFUSAL_CODES = frozenset(
    {VALIDATION_OPT_OUT_NOT_ENABLED, VALIDATION_OPT_OUT_NOT_REQUESTED}
)
MANDATORY_KINDS = frozenset(
    {
        CheckKind.CHANGESET_PRESENT,
        CheckKind.PATH_SAFETY,
        CheckKind.PROTECTED_PATHS,
        CheckKind.TEST_HARNESS,
        CheckKind.PLAN_SCOPE,
        CheckKind.CHANGE_LIMITS,
        CheckKind.SECRETS,
        CheckKind.REBUILD_INTEGRITY,
        CheckKind.TEST_EVIDENCE_INTEGRITY,
        CheckKind.REQUIRED_TESTS,
        CheckKind.COMMANDS,
        # reports written before the source-coverage check existed lack it: never deliverable
        CheckKind.SOURCE_COVERAGE,
    }
)


def _verified_contradiction(command: CommandRecord, ev: ResultEvidence) -> bool:
    """Verified evidence must describe a complete, failure-free run that executed a passing test:
    anything else contradicts the verification itself (a worker bug or an altered artifact)."""
    r = ev.runner
    if r is None:
        return True
    counted = r.passed + r.failed + r.errors + r.skipped + r.xfailed + r.xpassed + r.not_run
    return bool(
        ev.reason_code is not None
        or ev.detail is not None
        or ev.timed_out
        or ev.process_status != "PASSED"
        or ev.exit_code != command.exit_code
        or r.exitstatus != 0
        or not r.session_complete
        or r.interrupted
        or r.stopped_early
        or r.failed
        or r.errors
        or r.not_run
        or r.passed <= 0
        or counted != r.collected
    )


def _record_inconsistent(c: CommandRecord) -> bool:
    """A record whose outcome claims PASSED must have run to exit 0 (optional ones included)."""
    if command_outcome(c) is CheckStatus.PASSED:
        return c.status != "PASSED" or c.exit_code != 0
    return False


def _inconsistent(report: ValidationReport) -> bool:
    if decide(report.checks)[0] is not report.decision:
        return True
    passed = {c.kind for c in report.checks if c.mandatory and c.status is CheckStatus.PASSED}
    if not passed >= MANDATORY_KINDS:
        return True
    for c in report.commands:
        if _record_inconsistent(c):
            return True
        if c.required and command_outcome(c) is not CheckStatus.PASSED:
            return True
        ev = c.evidence
        verified = c.required and c.kind == "test" and ev is not None and ev.verified
        if verified and ev is not None and _verified_contradiction(c, ev):
            return True
    return not any(c.kind == "test" and c.required for c in report.commands)


def _argv_sha256(argv: Sequence[str]) -> str:
    return hashlib.sha256(json.dumps(list(argv)).encode()).hexdigest()


def _profile_mismatch(tests: Sequence[CommandRecord], profile: RepositoryProfile) -> bool:
    """The report's required test commands are exactly the profile's test commands, each bound to
    the argv the profile defines (a report that omits or alters a test command is refused)."""
    expected = {c.id: _argv_sha256(c.argv) for c in profile.commands if c.kind is CommandKind.TEST}
    if {c.command_id for c in tests} != set(expected):
        return True
    return any(
        c.evidence is not None and c.evidence.binding.argv_sha256 != expected[c.command_id]
        for c in tests
    )


# Validation checks that execute something: SKIPPED (opted out) in a NOT_VALIDATED report. Every
# other mandatory kind is static and must have PASSED.
_EXECUTED_KINDS = frozenset(
    {CheckKind.REQUIRED_TESTS, CheckKind.COMMANDS, CheckKind.SOURCE_COVERAGE}
)


def _opt_out_inconsistent(report: ValidationReport) -> bool:
    if decide(report.checks)[0] is not Decision.NOT_VALIDATED:
        return True
    if report.evidence_version < REPORT_EVIDENCE_VERSION:
        return True
    recorded = _report_options(report)
    if recorded is None or not recorded.skip_validation:
        return True
    mandatory = [c for c in report.checks if c.mandatory]
    opted_out = ReasonCode.VALIDATION_OPTED_OUT.value
    skipped = {
        c.kind for c in mandatory if c.status is CheckStatus.SKIPPED and c.reason_code == opted_out
    }
    passed = {c.kind for c in mandatory if c.status is CheckStatus.PASSED}
    if skipped != _EXECUTED_KINDS or not passed >= MANDATORY_KINDS - _EXECUTED_KINDS:
        return True
    if any(c.kind in _EXECUTED_KINDS for c in mandatory if c.status is CheckStatus.PASSED):
        return True
    return any(
        command_outcome(c) is CheckStatus.PASSED or c.status == "PASSED" for c in report.commands
    )


def _report_options(report: ValidationReport) -> TaskOptions | None:
    """The options the report was judged with; None when one is not a known option."""
    try:
        return TaskOptions.of_snapshot(TaskOption(o) for o in report.task_options)
    except ValueError:
        return None


def _unvalidated_refusals(
    report: ValidationReport,
    *,
    attempt_id: uuid.UUID | str,
    changes: Sequence[FileChange],
    base_commit_sha: str,
    task_options: TaskOptions | None,
    allow_unvalidated: bool,
) -> list[str]:
    found: list[str] = []
    if not allow_unvalidated:
        found.append(VALIDATION_OPT_OUT_NOT_ENABLED)
    if task_options is None or not task_options.skip_validation:
        found.append(VALIDATION_OPT_OUT_NOT_REQUESTED)
    if _opt_out_inconsistent(report) or _options_unchecked(report, task_options):
        found.append(REPORT_INCONSISTENT)
    if (
        report.base_commit_sha != base_commit_sha
        or report.changeset_sha256 != changeset_sha256(tuple(changes))
        or report.attempt_id != str(attempt_id)
        or (task_options is not None and _options_differ(report, task_options))
    ):
        found.append(EVIDENCE_MISMATCH)
    return found


def _options_unchecked(report: ValidationReport, options: TaskOptions | None) -> bool:
    """A test-file option is set and the report does not show its check PASSED."""
    if options is None or not options.forbids_new_tests:
        return False
    return not any(
        c.kind is CheckKind.TASK_OPTIONS and c.status is CheckStatus.PASSED for c in report.checks
    )


def _options_differ(report: ValidationReport, options: TaskOptions) -> bool:
    """The report was judged with other task options than the attempt's snapshot."""
    return sorted(report.task_options) != sorted(o.value for o in options.codes)


def evidence_unverified(command: CommandRecord) -> bool:
    """The test command has no platform evidence, or evidence the platform did not verify."""
    return command.evidence is None or not command.evidence.verified


def evidence_unbound(
    command: CommandRecord, *, attempt_id: uuid.UUID | str, changeset_sha256: str
) -> bool:
    """The test command's evidence is bound to another attempt, changeset or command, or claims
    verification without an execution id (False without evidence: see `evidence_unverified`)."""
    ev = command.evidence
    return ev is not None and (
        ev.binding.attempt_id != str(attempt_id)
        or ev.binding.changeset_sha256 != changeset_sha256
        or ev.binding.command_id != command.command_id
        or (ev.verified and not ev.binding.execution_id)
    )


def delivery_refusals(
    report: ValidationReport,
    *,
    attempt_id: uuid.UUID | str,
    changes: Sequence[FileChange],
    base_commit_sha: str,
    profile: RepositoryProfile | None = None,
    job_id: str | None = None,
    task_options: TaskOptions | None = None,
    allow_unvalidated: bool = False,
) -> list[str]:
    """Why `report` must not be delivered for this attempt and changeset (fixed codes, in a
    stable order); empty when it is eligible. `profile`: the attempt's published profile (the
    report's required test commands must be exactly its test commands, bound to their argv).
    `job_id`: the job that ran this validation, when the caller IS that job (the validate step);
    later steps run in other jobs and only check that every test command names the same job.
    A report from before platform evidence existed is refused first as evidence missing.
    `task_options`: the attempt's task-option snapshot (the report must have been judged with it);
    `allow_unvalidated`: the worker's ALLOW_UNVALIDATED_DELIVERY setting. A NOT_VALIDATED report
    takes the opt-out branch alone (`_unvalidated_refusals`)."""
    if report.decision is Decision.NOT_VALIDATED:
        return _unvalidated_refusals(
            report,
            attempt_id=attempt_id,
            changes=changes,
            base_commit_sha=base_commit_sha,
            task_options=task_options,
            allow_unvalidated=allow_unvalidated,
        )
    found: list[str] = []
    legacy = report.evidence_version < REPORT_EVIDENCE_VERSION
    tests = [c for c in report.commands if c.kind == "test" and c.required]
    if legacy or any(evidence_unverified(c) for c in tests):
        found.append(EVIDENCE_MISSING)
    if report.decision is not Decision.PASSED:
        found.append(VALIDATION_NOT_PASSED)
    if _inconsistent(report) or _options_unchecked(report, task_options):
        found.append(REPORT_INCONSISTENT)
    expected = changeset_sha256(tuple(changes))
    mismatch = report.base_commit_sha != base_commit_sha or report.changeset_sha256 != expected
    jobs = {c.evidence.binding.job_id for c in tests if c.evidence is not None}
    if len(jobs) > 1 or (job_id is not None and jobs and jobs != {job_id}):
        mismatch = True
    for c in tests:
        if evidence_unbound(c, attempt_id=attempt_id, changeset_sha256=report.changeset_sha256):
            mismatch = True
    if profile is not None and _profile_mismatch(tests, profile):
        mismatch = True
    if task_options is not None and _options_differ(report, task_options):
        mismatch = True
    if mismatch:
        found.append(EVIDENCE_MISMATCH)
    if legacy:  # the documented code first (docs/OPERATIONS-RUNBOOK.md, in-flight attempts)
        found.sort(key=lambda code: code != EVIDENCE_MISSING)
    else:
        found.sort(key=lambda code: code != VALIDATION_NOT_PASSED)
    return found
