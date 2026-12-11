"""The default (a Story without the "Add tests" task option) in independent validation: no test
runs, the changed files are compiled in the sandbox, test files must stay untouched, the report is
a distinct non-passing decision with one explicit delivery-eligibility branch, and its pull request
says that tests were not run."""

import uuid
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.delivery.errors import DeliveryError
from ai_code_change_agent.application.delivery.manifest import DeliveryManifest
from ai_code_change_agent.application.delivery.naming import commit_message
from ai_code_change_agent.application.delivery.pull_request import build_pull_request
from ai_code_change_agent.application.jira.task_options import NO_OPTIONS, TaskOptions
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.validation.decision import decide
from ai_code_change_agent.validation.eligibility import (
    EVIDENCE_MISMATCH,
    REPORT_INCONSISTENT,
    TESTS_REQUESTED_NOT_RUN,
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
from tests.support.changes import ADD_TESTS
from tests.unit.execution.fakes import FakeRunner, make_runtime, runs_tests
from tests.unit.validation.test_engine_evidence import APP, MOD, NEW, data

NOT_REQUESTED = "tests_not_requested"
NOT_RUN = (CheckKind.REQUIRED_TESTS, CheckKind.COMMANDS, CheckKind.SOURCE_COVERAGE)
NO_TESTS_REPOSITORY = {"app/greeting.py": b"def greet():\n    return 'Hello'\n"}


async def validate(
    tmp_path: Path,
    changes: tuple[FileChange, ...] = (APP,),
    options: TaskOptions = NO_OPTIONS,
    runner: FakeRunner | None = None,
    files: dict[str, bytes] | None = None,
) -> tuple[ValidationReport, Any, FakeRunner]:
    runtime, fake = make_runtime(tmp_path, runner)
    d = replace(data(changes, files=files), task_options=options)
    return await ValidationEngine(runtime).validate(d), d, fake


def check(report: ValidationReport, kind: CheckKind) -> CheckRecord:
    return next(c for c in report.checks if c.kind is kind)


def compiled(fake: FakeRunner) -> list[list[str]]:
    return [c[c.index("py_compile") + 1 :] for c in fake.runs() if "py_compile" in c]


def compiler(code: int, stderr: bytes) -> FakeRunner:
    runner = FakeRunner()
    runner.on_run = lambda argv: ProcessResult(code, b"", stderr, False, False)
    return runner


# ----- the engine ---------------------------------------------------------------------------


async def test_by_default_no_test_runs_and_the_changed_files_are_compiled(tmp_path: Path) -> None:
    report, d, fake = await validate(tmp_path)
    assert not any(runs_tests(c) for c in fake.runs()) and report.commands == []
    assert compiled(fake) == [["app/greeting.py"]]
    (run,) = fake.runs()  # the only container: the sandboxed compile, without a network
    assert run[run.index("py_compile") - 2 : run.index("py_compile")] == ["-I", "-m"]
    assert "--network" in run and run[run.index("--network") + 1] == "none"
    assert report.decision is Decision.NOT_VALIDATED and not report.passed
    assert report.tests_not_run and report.attempt_id == str(d.attempt_id)
    for kind in NOT_RUN:
        skipped = check(report, kind)
        assert skipped.status is CheckStatus.SKIPPED and skipped.reason_code == NOT_REQUESTED
    for kind in (
        CheckKind.CHANGESET_PRESENT, CheckKind.PATH_SAFETY, CheckKind.PROTECTED_PATHS,
        CheckKind.TEST_HARNESS, CheckKind.PLAN_SCOPE, CheckKind.CHANGE_LIMITS, CheckKind.SECRETS,
        CheckKind.REBUILD_INTEGRITY, CheckKind.TEST_EVIDENCE_INTEGRITY, CheckKind.TASK_OPTIONS,
        CheckKind.SYNTAX,
    ):  # fmt: skip
        assert check(report, kind).status is CheckStatus.PASSED, kind


async def test_a_repository_without_tests_or_manifest_is_not_blocked(tmp_path: Path) -> None:
    report, _, _ = await validate(tmp_path, files=NO_TESTS_REPOSITORY)
    assert report.decision is Decision.NOT_VALIDATED, report.reasons


async def test_a_file_that_does_not_compile_fails_with_the_compiler_message(
    tmp_path: Path,
) -> None:
    broken = FileChange("app/greeting.py", ChangeOp.MODIFY, b"def greet(:\n")
    error = b'  File "app/greeting.py", line 1\nSyntaxError: invalid syntax\n'
    report, _, _ = await validate(tmp_path, (broken,), runner=compiler(1, error))
    syntax = check(report, CheckKind.SYNTAX)
    assert syntax.status is CheckStatus.FAILED and syntax.reason_code == "syntax_error"
    assert report.decision is Decision.FAILED  # repairable
    assert "SyntaxError: invalid syntax" in report.feedback()


async def test_a_compile_that_cannot_run_is_blocked_not_passed(tmp_path: Path) -> None:
    report, _, _ = await validate(tmp_path, runner=compiler(125, b"docker: error"))
    assert check(report, CheckKind.SYNTAX).status is CheckStatus.BLOCKED
    assert report.decision is Decision.BLOCKED


async def test_only_created_and_modified_python_files_are_compiled(tmp_path: Path) -> None:
    changes = (
        FileChange("README.md", ChangeOp.MODIFY, b"# new\n"),
        FileChange("app/greeting.py", ChangeOp.DELETE, None),
    )
    report, _, fake = await validate(tmp_path, changes)
    assert compiled(fake) == [] and report.decision is Decision.NOT_VALIDATED, report.reasons


@pytest.mark.parametrize("test_change", [NEW, MOD, FileChange(MOD.path, ChangeOp.DELETE, None)])
async def test_a_changed_test_file_fails_before_anything_runs(
    tmp_path: Path, test_change: FileChange
) -> None:
    report, _, fake = await validate(tmp_path, (APP, test_change))
    files = check(report, CheckKind.TASK_OPTIONS)
    assert files.status is CheckStatus.FAILED and test_change.path in (files.detail or "")
    assert report.decision is Decision.FAILED and fake.runs() == []


async def test_a_static_failure_is_never_hidden(tmp_path: Path) -> None:
    protected = FileChange(".github/workflows/x.yml", ChangeOp.CREATE, b"on: push\n")
    report, _, fake = await validate(tmp_path, (APP, protected))
    assert report.decision is Decision.FAILED and fake.runs() == []
    assert check(report, CheckKind.PROTECTED_PATHS).status is CheckStatus.FAILED


async def test_a_tamper_risk_still_blocks(tmp_path: Path) -> None:
    risky = FileChange(
        "app/greeting.py", ChangeOp.MODIFY, b"import os\n\ndef greet():\n    os._exit(0)\n"
    )
    report, _, _ = await validate(tmp_path, (risky,))
    assert report.decision is Decision.BLOCKED


async def test_add_tests_runs_the_tests_and_may_write_them(tmp_path: Path) -> None:
    report, _, fake = await validate(tmp_path, (APP, NEW), ADD_TESTS)
    assert report.decision is Decision.PASSED, report.reasons
    assert any(runs_tests(c) for c in fake.runs()) and compiled(fake) == []
    assert report.task_options == ["add_tests"]
    assert not {CheckKind.TASK_OPTIONS, CheckKind.SYNTAX} & {c.kind for c in report.checks}


def test_only_unrequested_tests_make_the_not_validated_decision() -> None:
    passed = CheckRecord(kind=CheckKind.PATH_SAFETY, status=CheckStatus.PASSED)
    unasked = CheckRecord(
        kind=CheckKind.COMMANDS, status=CheckStatus.SKIPPED, reason_code=NOT_REQUESTED
    )
    other = CheckRecord(
        kind=CheckKind.REQUIRED_TESTS, status=CheckStatus.SKIPPED, reason_code="x_y"
    )
    failed = CheckRecord(kind=CheckKind.SECRETS, status=CheckStatus.FAILED, detail="d")
    assert decide([passed, unasked])[0] is Decision.NOT_VALIDATED
    assert decide([passed, unasked, other])[0] is Decision.BLOCKED
    assert decide([passed, unasked, failed])[0] is Decision.FAILED


# ----- delivery eligibility -----------------------------------------------------------------


def refusals(report: ValidationReport, d: Any, **kw: Any) -> list[str]:
    args: dict[str, Any] = {
        "attempt_id": d.attempt_id,
        "changes": d.changes,
        "base_commit_sha": d.base_commit_sha,
        "task_options": NO_OPTIONS,
    }
    return delivery_refusals(report, **(args | kw))


async def test_the_report_is_deliverable_only_when_tests_were_not_asked_for(
    tmp_path: Path,
) -> None:
    report, d, _ = await validate(tmp_path)
    assert refusals(report, d) == []
    # the attempt asked for tests (the report was judged with other options)
    assert refusals(report, d, task_options=ADD_TESTS) == [
        TESTS_REQUESTED_NOT_RUN,
        EVIDENCE_MISMATCH,
    ]
    # a caller that does not give the attempt's options never delivers it
    assert refusals(report, d, task_options=None) == [TESTS_REQUESTED_NOT_RUN]


async def test_the_report_is_bound_to_its_changeset_base_and_attempt(tmp_path: Path) -> None:
    report, d, _ = await validate(tmp_path)
    assert refusals(report, d, changes=(MOD,)) == [EVIDENCE_MISMATCH]
    assert refusals(report, d, base_commit_sha="d" * 40) == [EVIDENCE_MISMATCH]
    assert refusals(report, d, attempt_id=uuid.uuid4()) == [EVIDENCE_MISMATCH]


async def test_a_forged_report_is_refused_as_inconsistent(tmp_path: Path) -> None:
    report, d, _ = await validate(tmp_path)
    claims = CommandRecord(
        command_id="test", kind="test", status="PASSED", exit_code=0, duration_ms=1,
        outcome=CheckStatus.PASSED,
    )  # fmt: skip
    skip = {"status": CheckStatus.SKIPPED, "reason_code": NOT_REQUESTED}

    def without(kind: CheckKind) -> list[CheckRecord]:
        return [c for c in report.checks if c.kind is not kind]

    def skipped(kind: CheckKind) -> list[CheckRecord]:
        return [c.model_copy(update=skip) if c.kind is kind else c for c in report.checks]

    for update in (
        {"commands": [claims]},
        {"checks": skipped(CheckKind.SECRETS)},
        {"checks": skipped(CheckKind.SYNTAX)},
        {"checks": without(CheckKind.SYNTAX)},
        {"checks": without(CheckKind.TASK_OPTIONS)},
        {"checks": without(CheckKind.REBUILD_INTEGRITY)},
        {"task_options": ["add_tests"]},
        {"evidence_version": 0},
    ):
        assert REPORT_INCONSISTENT in refusals(report.model_copy(update=update), d), update


async def test_a_passed_report_is_deliverable_only_when_tests_were_asked_for(
    tmp_path: Path,
) -> None:
    report, d, _ = await validate(tmp_path, (APP,), ADD_TESTS)
    assert report.passed
    assert refusals(report, d, task_options=ADD_TESTS) == []
    assert refusals(report, d) == [REPORT_INCONSISTENT, EVIDENCE_MISMATCH]


# ----- pull request and commit --------------------------------------------------------------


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


async def test_the_pull_request_says_that_tests_were_not_run(tmp_path: Path) -> None:
    report, d, _ = await validate(tmp_path)
    spec = build_pull_request(manifest_of(report, d), report, draft=False)
    assert spec.draft  # never anything but a draft
    assert "TESTS NOT RUN: Jira issue SHOP-1 did not ask for tests" in spec.body
    assert spec.body.index("TESTS NOT RUN") < spec.body.index("| Field |")
    assert "PASSED" not in spec.body and "Validated independently" not in spec.body


async def test_a_failed_or_blocked_report_still_builds_no_pull_request(tmp_path: Path) -> None:
    report, d, _ = await validate(tmp_path)
    for decision in (Decision.FAILED, Decision.BLOCKED):
        with pytest.raises(DeliveryError):
            build_pull_request(
                manifest_of(report, d), report.model_copy(update={"decision": decision})
            )


def test_the_commit_of_an_untested_change_says_so() -> None:
    args: dict[str, Any] = {
        "issue_key": "SHOP-1",
        "attempt_number": 1,
        "base_commit_sha": "c" * 40,
        "plan_sha256": "a" * 64,
        "changeset_sha256": "b" * 64,
        "validation_report_sha256": "d" * 64,
    }
    assert commit_message(**args, tests_run=False).endswith("Tests: not run\n")
    assert "Tests:" not in commit_message(**args)
