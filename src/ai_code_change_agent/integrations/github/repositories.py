"""Read-only repository checks with the worker's fine-grained PAT: `GET /repos/{owner}/{name}`.

* `read_repository` is the runtime live check (the RepositoryAccess port): the intake resolves a
  Story's `owner/repo` through it. GitHub answers 404 when the token was not granted that
  repository, so the token's selected repositories are the authorisation. Status mapping:
  401 GITHUB_AUTHENTICATION_FAILED, 403 GITHUB_ACCESS_DENIED, 429 or a rate-limited 403
  GITHUB_RATE_LIMITED (retryable, Retry-After honoured), 404 and any other refusal
  GITHUB_REPOSITORY_INACCESSIBLE, 5xx, timeouts, transport failures and unusable bodies
  GITHUB_UNAVAILABLE (retryable).
* `describe_repository` is the operator registration helper (`repositories register
  --from-provider`, legacy codes). It never activates, maps or profiles anything.

Every error is a fixed code: never the token, a header or a response body.
"""

import math
import re
from email.utils import parsedate_to_datetime

import httpx

from ai_code_change_agent.application.git_providers.ports import (
    ProviderRepositoryInfo,
    ProviderRepositoryState,
    RepositoryAccessError,
)
from ai_code_change_agent.domain.repositories.errors import ProviderMismatchError
from ai_code_change_agent.domain.repositories.target import valid_default_branch
from ai_code_change_agent.integrations.github.authentication import (
    ACCESS_REFERENCE,
    INVALID_TOKEN,
    GitHubTokenAuth,
    rate_limited,
)

API_BASE = "https://api.github.com"
PROVIDER = "github"  # the provider key (same as the baseline reader's PROVIDER_KEY)
_ASCII_SECONDS = re.compile(r"[0-9]{1,10}")  # never str.isdigit(): it accepts "²"
_OWNER_NAME = re.compile(r"[A-Za-z0-9_.-]{1,100}")
_MAX_RETRY_AFTER_SECONDS = 900.0

# Fixed codes of the live check (lowercase, like every other workflow code).
GITHUB_AUTHENTICATION_FAILED = "github_authentication_failed"
GITHUB_ACCESS_DENIED = "github_access_denied"
GITHUB_RATE_LIMITED = "github_rate_limited"
GITHUB_REPOSITORY_INACCESSIBLE = "github_repository_inaccessible"
GITHUB_UNAVAILABLE = "github_unavailable"
GITHUB_RETRYABLE_CODES = frozenset({GITHUB_RATE_LIMITED, GITHUB_UNAVAILABLE})
_SELECTION = (
    "fine-grained personal access token (GITHUB_PAT_TOKEN): its 'Repository access' must list "
    "this repository under 'Only select repositories', with Metadata read, Contents read and "
    "write, and Pull requests read and write"
)
ADVICE = {
    GITHUB_AUTHENTICATION_FAILED: "GitHub rejected ACCA's access token (expired, revoked or "
    "mistyped). An operator must issue a new fine-grained personal access token and set "
    "GITHUB_PAT_TOKEN.",
    GITHUB_ACCESS_DENIED: f"GitHub refused access to this repository. Check ACCA's {_SELECTION}; "
    "an organisation may also need to approve the token.",
    GITHUB_REPOSITORY_INACCESSIBLE: "The repository does not exist under this name or is not "
    f"granted to ACCA's token. Check the 'Repository: owner/repo' line, then ACCA's {_SELECTION}.",
    GITHUB_RATE_LIMITED: "GitHub's API rate limit was reached; the check is retried automatically.",
    GITHUB_UNAVAILABLE: "GitHub could not be reached or answered with an error; the check is "
    "retried automatically.",
}


def _error(code: str, retry_after_seconds: float | None = None) -> RepositoryAccessError:
    return RepositoryAccessError(
        code,
        retryable=code in GITHUB_RETRYABLE_CODES,
        retry_after_seconds=retry_after_seconds,
        advice=ADVICE[code],
    )


def retry_after_seconds(response: httpx.Response) -> float | None:
    """The wait a rate-limited response asks for: `Retry-After` (seconds), else the reset time
    of `x-ratelimit-reset` relative to the response's `Date`; capped, None when absent."""
    value = response.headers.get("retry-after", "").strip()
    if _ASCII_SECONDS.fullmatch(value):
        return min(float(value), _MAX_RETRY_AFTER_SECONDS)
    reset = response.headers.get("x-ratelimit-reset", "").strip()
    date = response.headers.get("date")
    if _ASCII_SECONDS.fullmatch(reset) and date:
        try:
            now = parsedate_to_datetime(date).timestamp()
        except (TypeError, ValueError):
            return None
        wait = int(reset) - now
        return min(float(math.ceil(wait)), _MAX_RETRY_AFTER_SECONDS) if wait > 0 else None
    return None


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

    async def _get(self, owner: str, name: str) -> httpx.Response:
        """One `GET /repos/{owner}/{name}` (no redirects followed); httpx errors propagate."""
        async with httpx.AsyncClient(
            base_url=API_BASE,
            transport=self._transport,
            timeout=self._timeout,
            follow_redirects=False,
        ) as client:
            return await client.get(f"/repos/{owner}/{name}", headers=self._auth.headers())

    async def read_repository(self, *, owner: str, name: str) -> ProviderRepositoryState:
        """The live check (RepositoryAccess port). Owner and name must already be validated
        Story references; checked again here because they become a URL path."""
        if not (_OWNER_NAME.fullmatch(owner) and _OWNER_NAME.fullmatch(name)) or {
            owner,
            name,
        } & {".", ".."}:
            raise _error(GITHUB_REPOSITORY_INACCESSIBLE)
        try:
            response = await self._get(owner, name)
        except httpx.HTTPError:  # timeouts and transport failures
            raise _error(GITHUB_UNAVAILABLE) from None
        if response.status_code == 401:
            raise _error(GITHUB_AUTHENTICATION_FAILED)
        if rate_limited(response):
            raise _error(GITHUB_RATE_LIMITED, retry_after_seconds(response))
        if response.status_code >= 500:
            raise _error(GITHUB_UNAVAILABLE)
        if response.status_code == 403:
            raise _error(GITHUB_ACCESS_DENIED)
        if response.status_code != 200:  # 404, a 301 for a renamed repository, 410, 451...
            raise _error(GITHUB_REPOSITORY_INACCESSIBLE)
        try:
            body = response.json()
            full_owner, full_name = str(body["full_name"]).split("/", 1)
            language = body.get("language")
            repository_id = body["id"]
            if (
                not isinstance(repository_id, int)
                or isinstance(repository_id, bool)
                or repository_id < 1
                or not valid_default_branch(str(body["default_branch"]))
            ):
                raise ValueError("malformed repository")
            state = ProviderRepositoryState(
                provider=PROVIDER,
                provider_repository_id=str(repository_id),
                owner=full_owner,
                name=full_name,
                default_branch=str(body["default_branch"]),
                archived=body.get("archived") is not False or body.get("disabled") is True,
                primary_language=language if isinstance(language, str) and language else None,
            )
        except (ValueError, KeyError, TypeError, AttributeError):
            raise _error(GITHUB_UNAVAILABLE) from None  # a proxy or maintenance page
        if state.owner.lower() != owner.lower() or state.name.lower() != name.lower():
            raise _error(GITHUB_REPOSITORY_INACCESSIBLE)  # another account answered, or renamed
        return state

    async def describe_repository(
        self, *, owner: str, name: str, access_reference: str
    ) -> ProviderRepositoryInfo:
        if access_reference != ACCESS_REFERENCE:
            raise ProviderMismatchError("access_reference_not_this_credential")
        if not (_OWNER_NAME.fullmatch(owner) and _OWNER_NAME.fullmatch(name)):
            raise ProviderMismatchError("provider_identity_mismatch")
        try:
            response = await self._get(owner, name)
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
