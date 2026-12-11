"""The validation engine with platform test result capture (scripted docker client answering
like the image's launcher): verified evidence and its bindings, missing or invalid evidence,
baseline collection for the change's existing test files, the tamper-risk check, persistence."""

import asyncio
import json
import uuid
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.agents.coding.schemas import ImplementationPlan
from ai_code_change_agent.application.artifacts.redaction import find_secrets
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.domain.repositories.command_policy import (
    CommandKind,
    CommandPolicy,
    CommandRule,
    ToolchainPolicy,
)
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.validation.decision import required_tests
from ai_code_change_agent.validation.engine import ValidationEngine, ValidationInput
from ai_code_change_agent.validation.git_inspector import changeset_sha256
from ai_code_change_agent.validation.schemas import (
    CheckKind,
    CheckStatus,
    CommandRecord,
    Decision,
    ValidationReport,
)
from tests.support.changes import ADD_TESTS, python_profile
from tests.support.result_frames import (
    OTHER_NONCE,
    focus,
    frame,
    honest_response,
    launcher_module,
    payload,
)
from tests.unit.execution.fakes import FakeRunner, ListBaseline, make_runtime

B, F, P = CheckStatus.BLOCKED, CheckStatus.FAILED, CheckStatus.PASSED
FILES = {
    "app/greeting.py": b"def greet():\n    return 'Hello'\n",
    "tests/test_old.py": b"from app.greeting import greet\n\ndef test_old():\n    assert greet()\n",
    # the other passing test the scripted launcher reports (result_frames.OTHER_TEST_FILE)
    "tests/test_existing.py": b"from app import greeting\n\ndef test_existing():\n    assert greeting\n",
    "README.md": b"# Shop\n",
}
APP = FileChange("app/greeting.py", ChangeOp.MODIFY, b"def greet():\n    return 'Bye'\n")
NEW = FileChange("tests/test_new.py", ChangeOp.CREATE, b"def test_new():\n    assert True\n")
MOD = FileChange("tests/test_old.py", ChangeOp.MODIFY, FILES["tests/test_old.py"] + b"\n# more\n")
PROFILE = RepositoryProfile.model_validate(
    python_profile(commands=[python_profile()["commands"][0]])
)


def plan(changes: tuple[FileChange, ...]) -> ImplementationPlan:
    return ImplementationPlan.model_validate(
        {
            "summary": "s",
            "acceptance_criteria": ["a"],
            "changes": [{"path": c.path, "operation": c.op.value, "purpose": "p"} for c in changes],
            "tests": [],
        }
    )


def data(
    changes: tuple[FileChange, ...],
    profile: RepositoryProfile = PROFILE,
    files: dict[str, bytes] | None = None,
) -> ValidationInput:
    async def baseline() -> ListBaseline:
        return ListBaseline(dict(files or FILES))

    return ValidationInput(
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
        "c" * 40,
        profile,
        plan(changes),
        changes,
        baseline,
        task_options=ADD_TESTS,
    )


async def validate(
    tmp_path: Path, changes: tuple[FileChange, ...], runner: FakeRunner | None = None, **kw: Any
) -> tuple[ValidationReport, ValidationInput, FakeRunner]:
    runtime, fake = make_runtime(tmp_path, runner)
    d = data(changes, **kw)
    report = await ValidationEngine(runtime).validate(d)
    return report, d, fake


def test_record(report: ValidationReport) -> CommandRecord:
    return next(c for c in report.commands if c.kind == "test")


test_record.__test__ = False  # type: ignore[attr-defined]


async def test_honest_evidence_passes_and_is_bound_to_this_execution(tmp_path: Path) -> None:
    report, d, fake = await validate(tmp_path, (APP, NEW))
    assert report.decision is Decision.PASSED, report.reasons
    assert report.evidence_version == 1
    rec = test_record(report)
    ev = rec.evidence
    assert ev is not None and ev.verified and ev.attestation == "in_process"
    assert (rec.outcome, rec.reason_code, rec.repair_eligible) == (P, None, False)
    assert ev.runner is not None and ev.runner.passed == 2 and ev.runner.collected == 2
    assert ev.binding.attempt_id == str(d.attempt_id)
    assert ev.binding.changeset_sha256 == report.changeset_sha256 == changeset_sha256(d.changes)
    assert ev.binding.command_id == "test" and ev.binding.job_id is None
    (cli,) = fake.runs()
    assert ev.binding.execution_id == cli[cli.index("--name") + 1]
    assert len(ev.binding.argv_sha256) == 64 and ev.binding.started_at <= ev.binding.ended_at
    assert ev.changeset_tests is not None and ev.changeset_tests.attribution == "created_files"
    assert (ev.changeset_tests.introduced, ev.changeset_tests.introduced_passed) == (1, 1)
    integrity = next(c for c in report.checks if c.kind is CheckKind.TEST_EVIDENCE_INTEGRITY)
    assert integrity.status is P and integrity.mandatory


async def test_each_execution_gets_its_own_nonce(tmp_path: Path) -> None:
    runtime, fake = make_runtime(tmp_path)
    engine = ValidationEngine(runtime)
    reports = await asyncio.gather(*(engine.validate(data((APP,))) for _ in range(3)))
    nonces = [json.loads(s.split(b"\n")[0])["nonce"] for s in fake.stdins if s]
    assert len(set(nonces)) == 3 and all(len(n) == 32 for n in nonces)
    assert len({test_record(r).evidence.binding.attempt_id for r in reports}) == 3  # type: ignore[union-attr]
    assert all(r.decision is Decision.PASSED for r in reports)


@pytest.mark.parametrize(
    ("stdout", "code"),
    [
        (b"", "test_result_missing"),
        (b"ok\n3 passed in 0.01s\n", "test_result_missing"),
        (frame(OTHER_NONCE), "test_result_invalid"),  # another job / attempt / a stale run
    ],
)
async def test_exit_0_without_this_runs_evidence_is_blocked_and_never_repaired(
    tmp_path: Path, stdout: bytes, code: str
) -> None:
    runner = FakeRunner()
    runner.on_run = lambda argv: ProcessResult(0, stdout, b"", False, False)
    report, _, _ = await validate(tmp_path, (APP,), runner)
    rec = test_record(report)
    assert (rec.outcome, rec.reason_code, rec.repair_eligible) == (B, code, False)
    assert report.decision is Decision.BLOCKED
    assert rec.evidence is not None and not rec.evidence.verified


async def test_a_stale_frame_replayed_from_an_earlier_run_is_invalid(tmp_path: Path) -> None:
    runner = FakeRunner()
    seen: list[bytes] = []

    def replay(argv: list[str]) -> ProcessResult:
        stdin = runner.stdins[-1]
        honest = honest_response(stdin)
        seen.append(honest)
        return ProcessResult(0, seen[0], b"", False, False)  # always the first run's frame

    runner.on_run = replay
    runtime, _ = make_runtime(tmp_path, runner)
    engine = ValidationEngine(runtime)
    first = await engine.validate(data((APP,)))
    second = await engine.validate(data((APP,)))
    assert first.decision is Decision.PASSED
    assert test_record(second).reason_code == "test_result_invalid"


async def test_a_failing_run_keeps_the_exit_code_classifier_and_records_counts(
    tmp_path: Path,
) -> None:
    runner = FakeRunner()

    def failing(argv: list[str]) -> ProcessResult:
        nonce = json.loads(runner.stdins[-1].split(b"\n")[0])["nonce"]  # type: ignore[union-attr]
        body = launcher_module().encode_frame(
            nonce, payload(exit_code=1, exitstatus=1, outcomes={"passed": 0, "failed": 1})
        )
        out = b"F\n___ test_old ___\nE   assert 1 == 2\n1 failed in 0.01s\n" + body
        return ProcessResult(1, out, b"", False, False)

    runner.on_run = failing
    report, _, _ = await validate(tmp_path, (APP,), runner)
    rec = test_record(report)
    assert (rec.outcome, rec.reason_code, rec.repair_eligible) == (F, "tests_failed", True)
    assert rec.evidence is not None and rec.evidence.verification == "not_evaluated"
    assert rec.evidence.runner is not None and rec.evidence.runner.failed == 1
    assert "ACCA-PYTEST-RESULT" not in rec.output_tail
    assert "1 failed" in rec.output_tail


async def test_truncated_output_keeps_the_frame_through_the_tail(tmp_path: Path) -> None:
    runner = FakeRunner()

    def noisy(argv: list[str]) -> ProcessResult:
        honest = honest_response(runner.stdins[-1])
        return ProcessResult(0, b"x" * 1000, b"", True, False, b"w" * 5000 + honest)

    runner.on_run = noisy
    report, _, _ = await validate(tmp_path, (APP,), runner)
    rec = test_record(report)
    assert rec.outcome is P and rec.output_truncated
    assert rec.evidence is not None and rec.evidence.output_truncated


async def test_nothing_of_the_frame_or_the_nonce_is_persisted(tmp_path: Path) -> None:
    report, _, fake = await validate(tmp_path, (APP, NEW))
    stored = report.model_dump_json()
    nonce = json.loads(fake.stdins[-1].split(b"\n")[0])["nonce"]  # type: ignore[union-attr]
    assert nonce not in stored and "ACCA-PYTEST-RESULT" not in stored


async def test_secret_like_node_ids_are_never_persisted(tmp_path: Path) -> None:
    secret = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
    runner = FakeRunner()

    def leaky(argv: list[str]) -> ProcessResult:
        nonce = json.loads(runner.stdins[-1].split(b"\n")[0])["nonce"]  # type: ignore[union-attr]
        node = (f"tests/test_new.py::test_x[{secret}]", NEW.path, "skipped")
        body = payload(outcomes={"passed": 1, "skipped": 1}, **focus(node))
        return ProcessResult(0, launcher_module().encode_frame(nonce, body), b"", False, False)

    runner.on_run = leaky
    report, _, _ = await validate(tmp_path, (APP, NEW), runner)
    rec = test_record(report)
    assert rec.reason_code == "changeset_tests_not_executed"
    stored = report.model_dump_json()
    assert secret not in stored and not find_secrets(stored)
    assert rec.evidence is not None and rec.evidence.changeset_tests is not None
    assert len(rec.evidence.changeset_tests.not_passed_samples) == 1


# ----- R4: baseline collection -------------------------------------------------------------


async def test_a_modified_test_file_is_collected_on_the_baseline_tree_first(tmp_path: Path) -> None:
    runner = FakeRunner()
    trees: list[bytes] = []

    def answer(argv: list[str]) -> ProcessResult:
        mount = next(a for a in argv if a.startswith("type=bind,src=") and "dst=/workspace" in a)
        work = Path(mount.split("src=", 1)[1].split(",dst=")[0])
        trees.append((work / "tests/test_old.py").read_bytes())
        return ProcessResult(0, honest_response(runner.stdins[-1]), b"", False, False)

    runner.on_run = answer
    report, _, fake = await validate(tmp_path, (APP, MOD), runner)
    collect, work_run = (json.loads(s.split(b"\n")[0]) for s in fake.stdins if s)
    assert collect["collect_only"] is True and collect["focus"] == ["tests/test_old.py"]
    assert work_run["collect_only"] is False and work_run["focus"] == ["tests/test_old.py"]
    assert collect["nonce"] != work_run["nonce"]
    assert trees == [FILES["tests/test_old.py"], MOD.content]  # baseline tree, then the change
    ev = test_record(report).evidence
    assert ev is not None and ev.changeset_tests is not None
    assert (ev.changeset_tests.attribution, ev.changeset_tests.introduced) == ("baseline", 0)
    assert report.decision is Decision.PASSED


async def test_baseline_collection_that_fails_makes_attribution_unavailable(tmp_path: Path) -> None:
    runner = FakeRunner()

    def answer(argv: list[str]) -> ProcessResult:
        request = json.loads(runner.stdins[-1].split(b"\n")[0])  # type: ignore[union-attr]
        if request["collect_only"]:
            return ProcessResult(2, b"collection error", b"", False, False)
        return ProcessResult(0, honest_response(runner.stdins[-1]), b"", False, False)

    runner.on_run = answer
    report, _, _ = await validate(tmp_path, (APP, MOD), runner)
    ev = test_record(report).evidence
    assert ev is not None and ev.changeset_tests is not None
    assert ev.changeset_tests.attribution == "unavailable"
    assert report.decision is Decision.PASSED  # a test of the changed file passed


async def test_created_test_files_alone_need_no_baseline_run(tmp_path: Path) -> None:
    _, _, fake = await validate(tmp_path, (APP, NEW))
    assert len(fake.runs()) == 1


async def test_a_change_without_test_files_needs_no_baseline_run(tmp_path: Path) -> None:
    report, _, fake = await validate(tmp_path, (APP,))
    assert len(fake.runs()) == 1
    ev = test_record(report).evidence
    assert ev is not None and ev.changeset_tests is not None
    assert ev.changeset_tests.attribution == "not_required"


# ----- R5: tamper-risk check -----------------------------------------------------------------


@pytest.mark.parametrize(
    "line",
    [
        b"import os; os._exit(0)",
        b"pytest.exit('x', returncode=0)",
        b"config.pluginmanager.register(x)",
        b"def pytest_runtest_makereport(item, call): pass",
        b"def pytest_runtest_logreport(report): pass",
        b"import acca_pytest_launcher",
        b"print('ACCA-PYTEST-RESULT v1')",
    ],
)
async def test_added_lines_that_can_manipulate_results_are_blocked(
    tmp_path: Path, line: bytes
) -> None:
    change = FileChange("app/greeting.py", ChangeOp.MODIFY, FILES["app/greeting.py"] + line + b"\n")
    report, _, _ = await validate(tmp_path, (change,))
    check = next(c for c in report.checks if c.kind is CheckKind.TEST_EVIDENCE_INTEGRITY)
    assert (check.status, check.reason_code) == (B, "test_evidence_tamper_risk")
    assert report.decision is Decision.BLOCKED


async def test_only_lines_the_change_adds_to_python_files_count(tmp_path: Path) -> None:
    files = {
        **FILES,
        "app/greeting.py": b"import os\n# os._exit is never called\ndef greet():\n    return 1\n",
    }
    change = FileChange("app/greeting.py", ChangeOp.MODIFY, files["app/greeting.py"] + b"X = 2\n")
    notes = FileChange("NOTES.md", ChangeOp.CREATE, b"we never call os._exit or pytest.exit(\n")
    report, _, _ = await validate(tmp_path, (change, notes), files=files)
    check = next(c for c in report.checks if c.kind is CheckKind.TEST_EVIDENCE_INTEGRITY)
    assert check.status is P
    assert report.decision is Decision.PASSED


# ----- R3 / R6 aggregation ----------------------------------------------------------------


async def test_a_test_command_that_is_not_pytest_is_blocked(tmp_path: Path) -> None:
    rule = CommandRule(kind=CommandKind.TEST, prefix=("ruff", "check"))
    policy = CommandPolicy((ToolchainPolicy("python", (rule,)),))
    profile = RepositoryProfile.model_validate(
        python_profile(
            commands=[
                {
                    "id": "test",
                    "kind": "test",
                    "toolchain": "python",
                    "argv": ["ruff", "check"],
                    "network": "none",
                    "timeout_seconds": 60,
                }
            ]
        )
    )
    runtime, fake = make_runtime(tmp_path)
    report = await ValidationEngine(runtime, policy).validate(data((APP,), profile))
    rec = test_record(report)
    assert (rec.outcome, rec.reason_code) == (B, "test_result_unsupported_runner")
    assert fake.runs() == []
    assert rec.evidence is not None and rec.evidence.verification == "unsupported"


def test_optional_test_commands_alone_never_pass() -> None:
    optional = CommandRecord(
        command_id="t",
        kind="test",
        status="PASSED",
        exit_code=0,
        duration_ms=1,
        outcome=P,
        repair_eligible=False,
        required=False,
    )
    check = required_tests([optional])
    assert (check.status, check.reason_code) == (B, "no_required_test_command")
