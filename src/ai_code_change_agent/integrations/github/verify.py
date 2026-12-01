"""Read-only verification of the GitHub fine-grained PAT (`ai-code-change github verify`).

GET requests only, to the fixed host api.github.com, with the same headers as every other GitHub
call: who the token belongs to, its expiry when GitHub reports one, every repository it can list,
and whether it can read given repositories. Nothing is ever written. Errors carry fixed codes;
the token never appears in a result, a message or a URL.
"""

from dataclasses import dataclass, field
from typing import Any

import httpx

from ai_code_change_agent.integrations.github.authentication import (
    INVALID_TOKEN,
    GitHubAuthError,
    GitHubTokenAuth,
    rate_limited,
)

API_BASE = "https://api.github.com"
API_HOST = "api.github.com"
EXPIRY_HEADER = "github-authentication-token-expiration"
MAX_PAGES = 50  # 5,000 repositories at 100 per page
FORBIDDEN = "github_access_forbidden"


@dataclass(frozen=True)
class RepositoryAccess:
    full_name: str
    private: bool
    default_branch: str
    permissions: dict[str, bool] = field(default_factory=dict)


@dataclass(frozen=True)
class ReadCheck:
    owner: str
    name: str
    status: int  # the HTTP status GitHub answered for GET /repos/{owner}/{name}

    @property
    def readable(self) -> bool:
        return self.status == 200

    @property
    def moved(self) -> bool:
        """A 3xx: the repository was renamed or transferred (redirects are never followed)."""
        return 300 <= self.status < 400

    @property
    def verdict(self) -> str:
        if self.readable:
            return "yes (200)"
        if self.moved:
            return f"moved ({self.status})"
        return f"no ({self.status})"


@dataclass(frozen=True)
class Identity:
    login: str
    expiry: str | None  # GitHub's expiry header value, None when not reported


class GitHubAccessVerifier:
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

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=API_BASE,
            transport=self._transport,
            timeout=self._timeout,
            follow_redirects=False,
        )

    async def _get(
        self, client: httpx.AsyncClient, url: str, params: dict[str, str] | None = None
    ) -> httpx.Response:
        try:
            response = await client.get(url, params=params, headers=self._auth.headers())
        except httpx.TimeoutException:
            raise GitHubAuthError("provider_timeout") from None
        except httpx.HTTPError:
            raise GitHubAuthError("provider_unavailable") from None
        if response.status_code == 401:
            raise GitHubAuthError(INVALID_TOKEN)
        if rate_limited(response):
            raise GitHubAuthError("provider_rate_limited")
        if response.status_code >= 500:
            raise GitHubAuthError("provider_unavailable")
        return response

    async def identity(self) -> Identity:
        async with self._client() as client:
            response = await self._get(client, "/user")
        if response.status_code == 403:
            raise GitHubAuthError(FORBIDDEN)
        body = _json(response) if response.status_code == 200 else None
        login = body.get("login") if isinstance(body, dict) else None
        if not isinstance(login, str) or not login:
            raise GitHubAuthError("provider_response_invalid")
        return Identity(login, response.headers.get(EXPIRY_HEADER))

    async def repositories(self) -> list[RepositoryAccess]:
        """Every repository GET /user/repos lists for the token, following pagination."""
        found: list[RepositoryAccess] = []
        params: dict[str, str] | None = {
            "affiliation": "owner,collaborator,organization_member",
            "per_page": "100",
        }
        url = "/user/repos"
        async with self._client() as client:
            for _ in range(MAX_PAGES):
                response = await self._get(client, url, params)
                if response.status_code == 403:
                    raise GitHubAuthError(FORBIDDEN)
                if response.status_code != 200:
                    raise GitHubAuthError("provider_response_unexpected")
                page = _json(response)
                if not isinstance(page, list):
                    raise GitHubAuthError("provider_response_invalid")
                found += [_repository(item) for item in page]
                following = response.links.get("next", {}).get("url")
                if not following:
                    return found
                try:
                    nxt = httpx.URL(following)
                except (httpx.InvalidURL, TypeError, ValueError):
                    raise GitHubAuthError("provider_response_invalid") from None
                if nxt.scheme != "https" or nxt.host != API_HOST or nxt.userinfo:
                    raise GitHubAuthError("provider_response_invalid")  # token stays on GitHub
                url, params = str(nxt), None
        raise GitHubAuthError("provider_response_too_large")

    async def can_read(self, targets: list[tuple[str, str]]) -> list[ReadCheck]:
        checks: list[ReadCheck] = []
        async with self._client() as client:
            for owner, name in targets:
                response = await self._get(client, f"/repos/{owner}/{name}")
                checks.append(ReadCheck(owner, name, response.status_code))
        return checks


def _json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        raise GitHubAuthError("provider_response_invalid") from None


def _repository(item: Any) -> RepositoryAccess:
    if not isinstance(item, dict) or not isinstance(item.get("full_name"), str):
        raise GitHubAuthError("provider_response_invalid")
    raw = item.get("permissions")
    perms = {str(k): bool(v) for k, v in raw.items()} if isinstance(raw, dict) else {}
    return RepositoryAccess(
        full_name=item["full_name"],
        private=item.get("private") is True,
        default_branch=str(item.get("default_branch") or ""),
        permissions=perms,
    )
