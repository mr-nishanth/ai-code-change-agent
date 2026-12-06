"""Fix wave 3 of platform test result capture, launcher side (the image's launcher run for real
with this environment's pytest 9.2): result protocol v4 lists, for every collected file, a digest
and the 16-hex hashes of its selected items' ids, keyed by the workspace-relative path and the
node id after the file (so the rootdir does not change them), within the 2 MiB frame; when they do
not fit, ids are dropped (ids_complete false) and the digests stay."""

import hashlib
from pathlib import Path
from typing import Any

from ai_code_change_agent.application.workspaces.models import MAX_FRAME_BYTES
from tests.support.result_frames import id_hashes, launcher_module, run_launcher
from tests.unit.validation.test_launcher_v2 import raw_frame

TWO = "def test_ok():\n    assert True\n\n\ndef test_two():\n    assert True\n"


def _ids(body: dict[str, Any]) -> dict[str, list[str]]:
    assert body["ids_complete"] is True
    return {
        f[0]: [s[i : i + 16] for i in range(0, len(s), 16)]
        for f, s in zip(body["files"], body["ids"], strict=True)
    }


def test_every_file_lists_a_digest_and_its_selected_id_hashes(tmp_path: Path) -> None:
    files = {"tests/test_a.py": TWO, "tests/test_b.py": "def test_b():\n    pass\n"}
    run = run_launcher(tmp_path, files, "-k", "not test_two")
    version, body = raw_frame(run)
    assert run.exit_code == 0 and version == "v4" and body["protocol"] == 4
    ids = _ids(body)
    assert ids["tests/test_a.py"] == id_hashes("tests/test_a.py", "test_ok")  # deselected: not
    assert ids["tests/test_b.py"] == id_hashes("tests/test_b.py", "test_b")
    for f in body["files"]:
        hashes = ids[f[0]]
        assert f[4] == hashlib.sha256("".join(sorted(hashes)).encode()).hexdigest()[:32]


def test_ids_do_not_depend_on_the_rootdir(tmp_path: Path) -> None:
    rooted = run_launcher(
        tmp_path / "a", {"pytest.ini": "[pytest]\n", "tests/test_a.py": TWO}, "tests"
    )
    _, a = raw_frame(rooted)
    files = {"tox.ini": "[tox]\n", "tests/pytest.ini": "[pytest]\n", "tests/test_a.py": TWO}
    sub = run_launcher(tmp_path / "b", files, "tests")
    _, b = raw_frame(sub)
    assert (a["rootdir"], b["rootdir"]) == (".", "tests")
    expected = {"tests/test_a.py": id_hashes("tests/test_a.py", "test_ok", "test_two")}
    assert _ids(a) == _ids(b) == expected
    assert a["files"] == b["files"]


def test_more_than_1000_ids_in_an_unchanged_file_are_listed(tmp_path: Path) -> None:
    files = {
        "test_big.py": "import pytest\n\n@pytest.mark.parametrize('n', range(1500))\n"
        "def test_n(n):\n    assert n >= 0\n"
    }
    run = run_launcher(tmp_path, files)
    _, body = raw_frame(run)
    assert run.exit_code == 0 and len(_ids(body)["test_big.py"]) == 1500


def test_ids_that_do_not_fit_the_frame_are_dropped_and_the_digests_stay() -> None:
    module: Any = launcher_module()
    assert module.MAX_FRAME_BYTES == MAX_FRAME_BYTES
    plugin = module.ResultPlugin(frozenset(), "/w")
    for n in range(200_000):  # 3.2 MB of hashes: more than a frame can carry
        nodeid = f"t.py::test_{n}"
        plugin.collected_ids[nodeid] = 1
        plugin.item_files[nodeid] = "t.py"
        plugin.file_counts["t.py"] = plugin.file_counts.get("t.py", 0) + 1
        plugin.file_ids.setdefault("t.py", set()).add(module.id_hash(module.id_key("t.py", nodeid)))
        plugin.finals.append((nodeid, "passed"))
    plugin.collected = 200_000
    body = plugin.payload(0)
    assert (body["ids"], body["ids_complete"]) == ([], False)
    assert body["files_complete"] is True and len(body["files"][0][4]) == 32
    assert len(module.encode_frame("0" * 32, body)) <= MAX_FRAME_BYTES


def test_ids_that_fit_are_always_kept_within_the_frame_cap() -> None:
    module: Any = launcher_module()
    plugin = module.ResultPlugin(frozenset(), "/w")
    for n in range(60_000):
        nodeid = f"t.py::test_{n}"
        plugin.item_files[nodeid] = "t.py"
        plugin.file_counts["t.py"] = plugin.file_counts.get("t.py", 0) + 1
        plugin.file_ids.setdefault("t.py", set()).add(module.id_hash(module.id_key("t.py", nodeid)))
    body = plugin.payload(0)
    assert body["ids_complete"] is True and len(body["ids"][0]) == 60_000 * 16
    assert len(module.encode_frame("0" * 32, body)) <= MAX_FRAME_BYTES
