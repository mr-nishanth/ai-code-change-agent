"""Validation outcomes: PASSED, FAILED, BLOCKED and SKIPPED, their stable reason codes, the
classification of command results (with real pytest output captured in tmp_path), aggregation into
checks and the decision, and stored reports that always round-trip through redaction."""

import dataclasses
import json
import os
import subprocess
import sys
import time
import uuid
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from ai_code_change_agent.application.artifacts.hashing import load_verified, store_model
from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
from ai_code_change_agent.application.artifacts.redaction import find_secrets
from ai_code_change_agent.application.artifacts.service import ArtifactService
from ai_code_change_agent.application.workspaces import errors as e
from ai_code_change_agent.application.workspaces.models import (
    ChangeOp,
    CommandResult,
    CommandStatus,
    FileChange,
)
from ai_code_change_agent.application.workspaces.paths import is_test_harness_control
from ai_code_change_agent.domain.repositories.command_policy import CommandPolicy
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.validation.classification import Classification, ReasonCode, classify
from ai_code_change_agent.validation.decision import commands_check, decide, required_tests
from ai_code_change_agent.validation.engine import ValidationEngine, ValidationInput
from ai_code_change_agent.validation.schemas import (
    CheckKind,
    CheckRecord,
    CheckStatus,
    CommandRecord,
    Decision,
    ValidationReport,
)
from ai_code_change_agent.validation.test_evidence import ChangeFocus, extract_frame, verify_run
from ai_code_change_agent.validation.test_runner import run_commands
from tests.support.changes import python_profile
from tests.support.local_artifact_store import LocalFilesystemArtifactStore
from tests.support.result_frames import run_launcher
from tests.support.workflow import FILES, PLAN, UNTESTED_FILES
from tests.unit.execution.fakes import ListBaseline, make_runtime, runs_tests

PYTEST = ("python", "-m", "pytest", "-q")
PROFILE = RepositoryProfile.model_validate(python_profile())
GOOD = (FileChange("app/greeting.py", ChangeOp.MODIFY, b"def greet():\n    return 'Bye'\n"),)
BASELINE = ("app/__init__.py", "app/greeting.py", "README.md")
B, F, P, S = CheckStatus.BLOCKED, CheckStatus.FAILED, CheckStatus.PASSED, CheckStatus.SKIPPED


# ----- real pytest runs ---------------------------------------------------------------------


def run_pytest(
    tmp_path: Path, files: dict[str, str], *args: str, python_flags: Sequence[str] = ()
) -> tuple[str, int, str]:
    """Run the real pytest of this environment in a throwaway project under tmp_path, with plugin
    autoload disabled as in validation. Returns (status, exit code, decoded output)."""
    root = tmp_path / "proj"
    for name, content in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(content)
    root.mkdir(exist_ok=True)
    if not any(n in files for n in ("pytest.ini", "pytest.toml", "pyproject.toml")):
        (root / "pytest.ini").write_text("[pytest]\n")  # rootdir here, never the repo's config
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "COV_", "COVERAGE"))}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    proc = subprocess.run(  # noqa: S603 - this interpreter, fixed arguments
        [sys.executable, *python_flags, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args],
        cwd=root,
        capture_output=True,
        timeout=120,
        env=env,
        check=False,
    )
    status = "PASSED" if proc.returncode == 0 else "FAILED"
    return status, proc.returncode, (proc.stdout + b"\n" + proc.stderr).decode()


def classify_run(
    run: tuple[str, int, str],
    changes: Sequence[FileChange] = (),
    baseline: Sequence[str] = BASELINE,
) -> tuple[CheckStatus, str | None]:
    status, code, output = run
    return tuple(classify(status, code, None, output, PYTEST, changes, baseline))  # type: ignore[return-value]


OK_TEST = {"test_a.py": "def test_a():\n    assert True\n"}


def classify_captured(
    tmp_path: Path, files: dict[str, str], *args: str
) -> tuple[int, tuple[CheckStatus, str | None]]:
    """Run the image's launcher over a throwaway project (as validation does) and classify the
    result with its platform-captured evidence. Returns (exit code, classification)."""
    run = run_launcher(tmp_path, files, *args)
    extraction = extract_frame(run.stdout, run.stdout, truncated=False, nonce=run.nonce)
    verdict = verify_run(
        extraction, exit_code=run.exit_code, focus=ChangeFocus.of(()), baseline=None
    )
    evidence = (
        None if verdict.outcome is None else Classification(verdict.outcome, verdict.reason_code)
    )
    status = "PASSED" if run.exit_code == 0 else "FAILED"
    output = (extraction.output + b"\n" + run.stderr).decode()
    got = classify(status, run.exit_code, None, output, PYTEST, (), BASELINE, evidence=evidence)
    return run.exit_code, (got.outcome, got.reason_code)


def test_exit_0_with_tests_that_ran_passes(tmp_path: Path) -> None:
    assert classify_captured(tmp_path, OK_TEST) == (0, (P, None))


def test_exit_0_with_every_test_skipped_is_blocked(tmp_path: Path) -> None:
    files = {
        "test_a.py": "import pytest\n@pytest.mark.skip(reason='x')\ndef test_a():\n    assert False\n"
    }
    assert classify_captured(tmp_path, files) == (0, (B, "no_tests_executed"))


def test_exit_0_from_a_collect_only_config_is_blocked(tmp_path: Path) -> None:
    files = {
        "test_a.py": "def test_a():\n    assert False\n",
        "pytest.toml": '[pytest]\naddopts = ["--collect-only"]\n',
    }
    assert classify_captured(tmp_path, files) == (0, (B, "no_tests_executed"))


def test_exit_1_assertion_failure_is_failed(tmp_path: Path) -> None:
    run = run_pytest(tmp_path, {"test_a.py": "def test_a():\n    assert 1 == 2\n"})
    assert run[1] == 1 and classify_run(run) == (F, "tests_failed")


def test_exit_1_async_tests_without_a_plugin_are_blocked(tmp_path: Path) -> None:
    run = run_pytest(tmp_path, {"test_a.py": "async def test_a():\n    assert True\n"})
    assert run[1] == 1 and classify_run(run) == (B, "pytest_plugin_unavailable")


def test_exit_1_async_and_a_real_failure_is_failed(tmp_path: Path) -> None:
    files = {
        "test_a.py": "async def test_a():\n    assert True\n\ndef test_b():\n    assert 1 == 2\n"
    }
    run = run_pytest(tmp_path, files)
    assert run[1] == 1 and classify_run(run) == (F, "tests_failed")


def test_a_missing_test_runner_is_blocked(tmp_path: Path) -> None:
    run = run_pytest(tmp_path, OK_TEST, python_flags=("-I", "-S"))  # no site-packages: no pytest
    assert run[1] == 1 and "No module named pytest" in run[2]
    assert classify_run(run) == (B, "test_runner_missing")


def test_a_plugin_registered_twice_is_blocked(tmp_path: Path) -> None:
    files = {**OK_TEST, "conftest.py": 'pytest_plugins = ["pytest_asyncio.plugin"]\n'}
    run = run_pytest(tmp_path, files, "-p", "asyncio")
    assert run[1] in (1, 3) and classify_run(run) == (B, "pytest_plugin_conflict")


def test_exit_2_missing_third_party_module_is_blocked(tmp_path: Path) -> None:
    files = {"test_a.py": "import notinstalled_pkg_xyz\n\ndef test_a():\n    pass\n"}
    run = run_pytest(tmp_path, files)
    assert run[1] == 2 and classify_run(run) == (B, "missing_python_module")


def test_exit_2_missing_first_party_module_is_failed(tmp_path: Path) -> None:
    files = {
        "app/__init__.py": "",
        "test_a.py": "import app.nothere\n\ndef test_a():\n    pass\n",
    }
    run = run_pytest(tmp_path, files)
    assert run[1] == 2 and classify_run(run) == (F, "tests_collection_error")
    # first-party also when the package lives under src/ or is only being created by the change
    assert classify_run(run, baseline=("src/app/__init__.py",)) == (F, "tests_collection_error")
    created = (FileChange("app/new.py", ChangeOp.CREATE, b""),)
    assert classify_run(run, created, baseline=()) == (F, "tests_collection_error")
    assert classify_run(run, baseline=("tests/test_x.py",)) == (B, "missing_python_module")


def test_exit_2_syntax_error_is_failed(tmp_path: Path) -> None:
    run = run_pytest(tmp_path, {"test_a.py": "def test_a(:\n    pass\n"})
    assert run[1] == 2 and classify_run(run) == (F, "tests_collection_error")


INTERNAL = {
    "conftest.py": "def pytest_collection_modifyitems(items):\n    raise RuntimeError('boom')\n",
    **OK_TEST,
}


def test_exit_3_internal_error_is_blocked_unless_the_change_touched_the_harness(
    tmp_path: Path,
) -> None:
    run = run_pytest(tmp_path, INTERNAL)
    assert run[1] == 3 and classify_run(run) == (B, "pytest_internal_error")
    touched = (FileChange("conftest.py", ChangeOp.MODIFY, b"x"),)
    assert classify_run(run, touched) == (F, "tests_internal_error")


def test_exit_4_invalid_test_path_is_blocked(tmp_path: Path) -> None:
    run = run_pytest(tmp_path, OK_TEST, "nonexistent_dir")
    assert run[1] == 4 and classify_run(run) == (B, "invalid_test_path")
    touched = (FileChange("pyproject.toml", ChangeOp.MODIFY, b"x"),)
    assert classify_run(run, touched) == (F, "test_configuration_invalid")


@pytest.mark.parametrize(
    "files",
    [
        {**OK_TEST, "pytest.ini": "[pytest]\naddopts = --cov=app\n"},
        {**OK_TEST, "pytest.ini": "[pytest]\naddopts = --asyncio-mode=auto\n"},
        {**OK_TEST, "pytest.ini": "[pytest]\nrequired_plugins = pytest-asyncio\n"},
    ],
    ids=["unknown_cov_option", "unknown_asyncio_option", "required_plugin_missing"],
)
def test_exit_4_missing_plugin_is_blocked(tmp_path: Path, files: dict[str, str]) -> None:
    run = run_pytest(tmp_path, files)
    assert run[1] == 4 and classify_run(run) == (B, "pytest_plugin_unavailable")
    # a missing plugin never triggers a repair, whoever edited the configuration
    touched = (FileChange("pytest.ini", ChangeOp.MODIFY, b"x"),)
    assert classify_run(run, touched) == (B, "pytest_plugin_unavailable")


@pytest.mark.parametrize(
    "files",
    [
        {**OK_TEST, "pytest.ini": "[pytest]\nminversion = 99\n"},
        {**OK_TEST, "pyproject.toml": "[tool.pytest.ini_options\nx = 1\n"},
    ],
    ids=["minversion", "invalid_toml"],
)
def test_exit_4_invalid_configuration_is_blocked_unless_the_change_touched_it(
    tmp_path: Path, files: dict[str, str]
) -> None:
    run = run_pytest(tmp_path, files)
    assert run[1] == 4 and classify_run(run) == (B, "test_configuration_invalid")
    touched = (FileChange("pyproject.toml", ChangeOp.MODIFY, b"x"),)
    assert classify_run(run, touched) == (F, "test_configuration_invalid")


def test_exit_4_conftest_import_errors(tmp_path: Path) -> None:
    third = run_pytest(tmp_path / "a", {**OK_TEST, "conftest.py": "import notinstalled_pkg_xyz\n"})
    assert third[1] == 4 and classify_run(third) == (B, "missing_python_module")
    first = run_pytest(
        tmp_path / "b", {**OK_TEST, "app/__init__.py": "", "conftest.py": "import app.nothere\n"}
    )
    assert first[1] == 4 and classify_run(first) == (F, "tests_collection_error")


def test_exit_5_no_tests_at_all_is_blocked(tmp_path: Path) -> None:
    run = run_pytest(tmp_path, {"app.py": "x = 1\n"})
    assert run[1] == 5 and classify_run(run, baseline=("app.py",)) == (B, "no_tests_found")


def test_exit_5_tests_present_but_not_collected_is_blocked(tmp_path: Path) -> None:
    files = {**OK_TEST, "pytest.ini": "[pytest]\ntestpaths = other\n", "other/x.txt": ""}
    run = run_pytest(tmp_path, files)
    assert run[1] == 5
    assert classify_run(run, baseline=("tests/test_a.py",)) == (B, "tests_present_not_collected")
    assert classify_run(run, baseline=("pkg/a_test.py",)) == (B, "tests_present_not_collected")


@pytest.mark.parametrize(
    "change",
    [
        FileChange("tests/test_new.py", ChangeOp.CREATE, b"def test(): pass\n"),
        FileChange("tests/test_old.py", ChangeOp.MODIFY, b"def test(): pass\n"),
        FileChange("tests/test_old.py", ChangeOp.DELETE),
        FileChange("pyproject.toml", ChangeOp.MODIFY, b"x"),
        FileChange("pytest.toml", ChangeOp.CREATE, b"x"),
    ],
    ids=["adds_test", "modifies_test", "deletes_test", "touches_config", "adds_pytest_toml"],
)
def test_exit_5_after_the_change_touched_tests_or_config_is_failed(
    tmp_path: Path, change: FileChange
) -> None:
    run = run_pytest(tmp_path, {"app.py": "x = 1\n"})
    assert run[1] == 5 and classify_run(run, (change,)) == (F, "changeset_tests_not_collected")


# ----- non-pytest and runtime outcomes ----------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "exit_code", "reason", "expected"),
    [
        ("TIMED_OUT", None, "command_timeout", (F, "command_timeout")),
        ("ERROR", 127, "command_not_found", (B, "command_not_found")),
        ("ERROR", 125, "container_start_failed", (B, "container_start_failed")),
        ("ERROR", 125, "execution_image_missing", (B, "execution_image_missing")),
        ("ERROR", None, "workspace_disk_space_low", (B, "workspace_disk_space_low")),
        ("ERROR", None, None, (B, "command_error")),
        ("ERROR", None, "Not A Code!", (B, "command_error")),
        ("BLOCKED", None, "command_rejected_by_policy", (B, "command_rejected_by_policy")),
        ("BLOCKED", None, None, (B, "command_blocked")),
        ("FAILED", 137, None, (B, "command_killed")),
        ("FAILED", 143, None, (B, "command_killed")),
        ("FAILED", None, None, (B, "command_killed")),
        ("FAILED", -9, None, (B, "command_killed")),
        ("SOMETHING", 0, None, (B, "command_error")),
    ],
)
def test_runtime_outcomes(
    status: str, exit_code: int | None, reason: str | None, expected: tuple[CheckStatus, str]
) -> None:
    assert tuple(classify(status, exit_code, reason, "", PYTEST, (), ())) == expected


def test_non_pytest_commands() -> None:
    ruff = ("ruff", "check", "app")
    assert tuple(classify("FAILED", 1, None, "E501", ruff, (), ())) == (F, "command_failed")
    assert tuple(classify("FAILED", 5, None, "", ruff, (), ())) == (F, "command_failed")
    # "1 skipped" in the output of a command that is not pytest proves nothing either way
    assert tuple(classify("PASSED", 0, None, "1 skipped in 0.1s", ruff, (), ())) == (P, None)


def test_pytest_exit_0_without_platform_evidence_is_blocked() -> None:
    """Exit 0 with empty, unknown or even a well-formed summary is not a pass: only verified
    platform-captured evidence is (this test used to pin the opposite)."""
    missing = (B, "test_result_missing")
    assert tuple(classify("PASSED", 0, None, "", PYTEST, (), ())) == missing
    assert tuple(classify("PASSED", 0, None, "ok", PYTEST, (), ())) == missing
    assert tuple(classify("PASSED", 0, None, "3 passed, 1 skipped in 0.2s", PYTEST, (), ())) == (
        missing
    )
    verified = Classification(P, None)
    assert tuple(classify("PASSED", 0, None, "", PYTEST, (), (), evidence=verified)) == (P, None)
    # evidence is never read for a run that did not exit 0
    assert tuple(classify("FAILED", 1, None, "", PYTEST, (), (), evidence=verified)) == (
        F,
        "tests_failed",
    )


def test_pytest_is_recognised_in_each_argv_form() -> None:
    for argv in (
        PYTEST,
        ("pytest",),
        ("/usr/bin/pytest", "-x"),
        ("py.test",),
        ("python3", "-m", "pytest"),
    ):
        assert tuple(classify("FAILED", 1, None, "", argv, (), ()))[1] == "tests_failed"


def test_reason_codes_are_stable() -> None:
    assert {c.value for c in ReasonCode} >= {
        "no_tests_executed",
        "command_timeout",
        "command_error",
        "command_blocked",
        "command_killed",
        "command_failed",
        "test_runner_missing",
        "pytest_plugin_unavailable",
        "pytest_plugin_conflict",
        "tests_failed",
        "missing_python_module",
        "tests_collection_error",
        "tests_internal_error",
        "pytest_internal_error",
        "invalid_test_path",
        "test_configuration_invalid",
        "changeset_tests_not_collected",
        "tests_present_not_collected",
        "no_tests_found",
        "profile_defines_no_test_command",
        "static_checks_failed",
    }
    assert all(len(c.value) <= 64 and c.value == c.value.lower() for c in ReasonCode)


def test_pytest_toml_is_a_harness_control_file() -> None:
    assert is_test_harness_control("pytest.toml") and is_test_harness_control("sub/pytest.toml")


# ----- the outcome contract -----------------------------------------------------------------------


def test_four_outcomes_and_a_blocked_decision() -> None:
    assert {s.value for s in CheckStatus} >= {"PASSED", "FAILED", "BLOCKED", "SKIPPED"}
    assert Decision.BLOCKED.value == "BLOCKED"


def test_blocked_requires_a_reason_code_and_skipped_a_reason() -> None:
    with pytest.raises(ValidationError):
        CheckRecord(kind=CheckKind.COMMANDS, status=B)
    with pytest.raises(ValidationError):
        CheckRecord(kind=CheckKind.COMMANDS, status=B, detail="no code")
    with pytest.raises(ValidationError):
        CheckRecord(kind=CheckKind.COMMANDS, status=S)
    with pytest.raises(ValidationError):
        CheckRecord(kind=CheckKind.COMMANDS, status=B, reason_code="x" * 65)
    assert CheckRecord(kind=CheckKind.COMMANDS, status=B, reason_code="command_killed")
    assert CheckRecord(kind=CheckKind.COMMANDS, status=S, detail="static_checks_failed")
    assert CheckRecord(kind=CheckKind.COMMANDS, status=S, reason_code="static_checks_failed")


def test_unknown_statuses_are_rejected() -> None:
    with pytest.raises(ValidationError):
        CheckRecord.model_validate({"kind": "commands", "status": "MAYBE"})
    with pytest.raises(ValidationError):
        CommandRecord.model_validate(
            {
                "command_id": "t",
                "kind": "test",
                "status": "FAILED",
                "exit_code": 1,
                "duration_ms": 1,
                "outcome": "MAYBE",
            }
        )
    with pytest.raises(ValidationError):
        ValidationReport.model_validate({**_old_report(), "decision": "MAYBE"})


def test_a_long_detail_is_truncated_not_rejected() -> None:
    record = CheckRecord(kind=CheckKind.PLAN_SCOPE, status=F, detail="x" * 2000)
    assert record.detail == "x" * 500


def test_command_record_outcome_rules() -> None:
    base = {"command_id": "t", "kind": "test", "status": "FAILED", "exit_code": 1, "duration_ms": 1}
    failed = CommandRecord(**base, outcome=F, reason_code="tests_failed", repair_eligible=True)
    assert failed.required and failed.repair_eligible
    with pytest.raises(ValidationError):  # only a FAILED outcome is repair eligible
        CommandRecord(**base, outcome=B, reason_code="command_killed", repair_eligible=True)
    with pytest.raises(ValidationError):
        CommandRecord(**base, outcome=F, reason_code="tests_failed", repair_eligible=False)
    with pytest.raises(ValidationError):  # BLOCKED needs its reason
        CommandRecord(**base, outcome=B)
    with pytest.raises(ValidationError):
        CommandRecord(**base, outcome=CheckStatus.INFO, reason_code="x")


def _old_report() -> dict[str, object]:
    """A report as stored before outcomes, reason codes, repair eligibility and required existed."""
    return {
        "decision": "FAILED",
        "base_commit_sha": "c" * 40,
        "validation_policy": "standard",
        "changeset_sha256": "a" * 64,
        "changed_files": [
            {"path": "app/x.py", "operation": "modify", "size": 3, "sha256": "b" * 64}
        ],
        "checks": [
            {"kind": "changeset_present", "status": "PASSED", "detail": None, "mandatory": True},
            {"kind": "rebuild_integrity", "status": "PASSED", "detail": None, "mandatory": True},
            {
                "kind": "required_tests",
                "status": "FAILED",
                "detail": "tests did not pass: test",
                "mandatory": True,
            },
            {
                "kind": "commands",
                "status": "FAILED",
                "detail": "test=FAILED (policy standard)",
                "mandatory": True,
            },
            {
                "kind": "acceptance_evidence",
                "status": "INFO",
                "detail": "1 criteria",
                "mandatory": False,
            },
        ],
        "commands": [
            {
                "command_id": "test",
                "kind": "test",
                "status": "FAILED",
                "exit_code": 1,
                "duration_ms": 5,
                "output_tail": "1 failed",
                "reason": None,
            },
        ],
        "reasons": ["required_tests: tests did not pass: test"],
    }


async def test_an_old_stored_report_still_loads(tmp_path: Path) -> None:
    artifacts = _artifacts(tmp_path)
    scope = ArtifactScope(uuid.uuid4(), uuid.uuid4())
    meta = await artifacts.put(
        scope, ArtifactKind.VALIDATION_REPORT, json.dumps(_old_report()).encode()
    )
    loaded = await load_verified(artifacts, scope, meta.id, meta.sha256, ValidationReport)
    assert loaded.decision is Decision.FAILED and not loaded.passed
    command = loaded.commands[0]
    assert (command.outcome, command.reason_code, command.repair_eligible, command.required) == (
        None,
        None,
        None,
        True,
    )
    assert all(c.reason_code is None for c in loaded.checks)
    # aggregation treats a record without an outcome as before: not PASSED means FAILED
    assert required_tests(loaded.commands).status is F


def test_serialisation_round_trip() -> None:
    report = ValidationReport(
        decision=Decision.BLOCKED,
        base_commit_sha="c" * 40,
        validation_policy="standard",
        changeset_sha256="a" * 64,
        changed_files=[],
        checks=[
            CheckRecord(kind=CheckKind.COMMANDS, status=B, reason_code="no_tests_found", detail="d")
        ],
        commands=[
            CommandRecord(
                command_id="test",
                kind="test",
                status="FAILED",
                exit_code=5,
                duration_ms=1,
                outcome=B,
                reason_code="no_tests_found",
                repair_eligible=False,
            )
        ],
        reasons=["commands: d"],
    )
    again = ValidationReport.model_validate_json(report.model_dump_json())
    assert again == report and not again.passed


# ----- aggregation --------------------------------------------------------------------------------


def rec(
    cid: str,
    outcome: CheckStatus | None,
    code: str | None = None,
    kind: str = "test",
    status: str | None = None,
) -> CommandRecord:
    return CommandRecord(
        command_id=cid,
        kind=kind,
        status=status or ("PASSED" if outcome in (P, None) else "FAILED"),
        exit_code=0,
        duration_ms=1,
        outcome=outcome,
        reason_code=code,
        repair_eligible=None if outcome is None else outcome is F,
    )


def test_required_tests_aggregation() -> None:
    none = required_tests([rec("lint", P, kind="lint")])
    assert (none.status, none.reason_code) == (B, "profile_defines_no_test_command")
    assert none.detail == "profile_defines_no_test_command"
    assert required_tests([rec("test", P)]).status is P
    failed = required_tests([rec("test", F, "tests_failed"), rec("it", B, "no_tests_found")])
    assert failed.status is F and "test" in str(failed.detail) and "it" in str(failed.detail)
    blocked = required_tests(
        [rec("test", P), rec("it", B, "no_tests_found"), rec("x", B, "command_killed")]
    )
    assert (blocked.status, blocked.reason_code) == (B, "no_tests_found")
    legacy = required_tests([rec("test", None, status="BLOCKED")])  # no outcome: as before
    assert legacy.status is F


def test_commands_check_aggregation() -> None:
    assert commands_check([rec("test", P), rec("lint", P, kind="lint")], "standard").status is P
    mixed = commands_check(
        [
            rec("test", B, "command_not_found", status="ERROR"),
            rec("lint", F, "command_failed", kind="lint"),
        ],
        "standard",
    )
    assert mixed.status is F
    assert "test=ERROR" in str(mixed.detail) and "lint=FAILED" in str(mixed.detail)
    blocked = commands_check([rec("test", B, "command_not_found", status="ERROR")], "strict")
    assert (blocked.status, blocked.reason_code) == (B, "command_not_found")
    assert "strict" in str(blocked.detail) and "command_not_found" in str(blocked.detail)
    legacy = commands_check([rec("lint", None, kind="lint", status="TIMED_OUT")], "standard")
    assert legacy.status is F


def chk(
    status: CheckStatus, mandatory: bool = True, kind: CheckKind = CheckKind.COMMANDS
) -> CheckRecord:
    code = "some_code" if status in (B, S) else None
    return CheckRecord(kind=kind, status=status, mandatory=mandatory, reason_code=code)


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        ([P, P], Decision.PASSED),
        ([P, F], Decision.FAILED),
        ([P, B], Decision.BLOCKED),
        ([P, S], Decision.BLOCKED),
        ([F, B], Decision.FAILED),
        ([F, S], Decision.FAILED),
        ([B, S], Decision.BLOCKED),
        ([], Decision.BLOCKED),
    ],
)
def test_decision_precedence(statuses: list[CheckStatus], expected: Decision) -> None:
    decision, reasons = decide([chk(s) for s in statuses])
    assert decision is expected
    assert len(reasons) == (1 if not statuses else sum(s is not P for s in statuses))


def test_non_mandatory_checks_never_decide() -> None:
    info = CheckRecord(kind=CheckKind.ACCEPTANCE_EVIDENCE, status=CheckStatus.INFO, mandatory=False)
    assert decide([chk(P), chk(F, mandatory=False), chk(B, mandatory=False), info]) == (
        Decision.PASSED,
        [],
    )
    _, reasons = decide([chk(F, kind=CheckKind.PLAN_SCOPE), chk(B)])
    assert reasons == ["plan_scope: failed", "commands: some_code"]


# ----- the engine ----------------------------------------------------------------------------------


def _input(
    changes: tuple[FileChange, ...] = GOOD, files: dict[str, bytes] | None = None
) -> ValidationInput:
    async def baseline() -> ListBaseline:
        return ListBaseline(dict(files or FILES))

    return ValidationInput(
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
        "c" * 40,
        PROFILE,
        PLAN,
        changes,
        baseline,
    )


def _pytest_result(code: int, out: bytes) -> object:
    return lambda argv: (
        ProcessResult(code, out, b"", False, False)
        if runs_tests(argv)
        else ProcessResult(0, b"ok", b"", False, False)
    )


async def test_the_engine_blocks_when_no_tests_exist(tmp_path: Path) -> None:
    runtime, runner = make_runtime(tmp_path)
    runner.on_run = _pytest_result(5, b"\nno tests ran in 0.01s\n")  # type: ignore[assignment]
    report = await ValidationEngine(runtime).validate(_input(files=UNTESTED_FILES))
    assert report.decision is Decision.BLOCKED and not report.passed
    test = next(c for c in report.commands if c.kind == "test")
    assert (test.status, test.outcome, test.reason_code, test.repair_eligible) == (
        "FAILED",
        B,
        "no_tests_found",
        False,
    )
    tests = next(c for c in report.checks if c.kind is CheckKind.REQUIRED_TESTS)
    assert (tests.status, tests.reason_code) == (B, "no_tests_found")


async def test_the_engine_uses_the_baseline_to_find_uncollected_tests(tmp_path: Path) -> None:
    runtime, runner = make_runtime(tmp_path)
    runner.on_run = _pytest_result(5, b"\nno tests ran in 0.01s\n")  # type: ignore[assignment]
    files = {**FILES, "tests/test_greeting.py": b"def test(): pass\n"}
    report = await ValidationEngine(runtime).validate(_input(files=files))
    test = next(c for c in report.commands if c.kind == "test")
    assert (test.outcome, test.reason_code) == (B, "tests_present_not_collected")


async def test_the_engine_charges_uncollected_new_tests_to_the_change(tmp_path: Path) -> None:
    runtime, runner = make_runtime(tmp_path)
    runner.on_run = _pytest_result(5, b"\nno tests ran in 0.01s\n")  # type: ignore[assignment]
    changes = (*GOOD, FileChange("tests/test_greeting.py", ChangeOp.CREATE, b"def test(): pass\n"))
    report = await ValidationEngine(runtime).validate(_input(changes))
    assert report.decision is Decision.FAILED
    test = next(c for c in report.commands if c.kind == "test")
    assert (test.outcome, test.reason_code, test.repair_eligible) == (
        F,
        "changeset_tests_not_collected",
        True,
    )


async def test_the_engine_marks_static_skips_with_a_reason_code(tmp_path: Path) -> None:
    runtime, _ = make_runtime(tmp_path)
    report = await ValidationEngine(runtime).validate(
        _input((FileChange(".env", ChangeOp.CREATE, b"X=1\n"),))
    )
    skipped = [c for c in report.checks if c.status is S]
    assert [c.kind for c in skipped] == [
        CheckKind.REBUILD_INTEGRITY,
        CheckKind.TEST_EVIDENCE_INTEGRITY,
        CheckKind.REQUIRED_TESTS,
        CheckKind.COMMANDS,
        CheckKind.SOURCE_COVERAGE,
    ]
    assert all(c.reason_code == "static_checks_failed" for c in skipped)
    assert report.decision is Decision.FAILED


async def test_a_workspace_error_before_the_change_is_applied_blocks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime, _ = make_runtime(tmp_path)

    async def low(*_: object) -> None:
        raise e.WorkspaceDiskSpaceLowError

    monkeypatch.setattr(runtime, "create", low)
    report = await ValidationEngine(runtime).validate(_input())
    rebuild = next(c for c in report.checks if c.kind is CheckKind.REBUILD_INTEGRITY)
    assert (rebuild.status, rebuild.reason_code) == (B, "workspace_disk_space_low")
    assert report.decision is Decision.BLOCKED


async def test_a_baseline_error_blocks_with_its_code(tmp_path: Path) -> None:
    runtime, _ = make_runtime(tmp_path)
    data = _input()

    async def broken() -> ListBaseline:
        raise e.BaselineError("archive_unavailable")

    report = await ValidationEngine(runtime).validate(dataclasses.replace(data, baseline=broken))
    rebuild = next(c for c in report.checks if c.kind is CheckKind.REBUILD_INTEGRITY)
    assert (rebuild.status, rebuild.reason_code, rebuild.detail) == (
        B,
        "archive_unavailable",
        "archive_unavailable",
    )


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (e.InvalidChangeError("duplicate_path"), "duplicate_path"),
        (e.ProtectedPathError(), "protected_path"),
        (e.UnsafePathError(), "unsafe_path"),
        (e.WorkspaceLimitError(), "workspace_limit_exceeded"),
        (e.UnsupportedEntryError(), "unsupported_file_entry"),
    ],
)
async def test_errors_only_the_change_can_cause_stay_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception, code: str
) -> None:
    runtime, _ = make_runtime(tmp_path)

    async def refuse(*_: object) -> None:
        raise error

    monkeypatch.setattr(runtime, "apply_changes", refuse)
    report = await ValidationEngine(runtime).validate(_input())
    rebuild = next(c for c in report.checks if c.kind is CheckKind.REBUILD_INTEGRITY)
    assert (rebuild.status, rebuild.reason_code) == (F, code)
    assert report.decision is Decision.FAILED


async def test_an_environment_error_while_applying_the_change_blocks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime, _ = make_runtime(tmp_path)

    async def low(*_: object) -> None:
        raise e.WorkspaceRuntimeError("disk_exhausted")

    monkeypatch.setattr(runtime, "apply_changes", low)
    report = await ValidationEngine(runtime).validate(_input())
    rebuild = next(c for c in report.checks if c.kind is CheckKind.REBUILD_INTEGRITY)
    assert (rebuild.status, rebuild.reason_code) == (B, "disk_exhausted")


async def test_a_rebuilt_tree_that_differs_stays_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime, _ = make_runtime(tmp_path)

    async def nothing(*_: object) -> None:
        return None

    monkeypatch.setattr(runtime, "apply_changes", nothing)  # the change silently not applied
    report = await ValidationEngine(runtime).validate(_input())
    rebuild = next(c for c in report.checks if c.kind is CheckKind.REBUILD_INTEGRITY)
    assert (rebuild.status, rebuild.reason_code, rebuild.detail) == (
        F,
        "rebuilt_tree_differs",
        "rebuilt_tree_differs",
    )


# ----- the test runner: classification, policy blocks and storable output ---------------------------


class _Runtime:
    """Only run_command is used by run_commands."""

    def __init__(self, result: CommandResult) -> None:
        self.result = result

    async def run_command(
        self, handle: object, command: object, *, capture: object = None
    ) -> CommandResult:
        return self.result


HANDLE = SimpleNamespace(attempt_id=uuid.uuid4())


def _result(
    out: bytes, code: int = 1, status: CommandStatus = CommandStatus.FAILED
) -> CommandResult:
    return CommandResult("test", status, code, out, b"", False, 10)


async def _records(
    result: CommandResult, profile: RepositoryProfile = PROFILE
) -> list[CommandRecord]:
    return await run_commands(_Runtime(result), HANDLE, profile, CommandPolicy())  # type: ignore[arg-type]


async def test_every_record_is_classified() -> None:
    records = await _records(_result(b"F\nFAILED t.py::t - assert 1 == 2\n1 failed in 0.01s\n"))
    test = next(r for r in records if r.kind == "test")
    assert (test.outcome, test.reason_code, test.repair_eligible, test.required) == (
        F,
        "tests_failed",
        True,
        True,
    )


async def test_a_policy_blocked_command_records_its_code() -> None:
    # a profile the policy refuses (built without validation: the reader would reject it)
    commands = [
        c.model_copy(update={"argv": ("curl", "http://example.invalid")}) for c in PROFILE.commands
    ]
    profile = PROFILE.model_copy(update={"commands": commands})
    records = await _records(_result(b"", 0, CommandStatus.PASSED), profile)
    assert records and all(
        (r.status, r.outcome, r.reason, r.reason_code, r.repair_eligible)
        == ("BLOCKED", B, "command_rejected_by_policy", "command_rejected_by_policy", False)
        for r in records
    )


SECRET_OUTPUTS = {
    "escaped_quote": b'E   assert "password=abcdefgh12345" == x\n1 failed in 0.1s\n',
    "value_before_quote": b'E   AssertionError: password=abcdefg"\n',
    "after_newline": b"line\npassword=abcdefgh12\nmore\n",  # escaped, "\\npassword" hides it
    "long_tail": b"x" * 9000 + b"\ntoken=abcdefgh1\n" + b"y" * 50,
    "cut_creates_keyword": b"z" * 1000
    + b" xpassword=abcdefghijk "
    + b"w" * 7978,  # tail starts at "password"
    "unterminated_key": b"start\n-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA\n",
    "github_token": b"auth ghp_" + b"a" * 36 + b' "quoted"\n',
}
SECRET_VALUES = {
    "escaped_quote": "abcdefgh12345",
    "after_newline": "abcdefgh12",
    "long_tail": "abcdefgh1",
    "cut_creates_keyword": "abcdefghijk",
    "unterminated_key": "MIIEowIBAAKCAQEA",
    "github_token": "a" * 36,
}


@pytest.mark.parametrize("name", list(SECRET_OUTPUTS))
async def test_command_output_is_stored_redacted_and_always_round_trips(
    tmp_path: Path, name: str
) -> None:
    records = await _records(_result(SECRET_OUTPUTS[name]))
    report = ValidationReport(
        decision=Decision.FAILED,
        base_commit_sha="c" * 40,
        validation_policy="standard",
        changeset_sha256="a" * 64,
        changed_files=[],
        checks=[CheckRecord(kind=CheckKind.COMMANDS, status=F, detail="test=FAILED")],
        commands=records,
    )
    for r in records:
        assert len(r.output_tail) <= 8000 and not find_secrets(r.output_tail)
        assert name not in SECRET_VALUES or SECRET_VALUES[name] not in r.output_tail
    artifacts = _artifacts(tmp_path)
    scope = ArtifactScope(uuid.uuid4(), uuid.uuid4())
    stored = await store_model(artifacts, scope, ArtifactKind.VALIDATION_REPORT, report)
    loaded = await load_verified(artifacts, scope, stored.ref, stored.sha256, ValidationReport)
    assert loaded == report
    assert (await artifacts.meta(scope, stored.ref)).redactions == 0  # nothing left to redact


async def test_classification_sees_the_unredacted_output() -> None:
    out = (
        b"=== ERRORS ===\n___ ERROR collecting tests/test_a.py ___\n"
        b"E   ModuleNotFoundError: No module named 'secret_lib'\n"
        + b"x" * 9000
        + b"\n=== short test summary info ===\nERROR tests/test_a.py\n1 error in 0.1s\n"
    )
    records = await run_commands(_Runtime(_result(out, 2)), HANDLE, PROFILE, CommandPolicy())  # type: ignore[arg-type]
    test = next(r for r in records if r.kind == "test")
    assert (test.outcome, test.reason_code) == (B, "missing_python_module")  # the line was cut off


@pytest.mark.parametrize("name", ["escaped_quote", "unterminated_key", "value_before_quote"])
async def test_a_check_detail_with_secret_text_round_trips(tmp_path: Path, name: str) -> None:
    detail = SECRET_OUTPUTS[name].decode()
    check = CheckRecord(kind=CheckKind.REBUILD_INTEGRITY, status=B, reason_code="x", detail=detail)
    assert check.detail is not None and len(check.detail) <= 500 and not find_secrets(check.detail)
    report = ValidationReport(
        decision=Decision.BLOCKED,
        base_commit_sha="c" * 40,
        validation_policy="standard",
        changeset_sha256="a" * 64,
        changed_files=[],
        checks=[check],
        commands=[],
    )
    artifacts = _artifacts(tmp_path)
    scope = ArtifactScope(uuid.uuid4(), uuid.uuid4())
    stored = await store_model(artifacts, scope, ArtifactKind.VALIDATION_REPORT, report)
    assert (
        await load_verified(artifacts, scope, stored.ref, stored.sha256, ValidationReport) == report
    )


def _artifacts(tmp_path: Path) -> ArtifactService:
    return ArtifactService(
        LocalFilesystemArtifactStore(tmp_path / "artifacts", max_artifact_bytes=1_000_000),
        max_artifact_bytes=1_000_000,
        max_attempt_bytes=10_000_000,
    )


# ----- review fixes: real pytest output -------------------------------------------------------------

ASYNC_TEST = "async def test_a():\n    assert True\n"
SKIPPED_TEST = {
    "test_a.py": "import pytest\n@pytest.mark.skip(reason='x')\ndef test_a():\n    pass\n"
}


def test_coloured_output_is_read_like_plain_output(tmp_path: Path) -> None:
    assert classify_captured(tmp_path / "skip", SKIPPED_TEST, "--color=yes") == (
        0,
        (B, "no_tests_executed"),
    )
    run = run_pytest(tmp_path / "async", {"test_a.py": ASYNC_TEST}, "--color=yes")
    assert run[1] == 1 and "\x1b[" in run[2]
    assert classify_run(run) == (B, "pytest_plugin_unavailable")


@pytest.mark.parametrize("option", ["--setup-plan", "--setup-only"])
def test_exit_0_where_no_tests_ran_is_blocked(tmp_path: Path, option: str) -> None:
    assert classify_captured(tmp_path, OK_TEST, option) == (0, (B, "no_tests_executed"))


def test_async_tests_without_a_plugin_are_blocked_whatever_the_length_of_their_ids(
    tmp_path: Path,
) -> None:
    files = {
        "tests/test_payments.py": "async def test_refund_is_idempotent_on_replay():\n    pass\n\n"
        f"async def test_{'x' * 70}():\n    pass\n"
    }
    run = run_pytest(tmp_path, files)
    assert run[1] == 1 and classify_run(run) == (B, "pytest_plugin_unavailable")


def test_a_real_failure_with_a_space_in_its_id_is_not_hidden_by_async_tests(
    tmp_path: Path,
) -> None:
    files = {
        "test_a.py": "import pytest\n\n\nasync def test_a():\n    pass\n\n\n"
        "@pytest.mark.parametrize('x', [1], ids=['a b'])\ndef test_bug(x):\n    assert x == 2\n"
    }
    run = run_pytest(tmp_path, files)
    assert run[1] == 1 and "[a b]" in run[2]
    assert classify_run(run) == (F, "tests_failed")


MOCKER = "def test_a(mocker):\n    pass\n\n\ndef test_b():\n    pass\n"


def test_a_well_known_plugin_fixture_that_is_not_loaded_is_blocked(tmp_path: Path) -> None:
    run = run_pytest(tmp_path, {"test_a.py": MOCKER})
    assert run[1] == 1 and classify_run(run) == (B, "pytest_plugin_unavailable")
    # the change defines that fixture itself: its own defect
    defines = (
        FileChange(
            "tests/conftest.py",
            ChangeOp.MODIFY,
            b"import pytest\n\n\n@pytest.fixture\ndef mocker():\n    return 1\n",
        ),
    )
    assert classify_run(run, defines) == (F, "tests_failed")


@pytest.mark.parametrize(
    "test",
    [
        "def test_a(not_a_plugin_fixture):\n    pass\n",
        MOCKER + "\n\ndef test_c():\n    assert 1 == 2\n",
    ],
    ids=["unknown_fixture", "plugin_fixture_and_a_real_failure"],
)
def test_any_other_missing_fixture_or_failure_is_failed(tmp_path: Path, test: str) -> None:
    run = run_pytest(tmp_path, {"test_a.py": test})
    assert run[1] == 1 and classify_run(run) == (F, "tests_failed")


@pytest.mark.parametrize(
    ("mark", "expected"),
    [("django_db", (B, "pytest_plugin_unavailable")), ("custom_x", (F, "tests_collection_error"))],
)
def test_strict_markers_blocks_only_on_well_known_plugin_marks(
    tmp_path: Path, mark: str, expected: tuple[CheckStatus, str]
) -> None:
    files = {
        "test_a.py": f"import pytest\n\n\n@pytest.mark.{mark}\ndef test_a():\n    pass\n",
        "pytest.ini": "[pytest]\naddopts = --strict-markers\n",
    }
    run = run_pytest(tmp_path, files)
    assert run[1] == 2 and classify_run(run) == expected


@pytest.mark.parametrize(
    "files",
    [
        {
            "test_a.py": "import nope_pkg_xyz\n\ndef test_a():\n    pass\n",
            "test_b.py": "def test_b(:\n    pass\n",
        },
        {
            "app.py": "try:\n    import zz_fast_xyz\nexcept ImportError as e:\n    print('warning:', e)\n",
            "test_a.py": "from app import missing_fn\n\ndef test_a():\n    pass\n",
        },
    ],
    ids=["syntax_error_next_to_a_missing_module", "missing_module_only_in_captured_output"],
)
def test_exit_2_blocks_only_when_every_error_is_a_missing_third_party_module(
    tmp_path: Path, files: dict[str, str]
) -> None:
    run = run_pytest(tmp_path, files)
    assert run[1] == 2 and "No module named" in run[2]
    assert classify_run(run) == (F, "tests_collection_error")


def test_exit_1_where_every_failure_is_a_missing_third_party_module_is_blocked(
    tmp_path: Path,
) -> None:
    lazy = "def test_a():\n    import nothere_lib_xyz\n"
    run = run_pytest(tmp_path / "a", {"test_a.py": lazy})
    assert run[1] == 1 and classify_run(run) == (B, "missing_python_module")
    run = run_pytest(tmp_path / "b", {"test_a.py": lazy + "\n\ndef test_b():\n    assert 1 == 2\n"})
    assert run[1] == 1 and classify_run(run) == (F, "tests_failed")
    first = {"app/__init__.py": "", "test_a.py": "def test_a():\n    import app.nothere\n"}
    run = run_pytest(tmp_path / "c", first)
    assert run[1] == 1 and classify_run(run) == (F, "tests_failed")


def test_first_party_means_a_top_level_module_or_package_not_any_directory(
    tmp_path: Path,
) -> None:
    run = run_pytest(tmp_path, {"test_a.py": "import redis_zzz\n\ndef test_a():\n    pass\n"})
    assert run[1] == 2
    deep = ("svc/redis_zzz/readme.md", "deploy/k8s/redis_zzz/x.yml", "a/b/redis_zzz.py")
    assert classify_run(run, baseline=deep) == (B, "missing_python_module")
    for first in (
        ("redis_zzz.py",),
        ("redis_zzz/__init__.py",),
        ("src/redis_zzz/__init__.py",),
        ("lib/redis_zzz.py",),
        ("tests/test_x.py", "tests/redis_zzz.py"),  # beside the test files
    ):
        assert classify_run(run, baseline=first) == (F, "tests_collection_error"), first
    beside_a_change = (FileChange("svc/main.py", ChangeOp.MODIFY, b""),)
    assert classify_run(run, beside_a_change, baseline=("svc/redis_zzz.py", "svc/main.py")) == (
        F,
        "tests_collection_error",
    )


SYSTEM_EXIT = {
    "app.py": "import sys\nsys.exit(3)\n",
    "test_a.py": "import app\n\ndef test_a():\n    pass\n",
}


def test_exit_3_is_failed_only_when_its_traceback_names_a_changed_file(tmp_path: Path) -> None:
    run = run_pytest(tmp_path, SYSTEM_EXIT)
    assert run[1] == 3
    assert classify_run(run) == (B, "pytest_internal_error")
    changed = (FileChange("app.py", ChangeOp.MODIFY, b"x"),)
    assert classify_run(run, changed) == (F, "tests_internal_error")
    harness_only = (FileChange("pyproject.toml", ChangeOp.MODIFY, b"x"),)
    assert classify_run(run, harness_only) == (B, "pytest_internal_error")


def test_exit_3_from_a_plugin_module_the_change_broke_is_failed(tmp_path: Path) -> None:
    files = {
        **OK_TEST,
        "pytest.ini": "[pytest]\naddopts = -p helper_plugin\n",
        "helper_plugin.py": "raise RuntimeError('broken')\n",
    }
    run = run_pytest(tmp_path, files)
    assert run[1] == 3 and classify_run(run) == (B, "pytest_internal_error")
    changed = (FileChange("helper_plugin.py", ChangeOp.MODIFY, b"x"),)
    assert classify_run(run, changed) == (F, "tests_internal_error")


def test_exit_4_crash_is_failed_when_its_traceback_names_a_changed_file(tmp_path: Path) -> None:
    files = {
        **OK_TEST,
        "pytest.ini": "[pytest]\nfilterwarnings =\n    error::helper.W\n",
        "helper.py": "raise RuntimeError('broken')\n",
    }
    run = run_pytest(tmp_path, files)
    assert run[1] == 4 and "Traceback" in run[2]
    assert classify_run(run) == (B, "test_configuration_invalid")
    changed = (FileChange("helper.py", ChangeOp.MODIFY, b"x"),)
    assert classify_run(run, changed) == (F, "tests_internal_error")
    harness = (FileChange("pyproject.toml", ChangeOp.MODIFY, b"x"),)
    assert classify_run(run, harness) == (F, "test_configuration_invalid")


def test_plugin_conflict_text_does_not_override_a_completed_run_with_failures(
    tmp_path: Path,
) -> None:
    test = (
        "def test_a():\n    print('Plugin already registered under a different name')\n"
        "    assert 1 == 2\n"
    )
    run = run_pytest(tmp_path, {"test_a.py": test})
    assert run[1] == 1 and classify_run(run) == (F, "tests_failed")


# ----- review fixes: hostile output is classified in linear time -------------------------------------

_KIB = 1024
HOSTILE = {
    "newlines": "\n" * 512 * _KIB,
    "blank_lines": " \t\n" * 170 * _KIB,
    "underscores": "_" * 512 * _KIB,
    "frame_separators": "_ " * 256 * _KIB,
    "equals_lines": ("=" * 1023 + "\n") * 512,
    "summary_items": "1 passed, " * 52 * _KIB,
    "unrecognized_arguments": "unrecognized arguments: " * 21 * _KIB,
    "ansi_openers": "\x1b[" * 256 * _KIB,
    "error_lines": "E   ModuleNotFoundError: No module named 'x'\n" * 11 * _KIB,
    "sections": "=== FAILURES ===\n" + "_ t _\nasync def\n" * 40 * _KIB,
}


@pytest.mark.parametrize("name", list(HOSTILE))
def test_hostile_output_is_classified_quickly(name: str) -> None:
    output = HOSTILE[name] + "\nx: No module named pytest\n"
    changes = (*GOOD, FileChange("tests/test_x.py", ChangeOp.CREATE, b"def test(): pass\n"))
    start = time.monotonic()
    for status, code in (("PASSED", 0), *(("FAILED", n) for n in range(1, 6))):
        classify(status, code, None, output, PYTEST, changes, BASELINE)
    assert time.monotonic() - start < 5, name


def test_a_huge_number_in_a_summary_shaped_line_does_not_crash_classification() -> None:
    run = ("PASSED", 0, "9" * 5000 + " passed in 1s")
    assert classify_run(run) == (B, "test_result_missing")  # printed text is never a pass
    run = ("FAILED", 1, "9" * 5000 + " failed in 1s")
    assert classify_run(run)[0] is F


@pytest.mark.parametrize("name", ["main.py", "config/__init__.py"])
def test_pytests_own_frames_are_not_attributed_to_a_changed_file(tmp_path: Path, name: str) -> None:
    run = run_pytest(tmp_path, INTERNAL)
    changes = (FileChange(name, ChangeOp.MODIFY, b"x = 1\n"),)
    assert run[1] == 3 and classify_run(run, changes) == (B, "pytest_internal_error")
