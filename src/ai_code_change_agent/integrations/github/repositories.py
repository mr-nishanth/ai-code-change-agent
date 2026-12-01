"""Read-only registry helper: describes a repository the GitHub token can reach, by owner/name.

Used only by operator registration (`repositories register`, also with `--from-provider`). It
reads `GET /repos/{owner}/{name}` with the worker's fine-grained PAT: GitHub answers 404 when the
token was not granted that repository. It never activates, maps or profiles anything; the registry
service stores the repository DISABLED.
"""

import re

import httpx

from ai_code_change_agent.application.git_providers.ports import ProviderRepositoryInfo
from ai_code_change_agent.domain.repositories.errors import ProviderMismatchError
from ai_code_change_agent.integrations.github.authentication import (
    ACCESS_REFERENCE,
    INVALID_TOKEN,
    GitHubTokenAuth,
    rate_limited,
)

API_BASE = "https://api.github.com"
_OWNER_NAME = re.compile(r"[A-Za-z0-9_.-]{1,100}")


class GitHubRepositoryClient:
    def __init__(
        self,
        *,
        auth: GitHubTokenAuth,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_seconds: float = 15.0,
    ) -> None:
        self._auth = auth
        self._transport = transport
        self._timeout = httpx.Timeout(timeout_seconds, connect=5.0)

    async def describe_repository(
        self, *, owner: str, name: str, access_reference: str
    ) -> ProviderRepositoryInfo:
        if access_reference != ACCESS_REFERENCE:
            raise ProviderMismatchError("access_reference_not_this_credential")
        if not (_OWNER_NAME.fullmatch(owner) and _OWNER_NAME.fullmatch(name)):
            raise ProviderMismatchError("provider_identity_mismatch")
        async with httpx.AsyncClient(
            base_url=API_BASE,
            transport=self._transport,
            timeout=self._timeout,
            follow_redirects=False,
        ) as client:
            try:
                response = await client.get(f"/repos/{owner}/{name}", headers=self._auth.headers())
            except httpx.TimeoutException:
                raise ProviderMismatchError("provider_timeout") from None
            except httpx.HTTPError:
                raise ProviderMismatchError("provider_unavailable") from None
        if response.status_code == 401:
            raise ProviderMismatchError(INVALID_TOKEN)
        if rate_limited(response):
            raise ProviderMismatchError("provider_rate_limited")
        if response.status_code >= 500:
            raise ProviderMismatchError("provider_unavailable")
        if response.status_code != 200:
            raise ProviderMismatchError("repository_inaccessible")
        try:
            body = response.json()
            full_owner, full_name = str(body["full_name"]).split("/", 1)
            info = ProviderRepositoryInfo(
                provider_repository_id=str(int(body["id"])),
                owner=full_owner,
                name=full_name,
                default_branch=str(body["default_branch"]),
            )
            archived = body.get("archived") is not False or body.get("disabled") is True
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ProviderMismatchError("provider_response_invalid") from None
        if info.owner.lower() != owner.lower() or info.name.lower() != name.lower():
            raise ProviderMismatchError("provider_identity_mismatch")  # other account or renamed
        if archived:
            raise ProviderMismatchError("repository_archived")
        return info
