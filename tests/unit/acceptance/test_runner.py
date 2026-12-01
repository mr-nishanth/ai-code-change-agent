"""Catalog argv stays inside the local machine, and a refused command does not start."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from ai_code_change_agent.acceptance.catalog import CATALOG, TERRAFORM_ROOTS
from ai_code_change_agent.acceptance.model import AcceptanceCommandError
from ai_code_change_agent.acceptance.runner import SubprocessRunner, guard_argv


def test_catalog_commands_are_allowed_and_do_not_apply() -> None:
    for spec in CATALOG:
        for command in spec.commands:
            guard_argv(command)
            assert "apply" not in command
            assert "push" not in command


def test_apply_push_and_vendor_hosts_are_refused(tmp_path: Path) -> None:
    refused = (
        ["terraform", "apply"],
        ["terraform", "-chdir=infra/terraform/local", "apply"],
        ["git", "push", "origin", "HEAD"],
        ["git", "commit", "-m", "no"],
        ["gh", "pr", "create"],
        ["aws", "sts", "get-caller-identity"],
        ["curl", "https://api.anthropic.com/v1/messages"],
        ["uv", "run", "pytest", "https://dynamodb.us-east-1.amazonaws.com"],
    )
    runner = SubprocessRunner()
    for argv in refused:
        with pytest.raises(AcceptanceCommandError):
            runner.run(argv, cwd=tmp_path, timeout=5)


def test_child_processes_keep_vendor_writes_off(tmp_path: Path) -> None:
    result = SubprocessRunner().run(
        [
            sys.executable,
            "-c",
            "import os; print(os.environ['CODE_CHANGE_DELIVERY_ENABLED']);"
            "print(os.environ['GITHUB_PR_CREATE_ENABLED']);"
            "print(os.environ['JIRA_REPORTING_ENABLED'])",
        ],
        cwd=tmp_path,
        timeout=30,
    )
    assert result.exit_code == 0
    assert result.stdout.splitlines() == ["false", "false", "false"]
    result = SubprocessRunner().run([sys.executable, "-c", "print('ok')"], cwd=tmp_path, timeout=30)
    assert result.exit_code == 0
    assert "ok" in result.stdout


def test_a_timeout_is_exit_124(tmp_path: Path) -> None:
    result = SubprocessRunner().run(
        [sys.executable, "-c", "import time; time.sleep(30)"], cwd=tmp_path, timeout=0.5
    )
    assert result.exit_code == 124


def test_selectors_point_at_files_that_exist() -> None:
    root = Path(__file__).resolve().parents[3]
    assert [spec.gate_id for spec in CATALOG] == [f"G{i:02d}" for i in range(1, 24)]
    assert all(spec.mandatory for spec in CATALOG)
    for spec in CATALOG:
        for selector in spec.selectors:
            path = root / selector
            if selector.endswith("/"):
                assert path.is_dir(), selector
            else:
                assert path.is_file(), selector


def test_terraform_gate_initialises_each_root_without_a_backend_before_validate() -> None:
    """A fresh checkout has no .terraform/: init (no backend, committed lock only) precedes
    validate, and fmt -check and validate stay as they were."""
    (g23,) = [spec for spec in CATALOG if spec.gate_id == "G23"]
    root_dir = Path(__file__).resolve().parents[3]
    expected: list[tuple[str, ...]] = []
    for root in TERRAFORM_ROOTS:
        assert (root_dir / root / ".terraform.lock.hcl").is_file(), root
        chdir = f"-chdir={root}"
        expected += [
            ("terraform", chdir, "fmt", "-check"),
            ("terraform", chdir, "init", "-backend=false", "-input=false", "-lockfile=readonly"),
            ("terraform", chdir, "validate"),
        ]
    assert list(g23.commands) == expected
    assert not any("apply" in command or "plan" in command for command in g23.commands)
