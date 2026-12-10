"""scripts/jira_webhook_simulator: a real Story becomes one signed jira:issue_created delivery.

No network: Jira answers through an httpx MockTransport and the webhook POST is faked."""

import json
from typing import Any

import httpx
import pytest
from scripts.deploy_webhook_lambda_floci import DeployError
from scripts.jira_webhook_simulator import cli

from ai_code_change_agent.application.webhooks.payload import envelope_event, issue_ref
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.persistence.dynamodb.errors import PersistenceError
from tests.support import jira
from tests.support.mappings import FakeMappings

TOKEN = "jira-api-token-never-printed"
REAL_FETCH = cli.fetch_issue
SUMMARY = "[api] Add customer profile validation"


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "app_env": "test",
        "ACCA_AWS_ENDPOINT_URL": "http://127.0.0.1:4566",
        "ACCA_DYNAMODB_TABLE_NAME": "acca-local-app",
        "jira_webhook_secret": jira.SECRET,
        "jira_project_keys": "KAN",
        "jira_base_url": "https://example.atlassian.net",
        "jira_email": "bot@example.com",
        "jira_api_token": TOKEN,
        **overrides,
    }
    return Settings(**values)  # type: ignore[arg-type]


def _issue(key: str = "KAN-35", project: str = "KAN", issue_type: str = "Story") -> dict[str, Any]:
    return {
        "id": "10035",
        "key": key,
        "self": "https://example.atlassian.net/rest/api/3/issue/10035",
        "fields": {
            "summary": SUMMARY,
            "description": {"type": "doc", "version": 1, "content": []},
            "project": {"key": project},
            "issuetype": {"name": issue_type},
        },
    }


def _wire(
    monkeypatch: pytest.MonkeyPatch,
    issue: dict[str, Any] | None = None,
    reply: httpx.Response | None = None,
) -> dict[str, Any]:
    """Settings, Jira fetch and webhook POST stubs; returns what was posted."""
    sent: dict[str, Any] = {}
    monkeypatch.setattr(cli, "load_settings", _settings)
    mappings = FakeMappings({"api": "acme/api"})
    monkeypatch.setattr(cli, "repository_mappings", lambda settings: mappings)
    monkeypatch.setattr(cli, "fetch_issue", lambda settings, key: issue or _issue())
    monkeypatch.setattr(cli, "local_url", lambda: "http://127.0.0.1:4566/restapis/x/webhooks/jira")

    def post(url: str, *, content: bytes, headers: dict[str, str], timeout: float) -> object:
        sent.update(url=url, content=content, headers=headers)
        return reply or httpx.Response(200, json={"status": "accepted", "deliveryId": "d-1"})

    monkeypatch.setattr("httpx.post", post)
    return sent


def test_event_carries_the_real_story_and_parses_like_jira() -> None:
    body = cli.serialize(cli.build_event(_issue(), now_ms=1))
    data = json.loads(body)
    assert envelope_event(data) == "jira:issue_created"
    ref = issue_ref(data)
    assert (ref.project_key, ref.issue_key, ref.issue_id, ref.issue_type) == (
        "KAN",
        "KAN-35",
        "10035",
        "Story",
    )
    assert data["issue"]["fields"]["summary"] == SUMMARY
    assert cli.signature(body, jira.SECRET) == jira.sign(body)


def test_main_signs_exactly_the_bytes_it_sends_and_never_prints_secrets(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sent = _wire(monkeypatch)
    assert cli.main(["--issue", "kan-35"]) == 0
    out, err = capsys.readouterr()
    assert sent["headers"]["X-Hub-Signature"] == jira.sign(sent["content"])
    assert json.loads(sent["content"])["issue"]["id"] == "10035"
    assert "accepted" in out and "Add customer profile validation" in out
    for secret in (jira.SECRET, TOKEN):
        assert secret not in out + err


def test_dry_run_sends_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sent = _wire(monkeypatch)
    assert cli.main(["--issue", "KAN-35", "--dry-run"]) == 0
    assert sent == {}
    assert "dry run" in capsys.readouterr().out


def test_duplicate_delivery_is_reported_distinctly(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    reply = httpx.Response(200, json={"status": "duplicate", "deliveryId": "d-1"})
    _wire(monkeypatch, reply=reply)
    assert cli.main(["--issue", "KAN-35", "--delivery-id", "d-1"]) == 0
    assert "duplicate" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        (httpx.Response(401, json={"error": {"code": "unauthorized"}}), "rejected: unauthorized"),
        (httpx.Response(200, json={"status": "ignored", "deliveryId": "d"}), "ignored"),
        (httpx.Response(502, text="<html>"), "unexpected reply"),
    ],
)
def test_refusals_and_unexpected_replies_fail(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    reply: httpx.Response,
    expected: str,
) -> None:
    _wire(monkeypatch, reply=reply)
    assert cli.main(["--issue", "KAN-35"]) == 1
    assert expected in capsys.readouterr().out


@pytest.mark.parametrize(
    ("issue", "reason"),
    [
        (_issue(project="OTHER"), "JIRA_PROJECT_KEYS"),
        (_issue(key="KAN-99"), "moved issue"),
    ],
)
def test_unsupported_stories_are_refused_before_sending(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    issue: dict[str, Any],
    reason: str,
) -> None:
    sent = _wire(monkeypatch, issue=issue)
    assert cli.main(["--issue", "KAN-35"]) == 2
    assert sent == {}
    assert reason in capsys.readouterr().err


@pytest.mark.parametrize("extra", [[], ["--dry-run"]])
@pytest.mark.parametrize(
    ("summary", "code"),
    [
        ("Fix login", "repository_declaration_missing"),
        ("[nothing] Fix login", "repository_keyword_unknown"),
    ],
)
def test_a_summary_the_worker_would_block_is_refused_before_sending(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    summary: str,
    code: str,
    extra: list[str],
) -> None:
    issue = _issue()
    issue["fields"]["summary"] = summary
    sent = _wire(monkeypatch, issue=issue)
    assert cli.main(["--issue", "KAN-35", *extra]) == 2
    assert sent == {}
    assert code in capsys.readouterr().err


def test_an_unreadable_mapping_table_sends_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sent = _wire(monkeypatch)

    class Broken:
        async def get_many(self, keywords: object) -> dict[str, Any]:
            raise PersistenceError("table_missing")

    monkeypatch.setattr(cli, "repository_mappings", lambda settings: Broken())
    assert cli.main(["--issue", "KAN-35"]) == 1
    assert sent == {}
    assert "nothing was sent" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv", [["--issue", "not a key"], ["--issue", "KAN-35", "--url", "https://example.com/hook"]]
)
def test_bad_key_or_remote_url_is_refused(monkeypatch: pytest.MonkeyPatch, argv: list[str]) -> None:
    sent = _wire(monkeypatch)
    assert cli.main(argv) == 2
    assert sent == {}


def test_jira_failure_never_falls_back_to_a_synthetic_story(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sent = _wire(monkeypatch)
    monkeypatch.setattr(
        cli,
        "fetch_issue",
        lambda settings, key: REAL_FETCH(
            _settings(jira_max_retries=0),
            key,
            transport=httpx.MockTransport(lambda request: httpx.Response(404)),
        ),
    )
    assert cli.main(["--issue", "KAN-35"]) == 1
    assert sent == {}
    assert "nothing was sent" in capsys.readouterr().err


def test_fetch_issue_reads_the_story_read_only_with_basic_auth() -> None:
    seen: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_issue())

    issue = cli.fetch_issue(
        _settings(),
        "KAN-35",
        transport=httpx.MockTransport(answer),
    )
    assert issue["key"] == "KAN-35"
    (request,) = seen
    assert request.method == "GET"
    assert request.url.path == "/rest/api/3/issue/KAN-35"
    assert "summary" in request.url.params["fields"]  # the repository declaration
    assert "customfield_" not in request.url.params["fields"]
    assert request.headers["Authorization"].startswith("Basic ")


def test_fetch_issue_needs_jira_rest_settings() -> None:
    with pytest.raises(DeployError, match="JIRA_BASE_URL"):
        cli.fetch_issue(
            _settings(jira_base_url=None, jira_email=None, jira_api_token=None), "KAN-35"
        )


def test_summary_is_printed_without_terminal_control_characters(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    issue = _issue()
    issue["fields"]["summary"] = "[api] Fix\x1b[2J\x1b[H it\r\n" + "x" * 500
    _wire(monkeypatch, issue=issue)
    assert cli.main(["--issue", "KAN-35", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "\x1b" not in out and "\r" not in out
    assert max(len(line) for line in out.splitlines()) < 300


def test_fetch_issue_also_reads_the_task_options_field() -> None:
    seen: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_issue())

    cli.fetch_issue(
        _settings(jira_options_field="customfield_10099"),
        "KAN-35",
        transport=httpx.MockTransport(answer),
    )
    (request,) = seen
    assert {"summary", "customfield_10099"} <= set(request.url.params["fields"].split(","))
