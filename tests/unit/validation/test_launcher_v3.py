"""Fix wave 2 of platform test result capture, launcher side (the image's launcher run for real
with this environment's pytest 9.2): result protocol v3 reports the config file pytest chose, the
rootdir and the workspace files registered as plugins (N1), deselected items per file and the
change's deselected node ids (N2), and the files whose collection failed (N3)."""

from pathlib import Path

from tests.support.result_frames import run_launcher
from tests.unit.validation.test_launcher_v2 import raw_frame

OK = "def test_ok():\n    assert True\n"


def test_the_frame_names_the_config_file_and_rootdir_pytest_used(tmp_path: Path) -> None:
    files = {"pytest.toml": '[pytest]\naddopts = ["-q"]\n', "tests/test_ok.py": OK}
    run = run_launcher(tmp_path, files)
    version, body = raw_frame(run)
    assert run.exit_code == 0 and version == "v4" and body["protocol"] == 4
    assert (body["config_file"], body["rootdir"]) == ("pytest.toml", ".")


def test_a_pytest_toml_that_ignores_a_file_is_visible_in_the_frame(tmp_path: Path) -> None:
    files = {
        "pytest.toml": '[pytest]\naddopts = ["--ignore=tests/test_broken.py"]\n',
        "tests/test_ok.py": OK,
        "tests/test_broken.py": "def test_b():\n    assert 1 == 2\n",
    }
    run = run_launcher(tmp_path, files)
    _, body = raw_frame(run)
    assert run.exit_code == 0 and body["config_file"] == "pytest.toml"
    assert [f[0] for f in body["files"]] == ["tests/test_ok.py"]


def test_plugin_files_list_conftests_and_pytest_plugins_modules(tmp_path: Path) -> None:
    files = {
        "conftest.py": "pytest_plugins = ['tests.helpers']\n",
        "tests/__init__.py": "",
        "tests/helpers.py": "import pytest\n\n@pytest.fixture\ndef one():\n    return 1\n",
        "tests/sub/conftest.py": "",
        "tests/sub/test_x.py": "def test_x(one):\n    assert one\n",
    }
    run = run_launcher(tmp_path, files)
    _, body = raw_frame(run)
    assert run.exit_code == 0, run.stdout[-600:]
    assert body["plugin_files_complete"] is True
    assert {"conftest.py", "tests/helpers.py", "tests/sub/conftest.py"} <= set(body["plugin_files"])


def test_deselected_items_are_counted_per_file_and_listed_for_focus_files(tmp_path: Path) -> None:
    files = {
        "pytest.ini": "[pytest]\naddopts = -m 'not slow'\nmarkers =\n    slow: slow\n",
        "tests/test_ok.py": OK + "\nimport pytest\n\n@pytest.mark.slow\ndef test_s():\n    pass\n",
        "tests/test_new.py": "import pytest\n\ndef test_n():\n    pass\n\n"
        "@pytest.mark.slow\ndef test_ns():\n    pass\n",
    }
    run = run_launcher(tmp_path, files, focus=("tests/test_new.py",))
    _, body = raw_frame(run)
    assert run.exit_code == 0 and body["deselected"] == 2
    assert sorted(f[:4] for f in body["files"]) == [
        ["tests/test_new.py", 1, 1, 1],
        ["tests/test_ok.py", 1, 1, 1],
    ]
    assert sorted(o for _, _, o in body["focus"]) == ["deselected", "passed"]


def test_a_collect_only_run_with_collection_errors_lists_them(tmp_path: Path) -> None:
    files = {
        "pytest.ini": "[pytest]\naddopts = --strict-markers\n",
        "tests/test_ok.py": OK,
        "tests/test_s.py": "import pytest\n\n@pytest.mark.slow\ndef test_s():\n    pass\n",
        "tests/sub/conftest.py": "import not_installed_anywhere\n",
        "tests/sub/test_y.py": OK,
    }
    run = run_launcher(tmp_path, files, collect_only=True)
    _, body = raw_frame(run)
    assert run.exit_code == 2 and body["interrupted"] is True and body["exit_code"] == 2
    assert body["collection_errors_complete"] is True
    assert sorted(body["collection_errors"]) == ["tests/sub", "tests/test_s.py"]
    assert [f[:2] for f in body["files"]] == [["tests/test_ok.py", 1]]
