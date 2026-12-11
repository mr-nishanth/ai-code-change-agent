"""GitHub authentication: one personal access token, APP_GITHUB_TOKEN, for every repository.

The token is used for REST calls to the fixed host api.github.com only, as
`Authorization: Bearer <token>` with the GitHub JSON media type and a pinned API version. Access is
bounded by what the token was granted on github.com; ACCA re-reads the repository live, by its
immutable id, at the start of every operation.

A fine-grained token (`github_pat_`, recommended) reaches the repositories selected for one
resource owner, with Metadata read, Contents read and write and Pull requests read and write. A
classic token (`ghp_`) has scopes and no repository selection, so the live check requires the
`repo` scope (`public_repo` for a public repository); it is needed when repositories sit under
several owners.

The token lives only in this object's memory: never logged, rendered by repr, put in a URL, an
exception, an artifact, a job payload, a prompt or a subprocess, and never handed to a container.
"""

from typing import NoReturn

import httpx
from pydantic import SecretStr

from ai_code_change_agent.core.config import GITHUB_CLASSIC_TOKEN_RE, valid_github_token
from ai_code_change_agent.integrations.github.http import API_BASE, classify

__all__ = [
    "API_BASE",
    "GitHubTokenAuth",
    "rate_limited",
    "valid_token",
]

HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "ai-code-change-agent",
}
INVALID_TOKEN = "github_token_invalid"  # noqa: S105 - a fixed failure code, not a credential
# No token is configured: refused before any request.
GITHUB_NOT_CONFIGURED = "github_not_configured"
# GitHub refused the token (401: expired, revoked or mistyped).
GITHUB_CREDENTIAL_INVALID = "github_credential_invalid"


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


def valid_token(token: SecretStr | None) -> bool:
    return token is not None and valid_github_token(token.get_secret_value())


class GitHubTokenAuth:
    """The personal access token."""

    __slots__ = ("_token",)

    def __init__(self, token: SecretStr) -> None:
        # Settings already validates APP_GITHUB_TOKEN; re-checked here (defence in depth) because
        # this class is also built outside Settings (tests, future secret sources) and the value
        # becomes an HTTP header: a newline or any other shape must never get that far.
        if not valid_token(token):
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
