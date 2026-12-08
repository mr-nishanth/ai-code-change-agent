"""Delivery eligibility (R6): one shared function decides whether a stored validation report may
reach the delivery manifest, the FINAL gate and the publisher. A PASSED decision is not enough:
the report must be internally consistent, carry every mandatory check, and every required test
command must have verified platform evidence bound to this attempt and this changeset."""

import uuid
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.jira.task_options import TaskOptions
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.domain.changes.models import TaskOption
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.validation.eligibility import delivery_refusals
from ai_code_change_agent.validation.engine import ValidationEngine, ValidationInput
from ai_code_change_agent.validation.schemas import (
    CheckKind,
    CheckRecord,
    CheckStatus,
    CommandRecord,
    Decision,
    ValidationReport,
)
from tests.support.changes import python_profile
from tests.support.workflow import FILES, PLAN
from tests.unit.execution.fakes import ListBaseline, make_runtime

CHANGES = (FileChange("app/greeting.py", ChangeOp.MODIFY, b"def greet():\n    return 'Bye'\n"),)
PROFILE = RepositoryProfile.model_validate(python_profile())


async def passed(tmp_path: Path) -> tuple[ValidationReport, uuid.UUID]:
    runtime, _ = make_runtime(tmp_path)
    attempt = uuid.uuid4()

    async def baseline() -> ListBaseline:
        return ListBaseline(dict(FILES))

    report = await ValidationEngine(runtime).validate(
        ValidationInput(
            uuid.uuid4(), attempt, uuid.uuid4(), uuid.uuid4(), "c" * 40, PROFILE, PLAN, CHANGES,
            baseline,
        )
    )  # fmt: skip
    assert report.decision is Decision.PASSED, report.reasons
    return report, attempt


def refusals(report: ValidationReport, attempt: uuid.UUID, **kw: Any) -> list[str]:
    return delivery_refusals(
        report,
        attempt_id=attempt,
        changes=kw.get("changes", CHANGES),
        base_commit_sha=kw.get("base", "c" * 40),
        profile=kw.get("profile"),
        job_id=kw.get("job_id"),
    )


def _test_command(report: ValidationReport, **update: Any) -> ValidationReport:
    commands = [c.model_copy(update=update) if c.kind == "test" else c for c in report.commands]
    return report.model_copy(update={"commands": commands})


def _evidence(report: ValidationReport, **update: Any) -> ValidationReport:
    test = next(c for c in report.commands if c.kind == "test")
    assert test.evidence is not None
    return _test_command(report, evidence=test.evidence.model_copy(update=update))


async def test_a_report_with_verified_bound_evidence_is_eligible(tmp_path: Path) -> None:
    report, attempt = await passed(tmp_path)
    assert refusals(report, attempt) == []


async def test_a_report_that_did_not_pass_is_refused(tmp_path: Path) -> None:
    report, attempt = await passed(tmp_path)
    failed = report.model_copy(update={"decision": Decision.FAILED})
    assert refusals(failed, attempt)[0] == "validation_not_passed"


async def test_a_legacy_report_without_evidence_is_never_deliverable(tmp_path: Path) -> None:
    report, attempt = await passed(tmp_path)
    legacy = _test_command(report, evidence=None).model_copy(update={"evidence_version": 0})
    assert "validation_evidence_missing" in refusals(legacy, attempt)
    # a report written before evidence existed does not even carry the evidence fields
    doc = legacy.model_dump(mode="json")
    for c in doc["commands"]:
        c.pop("evidence")
        c.pop("output_truncated")
    doc.pop("evidence_version")
    doc["checks"] = [c for c in doc["checks"] if c["kind"] != "test_evidence_integrity"]
    old = ValidationReport.model_validate(doc)
    assert old.evidence_version == 0
    assert "validation_evidence_missing" in refusals(old, attempt)


async def test_unverified_evidence_is_refused(tmp_path: Path) -> None:
    report, attempt = await passed(tmp_path)
    rejected = _evidence(report, verification="rejected", reason_code="no_tests_executed")
    assert "validation_evidence_missing" in refusals(rejected, attempt)
    assert "validation_evidence_missing" in refusals(_test_command(report, evidence=None), attempt)


async def test_evidence_of_another_attempt_or_changeset_is_refused(tmp_path: Path) -> None:
    report, attempt = await passed(tmp_path)
    test = next(c for c in report.commands if c.kind == "test")
    assert test.evidence is not None
    other = test.evidence.binding.model_copy(update={"attempt_id": str(uuid.uuid4())})
    assert "validation_evidence_mismatch" in refusals(_evidence(report, binding=other), attempt)
    stale = test.evidence.binding.model_copy(update={"changeset_sha256": "0" * 64})
    assert "validation_evidence_mismatch" in refusals(_evidence(report, binding=stale), attempt)
    assert "validation_evidence_mismatch" in refusals(report, uuid.uuid4())


async def test_a_report_for_another_changeset_or_base_is_refused(tmp_path: Path) -> None:
    report, attempt = await passed(tmp_path)
    other = (FileChange("app/greeting.py", ChangeOp.MODIFY, b"x = 1\n"),)
    assert "validation_evidence_mismatch" in refusals(report, attempt, changes=other)
    assert "validation_evidence_mismatch" in refusals(report, attempt, base="d" * 40)


async def test_an_internally_inconsistent_passed_report_is_refused(tmp_path: Path) -> None:
    report, attempt = await passed(tmp_path)
    failing = CheckRecord(kind=CheckKind.SECRETS, status=CheckStatus.FAILED, detail="x")
    checks = [failing if c.kind is CheckKind.SECRETS else c for c in report.checks]
    assert "validation_report_inconsistent" in refusals(
        report.model_copy(update={"checks": checks}), attempt
    )
    no_checks = report.model_copy(update={"checks": []})
    assert "validation_report_inconsistent" in refusals(no_checks, attempt)
    missing = [c for c in report.checks if c.kind is not CheckKind.REQUIRED_TESTS]
    assert "validation_report_inconsistent" in refusals(
        report.model_copy(update={"checks": missing}), attempt
    )
    # a command whose outcome says PASSED over a failed execution
    odd = _test_command(report, status="FAILED", exit_code=1)
    assert "validation_report_inconsistent" in refusals(odd, attempt)
    lint_failed = [
        c.model_copy(update={"status": "FAILED", "exit_code": 1}) if c.kind == "lint" else c
        for c in report.commands
    ]
    assert "validation_report_inconsistent" in refusals(
        report.model_copy(update={"commands": lint_failed}), attempt
    )


async def test_a_report_whose_only_test_command_is_optional_is_refused(tmp_path: Path) -> None:
    report, attempt = await passed(tmp_path)
    assert "validation_report_inconsistent" in refusals(
        _test_command(report, required=False), attempt
    )
    no_tests = report.model_copy(
        update={"commands": [c for c in report.commands if c.kind != "test"]}
    )
    assert "validation_report_inconsistent" in refusals(no_tests, attempt)


def test_refusal_codes_are_fixed() -> None:
    from ai_code_change_agent.validation import eligibility

    assert (
        frozenset(
            {
                "validation_not_passed",
                "validation_report_inconsistent",
                "validation_evidence_missing",
                "validation_evidence_mismatch",
            }
        )
        == eligibility.REFUSAL_CODES
    )
    assert isinstance(CommandRecord, type)


# ----- fix wave 1 (F9) ----------------------------------------------------------------------------


def _runner(report: ValidationReport, **update: Any) -> ValidationReport:
    test = next(c for c in report.commands if c.kind == "test")
    assert test.evidence is not None and test.evidence.runner is not None
    runner = test.evidence.runner.model_copy(update=update)
    return _evidence(report, runner=runner)


@pytest.mark.parametrize(
    "update",
    [
        {"failed": 3},
        {"errors": 1},
        {"interrupted": True},
        {"session_complete": False},
        {"stopped_early": True},
        {"not_run": 1},
        {"exitstatus": 1},
        {"exitstatus": None},
        {"passed": 0, "skipped": 2},
        {"collected": 99},
    ],
)
async def test_verified_evidence_that_contradicts_a_pass_is_refused(
    tmp_path: Path, update: dict[str, Any]
) -> None:
    report, attempt = await passed(tmp_path)
    assert "validation_report_inconsistent" in refusals(_runner(report, **update), attempt)


@pytest.mark.parametrize(
    "update",
    [
        {"timed_out": True},
        {"process_status": "TIMED_OUT"},
        {"reason_code": "tests_interrupted"},
        {"output_truncated": False, "exit_code": 0, "detail": "duplicate_frame"},
    ],
)
async def test_verified_evidence_with_a_contradicting_process_fact_is_refused(
    tmp_path: Path, update: dict[str, Any]
) -> None:
    report, attempt = await passed(tmp_path)
    assert "validation_report_inconsistent" in refusals(_evidence(report, **update), attempt)


async def test_evidence_bound_to_another_job_or_argv_or_without_an_execution_is_refused(
    tmp_path: Path,
) -> None:
    report, attempt = await passed(tmp_path)
    test = next(c for c in report.commands if c.kind == "test")
    assert test.evidence is not None
    binding = test.evidence.binding

    def bound(**update: Any) -> ValidationReport:
        return _evidence(report, binding=binding.model_copy(update=update))

    with_job = bound(job_id="job-a")
    assert refusals(with_job, attempt, job_id="job-a", profile=PROFILE) == []
    assert "validation_evidence_mismatch" in refusals(with_job, attempt, job_id="job-b")
    assert "validation_evidence_mismatch" in refusals(report, attempt, job_id="job-b")
    assert "validation_evidence_mismatch" in refusals(
        bound(argv_sha256="0" * 64), attempt, profile=PROFILE
    )
    assert "validation_evidence_mismatch" in refusals(bound(execution_id=None), attempt)


async def test_a_report_missing_a_test_command_of_the_profile_is_refused(tmp_path: Path) -> None:
    report, attempt = await passed(tmp_path)
    doc = python_profile()
    extra = dict(doc["commands"][0], id="test-integration")
    two = RepositoryProfile.model_validate({**doc, "commands": [*doc["commands"], extra]})
    assert refusals(report, attempt, profile=PROFILE) == []
    assert "validation_evidence_mismatch" in refusals(report, attempt, profile=two)


async def test_a_legacy_report_is_refused_first_as_missing_evidence(tmp_path: Path) -> None:
    report, attempt = await passed(tmp_path)
    legacy = _test_command(report, evidence=None).model_copy(update={"evidence_version": 0})
    without_check = legacy.model_copy(
        update={
            "checks": [c for c in legacy.checks if c.kind is not CheckKind.TEST_EVIDENCE_INTEGRITY]
        }
    )
    for old in (legacy, without_check):
        assert refusals(old, attempt)[0] == "validation_evidence_missing"


async def test_optional_commands_are_not_held_to_the_required_rules(tmp_path: Path) -> None:
    report, attempt = await passed(tmp_path)
    optional_lint = CommandRecord(
        command_id="lint-extra",
        kind="lint",
        status="FAILED",
        exit_code=1,
        duration_ms=1,
        outcome=CheckStatus.FAILED,
        reason_code="command_failed",
        repair_eligible=True,
        required=False,
    )
    optional_test = CommandRecord(
        command_id="test-extra",
        kind="test",
        status="FAILED",
        exit_code=1,
        duration_ms=1,
        outcome=CheckStatus.FAILED,
        reason_code="tests_failed",
        repair_eligible=True,
        required=False,
    )
    with_optional = report.model_copy(
        update={"commands": [*report.commands, optional_lint, optional_test]}
    )
    assert refusals(with_optional, attempt) == []
    # an optional record must still be consistent in itself
    lying = optional_lint.model_copy(
        update={"outcome": CheckStatus.PASSED, "reason_code": None, "repair_eligible": False}
    )
    assert "validation_report_inconsistent" in refusals(
        report.model_copy(update={"commands": [*report.commands, lying]}), attempt
    )


async def test_a_report_without_the_source_coverage_check_is_refused(tmp_path: Path) -> None:
    """Reports written before the check existed are never deliverable (fail closed)."""
    report, attempt = await passed(tmp_path)
    assert any(c.kind is CheckKind.SOURCE_COVERAGE for c in report.checks)
    older = report.model_copy(
        update={"checks": [c for c in report.checks if c.kind is not CheckKind.SOURCE_COVERAGE]}
    )
    assert older.decision is Decision.PASSED
    assert "validation_report_inconsistent" in refusals(older, attempt)


async def test_a_blocked_source_coverage_check_is_refused_whatever_the_decision(
    tmp_path: Path,
) -> None:
    report, attempt = await passed(tmp_path)
    checks = [
        CheckRecord(
            kind=c.kind, status=CheckStatus.BLOCKED, detail="no passing test imports: app/x.py",
            reason_code="source_change_unvalidated",
        )
        if c.kind is CheckKind.SOURCE_COVERAGE
        else c
        for c in report.checks
    ]  # fmt: skip
    forged = report.model_copy(update={"checks": checks})  # decision still claims PASSED
    assert "validation_report_inconsistent" in refusals(forged, attempt)


async def test_a_no_tests_option_requires_a_passed_task_options_check(tmp_path: Path) -> None:
    report, attempt = await passed(tmp_path)
    options = TaskOptions(frozenset({TaskOption.NO_NEW_TESTS}))
    unchecked = report.model_copy(update={"task_options": [TaskOption.NO_NEW_TESTS.value]})

    def judge(r: ValidationReport) -> list[str]:
        return delivery_refusals(
            r, attempt_id=attempt, changes=CHANGES, base_commit_sha="c" * 40, task_options=options
        )

    assert judge(unchecked) == ["validation_report_inconsistent"]
    checked = unchecked.model_copy(
        update={
            "checks": [
                *unchecked.checks,
                CheckRecord(kind=CheckKind.TASK_OPTIONS, status=CheckStatus.PASSED),
            ]
        }
    )
    assert judge(checked) == []
