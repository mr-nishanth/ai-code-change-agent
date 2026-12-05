"""The Makefile's local POC contract: required targets exist and are phony, safe cleanup, guards."""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

MAKEFILE = Path(__file__).resolve().parents[2] / "Makefile"
TEXT = MAKEFILE.read_text()
REQUIRED = {
    "help", "status", "check", "test", "acceptance",
    "local-prepare", "local-up", "local-down", "local-status",
    "infra-up", "infra-down", "infra-logs", "infra-status", "infra-bootstrap",
    "lambda-build", "lambda-deploy-local", "lambda-status",
    "webhook-synthetic", "jira-sim", "run-story", "story-status",
    "worker", "worker-start", "worker-stop", "worker-status", "queue-status", "github-verify",
    "clean", "clean-floci-data",
}  # fmt: skip


def _targets() -> set[str]:
    return set(re.findall(r"^([a-z][a-z0-9-]*):", TEXT, flags=re.MULTILINE))


def _phony() -> set[str]:
    return {
        name for line in re.findall(r"^\.PHONY:(.*)$", TEXT, re.MULTILINE) for name in line.split()
    }


def _recipe(target: str) -> str:
    match = re.search(rf"^{re.escape(target)}:.*\n((?:\t.*\n)*)", TEXT, flags=re.MULTILINE)
    assert match, target
    return match.group(1)


def test_every_required_target_exists_is_phony_and_documented() -> None:
    assert _targets() >= REQUIRED
    assert _targets() <= _phony()
    assert not {t for t in _targets() if t.startswith("poc-")}
    for target in REQUIRED:
        assert re.search(rf"^{re.escape(target)}:.*## \S", TEXT, re.MULTILINE), target


def test_clean_never_deletes_protected_paths() -> None:
    recipe = _recipe("clean")
    for protected in (".env", ".work", "var", "acca-backups", "down -v", "volume"):
        assert protected not in recipe


def test_destructive_cleanup_asks_first() -> None:
    recipe = _recipe("clean-floci-data")
    assert "read -r" in recipe and '"delete"' in recipe


def test_no_target_runs_a_bare_ngrok_on_the_floci_port() -> None:
    for line in TEXT.splitlines():
        launches = "ngrok http 4566" in line and not re.search(r"pgrep|pkill", line)
        if launches and not line.lstrip().startswith("#"):
            assert "--host-header=" in line


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
def test_jira_sim_requires_an_issue() -> None:
    result = subprocess.run(  # noqa: S603
        ["make", "-s", "-C", str(MAKEFILE.parent), "jira-sim", "ISSUE="],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "usage: make jira-sim ISSUE=" in result.stdout


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.parametrize("issue", ["kan-1", "KAN-1;touch x", "KAN-1 --target x"])
def test_jira_sim_rejects_a_malformed_issue(issue: str) -> None:
    result = subprocess.run(  # noqa: S603
        ["make", "-s", "-C", str(MAKEFILE.parent), "jira-sim", f"ISSUE={issue}"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "usage: make jira-sim ISSUE=" in result.stdout


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
def test_jira_sim_dry_run_passes_the_flag() -> None:
    result = subprocess.run(  # noqa: S603
        ["make", "-n", "-C", str(MAKEFILE.parent), "jira-sim", "ISSUE=KAN-35", "DRY_RUN=1"],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
    )
    assert (
        "scripts.jira_webhook_simulator.cli --issue KAN-35 --target local-api --dry-run"
        in result.stdout
    )


def test_acceptance_cleans_up_on_any_exit() -> None:
    recipe = _recipe("acceptance")
    assert "trap cleanup EXIT" in recipe and "|| exit 1" in recipe
    assert 'cd "$$repo"' in recipe  # git commands run from the repo, not the removed worktree


def test_local_up_fails_closed_on_the_queue_check() -> None:
    recipe = _recipe("local-up")
    assert "local_status.py idle" in recipe and "awk" not in recipe


def test_local_stack_never_starts_ngrok() -> None:
    for target in ("local-prepare", "local-up", "up", "run-story"):
        line = re.search(rf"^{re.escape(target)}:(.*)$", TEXT, re.MULTILINE)
        assert line and "tunnel-start" not in line.group(1), target
        assert "ngrok" not in _recipe(target), target


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.parametrize("issue", ["", "kan-1", "KAN-0", "KAN-1;rm"])
def test_run_story_rejects_a_missing_or_malformed_issue(issue: str) -> None:
    # the image-check prerequisite runs first: name the current execution image so a local
    # WORKSPACE_IMAGE that predates the result protocol does not decide this test
    env = {**os.environ, "WORKSPACE_IMAGE": "ai-code-change-agent/execution-python:0.3.0"}
    result = subprocess.run(  # noqa: S603
        ["make", "-s", "-C", str(MAKEFILE.parent), "run-story", f"ISSUE={issue}"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert result.returncode != 0
    assert "usage: make run-story ISSUE=" in result.stdout


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
def test_run_story_dry_run_passes_the_flag() -> None:
    result = subprocess.run(  # noqa: S603
        ["make", "-n", "-C", str(MAKEFILE.parent), "run-story", "ISSUE=KAN-123", "DRY_RUN=1"],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
    )
    assert "scripts/run_story.py --issue KAN-123 --dry-run" in result.stdout
