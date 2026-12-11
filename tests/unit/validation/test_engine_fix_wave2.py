"""Fix wave 2 of platform test result capture, engine level (scripted docker client answering
like the image's launcher): the baseline is collected when a change adds a pytest hook to any
module or edits a module that a baseline conftest names in pytest_plugins (N1), and a baseline
collection that ended with collection errors still lets a change that repairs them pass (N3)."""

from pathlib import Path
from typing import Any

from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.validation.schemas import CheckStatus, Decision
from tests.unit.validation.test_engine_evidence import APP, FILES, validate
from tests.unit.validation.test_engine_fix_wave import collect, ran, records_of, requests, scripted

B, P = CheckStatus.BLOCKED, CheckStatus.PASSED


def _hiding(request: dict[str, Any], args: list[str]) -> tuple[int, dict[str, Any]]:
    if request["collect_only"]:
        return 0, collect([["tests/test_broken.py", 1, 0], ["tests/test_old.py", 1, 0]])
    return 0, ran([["tests/test_old.py", 1, 1]])


async def test_a_hook_added_to_a_helper_module_is_compared_with_the_baseline(
    tmp_path: Path,
) -> None:
    files = {**FILES, "tests/helpers.py": b"X = 1\n"}
    hook = FileChange(
        "tests/helpers.py",
        ChangeOp.MODIFY,
        b"X = 1\n\ndef pytest_configure(config):\n    config.option.ignore = ['tests']\n",
    )
    runner = scripted(_hiding)
    report, _, _ = await validate(tmp_path, (APP, hook), runner, files=files)
    assert [r["collect_only"] for r in requests(runner)] == [True, False]
    rec = records_of(report)["test"]
    assert (rec.outcome, rec.reason_code) == (B, "test_selection_changed")


async def test_a_module_named_in_pytest_plugins_is_compared_with_the_baseline(
    tmp_path: Path,
) -> None:
    files = {
        **FILES,
        "conftest.py": b"pytest_plugins = ['tests.plugin']\n",
        "tests/plugin.py": b"import pytest\n",
    }
    edit = FileChange("tests/plugin.py", ChangeOp.MODIFY, b"import pytest\nIGNORE = True\n")
    runner = scripted(_hiding)
    report, _, _ = await validate(tmp_path, (APP, edit), runner, files=files)
    assert [r["collect_only"] for r in requests(runner)] == [True, False]
    assert records_of(report)["test"].reason_code == "test_selection_changed"


async def test_a_plain_source_change_still_needs_no_baseline(tmp_path: Path) -> None:
    runner = scripted(lambda request, args: (0, ran([["tests/test_old.py", 1, 1]])))
    report, _, _ = await validate(tmp_path, (APP,), runner)
    assert [r["collect_only"] for r in requests(runner)] == [False]
    assert report.decision is Decision.PASSED, report.reasons


async def test_a_change_that_repairs_a_baseline_collection_error_passes(tmp_path: Path) -> None:
    files = {
        **FILES,
        "pyproject.toml": b"[tool.pytest.ini_options]\naddopts = '--strict-markers'\n",
    }
    marker = FileChange(
        "pyproject.toml",
        ChangeOp.MODIFY,
        files["pyproject.toml"] + b"markers = ['slow: slow']\n",
    )

    def answer(request: dict[str, Any], args: list[str]) -> tuple[int, dict[str, Any]]:
        if request["collect_only"]:
            body = collect([["tests/test_old.py", 1, 0]])
            body.update(
                exit_code=2, exitstatus=2, interrupted=True, collection_errors=["tests/test_s.py"]
            )
            return 2, body
        return 0, ran([["tests/test_old.py", 1, 1], ["tests/test_s.py", 1, 1]])

    report, _, _ = await validate(tmp_path, (APP, marker), scripted(answer), files=files)
    assert report.decision is Decision.PASSED, report.reasons
