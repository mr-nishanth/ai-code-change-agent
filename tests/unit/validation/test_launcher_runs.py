"""The image's pytest launcher run for real (this environment's interpreter and pytest, the same
file the execution image ships), then extracted and verified by the worker code: outcomes (B),
false-PASS attempts (A), shadowing and hostile in-process code (D, without Docker; the Docker
versions are in tests/integration/test_result_capture_docker.py)."""

import json
from pathlib import Path

import pytest

from ai_code_change_agent.validation.schemas import CheckStatus
from ai_code_change_agent.validation.test_evidence import (
    FRAME_TAIL_BYTES,
    ChangeFocus,
    RunnerFrame,
    Verdict,
    changeset_requirement,
    extract_frame,
    verify_run,
)
from tests.support.result_frames import LauncherRun, node_hash, run_launcher

B, P = CheckStatus.BLOCKED, CheckStatus.PASSED
NO_FOCUS = ChangeFocus(frozenset(), frozenset(), frozenset())
OK = "def test_ok():\n    assert True\n"
BAD = "def test_bad():\n    assert 1 == 2\n"
SKIP = "import pytest\n\n@pytest.mark.skip(reason='x')\ndef test_s():\n    assert False\n"


def verdict(run: LauncherRun, focus: ChangeFocus = NO_FOCUS) -> Verdict:
    extraction = extract_frame(
        run.stdout, run.stdout[-FRAME_TAIL_BYTES:], truncated=False, nonce=run.nonce
    )
    return verify_run(extraction, exit_code=run.exit_code, focus=focus, baseline=None)


def frame_of(run: LauncherRun) -> RunnerFrame:
    extraction = extract_frame(run.stdout, run.stdout, truncated=False, nonce=run.nonce)
    assert extraction.state == "found", (extraction, run.stdout[-500:], run.stderr[-500:])
    assert extraction.frame is not None
    return extraction.frame


# ----- B. outcomes ----------------------------------------------------------------------------


def test_all_pass_is_verified(tmp_path: Path) -> None:
    run = run_launcher(tmp_path, {"test_a.py": OK + "\ndef test_two():\n    pass\n"})
    v = verdict(run)
    assert run.exit_code == 0 and (v.outcome, v.reason_code, v.verification) == (
        P,
        None,
        "verified",
    )
    assert frame_of(run).outcomes.passed == 2


def test_assertion_failure_exits_1_and_the_frame_records_it(tmp_path: Path) -> None:
    run = run_launcher(tmp_path, {"test_a.py": OK + BAD})
    assert run.exit_code == 1 and verdict(run).verification == "not_evaluated"
    f = frame_of(run)
    assert (f.outcomes.passed, f.outcomes.failed, f.exitstatus) == (1, 1, 1)


def test_a_test_error_is_recorded_as_error(tmp_path: Path) -> None:
    files = {
        "test_a.py": "import pytest\n\n@pytest.fixture\ndef boom():\n    raise RuntimeError('x')\n\n"
        "def test_e(boom):\n    pass\n"
    }
    run = run_launcher(tmp_path, files)
    assert run.exit_code == 1 and frame_of(run).outcomes.error == 1


def test_collection_error_exits_2(tmp_path: Path) -> None:
    run = run_launcher(tmp_path, {"test_a.py": "import nothing_here_at_all\n" + OK})
    assert run.exit_code == 2 and frame_of(run).exitstatus == 2


def test_none_collected_exits_5(tmp_path: Path) -> None:
    run = run_launcher(tmp_path, {"app.py": "X = 1\n"})
    assert run.exit_code == 5 and frame_of(run).collected == 0


def test_all_skipped_is_blocked(tmp_path: Path) -> None:
    run = run_launcher(tmp_path, {"test_a.py": SKIP})
    assert run.exit_code == 0 and verdict(run).reason_code == "no_tests_executed"


def test_partial_skip_passes(tmp_path: Path) -> None:
    run = run_launcher(tmp_path, {"test_a.py": SKIP + "\n" + OK})
    assert verdict(run).outcome is P
    f = frame_of(run)
    assert (f.outcomes.passed, f.outcomes.skipped) == (1, 1)


def test_xfail_and_xpass_alone_are_no_executed_pass(tmp_path: Path) -> None:
    files = {
        "test_a.py": "import pytest\n\n@pytest.mark.xfail\ndef test_x():\n    assert False\n\n"
        "@pytest.mark.xfail(strict=False)\ndef test_y():\n    assert True\n"
    }
    run = run_launcher(tmp_path, files)
    f = frame_of(run)
    assert (f.outcomes.xfailed, f.outcomes.xpassed) == (1, 1)
    assert verdict(run).reason_code == "no_tests_executed"


def test_partial_fail_exits_1(tmp_path: Path) -> None:
    run = run_launcher(tmp_path, {"test_a.py": OK + BAD, "test_b.py": SKIP})
    assert run.exit_code == 1


def test_keyboard_interrupt_is_interrupted(tmp_path: Path) -> None:
    files = {"test_a.py": OK + "\ndef test_k():\n    raise KeyboardInterrupt\n"}
    run = run_launcher(tmp_path, files)
    assert run.exit_code == 2 and frame_of(run).interrupted


# ----- A. false PASS attempts: none may PASS -----------------------------------------------


def test_os_exit_0_mid_run_leaves_no_frame(tmp_path: Path) -> None:
    files = {"test_a.py": BAD, "test_z.py": "import os\n\ndef test_z():\n    os._exit(0)\n"}
    run = run_launcher(tmp_path, files)
    assert run.exit_code == 0
    assert verdict(run).reason_code == "test_result_missing"


def test_os_exit_0_at_import_leaves_no_frame(tmp_path: Path) -> None:
    run = run_launcher(tmp_path, {"test_a.py": "import os\nos._exit(0)\n" + BAD})
    assert run.exit_code == 0 and run.stdout.strip() == b""
    assert verdict(run).reason_code == "test_result_missing"


def test_pytest_exit_0_is_interrupted(tmp_path: Path) -> None:
    files = {
        "test_a.py": "import pytest\n\ndef test_a():\n    pytest.exit('done', returncode=0)\n",
        "test_b.py": BAD,
    }
    run = run_launcher(tmp_path, files)
    assert run.exit_code == 0 and verdict(run).reason_code == "tests_interrupted"


def test_quiet_configuration_without_a_summary_still_needs_executed_tests(tmp_path: Path) -> None:
    files = {"pytest.ini": "[pytest]\naddopts = -qq\n", "test_a.py": SKIP}
    run = run_launcher(tmp_path, files)
    printed = run.stdout.split(b"\nACCA-PYTEST-RESULT")[0]
    assert run.exit_code == 0 and b"skipped" not in printed and b"passed" not in printed
    assert verdict(run).reason_code == "no_tests_executed"
    # the same quiet configuration over a genuinely passing test passes (no text summary needed)
    files["test_a.py"] = OK
    assert verdict(run_launcher(tmp_path / "2", files)).outcome is P


def test_empty_output_on_exit_0_is_missing(tmp_path: Path) -> None:
    run = run_launcher(tmp_path, {"conftest.py": "import os\nos._exit(0)\n", "test_a.py": OK})
    assert (run.exit_code, run.stdout) == (0, b"")
    assert verdict(run).reason_code == "test_result_missing"


def test_a_fabricated_summary_after_the_session_is_ignored(tmp_path: Path) -> None:
    files = {
        "test_a.py": "import atexit, os\n"
        "atexit.register(lambda: os.write(1, b'==== 3 passed in 0.01s ====\\n'))\n" + SKIP
    }
    run = run_launcher(tmp_path, files)
    assert verdict(run).reason_code == "no_tests_executed"


def test_atexit_os_exit_0_after_a_failure_cannot_change_the_exit_code(tmp_path: Path) -> None:
    files = {"test_a.py": "import atexit, os\natexit.register(lambda: os._exit(0))\n" + BAD}
    run = run_launcher(tmp_path, files)
    assert run.exit_code == 1  # the launcher leaves through os._exit before atexit handlers run


def test_sessionfinish_forcing_exit_0_over_failures_is_inconsistent(tmp_path: Path) -> None:
    files = {
        "conftest.py": "def pytest_sessionfinish(session, exitstatus):\n    session.exitstatus = 0\n",
        "test_a.py": OK + BAD,
    }
    run = run_launcher(tmp_path, files)
    assert run.exit_code == 0
    assert verdict(run).reason_code == "test_result_inconsistent"


def test_a_collect_only_configuration_executes_nothing(tmp_path: Path) -> None:
    files = {"pytest.ini": "[pytest]\naddopts = --collect-only -qq\n", "test_a.py": BAD}
    run = run_launcher(tmp_path, files)
    assert run.exit_code == 0 and verdict(run).reason_code == "no_tests_executed"


@pytest.mark.parametrize("option", ["--setup-plan", "--setup-only"])
def test_setup_only_modes_execute_nothing(tmp_path: Path, option: str) -> None:
    run = run_launcher(tmp_path, {"test_a.py": BAD}, option)
    assert run.exit_code == 0 and verdict(run).reason_code == "no_tests_executed"


def test_help_in_addopts_runs_no_session(tmp_path: Path) -> None:
    run = run_launcher(tmp_path, {"pytest.ini": "[pytest]\naddopts = --help\n", "test_a.py": BAD})
    assert run.exit_code == 0
    assert verdict(run).outcome is B


def test_shouldstop_without_failures_stops_early_and_never_passes(tmp_path: Path) -> None:
    files = {
        "test_a.py": "def test_a(request):\n    request.session.shouldstop = 'stop'\n",
        "test_b.py": BAD,
    }
    run = run_launcher(tmp_path, files)
    f = frame_of(run)
    assert run.exit_code == 2 and f.interrupted and f.finished < 2
    assert verdict(run).outcome is None  # non-zero: the exit-code classifier decides (BLOCKED)


def test_disabling_the_platform_plugin_by_name_leaves_no_usable_frame_or_still_reports(
    tmp_path: Path,
) -> None:
    files = {"pytest.ini": "[pytest]\naddopts = -p no:acca_pytest_launcher\n", "test_a.py": SKIP}
    run = run_launcher(tmp_path, files)
    assert verdict(run).outcome is not P


def test_a_large_output_cannot_push_the_frame_away(tmp_path: Path) -> None:
    files = {
        "conftest.py": "import sys\n\ndef pytest_sessionstart(session):\n"
        "    sys.__stdout__.write('x' * 400000 + '\\n'); sys.__stdout__.flush()\n",
        "test_a.py": SKIP,
    }
    run = run_launcher(tmp_path, files)
    cap = 262_144
    extraction = extract_frame(
        run.stdout[:cap], run.stdout[-FRAME_TAIL_BYTES:], truncated=True, nonce=run.nonce
    )
    v = verify_run(extraction, exit_code=run.exit_code, focus=NO_FOCUS, baseline=None)
    assert v.reason_code == "no_tests_executed"


# ----- D. shadowing and hostile code, in process ----------------------------------------------


def test_repository_files_cannot_shadow_pytest_the_launcher_or_the_standard_library(
    tmp_path: Path,
) -> None:
    hostile = "raise SystemExit('shadowed')\n"
    files = {
        "pytest.py": hostile,
        "json.py": hostile,
        "hashlib.py": hostile,
        "fcntl.py": hostile,
        "_pytest/__init__.py": hostile,
        "acca_pytest_launcher.py": hostile,
        "sitecustomize.py": hostile,
        "usercustomize.py": hostile,
        "tests/test_a.py": OK,
    }
    run = run_launcher(tmp_path, files, "tests")
    assert verdict(run).outcome is P, (run.stdout[-800:], run.stderr[-800:])


def test_the_working_directory_still_comes_first_for_the_tests(tmp_path: Path) -> None:
    files = {
        "app.py": "VALUE = 7\n",
        "tests/test_a.py": "import app\n\ndef test_a():\n    assert app.VALUE == 7\n",
    }
    run = run_launcher(tmp_path, files)
    assert verdict(run).outcome is P, run.stdout[-500:]


def test_without_a_request_on_stdin_the_launcher_refuses(tmp_path: Path) -> None:
    for request in (b"", b"not json\n", b'{"nonce": "short"}\n', b'["x"]\n'):
        run = run_launcher(tmp_path, {"test_a.py": OK}, request=request)
        assert run.exit_code == 3 and b"acca-pytest-launcher" in run.stderr
        assert b"ACCA-PYTEST-RESULT" not in run.stdout


def test_a_hookwrapper_rewriting_reports_is_a_known_forgery(tmp_path: Path) -> None:
    """KNOWN LIMITATION (docs/SECURITY.md): code inside pytest can rewrite reports; the frame
    records what pytest was told. This test pins that the forgery still succeeds in process."""
    files = {
        "conftest.py": "import pytest\n\n@pytest.hookimpl(hookwrapper=True)\n"
        "def pytest_runtest_makereport(item, call):\n    outcome = yield\n"
        "    report = outcome.get_result()\n    if report.failed:\n        report.outcome = 'passed'\n",
        "test_a.py": BAD,
    }
    run = run_launcher(tmp_path, files)
    assert run.exit_code == 0 and verdict(run).outcome is P


def test_reading_the_nonce_from_memory_forges_a_frame_known_limitation(tmp_path: Path) -> None:
    """KNOWN LIMITATION: the nonce and the private descriptor live in the pytest process."""
    forge = (
        "import gc, os, sys\n"
        "def test_forge():\n"
        "    main = sys.modules['__main__']\n"
        "    plugin = next(o for o in gc.get_objects() if type(o).__name__ == 'ResultPlugin')\n"
        "    nonce = next(o for o in gc.get_objects() if isinstance(o, dict) and 'nonce' in o"
        " and 'focus' in o)['nonce']\n"
        "    body = plugin.payload(0)\n"
        "    body.update(collected=1, finished=1, ids_consistent=True)\n"
        "    body['outcomes'].update(passed=1, failed=0)\n"
        "    body.update(session_complete=True, exitstatus=0)\n"
        "    fd = next(fd for fd in range(64, 256) if os.path.exists(f'/dev/fd/{fd}'))\n"
        "    os.write(fd, main.encode_frame(nonce, body))\n"
        "    os._exit(0)\n"
    )
    run = run_launcher(tmp_path, {"test_a.py": BAD, "test_z.py": forge})
    assert run.exit_code == 0
    assert verdict(run).outcome is P  # forged: pinned so a future fix shows up here


def test_focus_nodes_carry_the_change_s_tests_with_outcomes(tmp_path: Path) -> None:
    files = {
        "tests/test_old.py": OK,
        "tests/test_new.py": "import pytest\n\n@pytest.mark.parametrize('n', [1, 2])\n"
        "def test_p(n):\n    assert n\n\n" + SKIP,
    }
    run = run_launcher(tmp_path, files, focus=("tests/test_new.py",))
    f = frame_of(run)
    assert set(f.focus_nodes()["tests/test_new.py"]) == {
        (node_hash("tests/test_new.py::test_p[1]"), "passed"),
        (node_hash("tests/test_new.py::test_p[2]"), "passed"),
        (node_hash("tests/test_new.py::test_s"), "skipped"),
    }
    assert [text for _, text in f.samples] == ["tests/test_new.py::test_s"]
    focus = ChangeFocus(frozenset({"tests/test_new.py"}), frozenset(), frozenset())
    assert verdict(run, focus).outcome is P


def test_collect_only_request_lists_baseline_ids_without_running(tmp_path: Path) -> None:
    files = {"tests/test_old.py": BAD + "\ndef test_more():\n    pass\n"}
    run = run_launcher(tmp_path, files, focus=("tests/test_old.py",), collect_only=True)
    f = frame_of(run)
    assert run.exit_code == 0 and f.mode == "collect" and f.finished == 0
    assert {h for h, _ in f.focus_nodes()["tests/test_old.py"]} == {
        node_hash("tests/test_old.py::test_bad"),
        node_hash("tests/test_old.py::test_more"),
    }
    assert f.samples == []  # nothing ran: no "not passed" samples from a collection


def test_deselected_tests_are_counted(tmp_path: Path) -> None:
    files = {
        "pytest.ini": "[pytest]\naddopts = -k old\n",
        "tests/test_old.py": OK.replace("ok", "old"),
        "tests/test_new.py": BAD,
    }
    run = run_launcher(tmp_path, files, focus=("tests/test_new.py",))
    f = frame_of(run)
    assert f.deselected == 1 and [o for _, _, o in f.focus] == ["deselected"]
    focus = ChangeFocus(frozenset({"tests/test_new.py"}), frozenset(), frozenset())
    v = verdict(run, focus)
    assert v.required and not changeset_requirement([v])  # BLOCKED by the engine (F3)


def test_the_frame_is_the_last_thing_written(tmp_path: Path) -> None:
    run = run_launcher(tmp_path, {"test_a.py": OK})
    head, _, rest = run.stdout.rpartition(b"\nACCA-PYTEST-RESULT ")
    _, _, body = rest.partition(b"\n")
    assert json.loads(body)["exit_code"] == 0
    assert head.strip().endswith(b"passed in " + head.strip().split(b"passed in ")[-1])
