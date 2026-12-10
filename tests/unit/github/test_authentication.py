"""GitHub authentication with a fine-grained personal access token (GITHUB_PAT_TOKEN)."""

import asyncio
import logging
import pickle

import pytest
from pydantic import SecretStr, ValidationError

from ai_code_change_agent.composition import build_github_credentials
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.integrations.github.authentication import (
    HEADERS,
    GitHubAuthError,
    GitHubTokenAuth,
    valid_token,
)
from tests.support.fake_github import FAKE_PAT


def s(**kw: object) -> Settings:
    return Settings(_env_file=None, **kw)  # type: ignore[arg-type]


def test_the_pat_is_loaded_from_settings_as_a_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_PAT_TOKEN", FAKE_PAT)
    monkeypatch.setenv("GITHUB_PAT_TOKEN_OWNER", "acme")
    loaded = s()
    assert isinstance(loaded.github_pat_token, SecretStr) and loaded.github_configured
    assert loaded.github_pat_token.get_secret_value() == FAKE_PAT
    assert FAKE_PAT not in repr(loaded) and FAKE_PAT not in str(loaded.model_dump())
    credentials = build_github_credentials(s())
    assert credentials is not None and credentials.owners == ("acme",)
    auth = asyncio.run(credentials.for_owner("ACME"))
    assert isinstance(auth, GitHubTokenAuth)
    assert auth.headers()["Authorization"] == f"Bearer {FAKE_PAT}"


def test_the_request_headers_are_exact() -> None:
    headers = GitHubTokenAuth(SecretStr(FAKE_PAT)).headers()
    assert headers == {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "ai-code-change-agent",
        "Authorization": f"Bearer {FAKE_PAT}",
    }
    assert "Authorization" not in HEADERS  # the shared constant never holds the token


def test_a_missing_or_empty_pat_builds_no_github_client_and_has_no_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in ("GITHUB_APP_ID", "GITHUB_APP_INSTALLATION_ID", "GITHUB_APP_PRIVATE_KEY_PATH"):
        monkeypatch.setenv(name, "1")  # retired App variables are ignored, never a fallback
    assert build_github_credentials(s()) is None
    monkeypatch.setenv("GITHUB_PAT_TOKEN", "")
    loaded = s()
    assert loaded.github_pat_token is None and not loaded.github_configured
    assert build_github_credentials(loaded) is None
    for retired in ("github_app_id", "github_app_installation_id", "github_app_private_key_path"):
        assert retired not in Settings.model_fields


def test_pr_creation_needs_the_pat() -> None:
    with pytest.raises(ValidationError, match="GITHUB_PR_CREATE_ENABLED=true needs GITHUB_PAT"):
        s(github_pr_create_enabled=True)
    assert s(
        github_pr_create_enabled=True, github_pat_token=FAKE_PAT, github_pat_token_owner="acme"
    ).github_pr_create_enabled


@pytest.mark.parametrize(
    "token",
    [
        "ghp_" + "a" * 36,  # classic token, refused when the switch is off
        "github_pat_short",
        "github_pat_" + "a" * 40 + "\nX-Injected: 1",  # header injection
        "Bearer github_pat_" + "a" * 40,
        "github_pat_" + "a" * 40 + " ",
    ],
)
def test_a_malformed_or_classic_token_is_refused_without_echoing_it(token: str) -> None:
    with pytest.raises(ValidationError) as err:
        s(github_pat_token=token, github_allow_classic_tokens=False)
    assert "fine-grained personal access token" in str(err.value)
    assert token not in str(err.value) and token.strip() not in str(err.value)
    assert not valid_token(SecretStr(token))
    with pytest.raises(GitHubAuthError) as auth_err:
        GitHubTokenAuth(SecretStr(token))
    assert str(auth_err.value) == "github_token_config_invalid"


def test_the_token_never_reaches_repr_logs_or_pickles(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    auth = GitHubTokenAuth(SecretStr(FAKE_PAT))
    logging.getLogger("test").info("auth %r %s", auth, auth)
    assert FAKE_PAT not in repr(auth) + str(auth) + caplog.text
    assert not hasattr(auth, "__dict__")  # no vars() view of the secret
    with pytest.raises(TypeError):
        pickle.dumps(auth)  # never serialised into a checkpoint or an artifact
