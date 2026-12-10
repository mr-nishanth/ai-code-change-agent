"""Classic personal access tokens (`ghp_`): accepted, then
usable only with the scope that allows pushing and opening a pull request."""

from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from ai_code_change_agent.application.git_providers.ports import RepositoryAccessError
from ai_code_change_agent.composition import build_github_auth
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.integrations.github.authentication import GitHubTokenAuth
from ai_code_change_agent.integrations.github.repositories import GitHubRepositoryClient
from tests.support.fake_github import later_policy
from tests.support.github_owners import TOKEN, repo

CLASSIC = "ghp_" + "a1B2" * 9


def settings(**kw: object) -> Settings:
    return Settings(_env_file=None, app_env="test", **kw)  # type: ignore[arg-type]


def test_a_classic_token_is_accepted() -> None:
    auth = build_github_auth(settings(app_github_token=CLASSIC))
    assert auth is not None and auth.classic


def test_the_credential_object_knows_which_kind_it_holds() -> None:
    assert GitHubTokenAuth(SecretStr(CLASSIC)).classic
    assert not GitHubTokenAuth(SecretStr(TOKEN)).classic


async def read(scopes: str | None, *, private: bool = True) -> Any:
    body = repo("acme/api", 7, private=private)

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/user/repos":
            return httpx.Response(200, json=[{"id": 7, "full_name": "acme/api"}])
        headers = {} if scopes is None else {"X-OAuth-Scopes": scopes}
        return httpx.Response(200, json=body, headers=headers)

    client = GitHubRepositoryClient(
        auth=GitHubTokenAuth(SecretStr(CLASSIC)),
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
