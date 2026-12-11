"""Fix wave 2 of platform test result capture, worker side (validation/test_evidence.py, review 6):
every configuration source pytest 9.2 reads triggers the selection check, and the frame's own
config file, rootdir and plugin files force it when they say configuration may have changed (N1);
deselection is attributed per file and by hashed id, so the change's own deselected tests do not
count while hidden existing ones do (N2); a baseline collection with collection errors still
compares the files that did collect, and blocks only when a file that failed to collect at baseline
is hidden after the change (N3)."""

from typing import Any

import pytest

from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.application.workspaces.paths import PYTEST_CONFIG_NAMES
from ai_code_change_agent.validation.schemas import CheckStatus
from ai_code_change_agent.validation.test_evidence import (
    FRAME_TAIL_BYTES,
    TEST_CONFIG_FILES,
    BaselineTests,
    ChangeFocus,
    baseline_tests,
    changeset_requirement,
    extract_frame,
    pytest_plugin_modules,
    touches_test_config,
    verify_run,
)
from tests.support.result_frames import NONCE, focus, frame

B, P = CheckStatus.BLOCKED, CheckStatus.PASSED
NO_FOCUS = ChangeFocus(frozenset(), frozenset(), frozenset())
SELECTION = "test_selection_changed"


def _extract(out: bytes):  # type: ignore[no-untyped-def]
    return extract_frame(out, out[-FRAME_TAIL_BYTES:], truncated=False, nonce=NONCE)


def _collect(files: list[list[object]], *nodes: tuple[str, str, str | None], **kw: Any) -> bytes:
    exit_code = kw.pop("exit_code", 0)
    return frame(
        mode="collect",
        exit_code=exit_code,
        exitstatus=exit_code,
        outcomes={"passed": 0},
        collected=sum(int(f[1]) for f in files),  # type: ignore[call-overload]
        finished=0,
        ids_consistent=False,
        files=files,
        **focus(*nodes),
        **kw,
    )


def _baseline(files: list[list[object]], *nodes: tuple[str, str, str | None], **kw: object):  # type: ignore[no-untyped-def]
    exit_code = kw.get("exit_code", 0)
    return baseline_tests(_extract(_collect(files, *nodes, **kw)), exit_code=exit_code)  # type: ignore[arg-type]


def _work(files: list[list[object]], *nodes: tuple[str, str, str | None], **kw: Any) -> bytes:
    passed = sum(int(f[2]) for f in files)  # type: ignore[call-overload]
    return frame(outcomes={"passed": passed}, files=files, **focus(*nodes), **kw)


def _verify(out: bytes, baseline: BaselineTests | None, changes=(), focus_=NO_FOCUS, touched=True):  # type: ignore[no-untyped-def]
    return verify_run(
        _extract(out),
        exit_code=0,
        focus=focus_,
        baseline=baseline,
        config_touched=touched,
        changes=tuple(changes),
    )


# ----- N1: every configuration source --------------------------------------------------------


def test_the_config_names_are_exactly_the_ones_pytest_discovers() -> None:
    from _pytest.config.findpaths import CONFIG_LOADERS_BY_NAME

    assert tuple(PYTEST_CONFIG_NAMES) == tuple(CONFIG_LOADERS_BY_NAME)
    assert set(PYTEST_CONFIG_NAMES) | {"conftest.py", "setup.py"} == TEST_CONFIG_FILES


@pytest.mark.parametrize(
    "path",
    ["pytest.toml", ".pytest.toml", "sub/pytest.toml", "setup.py", "pkg/setup.py", ".pytest.ini"],
)
def test_pytest_toml_and_the_rootdir_anchor_are_configuration(path: str) -> None:
    assert touches_test_config([FileChange(path, ChangeOp.CREATE, b"[pytest]\n")])


@pytest.mark.parametrize(
    "line",
    [
        "def pytest_configure(config):",
        "async def pytest_collect_file(file_path, parent):",
        "    def pytest_ignore_collect(self, collection_path):",
        "pytest_plugins = ['tests.helpers']",
    ],
)
def test_a_hook_or_plugin_list_added_to_any_module_is_configuration(line: str) -> None:
    change = FileChange(
        "tests/helpers.py", ChangeOp.MODIFY, f"import os\n{line}\n    pass\n".encode()
    )
    assert touches_test_config([change], {"tests/helpers.py": b"import os\n"})
    # the same line already in the baseline is not added by the change
    old = {"tests/helpers.py": f"import os\n{line}\n    pass\n".encode()}
    assert not touches_test_config([change], old)


def test_a_module_named_in_pytest_plugins_is_configuration() -> None:
    names, dynamic = pytest_plugin_modules(b"pytest_plugins = ['tests.fixtures.db', 'pkg']\n")
    assert names == frozenset({"tests.fixtures.db", "pkg"}) and not dynamic
    edit = FileChange("tests/fixtures/db.py", ChangeOp.MODIFY, b"X = 1\n")
    assert touches_test_config([edit], {}, plugin_modules=names)
    pkg = FileChange("src/pkg/__init__.py", ChangeOp.MODIFY, b"X = 1\n")
    assert touches_test_config([pkg], {}, plugin_modules=names)
    other = FileChange("tests/fixtures/web.py", ChangeOp.MODIFY, b"X = 1\n")
    assert not touches_test_config([other], {}, plugin_modules=names)
    assert pytest_plugin_modules(b"pytest_plugins = [NAME]\n") == (frozenset(), True)
    assert pytest_plugin_modules(b"def (\n") == (frozenset(), True)


HIDDEN_BASE = [["tests/test_broken.py", 1, 0], ["tests/test_ok.py", 1, 0]]
HIDDEN_WORK = [["tests/test_ok.py", 1, 1]]


def test_an_unknown_config_file_name_forces_the_check_and_blocks_without_a_baseline() -> None:
    out = _work(HIDDEN_WORK, config_file="pytest.yaml")
    v = _verify(out, None, touched=False)
    assert (v.outcome, v.reason_code, v.detail) == (B, SELECTION, "selection_unverifiable")
    known = _work(HIDDEN_WORK, config_file="sub/pytest.toml")
    assert _verify(known, None, touched=False).outcome is P
    assert _verify(_work(HIDDEN_WORK, config_file=None), None, touched=False).outcome is P


def test_a_config_file_or_rootdir_that_differs_from_the_baselines_forces_the_check() -> None:
    base = _baseline(HIDDEN_BASE, config_file="pytest.ini", rootdir=".")
    moved = _work(HIDDEN_WORK, config_file="tests/pytest.ini", rootdir="tests")
    v = _verify(moved, base, touched=False)
    assert (v.outcome, v.reason_code, v.detail) == (B, SELECTION, "test_files_dropped")
    rooted = _work(HIDDEN_WORK, config_file="pytest.ini", rootdir="sub")
    assert _verify(rooted, base, touched=False).reason_code == SELECTION
    same = _work(HIDDEN_WORK, config_file="pytest.ini", rootdir=".")
    assert _verify(same, base, touched=False).outcome is P


def test_a_changed_plugin_file_or_an_incomplete_plugin_list_forces_the_check() -> None:
    base = _baseline(HIDDEN_BASE)
    edit = FileChange("tests/plugin.py", ChangeOp.MODIFY, b"X = 1\n")
    listed = _work(HIDDEN_WORK, plugin_files=["conftest.py", "tests/plugin.py"])
    v = _verify(listed, base, changes=[edit], touched=False)
    assert (v.reason_code, v.detail) == (SELECTION, "test_files_dropped")
    unlisted = _work(HIDDEN_WORK, plugin_files=["conftest.py"])
    assert _verify(unlisted, base, changes=[edit], touched=False).outcome is P
    incomplete = _work(HIDDEN_WORK, plugin_files=[], plugin_files_complete=False)
    assert _verify(incomplete, base, changes=[edit], touched=False).reason_code == SELECTION


# ----- N2: deselection per file and by hashed id ----------------------------------------------


NEW_FILE = "tests/test_new.py"
CREATED = ChangeFocus(frozenset({NEW_FILE}), frozenset(), frozenset())


def test_the_changes_own_deselected_tests_do_not_count() -> None:
    base = _baseline([["tests/test_ok.py", 1, 0, 0]])
    out = _work(
        [["tests/test_ok.py", 1, 1, 0], [NEW_FILE, 1, 1, 1]],
        (f"{NEW_FILE}::test_new", NEW_FILE, "passed"),
        (f"{NEW_FILE}::test_new_slow", NEW_FILE, "deselected"),
        deselected=1,
    )
    new = FileChange(NEW_FILE, ChangeOp.CREATE, b"def test_new():\n    pass\n")
    v = _verify(out, base, changes=[new], focus_=CREATED)
    assert (v.outcome, v.reason_code) == (P, None)
    assert v.changeset_tests is not None and v.changeset_tests.introduced_passed == 1


def test_more_deselected_in_an_unchanged_file_is_blocked() -> None:
    base = _baseline([["tests/test_a.py", 2, 0, 1]], deselected=1)
    out = _work([["tests/test_a.py", 2, 2, 2], ["tests/test_more.py", 1, 1, 0]], deselected=2)
    v = _verify(out, base)
    assert (v.outcome, v.reason_code, v.detail) == (B, SELECTION, "deselection_increased")


def test_an_existing_test_deselected_in_a_modified_file_is_blocked() -> None:
    f = "tests/test_m.py"
    mod = ChangeFocus(frozenset(), frozenset({f}), frozenset())
    base = _baseline([[f, 2, 0, 0]], (f"{f}::test_a", f, None), (f"{f}::test_b", f, None))
    change = FileChange(f, ChangeOp.MODIFY, b"def test_a():\n    pass\n\ndef test_b():\n    pass\n")
    hidden = _work([[f, 1, 1, 1]], (f"{f}::test_a", f, "passed"), (f"{f}::test_b", f, "deselected"))
    v = _verify(hidden, base, changes=[change], focus_=mod)
    assert (v.outcome, v.reason_code, v.detail) == (B, SELECTION, "deselection_increased")
    added = _work(
        [[f, 2, 2, 1]],
        (f"{f}::test_a", f, "passed"),
        (f"{f}::test_b", f, "passed"),
        (f"{f}::test_c", f, "deselected"),
    )
    assert _verify(added, base, changes=[change], focus_=mod).outcome is P


def test_a_modified_test_file_that_still_defines_tests_but_collects_none_is_blocked() -> None:
    f = "tests/test_broken.py"
    base = _baseline([[f, 1, 0], ["tests/test_ok.py", 1, 0]])
    touched = FileChange(f, ChangeOp.MODIFY, b"def test_broken():\n    assert 1 == 2\n# x\n")
    out = _work([["tests/test_ok.py", 1, 1]])
    mod = ChangeFocus(frozenset(), frozenset({f}), frozenset())
    v = _verify(out, base, changes=[touched], focus_=mod)
    assert (v.outcome, v.reason_code, v.detail) == (B, SELECTION, "test_files_dropped")
    emptied = FileChange(f, ChangeOp.MODIFY, b"HELPER = 1\n")
    assert _verify(out, base, changes=[emptied], focus_=mod).outcome is P


def test_a_new_test_file_whose_every_test_is_deselected_still_blocks() -> None:
    other = "tests/test_other.py"
    both = ChangeFocus(frozenset({NEW_FILE, other}), frozenset(), frozenset())
    out = _work(
        [[NEW_FILE, 0, 0, 1], [other, 1, 1, 0]],
        (f"{NEW_FILE}::test_slow", NEW_FILE, "deselected"),
        (f"{other}::test_x", other, "passed"),
        deselected=1,
    )
    v = verify_run(_extract(out), exit_code=0, focus=both, baseline=None)
    assert v.outcome is P and v.required
    assert changeset_requirement([v]) is False
    alone = _work(
        [["tests/test_ok.py", 1, 1, 0], [NEW_FILE, 0, 0, 1]],
        (f"{NEW_FILE}::test_slow", NEW_FILE, "deselected"),
        deselected=1,
    )
    v2 = verify_run(_extract(alone), exit_code=0, focus=CREATED, baseline=None)
    assert v2.outcome is P and v2.required
    assert changeset_requirement([v2]) is False


# ----- N3: a baseline collection with collection errors ---------------------------------------


def _partial(files: list[list[object]], errors: list[str], **kw: object) -> BaselineTests:
    base = _baseline(files, exit_code=2, interrupted=True, collection_errors=errors, **kw)
    assert isinstance(base, BaselineTests)
    return base


def test_a_baseline_with_collection_errors_keeps_the_files_that_collected() -> None:
    base = _partial([["tests/test_ok.py", 1, 0]], ["tests/test_s.py"])
    assert base.available and base.files == {"tests/test_ok.py": 1}
    assert base.errored == frozenset({"tests/test_s.py"})


@pytest.mark.parametrize(
    "kw",
    [
        {"collection_errors": []},
        {"collection_errors": ["tests/test_s.py"], "collection_errors_complete": False},
        {"collection_errors": ["<outside>"]},
        {"collection_errors": ["tests/test_s.py"], "stopped_early": True},
    ],
)
def test_an_interrupted_baseline_without_attributable_collection_errors_is_unavailable(
    kw: dict[str, object],
) -> None:
    base = _baseline([["tests/test_ok.py", 1, 0]], exit_code=2, interrupted=True, **kw)
    assert not base.available


def test_a_change_that_repairs_a_collection_error_passes() -> None:
    base = _partial([["tests/test_ok.py", 1, 0]], ["tests/test_s.py"])
    out = _work([["tests/test_ok.py", 1, 1], ["tests/test_s.py", 1, 1]])
    assert _verify(out, base).outcome is P
    folder = _partial([["tests/test_ok.py", 1, 0]], ["tests/sub"])
    out2 = _work([["tests/test_ok.py", 1, 1], ["tests/sub/test_x.py", 2, 2]])
    assert _verify(out2, folder).outcome is P


@pytest.mark.parametrize(
    ("errors", "work"),
    [
        (["tests/test_s.py"], [["tests/test_ok.py", 1, 1]]),
        (["tests/test_s.py"], [["tests/test_ok.py", 1, 1], ["tests/test_s.py", 1, 1, 1]]),
        (["tests/sub"], [["tests/test_ok.py", 1, 1]]),
    ],
    ids=["file-hidden", "file-partly-deselected", "folder-hidden"],
)
def test_hiding_a_file_that_failed_to_collect_at_baseline_is_blocked(
    errors: list[str], work: list[list[object]]
) -> None:
    base = _partial([["tests/test_ok.py", 1, 0]], errors)
    v = _verify(_work(work), base)
    assert (v.outcome, v.reason_code, v.detail) == (B, SELECTION, "collection_error_dropped")


def test_a_file_that_failed_to_collect_and_that_the_change_deletes_is_not_compared() -> None:
    base = _partial([["tests/test_ok.py", 1, 0]], ["tests/test_s.py"])
    gone = FileChange("tests/test_s.py", ChangeOp.DELETE, None)
    assert _verify(_work([["tests/test_ok.py", 1, 1]]), base, changes=[gone]).outcome is P
    # an unchanged file that collected at baseline is still compared as before
    v = _verify(_work([["tests/test_s.py", 1, 1]]), base)
    assert (v.reason_code, v.detail) == (SELECTION, "test_files_dropped")
