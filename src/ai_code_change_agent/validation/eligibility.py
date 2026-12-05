"""Delivery eligibility (R6): the ONE function every path to a delivery manifest, the FINAL gate
and the publisher uses (orchestration/steps.py: validate, the automatic FINAL policy, publish;
revisions and multi-repository children run the same steps).

A stored report's PASSED decision is not trusted on its own: the report must be internally
consistent (its decision is what its checks decide, every mandatory check is present and passed,
every command that claims PASSED really exited 0), at least one required test command must exist,
and every required test command must carry VERIFIED platform evidence bound to this attempt and
to this exact changeset. Reports written before platform evidence existed (evidence_version 0)
stay readable for reporting but are never deliverable. Kept out of the model validators so that
historical reports always load."""

import uuid
from collections.abc import Sequence

from ai_code_change_agent.application.workspaces.models import FileChange
from ai_code_change_agent.validation.decision import command_outcome, decide
from ai_code_change_agent.validation.git_inspector import changeset_sha256
from ai_code_change_agent.validation.schemas import (
    REPORT_EVIDENCE_VERSION,
    CheckKind,
    CheckStatus,
    Decision,
    ValidationReport,
)

VALIDATION_NOT_PASSED = "validation_not_passed"
REPORT_INCONSISTENT = "validation_report_inconsistent"
EVIDENCE_MISSING = "validation_evidence_missing"
EVIDENCE_MISMATCH = "validation_evidence_mismatch"
REFUSAL_CODES = frozenset(
    {VALIDATION_NOT_PASSED, REPORT_INCONSISTENT, EVIDENCE_MISSING, EVIDENCE_MISMATCH}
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
    }
)


def _inconsistent(report: ValidationReport) -> bool:
    if decide(report.checks)[0] is not report.decision:
        return True
    passed = {c.kind for c in report.checks if c.mandatory and c.status is CheckStatus.PASSED}
    if not passed >= MANDATORY_KINDS:
        return True
    for c in report.commands:
        if command_outcome(c) is not CheckStatus.PASSED:
            return True
        if c.status != "PASSED" or c.exit_code != 0:
            return True
    return not any(c.kind == "test" and c.required for c in report.commands)


def delivery_refusals(
    report: ValidationReport,
    *,
    attempt_id: uuid.UUID | str,
    changes: Sequence[FileChange],
    base_commit_sha: str,
) -> list[str]:
    """Why `report` must not be delivered for this attempt and changeset (fixed codes, in a
    stable order); empty when it is eligible."""
    found: list[str] = []
    if report.decision is not Decision.PASSED:
        found.append(VALIDATION_NOT_PASSED)
    if _inconsistent(report):
        found.append(REPORT_INCONSISTENT)
    tests = [c for c in report.commands if c.kind == "test"]
    if report.evidence_version < REPORT_EVIDENCE_VERSION or any(
        c.evidence is None or not c.evidence.verified for c in tests
    ):
        found.append(EVIDENCE_MISSING)
    expected = changeset_sha256(tuple(changes))
    mismatch = report.base_commit_sha != base_commit_sha or report.changeset_sha256 != expected
    for c in tests:
        ev = c.evidence
        if ev is not None and (
            ev.binding.attempt_id != str(attempt_id)
            or ev.binding.changeset_sha256 != report.changeset_sha256
            or ev.binding.command_id != c.command_id
        ):
            mismatch = True
    if mismatch:
        found.append(EVIDENCE_MISMATCH)
    return found
