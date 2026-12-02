"""run-story takes the ISSUE argument as the target: no terminal, no retyped key, and an issue key
that is not a Jira key never reaches Jira. --dry-run still sends nothing."""

from typing import Any

import pytest
from scripts import run_story

from tests.unit.test_run_story import wired  # noqa: F401 - fixture reuse


def test_the_confirmation_prompt_is_gone() -> None:
    assert not hasattr(run_story, "confirm")


def test_dry_run_prints_the_summary_and_sends_nothing(
    wired: dict[str, Any],  # noqa: F811
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("builtins.input", lambda *a: pytest.fail("prompted"))
    assert run_story.main(["--issue", "KAN-123", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "Draft PR:" in out and "Jira report:" in out and "dry run: nothing sent" in out
    assert wired == {"sent": 0, "started": 0}


def test_malformed_key_is_refused_before_anything_else(
    wired: dict[str, Any],  # noqa: F811
) -> None:
    assert run_story.main(["--issue", "KAN-1; rm -rf"]) == 2
    assert wired == {"sent": 0, "started": 0}
