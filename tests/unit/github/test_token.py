"""One GitHub token, APP_GITHUB_TOKEN (fine-grained or classic), used for every repository. It
goes to the GitHub API only: never into a log line, an error, a repr, an artifact, the agent's
prompt or any container."""

import argparse
import io
import json
import pickle
from typing import Any

import pytest
from pydantic import SecretStr, ValidationError

from ai_code_change_agent.agents.coding.configuration import StoryContext
from ai_code_change_agent.agents.coding.prompts import planning_task
from ai_code_change_agent.application.artifacts.redaction import redact_text
from ai_code_change_agent.application.git_providers.ports import RepositoryAccessError
from ai_code_change_agent.application.jira.story import story_of
from ai_code_change_agent.cli.github import run_github
from ai_code_change_agent.composition import build_github_auth
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.logging import (
    REDACTED,
    configure_logging,
    get_logger,
    redact_sensitive,
)
from ai_code_change_agent.execution.browser.session import SubprocessSpawner
from ai_code_change_agent.execution.docker.process import SubprocessRunner, docker_client_env
from ai_code_change_agent.execution.docker.sandbox import _run_capped
from ai_code_change_agent.integrations.github.authentication import (
    GitHubAuthError,
    GitHubTokenAuth,
)
from ai_code_change_agent.integrations.github.repositories import GitHubRepositoryClient
from ai_code_change_agent.integrations.github.verify import Identity, RepositoryAccess
from ai_code_change_agent.integrations.jira.mapper import map_issue
from tests.support.fake_github import later_policy
from tests.support.github_owners import Hub, repo

FINE_GRAINED = "github_pat_" + "A1" * 20
CLASSIC = "ghp_" + "b" * 36


def s(**kw: object) -> Settings:
    return Settings(_env_file=None, **kw)  # type: ignore[arg-type]


@pytest.mark.parametrize("token", [FINE_GRAINED, CLASSIC], ids=["fine-grained", "classic"])
def test_both_token_kinds_load_from_app_github_token(
    token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_GITHUB_TOKEN", token)
    loaded = s()
    assert loaded.github_configured
    assert loaded.app_github_token is not None
    assert loaded.app_github_token.get_secret_value() == token
    assert token not in repr(loaded) + str(loaded.model_dump())
    auth = build_github_auth(loaded)
    assert auth is not None and auth.headers()["Authorization"] == f"Bearer {token}"


@pytest.mark.parametrize(
    "name", ["GITHUB_TOKEN", "GITHUB_PAT_TOKEN", "GITHUB_PAT_TOKENS", "GH_TOKEN"]
)
def test_no_other_variable_configures_the_token(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """A developer's gh CLI or a CI runner exports these; ACCA never reads them."""
    monkeypatch.setenv(name, CLASSIC)
    loaded = s()
    assert not loaded.github_configured and build_github_auth(loaded) is None


@pytest.mark.parametrize(
    "value", ["gho_" + "q" * 36, "ghs_" + "q" * 36, "ghp_short", FINE_GRAINED + "\n"]
)
def test_another_token_shape_is_refused_without_echoing_it(value: str) -> None:
    with pytest.raises(ValidationError) as raised:
        s(app_github_token=value)
    text = str(raised.value)
    assert "APP_GITHUB_TOKEN must be a fine-grained or classic" in text
    assert value.strip() not in text


def test_an_empty_value_is_unset() -> None:
    assert not s(app_github_token="").github_configured


def test_the_token_is_never_rendered_or_serialised() -> None:
    auth = GitHubTokenAuth(SecretStr(FINE_GRAINED))
    assert FINE_GRAINED not in repr(auth) + str(auth)
    with pytest.raises(TypeError):
        pickle.dumps(auth)


async def test_the_one_token_is_sent_for_repositories_of_every_owner_to_the_api_only() -> None:
    hub = Hub({"acme/api": repo("acme/api", 1), "globex/web": repo("globex/web", 2)})
    client = GitHubRepositoryClient(
        auth=GitHubTokenAuth(SecretStr(hub.token)),
        transport=hub.transport(),
        policy=later_policy(),
    )
    assert (await client.read_repository(owner="acme", name="api")).provider_repository_id == "1"
    assert (await client.read_repository(owner="globex", name="web")).name == "web"
    assert hub.seen == ["/repos/acme/api", "/repos/globex/web"]
    assert hub.hosts == {"api.github.com"} and hub.unauthenticated == 0


async def test_a_repository_the_token_was_not_given_says_how_to_fix_it() -> None:
    hub = Hub({"acme/api": repo("acme/api", 1)})
    client = GitHubRepositoryClient(
        auth=GitHubTokenAuth(SecretStr(hub.token)),
        transport=hub.transport(),
        policy=later_policy(),
    )
    with pytest.raises(RepositoryAccessError) as raised:
        await client.read_repository(owner="globex", name="web")
    assert raised.value.code == "repository_not_accessible"
    assert "give the token access to this repository" in raised.value.advice
    assert hub.token not in raised.value.advice + raised.value.hint


# ---- never in a container, nor in the docker client that starts one --------------------------
async def test_no_docker_client_environment_holds_the_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The sandbox, browser and dependency-resolver containers get only explicit --env values;
    the docker client processes that start them get an allow-listed environment."""
    monkeypatch.setenv("APP_GITHUB_TOKEN", FINE_GRAINED)
    assert "APP_GITHUB_TOKEN" not in docker_client_env()
    ran = await SubprocessRunner().run(["/usr/bin/env"], deadline=10, max_output=65_536)
    _, sandbox, _ = _run_capped(["/usr/bin/env"], 10, 65_536)
    browser = await SubprocessSpawner().spawn(["/usr/bin/env"])
    spawned = b""
    while line := await browser.readline():
        spawned += line
    browser.kill()
    for environment in (ran.stdout, sandbox, spawned):
        assert b"PATH=" in environment
        assert b"APP_GITHUB_TOKEN" not in environment
        assert FINE_GRAINED.encode() not in environment


# ---- no token in logs, artifacts or the prompt ------------------------------------------------
def test_a_token_in_any_logged_value_is_masked() -> None:
    try:
        raise RuntimeError(f"boom {CLASSIC}")
    except RuntimeError as exc:
        error = exc
    event: dict[str, Any] = {
        "event": "x",
        "detail": f"oops {FINE_GRAINED} leaked",
        "repositories": [{"note": f"X_{FINE_GRAINED}"}, (CLASSIC,)],
        "error": error,
        "exception": f"Traceback ...\nRuntimeError: boom {CLASSIC}",
        "owner_access": "configured",
        "app_github_token": "anything",
    }
    out = redact_sensitive(None, "info", event)
    text = json.dumps(out, default=str)
    assert FINE_GRAINED not in text and CLASSIC not in text
    assert out["owner_access"] == "configured"  # the safe preflight record stays readable
    assert out["app_github_token"] == REDACTED


def test_the_logging_pipeline_redacts_after_formatting_the_traceback(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging("INFO", json_output=True)
    try:
        raise RuntimeError(f"failed with {FINE_GRAINED}")
    except RuntimeError:
        get_logger("t").exception("github_call_failed")
    assert FINE_GRAINED not in capsys.readouterr().out


@pytest.mark.parametrize(
    "token",
    [
        FINE_GRAINED,
        "ghs_" + "x" * 36,
        "ghs_123456_eyJhbGciOiJSUzI1NiJ9.eyJpc3MiOiIxIn0.sig_part_long",
    ],
)
def test_artifact_redaction_masks_pat_and_installation_token_shapes(token: str) -> None:
    text, count = redact_text(f"APP_GITHUB_TOKEN={token}")
    assert token not in text and count >= 1


def test_no_token_reaches_the_story_or_the_agent_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_GITHUB_TOKEN", FINE_GRAINED)
    raw = {"id": "1", "key": "SHOP-1", "fields": {"summary": "[api] Change"}}
    story = story_of(map_issue(raw, {}))
    context = StoryContext(
        story.issue_key, story.summary, story.description, story.acceptance_criteria,
        "acme/api", "c" * 40, ("python -m pytest -q",),
    )  # fmt: skip
    text = repr(story) + planning_task(context)
    assert FINE_GRAINED not in text and "APP_GITHUB_TOKEN" not in text


# ---- ai-code-change github verify -------------------------------------------------------------
class _Verifier:
    def __init__(self, auth: GitHubTokenAuth, login: str) -> None:
        self.login = login

    async def identity(self) -> Identity:
        if self.login == "revoked":
            raise GitHubAuthError("github_token_invalid")
        return Identity(self.login, None)

    async def repositories(self) -> list[RepositoryAccess]:
        return [RepositoryAccess("acme/r", True, "main", {"push": True})]


@pytest.mark.parametrize(("login", "expected"), [("acme", 0), ("revoked", 1)])
def test_github_verify_checks_the_token_and_never_prints_it(login: str, expected: int) -> None:
    loaded = s(app_github_token=FINE_GRAINED)
    out, err = io.StringIO(), io.StringIO()
    code = run_github(
        argparse.Namespace(env_file=None, json=True), out, err,
        load_settings=lambda _p: loaded,
        verifier=lambda a: _Verifier(a, login),  # type: ignore[arg-type,return-value]
    )  # fmt: skip
    assert code == expected
    assert FINE_GRAINED not in out.getvalue() + err.getvalue()
    if expected:
        assert err.getvalue() == "error: github_token_invalid\n"
    else:
        assert json.loads(out.getvalue())["login"] == "acme"


def test_github_verify_without_a_token_names_the_setting() -> None:
    out, err = io.StringIO(), io.StringIO()
    code = run_github(argparse.Namespace(env_file=None), out, err, load_settings=lambda _p: s())
    assert code == 1 and err.getvalue() == "error: APP_GITHUB_TOKEN is not set\n"
