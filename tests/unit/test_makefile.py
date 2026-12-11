"""The Makefile's local POC contract: required targets exist and are phony, safe cleanup, guards."""

import argparse
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest

from ai_code_change_agent.application.jira.reports import ReportState
from ai_code_change_agent.cli.main import build_parser
from ai_code_change_agent.cli.mappings import add_mappings_parser

MAKEFILE = Path(__file__).resolve().parents[2] / "Makefile"
TEXT = MAKEFILE.read_text()
REQUIRED = {
    "help", "status", "check", "test", "acceptance",
    "local-prepare", "local-up", "local-down", "local-status",
    "infra-up", "infra-down", "infra-logs", "infra-status", "infra-bootstrap",
    "lambda-build", "lambda-deploy-local", "lambda-status",
    "webhook-synthetic", "jira-sim", "run-issue", "issue-status",
    "worker", "worker-start", "worker-stop", "worker-status", "queue-status", "github-verify",
    "clean", "clean-floci-data",
    "repo-list", "repo-add", "repo-update", "repo-disable", "repo-enable",
    "env-sync", "approval-key", "costs", "reports", "report-show", "report-requeue", "jobs-dlq",
    "change-show", "change-retry", "change-approve", "change-reject", "change-revoke",
    "sandbox-check",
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
    for target in ("local-prepare", "local-up", "up", "run-issue"):
        line = re.search(rf"^{re.escape(target)}:(.*)$", TEXT, re.MULTILINE)
        assert line and "tunnel-start" not in line.group(1), target
        assert "ngrok" not in _recipe(target), target


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.parametrize("issue", ["", "kan-1", "KAN-0", "KAN-1;rm"])
def test_run_issue_rejects_a_missing_or_malformed_issue(issue: str) -> None:
    # the image-check prerequisite runs first: name the current execution image so a local
    # WORKSPACE_IMAGE that predates the result protocol does not decide this test
    env = {**os.environ, "WORKSPACE_IMAGE": "ai-code-change-agent/execution-python:0.3.0"}
    result = subprocess.run(  # noqa: S603
        ["make", "-s", "-C", str(MAKEFILE.parent), "run-issue", f"ISSUE={issue}"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert result.returncode != 0
    assert "usage: make run-issue ISSUE=" in result.stdout


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
def test_run_issue_dry_run_passes_the_flag() -> None:
    result = subprocess.run(  # noqa: S603
        ["make", "-n", "-C", str(MAKEFILE.parent), "run-issue", "ISSUE=KAN-123", "DRY_RUN=1"],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
    )
    assert "scripts/run_issue.py --issue KAN-123 --dry-run" in result.stdout


# ---- repository mappings: thin wrappers over `ai-code-change mappings` ---------------------------

# quotes, $, ;, a backtick and make's own functions: all of it is text, none of it runs
HOSTILE = (
    """it's "quoted"; touch pwned1 $(touch pwned2) `touch pwned3` $(shell touch pwned4) $HOME"""
)


MAKE_ARGUMENTS = (
    "KEY", "REPO", "ROLE", "DESC", "ISSUE", "ID", "GATE", "SHA256", "REASON", "APPROVAL", "STATE",
    "APPLY",
)  # fmt: skip


def _repo_make(
    tmp_path: Path, target: str, *assignments: str
) -> tuple[subprocess.CompletedProcess[str], list[str] | None]:
    """Run the target with a stand-in for uv that records its arguments."""
    record = tmp_path / "argv"
    fake = tmp_path / "uv"
    fake.write_text(f'#!/bin/sh\nprintf "%s\\0" "$@" > "{record}"\n')
    fake.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k not in MAKE_ARGUMENTS}
    env.pop("MAKEFLAGS", None)
    result = subprocess.run(  # noqa: S603
        ["make", "-s", "-f", str(MAKEFILE), target, f"UV={fake}", *assignments],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        cwd=tmp_path,  # anything a value managed to run would leave its file here
        env=env,
    )
    argv = record.read_text().split("\0")[:-1] if record.exists() else None
    return result, argv


def _parsed(argv: list[str]) -> argparse.Namespace:
    assert argv[:3] == ["run", "ai-code-change", "mappings"]
    parser = argparse.ArgumentParser()
    add_mappings_parser(parser.add_subparsers(dest="area"))
    return parser.parse_args(argv[2:])


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
def test_repo_add_passes_hostile_values_through_verbatim(tmp_path: Path) -> None:
    result, argv = _repo_make(
        tmp_path,
        "repo-add",
        "KEY=shop",
        "REPO=owner/shop-service",
        f"ROLE=-Shop {HOSTILE}",
        f"DESC={HOSTILE}",
    )
    assert result.returncode == 0, result.stderr
    assert argv is not None
    args = _parsed(argv)
    assert (args.command, args.keyword, args.repository) == ("add", "shop", "owner/shop-service")
    assert (args.role, args.description) == (f"-Shop {HOSTILE}", HOSTILE)
    assert not list(tmp_path.glob("pwned*"))


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.parametrize("name", ["KEY", "REPO"])
def test_repo_add_never_runs_a_hostile_keyword_or_repository(tmp_path: Path, name: str) -> None:
    values = {"KEY": "shop", "REPO": "o/r", "ROLE": "r", "DESC": "d", name: HOSTILE}
    result, argv = _repo_make(tmp_path, "repo-add", *(f"{k}={v}" for k, v in values.items()))
    assert result.returncode == 0, result.stderr
    assert argv is not None and HOSTILE in " ".join(argv)
    assert not list(tmp_path.glob("pwned*"))


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
def test_repo_update_sends_only_the_given_fields(tmp_path: Path) -> None:
    result, argv = _repo_make(tmp_path, "repo-update", "KEY=shop", "DESC=Orders, refunds")
    assert result.returncode == 0, result.stderr
    assert argv is not None
    args = _parsed(argv)
    assert (args.command, args.keyword) == ("update", "shop")
    assert (args.repository, args.role, args.description) == (None, None, "Orders, refunds")


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.parametrize("command", ["disable", "enable"])
def test_repo_disable_and_enable_pass_the_keyword(tmp_path: Path, command: str) -> None:
    result, argv = _repo_make(tmp_path, f"repo-{command}", "KEY=shop")
    assert result.returncode == 0, result.stderr
    assert argv is not None
    assert (_parsed(argv).command, _parsed(argv).keyword) == (command, "shop")


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
def test_repo_list_runs_the_list_command(tmp_path: Path) -> None:
    result, argv = _repo_make(tmp_path, "repo-list")
    assert result.returncode == 0, result.stderr
    assert argv == ["run", "ai-code-change", "mappings", "list"]


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.parametrize(
    ("target", "assignments"),
    [
        ("repo-add", []),
        ("repo-add", ["KEY=shop", "REPO=o/r", "ROLE=r"]),
        ("repo-add", ["KEY=shop", "REPO=o/r", "DESC=d"]),
        ("repo-add", ["KEY=shop", "ROLE=r", "DESC=d"]),
        ("repo-add", ["REPO=o/r", "ROLE=r", "DESC=d"]),
        ("repo-update", ["KEY=shop"]),
        ("repo-update", ["DESC=d"]),
        ("repo-disable", []),
        ("repo-enable", ["KEY="]),
    ],
)
def test_repo_targets_print_usage_when_a_value_is_missing(
    tmp_path: Path, target: str, assignments: list[str]
) -> None:
    result, argv = _repo_make(tmp_path, target, *assignments)
    assert result.returncode == 2
    assert f"usage: make {target} KEY=" in result.stdout
    assert argv is None


# ---- operator commands: thin wrappers over the CLI and two scripts ------------------------------

ATTEMPT = "11111111-1111-4111-8111-111111111111"
APPROVAL = "22222222-2222-4222-8222-222222222222"
DIGEST = "a" * 64


def _cli(argv: list[str]) -> argparse.Namespace:
    """The real CLI parser accepts what the target sends."""
    assert argv[:2] == ["run", "ai-code-change"]
    return build_parser().parse_args(argv[2:])


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.parametrize(
    ("target", "assignments", "expected"),
    [
        ("costs", ["ISSUE=KAN-123"], {"area": "costs", "issue": ["KAN-123"]}),
        ("reports", [], {"area": "reports", "command": "list", "state": None}),
        ("report-show", ["ID=attempt-1"], {"command": "show", "report_id": "attempt-1"}),
        ("report-requeue", ["ID=attempt-1"], {"command": "requeue", "report_id": "attempt-1"}),
        ("jobs-dlq", [], {"area": "jobs", "command": "dlq"}),
        ("change-show", [f"ID={ATTEMPT}"], {"command": "show", "attempt": uuid.UUID(ATTEMPT)}),
        (
            "change-retry",
            [f"ID={ATTEMPT}"],
            {"command": "retry-child", "child": uuid.UUID(ATTEMPT)},
        ),
        (
            "change-approve",
            [f"ID={ATTEMPT}", "GATE=PLAN", f"SHA256={DIGEST}"],
            {"command": "approve", "attempt": uuid.UUID(ATTEMPT), "gate": "PLAN", "sha256": DIGEST},
        ),
        (
            "change-reject",
            [f"ID={ATTEMPT}", "GATE=FINAL", f"SHA256={DIGEST}"],
            {"command": "reject", "gate": "FINAL", "sha256": DIGEST, "reason": None},
        ),
        (
            "change-reject",
            [f"ID={ATTEMPT}", "GATE=FINAL", f"SHA256={DIGEST}", "REASON=wrong file"],
            {"command": "reject", "reason": "wrong file"},
        ),
        (
            "change-revoke",
            [f"ID={ATTEMPT}", f"APPROVAL={APPROVAL}"],
            {"command": "revoke", "attempt": uuid.UUID(ATTEMPT), "approval": uuid.UUID(APPROVAL)},
        ),
    ],
)
def test_operator_targets_call_the_cli(
    tmp_path: Path, target: str, assignments: list[str], expected: dict[str, object]
) -> None:
    result, argv = _repo_make(tmp_path, target, *assignments)
    assert result.returncode == 0, result.stderr
    assert argv is not None
    parsed = vars(_cli(argv))
    assert {name: parsed[name] for name in expected} == expected


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
def test_reports_filters_by_state(tmp_path: Path) -> None:
    state = next(iter(ReportState)).value
    result, argv = _repo_make(tmp_path, "reports", f"STATE={state}")
    assert result.returncode == 0, result.stderr
    assert argv is not None and _cli(argv).state == state


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.parametrize(
    ("target", "name", "others"),
    [
        ("costs", "ISSUE", []),
        ("reports", "STATE", []),
        ("report-show", "ID", []),
        ("change-reject", "REASON", [f"ID={ATTEMPT}", "GATE=PLAN", f"SHA256={DIGEST}"]),
        ("change-revoke", "APPROVAL", [f"ID={ATTEMPT}"]),
    ],
)
def test_operator_targets_never_run_a_hostile_value(
    tmp_path: Path, target: str, name: str, others: list[str]
) -> None:
    result, argv = _repo_make(tmp_path, target, *others, f"{name}={HOSTILE}")
    assert result.returncode == 0, result.stderr
    assert argv is not None and any(HOSTILE in word for word in argv)
    assert not list(tmp_path.glob("pwned*"))


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.parametrize(
    ("target", "assignments"),
    [
        ("costs", []),
        ("report-show", []),
        ("report-requeue", []),
        ("change-show", []),
        ("change-retry", []),
        ("change-approve", [f"ID={ATTEMPT}", "GATE=PLAN"]),
        ("change-approve", [f"ID={ATTEMPT}", f"SHA256={DIGEST}"]),
        ("change-approve", ["GATE=PLAN", f"SHA256={DIGEST}"]),
        ("change-reject", [f"ID={ATTEMPT}"]),
        ("change-revoke", [f"ID={ATTEMPT}"]),
        ("change-revoke", [f"APPROVAL={APPROVAL}"]),
        ("env-sync", ["APPLY=yes"]),
    ],
)
def test_operator_targets_print_usage_when_a_value_is_missing_or_wrong(
    tmp_path: Path, target: str, assignments: list[str]
) -> None:
    result, argv = _repo_make(tmp_path, target, *assignments)
    assert result.returncode == 2
    assert f"usage: make {target}" in result.stdout
    assert argv is None


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.parametrize(("assignments", "flags"), [([], []), (["APPLY=1"], ["--apply"])])
def test_env_sync_previews_unless_apply_is_one(
    tmp_path: Path, assignments: list[str], flags: list[str]
) -> None:
    result, argv = _repo_make(tmp_path, "env-sync", *assignments)
    assert result.returncode == 0, result.stderr
    assert argv == ["run", "python", "scripts/sync_env_comments.py", ".env", *flags]


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
def test_sandbox_check_requires_genuine_linux(tmp_path: Path) -> None:
    result, argv = _repo_make(tmp_path, "sandbox-check")
    assert result.returncode == 0, result.stderr
    assert argv == ["run", "python", "scripts/linux_sandbox_acceptance.py", "--require-linux"]


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
def test_approval_key_prints_a_new_key_and_writes_nothing(tmp_path: Path) -> None:
    first, second = (_repo_make(tmp_path, "approval-key")[0] for _ in range(2))
    assert first.returncode == 0, first.stderr
    assert re.fullmatch(r"[0-9a-f]{64}\n", first.stdout) and first.stdout != second.stdout
    assert [p.name for p in tmp_path.iterdir()] == ["uv"]  # only the test's own stand-in


def test_the_command_reference_lists_every_documented_target() -> None:
    reference = (MAKEFILE.parent / "docs" / "LOCAL-POC.md").read_text()
    reference = reference.split("## Command reference", 1)[1].split("\n## ", 1)[0]
    documented = set(re.findall(r"^([a-z][a-z0-9-]*):.*## ", TEXT, flags=re.MULTILINE))
    assert not {t for t in documented if f"make {t}" not in reference}
