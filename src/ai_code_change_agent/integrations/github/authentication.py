"""GitHub authentication: owner-scoped fine-grained personal access tokens (PATs) from Settings.

GitHub limits a fine-grained PAT to ONE resource owner (a user or one organisation), so ACCA keeps
one token per owner: `GitHubCredentials.for_owner(owner)` returns that owner's `GitHubTokenAuth`,
or fails closed with `github_owner_not_configured` before any request is sent. There is no
default token, no fallback to another owner's token and no global owner. Tokens come from
GITHUB_PAT_TOKENS (a JSON object owner -> token) and the legacy GITHUB_PAT_TOKEN, which is bound to
exactly the owner named by GITHUB_PAT_TOKEN_OWNER (required with it; never guessed from the token's
user, which for an organisation-owned token is not the resource owner).

Each token is used for REST calls to the fixed host api.github.com only, as
`Authorization: Bearer <token>` with the GitHub JSON media type and a pinned API version. Access is
bounded by what the owner granted it on github.com (repository selection and permissions:
Metadata read, Contents read and write, Pull requests read and write); ACCA re-reads the
repository live, by its immutable id, at the start of every operation.

Classic tokens (`ghp_`) are accepted only with GITHUB_ALLOW_CLASSIC_TOKENS=true. They have scopes
and no repository selection, so the live check requires the `repo` scope (`public_repo` for a
public repository).

Tokens live only in these objects' memory: never logged, rendered by repr, put in a URL, an
exception, an artifact, a job payload, a prompt or a subprocess, and never handed to the sandbox.
`CredentialProvider` is the small seam a future provider (for example GitHub App installation
tokens, out of scope) would implement.
"""

from collections.abc import Mapping
from typing import NoReturn, Protocol

import httpx
from pydantic import SecretStr

from ai_code_change_agent.core.config import GITHUB_CLASSIC_TOKEN_RE, github_token_allowed
from ai_code_change_agent.integrations.github.http import API_BASE, classify

__all__ = [
    "API_BASE",
    "CredentialProvider",
    "GitHubCredentials",
    "GitHubTokenAuth",
    "owner_key",
    "rate_limited",
    "valid_token",
]

HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "ai-code-change-agent",
}
INVALID_TOKEN = "github_token_invalid"  # noqa: S105 - a fixed failure code, not a credential
# No credential is configured for the repository's owner: refused before any request.
GITHUB_OWNER_NOT_CONFIGURED = "github_owner_not_configured"
# The owner's credential was refused by GitHub (401: expired, revoked or mistyped).
GITHUB_CREDENTIAL_INVALID = "github_credential_invalid"
# The same owner is configured twice (GITHUB_PAT_TOKENS and GITHUB_PAT_TOKEN_OWNER): a build-time
# configuration error (Settings refuses it first).
GITHUB_OWNER_CONFIGURED_TWICE = "github_owner_configured_twice"
GITHUB_OWNER_INVALID = "github_owner_invalid"


class GitHubAuthError(Exception):
    """A fixed failure code; never a token or a response body."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


# A response GitHub did give, with a status the caller does not expect (a non-rate-limit 403, 409,
# 410, 451, a 3xx...). Never a 5xx, a timeout or a transport failure (those are
# `provider_unavailable`/`provider_timeout`): a definite refusal, so it is not retried.
UNEXPECTED_RESPONSE = "provider_response_unexpected"


def rate_limited(response: httpx.Response) -> bool:
    """A primary or secondary rate limit (integrations/github/http.py `classify`)."""
    return classify(response, now=0.0) is not None


def valid_token(token: SecretStr | None, *, allow_classic: bool = False) -> bool:
    return token is not None and github_token_allowed(
        token.get_secret_value(), allow_classic=allow_classic
    )


def owner_key(owner: str) -> str:
    """The case-insensitive identity of a GitHub owner (GitHub logins are case-insensitive)."""
    return owner.strip().lower()


class GitHubTokenAuth:
    """One personal access token. Held by `GitHubCredentials`. A fine-grained PAT reaches one
    resource owner; a classic token (only with `allow_classic`) may be held for several."""

    __slots__ = ("_token",)

    def __init__(self, token: SecretStr, *, allow_classic: bool = False) -> None:
        # Settings already validates GITHUB_PAT_TOKEN; re-checked here (defence in depth) because
        # this class is also built outside Settings (tests, future secret sources) and the value
        # becomes an HTTP header: a newline or a disallowed token must never get that far.
        if not valid_token(token, allow_classic=allow_classic):
            raise GitHubAuthError("github_token_config_invalid")
        self._token = token

    def __repr__(self) -> str:
        return "GitHubTokenAuth(...)"

    def __reduce__(self) -> NoReturn:
        raise TypeError("GitHubTokenAuth is never serialised")  # no checkpoint, artifact or copy

    @property
    def classic(self) -> bool:
        """A classic token: scopes instead of a repository selection."""
        return GITHUB_CLASSIC_TOKEN_RE.fullmatch(self._token.get_secret_value()) is not None

    def headers(self) -> dict[str, str]:
        """The request headers for one api.github.com call. Never for any other host."""
        return {**HEADERS, "Authorization": f"Bearer {self._token.get_secret_value()}"}


class CredentialProvider(Protocol):
    """The authentication of one owner's repositories. Raises GitHubAuthError with a fixed code
    (`github_owner_not_configured` when the owner has no credential) and never sends a request
    for an owner it has no credential for."""

    async def for_owner(self, owner: str) -> GitHubTokenAuth: ...


class GitHubCredentials:
    """Owner-scoped PATs: owner (case-insensitive) -> GitHubTokenAuth. Immutable after build;
    every owner is configured explicitly (no discovery, no default)."""

    __slots__ = ("_by_owner",)

    def __init__(
        self,
        tokens: Mapping[str, GitHubTokenAuth] | None = None,
        *,
        legacy: GitHubTokenAuth | None = None,
        legacy_owner: str | None = None,
    ) -> None:
        by_owner: dict[str, GitHubTokenAuth] = {}
        for owner, auth in (tokens or {}).items():
            key = owner_key(owner)
            if not key or key in by_owner:
                raise GitHubAuthError(
                    GITHUB_OWNER_CONFIGURED_TWICE if key else GITHUB_OWNER_INVALID
                )
            by_owner[key] = auth
        if legacy is not None:
            key = owner_key(legacy_owner or "")
            if not key:  # the legacy token is bound to an explicit owner, never guessed
                raise GitHubAuthError(GITHUB_OWNER_INVALID)
            if key in by_owner:
                raise GitHubAuthError(GITHUB_OWNER_CONFIGURED_TWICE)
            by_owner[key] = legacy
        self._by_owner = by_owner

    def __repr__(self) -> str:
        return f"GitHubCredentials(owners={sorted(self._by_owner)!r})"

    def __reduce__(self) -> NoReturn:
        raise TypeError("GitHubCredentials is never serialised")

    @property
    def owners(self) -> tuple[str, ...]:
        """The owners with a credential (lower-cased)."""
        return tuple(sorted(self._by_owner))

    @property
    def empty(self) -> bool:
        return not self._by_owner

    def configured(self, owner: str) -> bool:
        """True when `owner` has a credential (no request is sent)."""
        return owner_key(owner) in self._by_owner

    async def for_owner(self, owner: str) -> GitHubTokenAuth:
        found = self._by_owner.get(owner_key(owner))
        if found is None:
            raise GitHubAuthError(GITHUB_OWNER_NOT_CONFIGURED)
        return found


def single_owner(owner: str, auth: GitHubTokenAuth) -> GitHubCredentials:
    """Credentials holding one owner's token (tests and one-owner tools)."""
    return GitHubCredentials({owner: auth})
