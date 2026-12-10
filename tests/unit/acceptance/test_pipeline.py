"""The acceptance command scores one fake suite without granting owner authorization."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest
from tests.support.fake_github import FAKE_PAT

from ai_code_change_agent.acceptance.catalog import CATALOG
from ai_code_change_agent.acceptance.model import CommandResult, GitInfo
from ai_code_change_agent.acceptance.pipeline import _settings_for_run, run_local
from ai_code_change_agent.acceptance.report import AcceptanceReport
from ai_code_change_agent.composition import (
    build_delivery_publishers,
    build_github_credentials,
    build_jira_reporter,
)
from ai_code_change_agent.core.config import Settings

REAL_LOOKING = {
    "GITHUB_PAT_TOKEN": FAKE_PAT,
    "GITHUB_PAT_TOKEN_OWNER": "acme",
    "GIT_COMMIT_IDENTITY_NAME": "Example Committer",
    "GIT_COMMIT_IDENTITY_EMAIL": "committer@example.invalid",
    "JIRA_BASE_URL": "https://tenant.atlassian.net",
    "JIRA_EMAIL": "bot@example.invalid",
    "JIRA_API_TOKEN": "jira-token",
}


def settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "app_env": "development",
        "ACCA_AWS_ENDPOINT_URL": "http://127.0.0.1:4566",
        "deep_agent_max_model_calls": 80,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def git_info(root: Path, *, dirty: str = "", primary: Path | None = None) -> GitInfo:
    return GitInfo(
        "test/s2128-automated-local-acceptance",
        "b" * 40,
        dirty,
        primary or (root / "other-checkout"),
    )


class FakeRunner:
    def __init__(
        self,
        *,
        code: int = 0,
        coverage: float = 95.0,
        fail_e2e: bool = False,
        touch: Path | None = None,
    ) -> None:
        self.calls: list[tuple[str, ...]] = []
        self.code = code
        self.coverage = coverage
        self.fail_e2e = fail_e2e
        self.touch = touch

    def run(self, argv: Sequence[str], *, cwd: Path, timeout: float) -> CommandResult:
        del cwd, timeout
        command = tuple(argv)
        self.calls.append(command)
        if self.touch is not None:
            self.touch.write_text(
                self.touch.read_text(encoding="utf-8") + "\nchanged\n", encoding="utf-8"
            )
        if "pytest" in command:
            _write_junit(command, fail_e2e=self.fail_e2e)
            _write_coverage(command, self.coverage)
            exit_code = 1 if self.fail_e2e or self.coverage < 90 else self.code
            return CommandResult(command, exit_code, 0.4, "pytest ok\n", "")
        exit_code = self.code
        return CommandResult(
            command, exit_code, 0.1, "static ok\n", "" if exit_code == 0 else "static failed\n"
        )


def _write_junit(argv: Sequence[str], *, fail_e2e: bool) -> None:
    junit = Path(next(part.split("=", 1)[1] for part in argv if part.startswith("--junitxml=")))
    rows: list[str] = []
    for spec in CATALOG:
        if spec.kind != "junit" or spec.entire_suite:
            continue
        for selector in spec.selectors:
            path = selector if not selector.endswith("/") else f"{selector}test_gate.py"
            if fail_e2e and path == "tests/e2e/test_pipeline_floci.py":
                rows.append(
                    f'<testcase name="test_flow" file="{path}"><failure message="no"/></testcase>'
                )
            else:
                rows.append(f'<testcase name="test_ok" file="{path}"/>')
    junit.write_text(
        "<?xml version='1.0'?><testsuite>" + "".join(rows) + "</testsuite>", encoding="utf-8"
    )


def _write_coverage(argv: Sequence[str], percent: float) -> None:
    raw = next(part.split("=", 1)[1] for part in argv if part.startswith("--cov-report="))
    cov = Path(raw.removeprefix("json:"))
    cov.write_text(json.dumps({"totals": {"percent_covered": percent}}), encoding="utf-8")


@pytest.mark.parametrize("source", ["environment", "env_file"])
def test_acceptance_can_build_no_publisher_and_no_reporter(
    monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    """The operator has GitHub and Jira configured, so a worker would write. Acceptance must not
    be able to, wherever the credentials come from."""
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("ACCA_AWS_ENDPOINT_URL", "http://127.0.0.1:4566")
    if source == "environment":
        for name, value in REAL_LOOKING.items():
            monkeypatch.setenv(name, value)
    else:  # the cwd is a temporary directory (tests/conftest.py)
        Path(".env").write_text("".join(f"{n}={v}\n" for n, v in REAL_LOOKING.items()))
    operators = Settings()
    assert operators.github_configured and operators.jira_rest_configured

    forced, operator, overlay = _settings_for_run(None)

    assert overlay is True
    assert operator == {"github_configured": True, "jira_rest_configured": True}
    credentials = build_github_credentials(forced)
    assert credentials is None
    assert build_delivery_publishers(forced, credentials).keys == ()
    assert build_jira_reporter(forced).enabled is False


def test_a_green_local_run_approves_only_the_technical_gate(tmp_path: Path) -> None:
    loaded = settings()
    report = run_local(
        tmp_path,
        runner=FakeRunner(),
        settings=loaded,
        git=git_info(tmp_path),
        credentials_ok=True,
    )
    assert report["technical_acceptance"] == "APPROVED"
    assert report["h2"] == "OPEN"
    assert report["synthetic_approval_is_owner_authorization"] is False
    assert set(report["owner_operational_authorization"].values()) == {"UNAUTHORIZED"}
    assert loaded.deep_agent_max_model_calls == 80
    assert not loaded.github_configured and not loaded.jira_rest_configured
    assert (tmp_path / ".work" / "s2128-acceptance-report.json").is_file()
    assert (tmp_path / ".work" / "S2128-HANDOFF.md").is_file()


def test_the_primary_checkout_does_not_run_or_write(tmp_path: Path) -> None:
    runner = FakeRunner()
    report = run_local(
        tmp_path,
        runner=runner,
        settings=settings(),
        git=git_info(tmp_path, primary=tmp_path),
        credentials_ok=True,
    )
    assert report["technical_acceptance"] == "BLOCKED"
    assert runner.calls == []
    assert not (tmp_path / ".work" / "s2128-acceptance-report.json").exists()


def test_configured_github_credentials_block_the_suite(tmp_path: Path) -> None:
    loaded = settings(
        github_pat_token=FAKE_PAT,
        github_pat_token_owner="acme",
    )
    runner = FakeRunner()
    report = run_local(
        tmp_path, runner=runner, settings=loaded, git=git_info(tmp_path), credentials_ok=True
    )
    assert report["technical_acceptance"] == "BLOCKED"
    assert all("pytest" not in call for call in runner.calls)
    assert loaded.github_configured
    assert report["owner_operational_authorization"]["real_github_write"] == "UNAUTHORIZED"
    assert report["owner_operational_authorization"]["production_aws"] == "UNAUTHORIZED"


def test_a_failing_suite_stays_blocked_and_owner_stays_unauthorized(tmp_path: Path) -> None:
    report = run_local(
        tmp_path,
        runner=FakeRunner(fail_e2e=True),
        settings=settings(),
        git=git_info(tmp_path),
        credentials_ok=True,
    )
    assert report["technical_acceptance"] == "BLOCKED"
    assert report["end_to_end"].startswith("FAILED")
    assert report["owner_operational_authorization"]["paid_anthropic"] == "UNAUTHORIZED"


def test_low_coverage_blocks(tmp_path: Path) -> None:
    report = run_local(
        tmp_path,
        runner=FakeRunner(coverage=89.0),
        settings=settings(),
        git=git_info(tmp_path),
        credentials_ok=True,
    )
    assert report["technical_acceptance"] == "BLOCKED"
    assert report["coverage_percent"] == 89.0


def test_a_changed_owner_document_blocks_the_run(tmp_path: Path) -> None:
    path = tmp_path / ".work" / "s2126-model-budget-decision.md"
    path.parent.mkdir()
    path.write_text("- [ ] Option A\n", encoding="utf-8")
    report = run_local(
        tmp_path,
        runner=FakeRunner(touch=path),
        settings=settings(),
        git=git_info(tmp_path),
        credentials_ok=True,
    )
    assert report["technical_acceptance"] == "BLOCKED"
    assert report["owner_documents_unchanged"] is False
    assert report["owner_operational_authorization"]["model_budget"] == "UNAUTHORIZED"


def test_static_failure_is_blocked(tmp_path: Path) -> None:
    report: AcceptanceReport = run_local(
        tmp_path,
        runner=FakeRunner(code=1),
        settings=settings(),
        git=git_info(tmp_path),
        credentials_ok=True,
    )
    assert report["technical_acceptance"] == "BLOCKED"
    assert report["ruff"].startswith("FAILED")
