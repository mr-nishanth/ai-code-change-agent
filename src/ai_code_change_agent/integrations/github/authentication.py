"""GitHub authentication: a fine-grained personal access token (PAT) read from Settings.

The token (GITHUB_PAT_TOKEN, a SecretStr) is the worker's only GitHub credential. It is used for
REST calls to the fixed host api.github.com only, as `Authorization: Bearer <token>` with the
GitHub JSON media type and a pinned API version. Access is bounded by what the token's owner
granted it on github.com (repository selection and permissions: Metadata read, Contents read and
write, Pull requests read and write); ACCA adds its own registry checks on top (ACTIVE repository,
project mapping, published profile) and re-reads the repository at the start of every operation.

The token lives only in this object's memory: it is never logged, rendered by repr, put in a URL,
an exception, an artifact or a subprocess, and never handed to the sandbox. There is no other
GitHub credential and no fallback: without a valid token the GitHub adapters are not built.
"""

from typing import NoReturn

import httpx
from pydantic import SecretStr

from ai_code_change_agent.core.config import GITHUB_PAT_RE
from ai_code_change_agent.integrations.github.http import API_BASE, classify

__all__ = ["API_BASE", "GitHubTokenAuth", "rate_limited", "valid_token"]

# The opaque registry access reference that names this credential (never the credential itself).
ACCESS_REFERENCE = "secret:github-pat"
HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "ai-code-change-agent",
}
INVALID_TOKEN = "github_token_invalid"  # noqa: S105 - a fixed failure code, not a credential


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
    return token is not None and GITHUB_PAT_RE.fullmatch(token.get_secret_value()) is not None


class GitHubTokenAuth:
    """The one GitHub authentication object of this process (built once in the composition root
    and shared by the baseline reader, the registration client and the publisher)."""

    __slots__ = ("_token",)

    def __init__(self, token: SecretStr) -> None:
        # Settings already validates GITHUB_PAT_TOKEN; re-checked here (defence in depth) because
        # this class is also built outside Settings (tests, future secret sources) and the value
        # becomes an HTTP header: a newline or a classic token must never get that far.
        if not valid_token(token):
            raise GitHubAuthError("github_token_config_invalid")
        self._token = token

    def __repr__(self) -> str:
        return "GitHubTokenAuth(...)"

    def __reduce__(self) -> NoReturn:
        raise TypeError("GitHubTokenAuth is never serialised")  # no checkpoint, artifact or copy

    def headers(self) -> dict[str, str]:
        """The request headers for one api.github.com call. Never for any other host."""
        return {**HEADERS, "Authorization": f"Bearer {self._token.get_secret_value()}"}
