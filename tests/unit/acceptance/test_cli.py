"""The CLI prints the two decisions and does not treat a blocked run as success."""

from __future__ import annotations

from pathlib import Path

import pytest

from ai_code_change_agent.acceptance.report import AcceptanceReport
from ai_code_change_agent.cli.main import main


def _report(decision: str) -> AcceptanceReport:
    owner = {"paid_anthropic": "UNAUTHORIZED"}
    return {
        "policy_version": "s2128-1",
        "repository": "/repo",
        "branch": "test",
        "commit": "c" * 40,
        "run_id": "run",
        "timestamp": "2026-11-30T00:00:00+00:00",
        "environment": "development",
        "floci_endpoint": "http://127.0.0.1:4566",
        "aws_account": "unverified",
        "external_provider_mode": "local-tests-only",
        "local_only": True,
        "technical_acceptance": decision,  # type: ignore[typeddict-item]
        "owner_operational_authorization": owner,  # type: ignore[typeddict-item]
        "h2": "OPEN",
        "vendor_writes_forced_off": False,
        "operator_delivery_enabled": False,
        "operator_pr_create_enabled": False,
        "operator_jira_reporting_enabled": False,
        "synthetic_approval_is_owner_authorization": False,
        "gates": [],
        "tests_passed": 0,
        "tests_failed": 0,
        "tests_skipped": 0,
        "tests_errors": 0,
        "failed_tests": [],
        "skipped_tests": [],
        "coverage_percent": None,
        "ruff": "PASSED",
        "mypy": "PASSED",
        "terraform": "PASSED",
        "end_to_end": "PASSED",
        "failure_injection": "PASSED",
        "security": "PASSED",
        "cost_ledger": "PASSED",
        "technical_blockers": [],
        "owner_blockers": ["paid_anthropic=UNAUTHORIZED"],
        "owner_document_checkboxes": {},
        "owner_documents_unchanged": True,
    }


def test_local_exits_0_only_for_technical_approval(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    monkeypatch.setattr(
        "ai_code_change_agent.cli.acceptance.run_local", lambda root, *, emit: _report("APPROVED")
    )
    assert main(["acceptance", "local", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "TECHNICAL_ACCEPTANCE=APPROVED" in out
    assert "OWNER_OPERATIONAL_AUTHORIZATION=UNAUTHORIZED" in out


def test_a_blocked_report_exits_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    monkeypatch.setattr(
        "ai_code_change_agent.cli.acceptance.run_local", lambda root, *, emit: _report("BLOCKED")
    )
    assert main(["--json", "acceptance", "local", "--root", str(tmp_path)]) == 1
    text = capsys.readouterr().out
    assert '"technical_acceptance": "BLOCKED"' in text
    assert "UNAUTHORIZED" in text


def test_acceptance_without_a_command_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["acceptance"]) == 2
    capsys.readouterr()
