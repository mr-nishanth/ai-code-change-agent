"""Fix wave 1 of platform test result capture, launcher side (the image's launcher run for real
with this environment's interpreter and pytest): node ids are sent as fixed-size hashes so no
number or length of ids invalidates a run (F1), per-file counts for every collected file (F5),
a failed subtest fails its test (F11), a broken frame descriptor fails closed (F11) and the
console-script form keeps the workspace off sys.path (F11)."""

import json
import re
from pathlib import Path
from typing import Any

from tests.support.result_frames import LauncherRun, launcher_module, run_launcher

_HEADER = re.compile(rb"\nACCA-PYTEST-RESULT (v\d+) ([0-9a-f]{32}) (\d+) ([0-9a-f]{64})\n")
_HEX32 = re.compile(r"[0-9a-f]{32}")


def raw_frame(run: LauncherRun) -> tuple[str, dict[str, Any]]:
    """(protocol version, payload) of the run's frame, parsed without the worker's model."""
    match = _HEADER.search(run.stdout)
    assert match is not None, (run.stdout[-800:], run.stderr[-800:])
    body = run.stdout[match.end() : match.end() + int(match.group(3))]
    return match.group(1).decode(), json.loads(body)


def test_more_than_1000_focus_tests_are_listed_as_hashes(tmp_path: Path) -> None:
    files = {
        "test_big.py": "import pytest\n\n@pytest.mark.parametrize('n', range(1001))\n"
        "def test_n(n):\n    assert n >= 0\n"
    }
    run = run_launcher(tmp_path, files, focus=("test_big.py",))
    version, body = raw_frame(run)
    assert run.exit_code == 0 and version == "v4" and body["protocol"] == 4
    assert body["focus_complete"] is True and body["focus_files"] == ["test_big.py"]
    assert len(body["focus"]) == 1001
    assert all(_HEX32.fullmatch(h) and i == 0 and o == "passed" for h, i, o in body["focus"])
    assert len({h for h, _, _ in body["focus"]}) == 1001


def test_a_node_id_over_500_characters_is_hashed(tmp_path: Path) -> None:
    files = {
        "test_long.py": "import pytest\n\n@pytest.mark.parametrize('n', [1], ids=['x' * 600])\n"
        "def test_n(n):\n    assert n\n"
    }
    run = run_launcher(tmp_path, files, focus=("test_long.py",))
    _, body = raw_frame(run)
    assert body["focus_complete"] is True
    ((digest, index, outcome),) = body["focus"]
    assert _HEX32.fullmatch(digest) and (index, outcome) == (0, "passed")
    assert "x" * 600 not in json.dumps(body)


def test_over_the_id_cap_only_per_file_counts_are_sent() -> None:
    module: Any = launcher_module()
    module.MAX_FOCUS_IDS = 3
    plugin = module.ResultPlugin(frozenset({"t.py"}), "/w")
    for n in range(4):
        nodeid = f"t.py::test_{n}"
        plugin.collected_ids[nodeid] = 1
        plugin.item_files[nodeid] = "t.py"
        plugin.file_counts["t.py"] = plugin.file_counts.get("t.py", 0) + 1
        plugin.focus_ids[nodeid] = "t.py"
        plugin.finals.append((nodeid, "passed"))
    plugin.collected = 4
    body = plugin.payload(0)
    assert (body["focus"], body["focus_complete"]) == ([], False)
    assert ([f[:4] for f in body["files"]], body["files_complete"]) == ([["t.py", 4, 4, 0]], True)


def test_every_collected_file_has_collected_and_passed_counts(tmp_path: Path) -> None:
    files = {
        "tests/test_a.py": "import pytest\n\ndef test_a():\n    pass\n\n"
        "@pytest.mark.skip(reason='x')\ndef test_s():\n    pass\n",
        "tests/test_b.py": "def test_b():\n    pass\n",
    }
    run = run_launcher(tmp_path, files, "-k", "not test_b")
    _, body = raw_frame(run)
    assert [f[:4] for f in body["files"]] == [
        ["tests/test_a.py", 2, 1, 0],
        ["tests/test_b.py", 0, 0, 1],
    ]
    assert body["files_complete"] is True
    assert body["deselected"] == 1


def test_a_failing_unittest_subtest_fails_its_test(tmp_path: Path) -> None:
    files = {
        "test_sub.py": "import unittest\n\nclass T(unittest.TestCase):\n"
        "    def test_sub(self):\n        for i in range(2):\n"
        "            with self.subTest(i=i):\n                self.assertEqual(i, 0)\n"
    }
    run = run_launcher(tmp_path, files, focus=("test_sub.py",))
    _, body = raw_frame(run)
    assert run.exit_code == 1
    assert (body["outcomes"]["failed"], body["outcomes"]["passed"]) == (1, 0)
    assert [o for _, _, o in body["focus"]] == ["failed"]


def test_a_failing_pytest_subtest_fails_its_test(tmp_path: Path) -> None:
    files = {
        "test_sub.py": "def test_s(subtests):\n    with subtests.test(msg='one'):\n"
        "        assert False\n    with subtests.test(msg='two'):\n        assert True\n"
    }
    run = run_launcher(tmp_path, files)
    _, body = raw_frame(run)
    assert run.exit_code == 1
    assert (body["outcomes"]["failed"], body["outcomes"]["passed"]) == (1, 0)


def test_a_test_that_closes_the_frame_descriptor_leaves_no_frame_and_keeps_its_exit(
    tmp_path: Path,
) -> None:
    files = {"test_close.py": "import os\n\ndef test_close():\n    os.closerange(60, 400)\n"}
    run = run_launcher(tmp_path, files)
    assert run.exit_code == 0 and b"ACCA-PYTEST-RESULT" not in run.stdout
    assert b"Traceback" not in run.stderr


def test_the_console_script_form_keeps_the_working_directory_off_sys_path(
    tmp_path: Path,
) -> None:
    files = {
        "helper_mod.py": "X = 1\n",
        "tests/test_a.py": "import helper_mod\n\ndef test_a():\n    assert helper_mod.X\n",
    }
    assert run_launcher(tmp_path / "m", files, module=True).exit_code == 0
    assert run_launcher(tmp_path / "s", files, module=False).exit_code == 2


def test_a_path_mode_that_is_not_a_boolean_is_refused(tmp_path: Path) -> None:
    request = json.dumps({"nonce": "0" * 32, "module": "yes"}).encode() + b"\n"
    run = run_launcher(tmp_path, {"test_a.py": "def test_a():\n    pass\n"}, request=request)
    assert run.exit_code == 3 and b"path mode" in run.stderr


def test_paths_too_large_for_the_frame_drop_the_lists_not_the_frame() -> None:
    module: Any = launcher_module()
    module.MAX_FILE_PATH_BYTES = 10
    module.MAX_FOCUS_PATH_BYTES = 10
    plugin = module.ResultPlugin(frozenset({"tests/test_long_name.py"}), "/w")
    nodeid = "tests/test_long_name.py::test_a"
    plugin.collected_ids[nodeid] = 1
    plugin.item_files[nodeid] = "tests/test_long_name.py"
    plugin.file_counts["tests/test_long_name.py"] = 1
    plugin.focus_ids[nodeid] = "tests/test_long_name.py"
    plugin.finals.append((nodeid, "passed"))
    body = plugin.payload(0)
    assert (body["files"], body["files_complete"]) == ([], False)
    assert (body["focus_files"], body["focus"], body["focus_complete"]) == ([], [], False)
