"""Classic personal access tokens (`ghp_`): accepted unless GITHUB_ALLOW_CLASSIC_TOKENS=false, then
usable only with the scope that allows pushing and opening a pull request."""

import json
from typing import Any

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from ai_code_change_agent.application.git_providers.ports import RepositoryAccessError
from ai_code_change_agent.composition import build_github_credentials
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.integrations.github.authentication import (
    GitHubAuthError,
    GitHubTokenAuth,
    single_owner,
)
from ai_code_change_agent.integrations.github.repositories import GitHubRepositoryClient
from tests.support.fake_github import later_policy
from tests.support.github_owners import TOKEN_ACME, repo

CLASSIC = "ghp_" + "a1B2" * 9


def settings(**kw: object) -> Settings:
    return Settings(_env_file=None, app_env="test", **kw)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "kw",
    [
        {"github_pat_token": CLASSIC, "github_pat_token_owner": "acme"},
        {"github_pat_tokens": json.dumps({"acme": CLASSIC})},
    ],
    ids=["single", "per-owner"],
)
def test_a_classic_token_is_accepted_by_default_and_refused_with_the_switch_off(
    kw: dict[str, str],
) -> None:
    assert settings().github_allow_classic_tokens is True
    with pytest.raises(ValidationError, match="GITHUB_ALLOW_CLASSIC_TOKENS") as raised:
        settings(**kw, github_allow_classic_tokens=False)
    assert CLASSIC not in str(raised.value.errors(include_input=False))
    allowed = settings(**kw)
    credentials = build_github_credentials(allowed)
    assert credentials is not None and credentials.owners == ("acme",)


def test_the_credential_object_refuses_a_classic_token_unless_told() -> None:
    with pytest.raises(GitHubAuthError, match="github_token_config_invalid"):
        GitHubTokenAuth(SecretStr(CLASSIC))
    assert GitHubTokenAuth(SecretStr(CLASSIC), allow_classic=True).classic
    assert not GitHubTokenAuth(SecretStr(TOKEN_ACME), allow_classic=True).classic


def test_one_classic_token_may_serve_two_owners_but_a_fine_grained_one_may_not() -> None:
    both = settings(
        github_pat_tokens=json.dumps({"acme": CLASSIC, "globex": CLASSIC}),
        github_allow_classic_tokens=True,
    )
    assert set(both.github_owner_tokens) == {"acme", "globex"}
    settings(
        github_pat_tokens=json.dumps({"globex": CLASSIC}),
        github_pat_token=CLASSIC,
        github_pat_token_owner="acme",
        github_allow_classic_tokens=True,
    )
    with pytest.raises(ValidationError, match="one token, one owner"):
        settings(
            github_pat_tokens=json.dumps({"acme": TOKEN_ACME, "globex": TOKEN_ACME}),
            github_allow_classic_tokens=True,
        )
    with pytest.raises(ValidationError, match="one token, one owner"):
        settings(
            github_pat_tokens=json.dumps({"globex": TOKEN_ACME}),
            github_pat_token=TOKEN_ACME,
            github_pat_token_owner="acme",
            github_allow_classic_tokens=True,
        )


async def read(scopes: str | None, *, private: bool = True) -> Any:
    body = repo("acme/api", 7, private=private)

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/user/repos":
            return httpx.Response(200, json=[{"id": 7, "full_name": "acme/api"}])
        headers = {} if scopes is None else {"X-OAuth-Scopes": scopes}
        return httpx.Response(200, json=body, headers=headers)

    client = GitHubRepositoryClient(
        credentials=single_owner("acme", GitHubTokenAuth(SecretStr(CLASSIC), allow_classic=True)),
        transport=httpx.MockTransport(handle),
        policy=later_policy(),
    )
    return await client.read_repository(owner="acme", name="api")


@pytest.mark.parametrize(
    ("scopes", "private"),
    [("repo", True), ("read:org, repo, workflow", True), ("repo", False), ("public_repo", False)],
)
async def test_a_classic_token_with_the_needed_scope_passes(scopes: str, private: bool) -> None:
    assert (await read(scopes, private=private)).provider_repository_id == "7"


@pytest.mark.parametrize(
    ("scopes", "private"),
    [
        (None, True),  # no header: fail closed
        (None, False),
        ("", True),
        ("public_repo", True),  # not enough for a private repository
        ("read:org, repo:status", True),
        ("read:org", False),
    ],
)
async def test_a_classic_token_without_the_needed_scope_is_refused(
    scopes: str | None, private: bool
) -> None:
    with pytest.raises(RepositoryAccessError) as raised:
        await read(scopes, private=private)
    assert raised.value.code == "github_required_permission_missing"
    assert "'repo' scope" in str(raised.value.advice) and CLASSIC not in str(raised.value.advice)
