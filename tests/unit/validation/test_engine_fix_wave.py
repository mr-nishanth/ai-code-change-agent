"""Fix wave 1 of platform test result capture, engine level (scripted docker client answering
like the image's launcher): the change's-tests rule is judged once over every required test
command (F3), the baseline is collected per test command (F4), pytest configuration changes are
compared with the baseline collection (F5), a baseline collection that could not run blocks
instead of weakening the rule (F10), and truncated output is never duplicated (F2)."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.workspaces.models import LAUNCHER_PATH, ChangeOp, FileChange
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.validation.schemas import CheckKind, CheckStatus, Decision
from tests.support.changes import python_profile
from tests.support.result_frames import focus, launcher_module, payload
from tests.unit.execution.fakes import FakeRunner
from tests.unit.validation.test_engine_evidence import APP, FILES, validate

B, F, P = CheckStatus.BLOCKED, CheckStatus.FAILED, CheckStatus.PASSED
Answer = Callable[[dict[str, Any], list[str]], tuple[int, dict[str, Any]]]


def _cmd(cid: str, *argv: str) -> dict[str, Any]:
    return {
        "id": cid,
        "kind": "test",
        "toolchain": "python",
        "argv": list(argv),
        "network": "none",
        "timeout_seconds": 120,
    }


TWO = RepositoryProfile.model_validate(
    python_profile(
        commands=[
            _cmd("unit", "python", "-m", "pytest", "-q", "tests/unit"),
            _cmd("integ", "python", "-m", "pytest", "-q", "tests/integration"),
        ]
    )
)
TWO_FILES = {
    **FILES,
    # imports the module APP changes (the source-coverage check)
    "tests/unit/test_u.py": b"from app.greeting import greet\n\ndef test_u():\n    assert greet()\n",
    "tests/integration/test_int.py": b"import pytest\n\n@pytest.mark.skip\ndef test_s():\n"
    b"    pass\n",
}


def scripted(answer: Answer) -> FakeRunner:
    runner = FakeRunner()

    def on_run(cli: list[str]) -> ProcessResult:
        stdin = runner.stdins[-1]
        if not stdin:
            return ProcessResult(0, b"ok", b"", False, False)
        request = json.loads(stdin.split(b"\n")[0])
        code, body = answer(request, cli[cli.index(LAUNCHER_PATH) + 1 :])
        encoded = launcher_module().encode_frame(request["nonce"], body)
        return ProcessResult(code, b".\n" + encoded, b"", False, False)

    runner.on_run = on_run
    return runner


def collect(
    files: list[list[object]], *nodes: tuple[str, str, None], deselected: int = 0
) -> dict[str, Any]:
    return payload(
        mode="collect",
        outcomes={"passed": 0},
        collected=sum(int(f[1]) for f in files),  # type: ignore[call-overload]
        finished=0,
        ids_consistent=False,
        deselected=deselected,
        files=files,
        **focus(*nodes),
    )


def ran(files: list[list[object]], *nodes: tuple[str, str, str], **outcomes: int) -> dict[str, Any]:
    counts = {"passed": sum(int(f[2]) for f in files)}  # type: ignore[call-overload]
    counts.update(outcomes)
    total = sum(counts.values())
    return payload(outcomes=counts, collected=total, finished=total, files=files, **focus(*nodes))


def requests(runner: FakeRunner) -> list[dict[str, Any]]:
    return [json.loads(s.split(b"\n")[0]) for s in runner.stdins if s]


def records_of(report: Any) -> dict[str, Any]:
    return {c.command_id: c for c in report.commands if c.kind == "test"}


NEW_INTEG = FileChange(
    "tests/integration/test_new.py", ChangeOp.CREATE, b"def test_new():\n    assert True\n"
)


# ----- F3: the change's tests are judged once over every required test command ------------------


async def test_a_new_test_in_one_of_two_commands_passes(tmp_path: Path) -> None:
    def answer(request: dict[str, Any], args: list[str]) -> tuple[int, dict[str, Any]]:
        if "tests/unit" in args:
            return 0, ran([["tests/unit/test_u.py", 1, 1]])
        return 0, ran(
            [["tests/integration/test_new.py", 1, 1]],
            ("tests/integration/test_new.py::test_new", "tests/integration/test_new.py", "passed"),
        )

    report, _, _ = await validate(
        tmp_path, (APP, NEW_INTEG), scripted(answer), profile=TWO, files=TWO_FILES
    )
    assert report.decision is Decision.PASSED, report.reasons
    recs = records_of(report)
    assert {k: r.outcome for k, r in recs.items()} == {"unit": P, "integ": P}
    assert recs["unit"].evidence.changeset_tests.introduced == 0


async def test_a_new_test_that_passes_in_no_command_blocks_every_test_command(
    tmp_path: Path,
) -> None:
    def answer(request: dict[str, Any], args: list[str]) -> tuple[int, dict[str, Any]]:
        if "tests/unit" in args:
            return 0, ran([["tests/unit/test_u.py", 1, 1]])
        return 0, ran(
            [["tests/integration/test_new.py", 1, 0], ["tests/integration/test_x.py", 1, 1]],
            ("tests/integration/test_new.py::test_new", "tests/integration/test_new.py", "skipped"),
            skipped=1,
        )

    report, _, _ = await validate(
        tmp_path, (APP, NEW_INTEG), scripted(answer), profile=TWO, files=TWO_FILES
    )
    assert report.decision is Decision.BLOCKED
    for rec in records_of(report).values():
        assert (rec.outcome, rec.reason_code, rec.repair_eligible) == (
            B,
            "changeset_tests_not_executed",
            False,
        )
        assert rec.evidence is not None and not rec.evidence.verified


# ----- F4: the baseline is collected per test command -----------------------------------------


async def test_the_baseline_is_collected_per_test_command(tmp_path: Path) -> None:
    skipped = ("tests/integration/test_int.py::test_s", "tests/integration/test_int.py")
    edit = FileChange(
        "tests/integration/test_int.py",
        ChangeOp.MODIFY,
        TWO_FILES["tests/integration/test_int.py"] + b"# edited\n",
    )

    def answer(request: dict[str, Any], args: list[str]) -> tuple[int, dict[str, Any]]:
        unit = "tests/unit" in args
        if request["collect_only"]:
            if unit:
                return 0, collect([["tests/unit/test_u.py", 1, 0]])
            return 0, collect([["tests/integration/test_int.py", 1, 0]], (*skipped, None))
        if unit:
            return 0, ran([["tests/unit/test_u.py", 1, 1]])
        return 0, ran(
            [["tests/integration/test_int.py", 1, 0], ["tests/integration/test_x.py", 1, 1]],
            (*skipped, "skipped"),
            skipped=1,
        )

    runner = scripted(answer)
    report, _, _ = await validate(tmp_path, (APP, edit), runner, profile=TWO, files=TWO_FILES)
    collects = [r for r in requests(runner) if r["collect_only"]]
    assert len(collects) == 2
    collect_args = [c[c.index(LAUNCHER_PATH) + 1 :] for c in runner.runs() if LAUNCHER_PATH in c][
        :2
    ]
    assert ["tests/unit" in a for a in collect_args] == [True, False]
    assert report.decision is Decision.PASSED, report.reasons
    for rec in records_of(report).values():
        assert rec.evidence is not None and rec.evidence.changeset_tests is not None
        assert rec.evidence.changeset_tests.introduced == 0


# ----- F5: pytest configuration changes ----------------------------------------------------------


INI = FileChange(
    "pytest.ini", ChangeOp.CREATE, b"[pytest]\naddopts = --ignore=tests/test_broken.py\n"
)
CONF = FileChange("tests/conftest.py", ChangeOp.CREATE, b"collect_ignore = []\n")


@pytest.mark.parametrize("config", [INI, CONF])
async def test_a_config_change_that_hides_a_test_file_is_blocked_and_not_repaired(
    tmp_path: Path, config: FileChange
) -> None:
    def answer(request: dict[str, Any], args: list[str]) -> tuple[int, dict[str, Any]]:
        if request["collect_only"]:
            return 0, collect([["tests/test_broken.py", 1, 0], ["tests/test_old.py", 1, 0]])
        return 0, ran([["tests/test_old.py", 1, 1]])

    runner = scripted(answer)
    report, _, _ = await validate(tmp_path, (APP, config), runner)
    assert [r["collect_only"] for r in requests(runner)] == [True, False]
    rec = records_of(report)["test"]
    assert (rec.outcome, rec.reason_code, rec.repair_eligible) == (
        B,
        "test_selection_changed",
        False,
    )
    assert rec.evidence is not None and rec.evidence.detail == "test_files_dropped"
    assert report.decision is Decision.BLOCKED


async def test_a_config_change_that_keeps_every_test_passes(tmp_path: Path) -> None:
    def answer(request: dict[str, Any], args: list[str]) -> tuple[int, dict[str, Any]]:
        if request["collect_only"]:
            return 0, collect([["tests/test_old.py", 1, 0]])
        return 0, ran([["tests/test_old.py", 1, 1]])

    report, _, _ = await validate(tmp_path, (APP, INI), scripted(answer))
    assert report.decision is Decision.PASSED, report.reasons


# ----- F10: a baseline collection that could not run ---------------------------------------------


MOD_OLD = FileChange(
    "tests/test_old.py",
    ChangeOp.MODIFY,
    FILES["tests/test_old.py"] + b"\ndef test_more():\n    pass\n",
)


@pytest.mark.parametrize(
    ("result", "detail"),
    [
        (ProcessResult(None, b"", b"", False, True), "command_timeout"),
        (ProcessResult(125, b"", b"docker: error", False, False), "container_start_failed"),
    ],
)
async def test_a_baseline_collection_that_could_not_run_blocks_validation(
    tmp_path: Path, result: ProcessResult, detail: str
) -> None:
    runner = FakeRunner()

    def on_run(cli: list[str]) -> Any:
        stdin = runner.stdins[-1]
        if stdin and json.loads(stdin.split(b"\n")[0])["collect_only"]:
            return result
        return runner.honest(cli)

    runner.on_run = on_run
    report, _, _ = await validate(tmp_path, (APP, MOD_OLD), runner)
    rebuild = next(c for c in report.checks if c.kind is CheckKind.REBUILD_INTEGRITY)
    assert (rebuild.status, rebuild.reason_code, rebuild.detail) == (
        B,
        "baseline_collection_failed",
        detail,
    )
    assert report.decision is Decision.BLOCKED and report.commands == []


async def test_a_genuine_baseline_collection_error_still_falls_back(tmp_path: Path) -> None:
    runner = FakeRunner()

    def on_run(cli: list[str]) -> Any:
        stdin = runner.stdins[-1]
        if stdin and json.loads(stdin.split(b"\n")[0])["collect_only"]:
            return ProcessResult(2, b"collection error", b"", False, False)
        return runner.honest(cli)

    runner.on_run = on_run
    report, _, _ = await validate(tmp_path, (APP, MOD_OLD), runner)
    assert report.decision is Decision.PASSED, report.reasons
    ev = records_of(report)["test"].evidence
    assert ev is not None and ev.changeset_tests is not None
    assert ev.changeset_tests.attribution == "unavailable"


# ----- F2: truncation never turns a BLOCKED cause into a repairable FAILED -------------------------

MISSING = (
    b"F\n=================================== FAILURES ===================================\n"
    b"___________________________________ test_old ___________________________________\n"
    b"tests/test_old.py:1: in <module>\n"
    b"    import requests\n"
    b"E   ModuleNotFoundError: No module named 'requests'\n"
    b"=========================== short test summary info ============================\n"
    b"FAILED tests/test_old.py::test_old\n"
    b"1 failed in 0.01s\n"
)


def _failing(runner: FakeRunner, shape: Callable[[bytes], ProcessResult]) -> None:
    def on_run(cli: list[str]) -> Any:
        stdin = runner.stdins[-1]
        if not stdin:
            return ProcessResult(0, b"ok", b"", False, False)
        nonce = json.loads(stdin.split(b"\n")[0])["nonce"]
        body = payload(exit_code=1, exitstatus=1, outcomes={"passed": 0, "failed": 1})
        return shape(MISSING + launcher_module().encode_frame(nonce, body))

    runner.on_run = on_run


@pytest.mark.parametrize(
    "shape",
    [
        pytest.param(lambda out: ProcessResult(1, out, b"", False, False), id="complete"),
        pytest.param(
            lambda out: ProcessResult(
                1, out, b"e" * 100, True, False, out, stdout_truncated=False, stdout_bytes=len(out)
            ),
            id="only-stderr-cut",
        ),
        pytest.param(
            lambda out: ProcessResult(
                1,
                out,
                b"n" * 262_144,
                True,
                False,
                out,
                stdout_truncated=False,
                stdout_bytes=len(out),
            ),
            id="stderr-at-the-cap-after-the-summary",
        ),
        pytest.param(
            lambda out: ProcessResult(
                1,
                out[:200],
                b"",
                True,
                False,
                out[-900:],
                stdout_truncated=True,
                stdout_bytes=len(out),
            ),
            id="head-and-tail-overlap",
        ),
    ],
)
async def test_a_missing_module_stays_blocked_whatever_was_cut(
    tmp_path: Path, shape: Callable[[bytes], ProcessResult]
) -> None:
    runner = FakeRunner()
    _failing(runner, shape)
    report, _, _ = await validate(tmp_path, (APP,), runner)
    rec = records_of(report)["test"]
    assert (rec.outcome, rec.reason_code, rec.repair_eligible) == (
        B,
        "missing_python_module",
        False,
    )
    assert rec.output_tail.count("No module named") == 1
