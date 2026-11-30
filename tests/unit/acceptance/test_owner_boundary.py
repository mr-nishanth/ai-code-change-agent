"""A green technical report cannot authorize a vendor, a budget, or H2."""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest
from tests.unit.acceptance.test_decide import _filled
from tests.unit.acceptance.test_pipeline import FakeRunner, git_info, settings

from ai_code_change_agent.acceptance.catalog import CATALOG
from ai_code_change_agent.acceptance.decide import decide
from ai_code_change_agent.acceptance.owner import checkbox_state, h2_status, owner_authorization
from ai_code_change_agent.acceptance.pipeline import run_local
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.domain.changes.models import AUTOMATIC_ACTOR


def test_decide_has_no_budget_or_owner_parameter() -> None:
    names = set(inspect.signature(decide).parameters)
    assert "budget" not in names
    assert "owner" not in names
    assert decide(_filled(), catalog=CATALOG, local_only=True) == "APPROVED"


def test_a_passing_report_does_not_authorize_anthropic_github_aws_or_h2(tmp_path: Path) -> None:
    unsigned = "- [ ] not signed\nName:\nDate:\n"
    for relative in (
        ".work/s2126-model-budget-decision.md",
        ".work/s2126-h2-authorization-review.md",
        ".work/s2126-sandbox-integration-plan.md",
        ".work/s2126-production-aws-readiness.md",
    ):
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(unsigned, encoding="utf-8")
    before = {path: path.read_bytes() for path in (tmp_path / ".work").glob("s2126-*.md")}
    loaded = settings()
    report = run_local(
        tmp_path,
        runner=FakeRunner(),
        settings=loaded,
        git=git_info(tmp_path),
        credentials_ok=True,
    )
    assert report["technical_acceptance"] == "APPROVED"
    owner = report["owner_operational_authorization"]
    assert owner["paid_anthropic"] == "UNAUTHORIZED"
    assert owner["real_github_write"] == "UNAUTHORIZED"
    assert owner["production_aws"] == "UNAUTHORIZED"
    assert owner["terraform_apply"] == "UNAUTHORIZED"
    assert owner["model_budget"] == "UNAUTHORIZED"
    assert owner["sandbox_repository"] == "UNAUTHORIZED"
    assert owner["sandbox_story"] == "UNAUTHORIZED"
    assert owner["h2_design_acceptance"] == "UNAUTHORIZED"
    assert report["h2"] == "OPEN"
    assert h2_status() == "OPEN"
    assert owner_authorization() == owner
    assert AUTOMATIC_ACTOR not in owner.values()
    assert report["synthetic_approval_is_owner_authorization"] is False
    assert loaded.deep_agent_max_model_calls == 80
    assert loaded.manual_final_approval_required() is False
    after = {path: path.read_bytes() for path in (tmp_path / ".work").glob("s2126-*.md")}
    assert before == after
    assert set(checkbox_state(tmp_path).values()) == {"unchecked"}


def test_a_marked_checkbox_is_still_not_granted_by_the_pipeline(tmp_path: Path) -> None:
    path = tmp_path / ".work" / "s2126-h2-authorization-review.md"
    path.parent.mkdir()
    path.write_text("- [x] approved outside this pipeline\n", encoding="utf-8")
    report = run_local(
        tmp_path,
        runner=FakeRunner(),
        settings=settings(),
        git=git_info(tmp_path),
        credentials_ok=True,
    )
    assert report["technical_acceptance"] == "APPROVED"
    assert report["h2"] == "OPEN"
    assert report["owner_operational_authorization"]["h2_design_acceptance"] == "UNAUTHORIZED"
    assert checkbox_state(tmp_path)[".work/s2126-h2-authorization-review.md"] == "marked"


def test_production_delivery_still_requires_a_person(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ACCA_AWS_ENDPOINT_URL", raising=False)
    monkeypatch.delenv("ACCA_BEDROCK_ENDPOINT_URL", raising=False)
    loaded = Settings(
        _env_file=None,
        app_env="production",
        llm_provider="bedrock",
        jira_webhook_secret="x",
        jira_project_keys="SHOP",
        code_change_delivery_enabled=True,
        github_pr_create_enabled=True,
        github_app_id=1,
        github_app_installation_id=2,
        github_app_private_key_path="/opt/github-app.pem",
    )
    assert loaded.manual_final_approval_required() is True
    assert decide(_filled(), catalog=CATALOG, local_only=True) == "APPROVED"
    assert loaded.manual_final_approval_required() is True
    assert loaded.code_change_delivery_enabled is True
