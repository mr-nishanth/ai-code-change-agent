"""scripts/run_story.py: environment checks, read-only preflight, typed confirmation, the local
webhook send, worker start and monitoring, with every external system faked (no Floci, Jira,
GitHub, Docker or model)."""

import uuid
from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from botocore.exceptions import EndpointConnectionError  # type: ignore[import-untyped]
from scripts import local_status, run_story
from scripts.deploy_webhook_lambda_floci import DeployError
from scripts.jira_webhook_simulator import cli as sim

from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.domain.repositories.resolution import ResolutionOutcome, ResolutionResult
from ai_code_change_agent.persistence.dynamodb import keys
from tests.support import jira

REPO_ID = uuid.uuid4()
MAKEFILE = Path(__file__).resolve().parents[2] / "Makefile"


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "app_env": "test",
        "ACCA_AWS_ENDPOINT_URL": "http://127.0.0.1:4566",
        "ACCA_DYNAMODB_TABLE_NAME": "acca-local-app",
        "jira_webhook_secret": jira.SECRET,
        "jira_project_keys": "KAN",
        "jira_story_issue_types": "Story",
        "jira_base_url": "https://example.atlassian.net",
        "jira_email": "bot@example.com",
        "jira_api_token": "jira-token-never-printed",
        "llm_model": "claude-haiku-5-5",
        **overrides,
    }
    return Settings(**values)  # type: ignore[arg-type]


def _raw(key: str = "KAN-123", issue_id: str = "10123") -> dict[str, Any]:
    return {
        "id": issue_id,
        "key": key,
        "self": f"https://example.atlassian.net/rest/api/3/issue/{issue_id}",
        "fields": {
            "summary": "Add VIN checksum validation",
            "description": None,
            "project": {"id": "1", "key": "KAN", "name": "KAN"},
            "issuetype": {"id": "1", "name": "Story"},
            "status": {"name": "To Do"},
            "labels": [],
            "components": [],
        },
    }


class _Table:
    def __init__(self, items: dict[tuple[str, str], dict[str, Any]] | None = None) -> None:
        self.items = items or {}

    async def get(self, key: Any, *, consistent: bool = True) -> dict[str, Any] | None:
        return self.items.get((key.pk, key.sk))


def _stores(
    table: _Table | None = None, result: ResolutionResult | None = None, repo: Any = "default"
) -> Any:
    resolved = result or ResolutionResult(
        ResolutionOutcome.RESOLVED, "ok", repository_id=REPO_ID, repository_key="automate-connector"
    )
    repository = (
        SimpleNamespace(owner="mr-nishanth", name="automate_connector", default_branch="main")
        if repo == "default"
        else repo
    )

    class _Resolver:
        async def resolve(self, request: Any) -> ResolutionResult:
            return resolved

    @asynccontextmanager
    async def uow() -> Any:
        async def get_repository_by_id(repository_id: uuid.UUID) -> Any:
            return repository

        yield SimpleNamespace(store=SimpleNamespace(get_repository_by_id=get_repository_by_id))

    return SimpleNamespace(table=table or _Table(), resolver=_Resolver, registry_uow=uow)


def _spent(units: int) -> _Table:
    k = keys.campaign_spent("s2131")
    return _Table({(k.pk, k.sk): {"spent_units": units}})


# ---- environment ---------------------------------------------------------------------------------


def _healthy_client() -> Any:
    return lambda service: None


@pytest.fixture
def healthy(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / ".env").touch()  # hermetic: never the developer's real .env
    monkeypatch.setattr(run_story, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(run_story, "docker_ready", lambda: True)
    monkeypatch.setattr(local_status, "lambda_status", lambda c: (True, []))
    monkeypatch.setattr(local_status, "idle", lambda c: (True, []))


def _failed(checks: list[tuple[str, bool]]) -> set[str]:
    return {name for name, ok in checks if not ok}


@pytest.mark.usefixtures("healthy")
def test_environment_all_green() -> None:
    assert _failed(run_story.check_environment(_settings(), _healthy_client())) == set()


@pytest.mark.usefixtures("healthy")
def test_environment_reports_missing_env_docker_and_busy_queue(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / ".env").unlink()  # no .env there
    monkeypatch.setattr(run_story, "docker_ready", lambda: False)
    monkeypatch.setattr(local_status, "idle", lambda c: (False, ["2 waiting"]))
    failed = _failed(run_story.check_environment(_settings(), _healthy_client()))
    assert failed == {
        ".env present",
        "Docker available",
        "job queue idle (nothing waiting or in flight)",
    }


@pytest.mark.usefixtures("healthy")
def test_environment_reports_unreachable_floci(monkeypatch: pytest.MonkeyPatch) -> None:
    def down(client: Any) -> Any:
        raise EndpointConnectionError(endpoint_url="http://127.0.0.1:4566/")

    monkeypatch.setattr(local_status, "lambda_status", down)
    assert "Floci reachable" in _failed(run_story.check_environment(_settings(), _healthy_client()))


@pytest.mark.usefixtures("healthy")
def test_environment_reports_missing_jira_configuration() -> None:
    settings = _settings(jira_base_url=None, jira_email=None, jira_api_token=None)
    assert "Jira REST configured" in _failed(
        run_story.check_environment(settings, _healthy_client())
    )


# ---- preflight -----------------------------------------------------------------------------------


async def test_preflight_builds_the_plan_from_registry_and_ledger() -> None:
    plan = await run_story.preflight(_settings(), _stores(table=_spent(372_347_250)), _raw())
    assert (plan.issue_key, plan.issue_id, plan.repository, plan.base_branch) == (
        "KAN-123",
        "10123",
        "mr-nishanth/automate_connector",
        "main",
    )
    assert plan.spent_usd == Decimal("0.0372347250")
    assert plan.remaining_usd == Decimal("1.00") - Decimal("0.0372347250")


async def test_preflight_refuses_a_story_that_was_already_accepted() -> None:
    guard = keys.issue_guard("10123")
    table = _Table({(guard.pk, guard.sk): {"request_id": "r-1"}})
    with pytest.raises(run_story.StopRun, match="already accepted") as raised:
        await run_story.preflight(_settings(), _stores(table=table), _raw())
    assert raised.value.code == run_story.EXIT_REFUSED


@pytest.mark.parametrize(
    ("outcome", "detail"),
    [
        (ResolutionOutcome.MISSING_REFERENCE, "no_reference_and_no_project_mapping"),
        (ResolutionOutcome.UNKNOWN_REPOSITORY, "reference_not_registered"),
        (ResolutionOutcome.AMBIGUOUS_REFERENCE, "multiple_references"),
    ],
)
async def test_preflight_refuses_an_unresolved_repository(
    outcome: ResolutionOutcome, detail: str
) -> None:
    stores = _stores(result=ResolutionResult(outcome, detail))
    with pytest.raises(run_story.StopRun, match=detail):
        await run_story.preflight(_settings(), stores, _raw())


async def test_preflight_refuses_an_exhausted_budget() -> None:
    with pytest.raises(run_story.StopRun, match="exhausted"):
        await run_story.preflight(_settings(), _stores(table=_spent(10_000_000_000)), _raw())


def test_summary_states_model_budget_and_authorisations() -> None:
    plan = run_story.Plan(
        "KAN-123", "10123", "Add VIN", "KAN", "o/r", "main", "anthropic", "claude-haiku-5-5",
        "s2131", Decimal("0.04"), Decimal("1.00"), 80, Decimal("2.0"), "automatic", True, False,
    )  # fmt: skip
    text = "\n".join(run_story.summary(plan))
    assert "USD 0.9600 left" in text and "claude-haiku-5-5" in text
    assert "Draft PR:     yes" in text and "Jira report:  no" in text
    assert "no ngrok" in text


# ---- confirmation --------------------------------------------------------------------------------


def test_confirmation_needs_a_terminal_and_the_exact_key() -> None:
    with pytest.raises(run_story.StopRun, match="interactive terminal"):
        run_story.confirm("KAN-123", lambda prompt: "KAN-123", interactive=False)
    with pytest.raises(run_story.StopRun, match="not confirmed"):
        run_story.confirm("KAN-123", lambda prompt: "yes", interactive=True)
    run_story.confirm("KAN-123", lambda prompt: " KAN-123 ", interactive=True)


# ---- send ----------------------------------------------------------------------------------------


def _post(monkeypatch: pytest.MonkeyPatch, reply: httpx.Response) -> dict[str, Any]:
    sent: dict[str, Any] = {}

    def post(url: str, *, content: bytes, headers: dict[str, str], timeout: float) -> object:
        sent.update(url=url, content=content, headers=headers)
        return reply

    monkeypatch.setattr("httpx.post", post)
    monkeypatch.setattr(
        run_story, "local_url", lambda: "http://127.0.0.1:4566/execute-api/x/$default/webhooks/jira"
    )
    return sent


@pytest.mark.parametrize("status", [200, 202])
def test_send_signs_the_exact_body_and_accepts_200_or_202(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    sent = _post(
        monkeypatch, httpx.Response(status, json={"status": "accepted", "deliveryId": "d"})
    )
    delivery = run_story.send(_raw(), jira.SECRET)
    assert sent["headers"]["X-Hub-Signature"] == jira.sign(sent["content"])
    assert sent["headers"]["X-Atlassian-Webhook-Identifier"] == delivery
    assert sent["url"].startswith("http://127.0.0.1:4566/")


@pytest.mark.parametrize(
    "reply",
    [
        httpx.Response(200, json={"status": "duplicate", "deliveryId": "d"}),
        httpx.Response(401, json={"error": {"code": "unauthorized"}}),
        httpx.Response(500, text="<html>"),
    ],
)
def test_send_fails_on_anything_but_accepted(
    monkeypatch: pytest.MonkeyPatch, reply: httpx.Response
) -> None:
    _post(monkeypatch, reply)
    with pytest.raises(run_story.StopRun, match="did not accept"):
        run_story.send(_raw(), jira.SECRET)


# ---- monitor -------------------------------------------------------------------------------------


def _snap(status: AttemptStatus | None, request: str = "IN_PROGRESS") -> run_story.Snapshot:
    attempt = None if status is None else "a-1"
    return run_story.Snapshot("r-1", request, attempt, status, None)


async def test_monitor_prints_changes_and_stops_at_a_terminal_state() -> None:
    states = iter(
        [
            run_story.Snapshot(None, None, None, None, None),
            _snap(None, "RECEIVED"),
            _snap(AttemptStatus.PLANNING),
            _snap(AttemptStatus.PLANNING),
            _snap(AttemptStatus.AWAITING_FINAL_APPROVAL),
            _snap(AttemptStatus.COMPLETED, "COMPLETED"),
        ]
    )
    lines: list[str] = []

    async def take() -> run_story.Snapshot:
        return next(states)

    async def no_sleep(seconds: float) -> None:
        return None

    result = await run_story.monitor(take, timeout_seconds=60, out=lines.append, sleep=no_sleep)
    assert result.attempt_status is AttemptStatus.COMPLETED
    assert sum("PLANNING" in line for line in lines) == 1  # printed once per change
    assert any("waiting for an approval" in line for line in lines)


async def test_monitor_stops_at_the_timeout_and_on_a_refused_intake() -> None:
    clock = iter([0.0, 10.0, 100.0])

    async def planning() -> run_story.Snapshot:
        return _snap(AttemptStatus.PLANNING)

    async def no_sleep(seconds: float) -> None:
        return None

    result = await run_story.monitor(
        planning, timeout_seconds=50, out=lambda s: None, sleep=no_sleep, clock=lambda: next(clock)
    )
    assert result.attempt_status is AttemptStatus.PLANNING

    async def blocked() -> run_story.Snapshot:
        return _snap(None, "BLOCKED")

    assert (await run_story.monitor(blocked, timeout_seconds=50, out=lambda s: None)).finished


# ---- the whole run (main) ------------------------------------------------------------------------


@pytest.fixture
def wired(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, Any]:
    calls: dict[str, Any] = {"sent": 0, "started": 0}
    plan = run_story.Plan(
        "KAN-123", "10123", "Add VIN", "KAN", "o/r", "main", "anthropic", "m", "s2131",
        Decimal("0.04"), Decimal("1.00"), 80, Decimal("2.0"), "automatic", True, True,
    )  # fmt: skip
    monkeypatch.setattr(run_story, "load_settings", _settings)
    monkeypatch.setattr(run_story, "CliStores", lambda settings: object())
    monkeypatch.setattr(local_status, "floci", lambda: object())
    monkeypatch.setattr(run_story, "check_environment", lambda s, c: [("all", True)])
    monkeypatch.setattr(sim, "fetch_issue", lambda s, k: _raw())

    async def preflight(settings: Any, stores: Any, raw: Any) -> run_story.Plan:
        return plan

    monkeypatch.setattr(run_story, "preflight", preflight)

    def send(raw: Any, secret: str) -> str:
        calls["sent"] += 1
        return "delivery-1"

    monkeypatch.setattr(run_story, "send", send)
    monkeypatch.setattr(run_story, "worker_running", lambda: False)
    monkeypatch.setattr(run_story, "start_worker", lambda: calls.__setitem__("started", 1))

    async def monitor(take: Any, **kwargs: Any) -> run_story.Snapshot:
        return _snap(AttemptStatus.COMPLETED, "COMPLETED")

    monkeypatch.setattr(run_story, "monitor", monitor)
    monkeypatch.setattr(run_story, "final_lines", lambda p, r, d: ["Draft PR: https://x/pull/1"])
    monkeypatch.setattr(run_story, "REPORT_DIR", tmp_path / "var" / "run-story")
    monkeypatch.setattr(run_story, "PROJECT_ROOT", tmp_path)
    return calls


def test_dry_run_sends_nothing_and_starts_no_worker(wired: dict[str, Any]) -> None:
    assert run_story.main(["--issue", "KAN-123", "--dry-run"], interactive=True) == 0
    assert wired == {"sent": 0, "started": 0}


def test_rejected_confirmation_sends_nothing(wired: dict[str, Any]) -> None:
    assert run_story.main(["--issue", "KAN-123"], ask=lambda p: "no", interactive=True) == 2
    assert wired == {"sent": 0, "started": 0}


def test_non_interactive_run_is_refused(wired: dict[str, Any]) -> None:
    assert run_story.main(["--issue", "KAN-123"], ask=lambda p: "KAN-123", interactive=False) == 2
    assert wired["sent"] == 0


def test_confirmed_run_sends_once_starts_the_worker_and_writes_the_report(
    wired: dict[str, Any], tmp_path: Path
) -> None:
    assert run_story.main(["--issue", "kan-123"], ask=lambda p: "KAN-123", interactive=True) == 0
    assert wired == {"sent": 1, "started": 1}
    assert "pull/1" in (tmp_path / "var" / "run-story" / "KAN-123.md").read_text()


def test_a_running_worker_is_reused(wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run_story, "worker_running", lambda: True)
    run_story.main(["--issue", "KAN-123"], ask=lambda p: "KAN-123", interactive=True)
    assert wired["started"] == 0


def test_failed_send_starts_no_worker(
    wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refused(raw: Any, secret: str) -> str:
        raise run_story.StopRun(1, "webhook did not accept the Story: duplicate")

    monkeypatch.setattr(run_story, "send", refused)
    assert run_story.main(["--issue", "KAN-123"], ask=lambda p: "KAN-123", interactive=True) == 1
    assert wired["started"] == 0


def test_environment_failure_stops_before_jira(
    wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(run_story, "check_environment", lambda s, c: [("Docker available", False)])
    monkeypatch.setattr(sim, "fetch_issue", lambda s, k: pytest.fail("Jira was called"))
    assert run_story.main(["--issue", "KAN-123", "--dry-run"], interactive=True) == 1


def test_invalid_key_and_missing_configuration(
    wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert run_story.main(["--issue", "not-a-key"]) == 2

    def broken() -> Settings:
        raise DeployError("invalid settings: jira_project_keys: bad")

    monkeypatch.setattr(run_story, "load_settings", broken)
    assert run_story.main(["--issue", "KAN-123", "--dry-run"]) == 1


def test_unfinished_attempt_exits_non_zero(
    wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def failed(take: Any, **kwargs: Any) -> run_story.Snapshot:
        return _snap(AttemptStatus.FAILED, "FAILED")

    monkeypatch.setattr(run_story, "monitor", failed)
    assert run_story.main(["--issue", "KAN-123"], ask=lambda p: "KAN-123", interactive=True) == 1


def test_local_execution_never_uses_ngrok() -> None:
    source = Path(run_story.__file__).read_text()
    assert "ngrok" not in source.replace("no ngrok", "").replace("No ngrok", "")
    recipe = MAKEFILE.read_text().split("\nrun-story:", 1)[1].split("\n\n", 1)[0]
    assert "tunnel" not in recipe and "ngrok" not in recipe


def test_preview_lists_attachments_to_send_and_to_skip() -> None:
    from ai_code_change_agent.application.jira.models import JiraAttachment, JiraIssue

    issue = JiraIssue(
        id="1",
        key="KAN-1",
        attachments=(
            JiraAttachment(id="11", filename="layout.png", mime_type="image/png", size=1000),
            JiraAttachment(id="12", filename="run.sh", mime_type="text/x-sh", size=10),
        ),
    )
    lines = run_story.attachment_preview(_settings(), issue)
    assert lines == (
        "send layout.png (image/png, 1000 bytes)",
        "skip run.sh (text/x-sh): type_not_allowed",
    )
    off = run_story.attachment_preview(_settings(jira_attachments_enabled=False), issue)
    assert off == ("2 attached; JIRA_ATTACHMENTS_ENABLED=false: none sent",)
    assert run_story.attachment_preview(_settings(), JiraIssue(id="1", key="KAN-1")) == ()
