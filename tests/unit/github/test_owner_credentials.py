"""Owner-scoped GitHub credentials (integrations/github/authentication.py `GitHubCredentials`):
one fine-grained PAT per owner, chosen by the repository's owner, never another owner's, fail
closed before any request; the settings that build them; the per-credential rate-limit gate; and
that a token never reaches a log line, an error, a repr or an artifact."""

import argparse
import io
import json
import pickle
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from ai_code_change_agent.agents.coding.configuration import MultiRepoBrief, StoryContext
from ai_code_change_agent.agents.coding.prompts import planning_task
from ai_code_change_agent.application.artifacts.redaction import redact_text
from ai_code_change_agent.application.git_providers.ports import RepositoryAccessError
from ai_code_change_agent.application.jira.story import story_of
from ai_code_change_agent.application.repositories.live_resolver import field_references
from ai_code_change_agent.application.workspaces.errors import BaselineError
from ai_code_change_agent.cli.github import run_github
from ai_code_change_agent.composition import build_github_credentials
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.logging import (
    REDACTED,
    configure_logging,
    get_logger,
    redact_sensitive,
)
from ai_code_change_agent.domain.repositories.selection import RepositorySelectionError
from ai_code_change_agent.integrations.github.authentication import (
    GitHubAuthError,
    GitHubCredentials,
    GitHubTokenAuth,
)
from ai_code_change_agent.integrations.github.baseline import GitHubBaselineReader
from ai_code_change_agent.integrations.github.http import (
    GitHubRateLimitedError,
    GitHubRequestPolicy,
)
from ai_code_change_agent.integrations.github.publisher import GitHubPublisher
from ai_code_change_agent.integrations.github.repositories import GitHubRepositoryClient
from ai_code_change_agent.integrations.github.verify import Identity, RepositoryAccess
from ai_code_change_agent.integrations.jira.mapper import map_issue
from tests.support.fake_github import FAKE_PAT, later_policy
from tests.support.github_owners import Hub, repo
from tests.support.github_repos import reader_rig
from tests.support.publishing import publish_rig

TOKEN_A = "github_pat_" + "A1" * 20
TOKEN_B = "github_pat_" + "B2" * 20
TOKEN_C = "github_pat_" + "C3" * 20


def auth(token: str) -> GitHubTokenAuth:
    return GitHubTokenAuth(SecretStr(token))


def s(**kw: object) -> Settings:
    return Settings(_env_file=None, **kw)  # type: ignore[arg-type]


# ---- the provider ----------------------------------------------------------------------------
async def test_each_owner_gets_its_own_token_case_insensitively() -> None:
    a, b = auth(TOKEN_A), auth(TOKEN_B)
    credentials = GitHubCredentials({"Acme": a, "globex": b})
    assert credentials.owners == ("acme", "globex")
    assert await credentials.for_owner("acme") is a
    assert await credentials.for_owner("ACME") is a
    assert await credentials.for_owner("GloBex") is b
    assert credentials.configured("acme") and not credentials.configured("initech")


async def test_a_missing_owner_fails_closed_and_never_borrows_another_token() -> None:
    credentials = GitHubCredentials({"acme": auth(TOKEN_A)})
    with pytest.raises(GitHubAuthError) as raised:
        await credentials.for_owner("initech")
    assert raised.value.code == "github_owner_not_configured"


def test_the_same_owner_twice_is_refused() -> None:
    with pytest.raises(GitHubAuthError, match="github_owner_configured_twice"):
        GitHubCredentials({"acme": auth(TOKEN_A), "ACME": auth(TOKEN_B)})
    with pytest.raises(GitHubAuthError, match="github_owner_configured_twice"):
        GitHubCredentials({"acme": auth(TOKEN_A)}, legacy=auth(TOKEN_B), legacy_owner="Acme")


async def test_the_legacy_token_bound_to_its_owner_serves_only_that_owner() -> None:
    legacy = auth(TOKEN_C)
    credentials = GitHubCredentials({"acme": auth(TOKEN_A)}, legacy=legacy, legacy_owner="globex")
    assert await credentials.for_owner("globex") is legacy
    with pytest.raises(GitHubAuthError, match="github_owner_not_configured"):
        await credentials.for_owner("initech")


def test_the_legacy_token_is_never_bound_without_an_explicit_owner() -> None:
    with pytest.raises(GitHubAuthError, match="github_owner_invalid"):
        GitHubCredentials(legacy=auth(TOKEN_C))
    with pytest.raises(ValidationError, match="needs GITHUB_PAT_TOKEN_OWNER"):
        s(github_pat_token=FAKE_PAT)  # startup error: no GET /user guess
    loaded = s(github_pat_token=FAKE_PAT, github_pat_token_owner="Acme-Org")
    credentials = build_github_credentials(loaded)
    assert credentials is not None and credentials.owners == ("acme-org",)


def test_credentials_are_never_rendered_or_serialised() -> None:
    credentials = GitHubCredentials({"acme": auth(TOKEN_A), "globex": auth(TOKEN_B)})
    text = repr(credentials) + str(credentials)
    assert TOKEN_A not in text and TOKEN_B not in text and "acme" in text
    with pytest.raises(TypeError):
        pickle.dumps(credentials)


# ---- settings --------------------------------------------------------------------------------
def test_github_pat_tokens_is_a_validated_owner_map() -> None:
    loaded = s(github_pat_tokens=json.dumps({"Acme": TOKEN_A, "globex": TOKEN_B}))
    assert loaded.github_configured
    tokens = loaded.github_owner_tokens
    assert sorted(tokens) == ["acme", "globex"]
    assert tokens["acme"].get_secret_value() == TOKEN_A
    dumped = repr(loaded) + str(loaded.model_dump())
    assert TOKEN_A not in dumped and TOKEN_B not in dumped
    credentials = build_github_credentials(loaded)
    assert credentials is not None and credentials.owners == ("acme", "globex")


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("not json", "JSON object"),
        ("[]", "non-empty JSON object"),
        ("{}", "non-empty JSON object"),
        (json.dumps({"https://github.com/acme": TOKEN_A}), "not a GitHub user or organisation"),
        (json.dumps({"ac_me": TOKEN_A}), "not a GitHub user or organisation"),
        (json.dumps({"acme": "ghp_" + "q" * 36}), "fine-grained"),
        (json.dumps({"acme": ""}), "fine-grained"),
        (json.dumps({"acme": 7}), "fine-grained"),
        (f'{{"acme": "{TOKEN_A}", "ACME": "{TOKEN_B}"}}', "same owner twice"),
        (json.dumps({"acme": TOKEN_A, "globex": TOKEN_A}), "same token for two owners"),
    ],
)
def test_a_malformed_github_pat_tokens_is_refused_without_echoing_it(
    value: str, message: str
) -> None:
    with pytest.raises(ValidationError) as raised:
        s(github_pat_tokens=value)
    text = str(raised.value)
    assert message in text
    assert TOKEN_A not in text and TOKEN_B not in text and "ghp_" not in text


def test_the_legacy_token_owner_rules() -> None:
    bound = s(github_pat_token=FAKE_PAT, github_pat_token_owner="acme")
    assert bound.github_pat_token_owner == "acme"
    with pytest.raises(ValidationError, match="needs GITHUB_PAT_TOKEN"):
        s(github_pat_token_owner="acme")
    with pytest.raises(ValidationError, match="GitHub user or organisation login"):
        s(github_pat_token=FAKE_PAT, github_pat_token_owner="https://github.com/acme")
    with pytest.raises(ValidationError, match="same owner"):
        s(
            github_pat_tokens=json.dumps({"acme": TOKEN_A}),
            github_pat_token=FAKE_PAT,
            github_pat_token_owner="ACME",
        )
    with pytest.raises(ValidationError, match="one token, one owner"):
        s(
            github_pat_tokens=json.dumps({"acme": TOKEN_A}),
            github_pat_token=TOKEN_A,
            github_pat_token_owner="globex",
        )


@pytest.mark.parametrize("value", ["10067", "summary", "customfield_", "customfield_10x", "cf_1"])
def test_the_jira_repository_field_must_be_a_custom_field_id(value: str) -> None:
    with pytest.raises(ValidationError, match="customfield_<number>"):
        s(jira_repository_field=value)
    assert s(jira_repository_field="customfield_10067").jira_repository_field == "customfield_10067"


# ---- the adapters pick the owner's token -----------------------------------------------------
async def test_the_live_check_uses_each_owners_own_token_and_refuses_an_unknown_owner() -> None:
    hub = Hub(
        {"acme": TOKEN_A, "globex": TOKEN_B},
        {"acme/api": repo("acme/api", 1), "globex/web": repo("globex/web", 2)},
    )
    client = GitHubRepositoryClient(
        credentials=GitHubCredentials({"acme": auth(TOKEN_A), "globex": auth(TOKEN_B)}),
        transport=httpx.MockTransport(hub.handle),
        policy=later_policy(),
    )
    assert (await client.read_repository(owner="acme", name="api")).provider_repository_id == "1"
    assert (await client.read_repository(owner="Globex", name="web")).name == "web"
    assert hub.seen == [("/repos/acme/api", "acme"), ("/repos/Globex/web", "globex")]
    with pytest.raises(RepositoryAccessError) as raised:
        await client.read_repository(owner="initech", name="cli")
    assert raised.value.code == "github_owner_not_configured" and not raised.value.retryable
    assert len(hub.seen) == 2  # refused before any request
    assert TOKEN_A not in str(raised.value) + raised.value.advice + raised.value.hint


async def test_the_baseline_reader_uses_the_stored_owners_token(tmp_path: Path) -> None:
    rig = reader_rig(tmp_path)  # the fake repository acme/shop-service answers only FAKE_PAT
    mixed = GitHubCredentials({"globex": auth(TOKEN_B), "acme": auth(FAKE_PAT)})
    reader = GitHubBaselineReader(credentials=mixed, transport=rig.hub.transport())
    assert await reader.pin(rig.identity) == rig.sha
    assert {r.headers["Authorization"] for r in rig.hub.requests} == {f"Bearer {FAKE_PAT}"}
    other = GitHubBaselineReader(
        credentials=GitHubCredentials({"globex": auth(TOKEN_B)}), transport=rig.hub.transport()
    )
    before = len(rig.hub.requests)
    with pytest.raises(BaselineError) as raised:
        await other.pin(rig.identity)
    assert raised.value.code == "github_owner_not_configured" and len(rig.hub.requests) == before


async def test_the_publisher_uses_the_targets_owner_token_or_publishes_nothing(
    tmp_path: Path,
) -> None:
    rig = publish_rig(tmp_path)
    rig.publisher = GitHubPublisher(
        credentials=GitHubCredentials({"globex": auth(TOKEN_B)}),
        transport=rig.hub.transport(),
        policy=later_policy(),
    )
    receipt = await rig.publish()
    assert receipt.failure_code == "github_owner_not_configured"
    assert receipt.branch is None and rig.hub.calls == [] and rig.hub.pulls == {}
    rig.publisher = GitHubPublisher(
        credentials=GitHubCredentials({"globex": auth(TOKEN_B), "acme": auth(FAKE_PAT)}),
        transport=rig.hub.transport(),
        policy=later_policy(),
    )
    done = await rig.publish()
    assert done.failure_code is None and len(rig.hub.pulls) == 1
    assert {r.headers["Authorization"] for r in rig.hub.requests} == {f"Bearer {FAKE_PAT}"}


# ---- the rate-limit gate is per credential (per owner) ---------------------------------------
async def test_one_owners_rate_limit_does_not_hold_another_owner() -> None:
    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        token = request.headers["Authorization"]
        sent.append(token)
        if token == f"Bearer {TOKEN_A}":
            return httpx.Response(429, headers={"retry-after": "600"})
        return httpx.Response(200, json={})

    async def no_sleep(_: float) -> None:
        return None

    policy = GitHubRequestPolicy(
        inline_wait_cap_seconds=0, sleep=no_sleep, clock=lambda: 1_800_000_000.0, rand=lambda: 0
    )
    a, b = auth(TOKEN_A).headers(), auth(TOKEN_B).headers()
    async with httpx.AsyncClient(
        base_url="https://api.github.com", transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(GitHubRateLimitedError):
            await policy.send(client, "GET", "/repos/acme/x", headers=a)
        with pytest.raises(GitHubRateLimitedError):  # gated: nothing sent into the known limit
            await policy.send(client, "GET", "/repos/acme/y", headers=a)
        response = await policy.send(client, "GET", "/repos/globex/z", headers=b)
    assert response.status_code == 200
    assert sent == [f"Bearer {TOKEN_A}", f"Bearer {TOKEN_B}"]


# ---- no token in logs, artifacts or the sandbox environment ---------------------------------
def test_no_github_setting_reaches_a_docker_client_or_sandbox_environment() -> None:
    from ai_code_change_agent.execution.docker.process import ENV_PASSTHROUGH

    assert not [n for n in ENV_PASSTHROUGH if "GITHUB" in n.upper() or "TOKEN" in n.upper()]


# ---- no token in logs or artifacts ------------------------------------------------------------
def test_a_token_in_any_logged_value_is_masked() -> None:
    event: dict[str, Any] = {
        "event": "x",
        "detail": f"oops {TOKEN_A} leaked",
        "owner_access": "configured",
        "github_pat_tokens": "anything",
    }
    out = redact_sensitive(None, "info", event)
    assert TOKEN_A not in out["detail"] and REDACTED in out["detail"]
    assert out["owner_access"] == "configured"  # the safe preflight record stays readable
    assert out["github_pat_tokens"] == REDACTED


@pytest.mark.parametrize(
    "token",
    [TOKEN_A, "ghs_" + "x" * 36, "ghs_123456_eyJhbGciOiJSUzI1NiJ9.eyJpc3MiOiIxIn0.sig_part_long"],
)
def test_artifact_redaction_masks_pat_and_installation_token_shapes(token: str) -> None:
    text, count = redact_text(f'GITHUB_PAT_TOKENS={{"acme":"{token}"}}')
    assert token not in text and count >= 1


# ---- github verify: every owner's token ---------------------------------------------------------
class _Verifier:
    def __init__(self, token: GitHubTokenAuth, logins: dict[str, str]) -> None:
        self.login = logins[token.headers()["Authorization"].removeprefix("Bearer ")]

    async def identity(self) -> Identity:
        if self.login == "revoked":
            raise GitHubAuthError("github_token_invalid")
        return Identity(self.login, None)

    async def repositories(self) -> list[RepositoryAccess]:
        return [RepositoryAccess(f"{self.login}/r", True, "main", {"push": True})]


def test_github_verify_checks_every_owners_token_and_names_a_failing_owner() -> None:
    loaded = s(github_pat_tokens=json.dumps({"acme": TOKEN_A, "globex": TOKEN_B}))
    logins = {TOKEN_A: "acme", TOKEN_B: "globex"}
    out, err = io.StringIO(), io.StringIO()
    code = run_github(
        argparse.Namespace(env_file=None, json=True), out, err,
        load_settings=lambda _p: loaded,
        verifier=lambda a: _Verifier(a, logins),  # type: ignore[arg-type,return-value]
    )  # fmt: skip
    assert code == 0 and err.getvalue() == ""
    document = json.loads(out.getvalue())
    assert sorted(document["owners"]) == ["acme", "globex"]
    assert document["owners"]["acme"]["owner_repositories"] == 1
    assert TOKEN_A not in out.getvalue() and TOKEN_B not in out.getvalue()
    logins[TOKEN_B] = "revoked"
    out, err = io.StringIO(), io.StringIO()
    code = run_github(
        argparse.Namespace(env_file=None), out, err,
        load_settings=lambda _p: loaded,
        verifier=lambda a: _Verifier(a, logins),  # type: ignore[arg-type,return-value]
    )  # fmt: skip
    assert code == 1 and err.getvalue() == "error: owner globex: github_token_invalid\n"
    assert "== owner: acme ==" in out.getvalue()


# ---- review hardening ---------------------------------------------------------------------------
def test_a_repeated_key_in_github_pat_tokens_is_refused_not_last_wins() -> None:
    with pytest.raises(ValidationError, match="same owner twice"):
        s(github_pat_tokens=f'{{"acme": "{TOKEN_A}", "acme": "{TOKEN_B}"}}')


def test_github_pat_tokens_holds_at_most_fifty_owners() -> None:
    def token(i: int) -> str:
        return "github_pat_" + f"{i:02d}" * 20

    fifty = {f"owner{i}": token(i) for i in range(50)}
    assert len(s(github_pat_tokens=json.dumps(fifty)).github_owner_tokens) == 50
    with pytest.raises(ValidationError, match="more than 50 owners"):
        s(github_pat_tokens=json.dumps({**fifty, "owner50": token(50)}))


def test_underscore_owners_are_refused_and_documented() -> None:
    # Enterprise Managed User logins (name_shortcode) contain '_': refused, fail closed
    with pytest.raises(ValidationError, match="not a GitHub user or organisation"):
        s(github_pat_tokens=json.dumps({"ada_acme": TOKEN_A}))


def test_nested_values_tracebacks_and_underscore_prefixed_tokens_are_masked() -> None:
    try:
        raise RuntimeError(f"boom {TOKEN_B}")
    except RuntimeError as exc:
        error = exc
    event: dict[str, Any] = {
        "event": "x",
        "repositories": [{"note": f"X_{TOKEN_A}"}, (TOKEN_C,)],
        "error": error,
        "exception": f"Traceback ...\nRuntimeError: boom {TOKEN_B}",
    }
    out = json.dumps(redact_sensitive(None, "info", event), default=str)
    assert TOKEN_A not in out and TOKEN_B not in out and TOKEN_C not in out
    assert out.count(REDACTED) >= 4


def test_the_logging_pipeline_redacts_after_formatting_the_traceback(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging("INFO", json_output=True)
    try:
        raise RuntimeError(f"failed with {TOKEN_A}")
    except RuntimeError:
        get_logger("t").exception("github_call_failed")
    assert TOKEN_A not in capsys.readouterr().out


@pytest.mark.parametrize(
    "value",
    [
        ["acme/api"],  # labels: plain strings
        [{"accountId": "u1", "displayName": "acme/api"}],  # multi-user picker
        [{"id": "1", "name": "acme/api"}],  # versions / components
        {"name": "acme/api"},
    ],
)
def test_a_non_select_jira_field_is_never_a_repository_selection(value: Any) -> None:
    raw = {"id": "1", "key": "SHOP-1", "fields": {"customfield_10067": value}}
    issue = map_issue(raw, {"repository": "customfield_10067"})
    with pytest.raises(RepositorySelectionError) as raised:
        field_references(issue, "repository")
    assert raised.value.code == "repository_field_invalid_type"
    option = {"self": "x", "value": "acme/api", "id": "10020"}
    ok = map_issue(
        {"id": "1", "key": "SHOP-1", "fields": {"customfield_10067": [option]}},
        {"repository": "customfield_10067"},
    )
    assert [r.full_name for r in field_references(ok, "repository")] == ["acme/api"]


def test_no_token_reaches_the_story_or_the_agent_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    """The Story the agent sees and its task text are built from Jira data and platform ids only:
    a token in the worker environment (or in a Jira field) never reaches them."""
    monkeypatch.setenv("GITHUB_PAT_TOKENS", json.dumps({"acme": TOKEN_A, "globex": TOKEN_B}))
    monkeypatch.setenv("GITHUB_PAT_TOKEN", TOKEN_C)
    raw = {
        "id": "1",
        "key": "SHOP-1",
        "fields": {
            "summary": "Cross-owner change",
            "customfield_10067": [{"value": "acme/api", "id": "1"}, {"value": "globex/web"}],
        },
    }
    issue = map_issue(raw, {"repository": "customfield_10067"})
    story = story_of(issue)
    context = StoryContext(
        story.issue_key, story.summary, story.description, story.acceptance_criteria,
        "globex/web", "c" * 40, ("python -m pytest -q",),
        multi_repo=MultiRepoBrief("frontend", None, ("acme/api",), ()),
    )  # fmt: skip
    text = repr(story) + planning_task(context)
    for token in (TOKEN_A, TOKEN_B, TOKEN_C):
        assert token not in text
    assert "GITHUB_PAT" not in text
