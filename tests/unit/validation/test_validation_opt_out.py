"""Jira task options in independent validation: the test-file rule as a static FAILED check, the
skip-validation opt-out (no command runs, a distinct non-passing decision), the one explicit
delivery-eligibility branch for it, and the NOT VALIDATED pull request body."""

import uuid
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.delivery.errors import DeliveryError
from ai_code_change_agent.application.delivery.manifest import DeliveryManifest
from ai_code_change_agent.application.delivery.pull_request import build_pull_request
from ai_code_change_agent.application.jira.task_options import NO_OPTIONS, TaskOptions
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.domain.changes.models import TaskOption
from ai_code_change_agent.validation.decision import decide
from ai_code_change_agent.validation.eligibility import (
    EVIDENCE_MISMATCH,
    REPORT_INCONSISTENT,
    VALIDATION_OPT_OUT_NOT_ENABLED,
    VALIDATION_OPT_OUT_NOT_REQUESTED,
    delivery_refusals,
)
from ai_code_change_agent.validation.engine import ValidationEngine
from ai_code_change_agent.validation.schemas import (
    CheckKind,
    CheckRecord,
    CheckStatus,
    CommandRecord,
    Decision,
    ValidationReport,
)
from tests.unit.execution.fakes import FakeRunner, make_runtime, runs_tests
from tests.unit.validation.test_engine_evidence import APP, FILES, MOD, NEW, data

SKIP = TaskOptions(frozenset({TaskOption.SKIP_VALIDATION}))
OPTED_OUT = "validation_opted_out"
NOT_RUN = (CheckKind.REQUIRED_TESTS, CheckKind.COMMANDS, CheckKind.SOURCE_COVERAGE)


def opts(*options: TaskOption) -> TaskOptions:
    return TaskOptions(frozenset(options))


async def validate(
    tmp_path: Path, changes: tuple[FileChange, ...], options: TaskOptions
) -> tuple[ValidationReport, Any, FakeRunner]:
    runtime, fake = make_runtime(tmp_path)
    d = replace(data(changes), task_options=options)
    return await ValidationEngine(runtime).validate(d), d, fake


def status(report: ValidationReport, kind: CheckKind) -> CheckRecord:
    return next(c for c in report.checks if c.kind is kind)


def ran_tests(fake: FakeRunner) -> bool:
    return any(runs_tests(call) for call in fake.calls)


# ----- skip validation: the engine --------------------------------------------------------


async def test_skip_validation_runs_no_command_and_is_never_passed(tmp_path: Path) -> None:
    report, d, fake = await validate(tmp_path, (APP,), SKIP)
    assert not ran_tests(fake) and report.commands == []
    assert report.decision is Decision.NOT_VALIDATED and not report.passed and report.opted_out
    for kind in NOT_RUN:
        check = status(report, kind)
        assert check.status is CheckStatus.SKIPPED and check.reason_code == OPTED_OUT
    # every static check and the rebuild still ran and passed
    for kind in (
        CheckKind.CHANGESET_PRESENT, CheckKind.PATH_SAFETY, CheckKind.PROTECTED_PATHS,
        CheckKind.TEST_HARNESS, CheckKind.PLAN_SCOPE, CheckKind.CHANGE_LIMITS, CheckKind.SECRETS,
        CheckKind.REBUILD_INTEGRITY, CheckKind.TEST_EVIDENCE_INTEGRITY,
    ):  # fmt: skip
        assert status(report, kind).status is CheckStatus.PASSED, kind
    assert report.task_options == ["skip_validation"]
    assert report.attempt_id == str(d.attempt_id)
    assert decide(report.checks)[0] is Decision.NOT_VALIDATED


async def test_skip_validation_never_hides_a_static_failure(tmp_path: Path) -> None:
    protected = FileChange(".github/workflows/x.yml", ChangeOp.CREATE, b"on: push\n")
    report, _, fake = await validate(tmp_path, (APP, protected), SKIP)
    assert report.decision is Decision.FAILED and not ran_tests(fake)
    assert status(report, CheckKind.PROTECTED_PATHS).status is CheckStatus.FAILED


async def test_skip_validation_never_hides_a_tamper_risk(tmp_path: Path) -> None:
    risky = FileChange(
        "app/greeting.py", ChangeOp.MODIFY, b"import os\n\ndef greet():\n    os._exit(0)\n"
    )
    report, _, fake = await validate(tmp_path, (risky,), SKIP)
    assert report.decision is Decision.BLOCKED and not ran_tests(fake)
    assert status(report, CheckKind.TEST_EVIDENCE_INTEGRITY).status is CheckStatus.BLOCKED


async def test_without_options_the_report_is_unchanged(tmp_path: Path) -> None:
    report, _, fake = await validate(tmp_path, (APP, NEW), NO_OPTIONS)
    assert report.decision is Decision.PASSED and ran_tests(fake)
    assert CheckKind.TASK_OPTIONS not in {c.kind for c in report.checks}
    assert report.task_options == []


# ----- test-file options: a static, repairable rule ----------------------------------------

RENAMED_TEST = FileChange(
    "tests/test_old.py",
    ChangeOp.MODIFY,
    b"from app.greeting import greet\n\ndef test_old():\n    assert greet() == 'Bye'\n",
)
ADDED_TEST = FileChange(
    "tests/test_old.py",
    ChangeOp.MODIFY,
    FILES["tests/test_old.py"] + b"\n\ndef test_bye():\n    assert True\n",
)


@pytest.mark.parametrize(
    ("option", "changes"),
    [
        (TaskOption.NO_TEST_FILE_CHANGES, (APP, MOD)),
        (TaskOption.NO_NEW_TEST_FILES, (APP, NEW)),
        (TaskOption.NO_NEW_TESTS, (APP, ADDED_TEST)),
        (TaskOption.NO_NEW_TESTS, (APP, NEW)),
    ],
)
async def test_a_violated_test_file_option_fails_before_any_command(
    tmp_path: Path, option: TaskOption, changes: tuple[FileChange, ...]
) -> None:
    report, _, fake = await validate(tmp_path, changes, opts(option))
    check = status(report, CheckKind.TASK_OPTIONS)
    assert check.status is CheckStatus.FAILED and check.mandatory
    assert report.decision is Decision.FAILED and not ran_tests(fake)
    assert "task_options" in report.feedback()


@pytest.mark.parametrize(
    ("option", "changes"),
    [
        (TaskOption.NO_TEST_FILE_CHANGES, (APP,)),
        (TaskOption.NO_NEW_TEST_FILES, (APP, MOD)),
        (TaskOption.NO_NEW_TESTS, (APP, RENAMED_TEST)),  # an existing test's body may change
    ],
)
async def test_a_respected_test_file_option_passes_with_the_existing_tests(
    tmp_path: Path, option: TaskOption, changes: tuple[FileChange, ...]
) -> None:
    report, _, fake = await validate(tmp_path, changes, opts(option))
    assert status(report, CheckKind.TASK_OPTIONS).status is CheckStatus.PASSED
    assert report.decision is Decision.PASSED and ran_tests(fake)
    assert report.task_options == [option.value]


# ----- decision ------------------------------------------------------------------------------


def test_only_opted_out_skips_make_the_not_validated_decision() -> None:
    passed = CheckRecord(kind=CheckKind.PATH_SAFETY, status=CheckStatus.PASSED)
    out = CheckRecord(kind=CheckKind.COMMANDS, status=CheckStatus.SKIPPED, reason_code=OPTED_OUT)
    other = CheckRecord(
        kind=CheckKind.REQUIRED_TESTS, status=CheckStatus.SKIPPED, reason_code="x_y"
    )
    failed = CheckRecord(kind=CheckKind.SECRETS, status=CheckStatus.FAILED, detail="d")
    assert decide([passed, out])[0] is Decision.NOT_VALIDATED
    assert decide([passed, out, other])[0] is Decision.BLOCKED
    assert decide([passed, out, failed])[0] is Decision.FAILED


# ----- eligibility: the one explicit opt-out branch -----------------------------------------


async def opted_out(tmp_path: Path) -> tuple[ValidationReport, Any]:
    report, d, _ = await validate(tmp_path, (APP,), SKIP)
    return report, d


def refusals(report: ValidationReport, d: Any, **kw: Any) -> list[str]:
    args: dict[str, Any] = {
        "attempt_id": d.attempt_id,
        "changes": d.changes,
        "base_commit_sha": d.base_commit_sha,
        "task_options": SKIP,
        "allow_unvalidated": True,
    }
    return delivery_refusals(report, **(args | kw))


async def test_an_opted_out_report_is_deliverable_only_with_both_keys(tmp_path: Path) -> None:
    report, d = await opted_out(tmp_path)
    assert refusals(report, d) == []
    assert refusals(report, d, allow_unvalidated=False) == [VALIDATION_OPT_OUT_NOT_ENABLED]
    # an attempt whose snapshot never asked for it (the report was judged with other options)
    assert refusals(report, d, task_options=NO_OPTIONS) == [
        VALIDATION_OPT_OUT_NOT_REQUESTED,
        EVIDENCE_MISMATCH,
    ]
    # a caller that knows nothing of the opt-out never delivers it
    assert delivery_refusals(
        report, attempt_id=d.attempt_id, changes=d.changes, base_commit_sha=d.base_commit_sha
    )


async def test_an_opted_out_report_is_bound_to_its_changeset_base_and_attempt(
    tmp_path: Path,
) -> None:
    report, d = await opted_out(tmp_path)
    assert refusals(report, d, changes=(MOD,)) == [EVIDENCE_MISMATCH]
    assert refusals(report, d, base_commit_sha="d" * 40) == [EVIDENCE_MISMATCH]
    assert refusals(report, d, attempt_id=uuid.uuid4()) == [EVIDENCE_MISMATCH]


def _forged(report: ValidationReport, **update: Any) -> ValidationReport:
    return report.model_copy(update=update)


async def test_a_forged_opted_out_report_is_refused_as_inconsistent(tmp_path: Path) -> None:
    report, d = await opted_out(tmp_path)
    claims = CommandRecord(
        command_id="test", kind="test", status="PASSED", exit_code=0, duration_ms=1,
        outcome=CheckStatus.PASSED,
    )  # fmt: skip
    static_skipped = [
        c.model_copy(update={"status": CheckStatus.SKIPPED, "reason_code": OPTED_OUT})
        if c.kind is CheckKind.SECRETS
        else c
        for c in report.checks
    ]
    missing = [c for c in report.checks if c.kind is not CheckKind.REBUILD_INTEGRITY]
    for forged in (
        _forged(report, commands=[claims]),
        _forged(report, checks=static_skipped),
        _forged(report, checks=missing),
        _forged(report, task_options=[]),
        _forged(report, evidence_version=0),
    ):
        assert REPORT_INCONSISTENT in refusals(forged, d), forged


async def test_a_passed_report_must_carry_the_attempts_options(tmp_path: Path) -> None:
    report, d, _ = await validate(tmp_path, (APP,), opts(TaskOption.NO_NEW_TEST_FILES))
    assert report.passed
    kw = {"allow_unvalidated": False}
    assert refusals(report, d, task_options=opts(TaskOption.NO_NEW_TEST_FILES), **kw) == []
    assert refusals(report, d, task_options=NO_OPTIONS, **kw) == [EVIDENCE_MISMATCH]


# ----- pull request body --------------------------------------------------------------------


def manifest_of(report: ValidationReport, d: Any) -> DeliveryManifest:
    return DeliveryManifest(
        issue_key="SHOP-1",
        request_id=str(uuid.uuid4()),
        attempt_id=str(d.attempt_id),
        attempt_number=1,
        repository_id=str(uuid.uuid4()),
        base_commit_sha=d.base_commit_sha,
        plan_sha256="a" * 64,
        changeset_ref="art_c",
        changeset_sha256=report.changeset_sha256,
        validation_report_ref="art_r",
        validation_report_sha256="b" * 64,
        result_tree_hash="e" * 64,
        branch="aica/shop-1-a1-0000000",
        commit_message="m",
        commit_time=datetime(2026, 12, 1, tzinfo=UTC),
    )


async def test_the_pull_request_of_an_opted_out_change_says_not_validated(tmp_path: Path) -> None:
    report, d = await opted_out(tmp_path)
    spec = build_pull_request(manifest_of(report, d), report, draft=False)
    assert spec.draft  # never anything but a draft
    assert "NOT VALIDATED: validation was skipped on request of Jira issue SHOP-1" in spec.body
    assert spec.body.index("NOT VALIDATED") < spec.body.index("| Field |")
    assert "PASSED" not in spec.body and "Validated independently" not in spec.body
    assert "Skip validation" in spec.body


async def test_a_failed_or_blocked_report_still_builds_no_pull_request(tmp_path: Path) -> None:
    report, d = await opted_out(tmp_path)
    for decision in (Decision.FAILED, Decision.BLOCKED):
        with pytest.raises(DeliveryError):
            build_pull_request(manifest_of(report, d), _forged(report, decision=decision))


async def test_the_opt_out_branch_requires_a_passed_task_options_check(tmp_path: Path) -> None:
    options = opts(TaskOption.SKIP_VALIDATION, TaskOption.NO_NEW_TESTS)
    report, d, _ = await validate(tmp_path, (APP,), options)

    def judge(r: ValidationReport) -> list[str]:
        return delivery_refusals(
            r,
            attempt_id=d.attempt_id,
            changes=(APP,),
            base_commit_sha=d.base_commit_sha,
            task_options=options,
            allow_unvalidated=True,
        )

    assert judge(report) == []
    dropped = [c for c in report.checks if c.kind is not CheckKind.TASK_OPTIONS]
    assert judge(report.model_copy(update={"checks": dropped})) == [REPORT_INCONSISTENT]
