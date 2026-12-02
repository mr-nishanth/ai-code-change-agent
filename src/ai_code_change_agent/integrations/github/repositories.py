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
import time
from datetime import datetime

import httpx

from ai_code_change_agent.application.git_providers.ports import (
    ProviderRepositoryInfo,
    ProviderRepositoryState,
    RepositoryAccessError,
)
from ai_code_change_agent.domain.repositories.errors import ProviderMismatchError
from ai_code_change_agent.domain.repositories.selection import (
    REPOSITORY_IDENTITY_CHANGED,
    RepositorySelectionError,
    parse_reference,
)
from ai_code_change_agent.domain.repositories.target import valid_default_branch
from ai_code_change_agent.integrations.github.authentication import (
    ACCESS_REFERENCE,
    API_BASE,
    INVALID_TOKEN,
    UNEXPECTED_RESPONSE,
    GitHubTokenAuth,
    rate_limited,
)
from ai_code_change_agent.integrations.github.http import (
    GITHUB_REQUEST_BUDGET_EXCEEDED,
    GitHubRateLimitedError,
    GitHubRequestBudgetError,
    GitHubRequestPolicy,
    classify,
    http_date_epoch,
    response_message,
)

PROVIDER = "github"  # the provider key (same as the baseline reader's PROVIDER_KEY)
_OWNER_NAME = re.compile(r"[A-Za-z0-9_.-]{1,100}")
_MOVED = re.compile(r"/repositories/([0-9]{1,20})")
_SECONDS = re.compile(r"[0-9]{1,10}")  # ASCII only: str.isdigit() accepts "²"
_MAX_RETRY_AFTER_SECONDS = 900.0

# Fixed codes of the live check (lowercase, like every other workflow code).
GITHUB_AUTHENTICATION_FAILED = "github_authentication_failed"
GITHUB_ACCESS_DENIED = "github_access_denied"
GITHUB_RATE_LIMITED = "github_rate_limited"
GITHUB_REPOSITORY_INACCESSIBLE = "github_repository_inaccessible"
GITHUB_UNAVAILABLE = "github_unavailable"
GITHUB_REQUIRED_PERMISSION_MISSING = "github_required_permission_missing"
PROVIDER_RESPONSE_UNEXPECTED = UNEXPECTED_RESPONSE  # "provider_response_unexpected": terminal
REPOSITORY_EMPTY = "repository_empty"
GITHUB_RETRYABLE_CODES = frozenset({GITHUB_RATE_LIMITED, GITHUB_UNAVAILABLE})
_SELECTION = (
    "fine-grained personal access token (GITHUB_PAT_TOKEN): its 'Repository access' must list "
    "this repository under 'Only select repositories', with Metadata read, Contents read and "
    "write, and Pull requests read and write"
)
SSO_ADVICE = (
    "GitHub refused the token for this organisation: the organisation enforces SAML single "
    "sign-on or must approve fine-grained personal access tokens. An organisation owner must "
    "approve ACCA's token (Organisation settings > Personal access tokens > Pending requests), "
    "or the token owner must authorise it for SSO; then file the Story again."
)
ADVICE = {
    GITHUB_AUTHENTICATION_FAILED: "GitHub rejected ACCA's access token (expired, revoked or "
    "mistyped). An operator must issue a new fine-grained personal access token and set "
    "GITHUB_PAT_TOKEN.",
    GITHUB_ACCESS_DENIED: f"GitHub refused access to this repository. Check ACCA's {_SELECTION}; "
    "an organisation may also need to approve the token.",
    GITHUB_REQUIRED_PERMISSION_MISSING: "GitHub answered 'Resource not accessible by personal "
    f"access token': the token lacks a repository permission. Check ACCA's {_SELECTION}.",
    GITHUB_REPOSITORY_INACCESSIBLE: "The repository does not exist under this name or is not "
    f"granted to ACCA's token (GitHub answers the same for both). Check the 'Repository: "
    f"owner/repo' line, then ACCA's {_SELECTION}.",
    GITHUB_RATE_LIMITED: "GitHub's API rate limit for ACCA's token was reached; the check is "
    "retried automatically after the limit resets.",
    GITHUB_UNAVAILABLE: "GitHub could not be reached (timeout, DNS, TLS or connection error) or "
    "answered with a server error; the check is retried automatically.",
    REPOSITORY_IDENTITY_CHANGED: "The repository was renamed or transferred: GitHub redirects "
    "this name to another repository. ACCA never follows a redirect to another name; write the "
    "repository's current owner/name in the Story and file it again.",
    PROVIDER_RESPONSE_UNEXPECTED: "GitHub (or a proxy in between) answered with a response ACCA "
    "cannot use (an unexpected status, an HTML page, truncated JSON or missing fields). An "
    "operator should check the network path to api.github.com.",
    GITHUB_REQUEST_BUDGET_EXCEEDED: "This job sent as many GitHub requests as one job may "
    "(ACCA_GITHUB_MAX_REQUESTS_PER_JOB). An operator should check why, or raise the limit.",
    REPOSITORY_EMPTY: "The repository is empty (no default branch or no commit). Push an initial "
    "commit to its default branch, then file the Story again.",
}
_STATUS_ADVICE = {
    410: "GitHub reports the repository as gone (HTTP 410: deleted). Name an existing repository.",
    451: "GitHub blocks access to this repository for legal reasons (HTTP 451). Name another "
    "repository.",
}


def _error(
    code: str,
    retry_after_seconds: float | None = None,
    *,
    advice: str | None = None,
    reset_at: datetime | None = None,
    hint: str = "",
) -> RepositoryAccessError:
    return RepositoryAccessError(
        code,
        retryable=code in GITHUB_RETRYABLE_CODES,
        retry_after_seconds=retry_after_seconds,
        advice=advice or ADVICE[code],
        reset_at=reset_at,
        hint=hint,
    )


def retry_after_seconds(response: httpx.Response) -> float | None:
    """The wait (seconds, no jitter) a rate-limited response names: `Retry-After` (seconds or an
    HTTP date), else `x-ratelimit-reset` measured against the response's `Date`; capped at
    900 s. None when the response is no rate limit or names no usable wait."""
    if classify(response, now=0.0, rand=lambda: 0.0) is None:
        return None
    raw = response.headers.get("retry-after", "").strip()
    server_now = http_date_epoch(response.headers.get("date"))
    wait: float | None = None
    if _SECONDS.fullmatch(raw):
        wait = float(int(raw))
    elif raw and (when := http_date_epoch(raw)) is not None:
        wait = when - (server_now if server_now is not None else time.time())
    elif not raw:
        reset = response.headers.get("x-ratelimit-reset", "").strip()
        if _SECONDS.fullmatch(reset) and server_now is not None:
            wait = int(reset) - server_now
    if wait is None or wait <= 0:
        return None
    return min(float(math.ceil(wait)), _MAX_RETRY_AFTER_SECONDS)


_MAX_METADATA_BYTES = 1024 * 1024  # a repository's metadata is a few KiB, whatever its size


def _body(response: httpx.Response) -> dict[str, object]:
    if len(response.content) > _MAX_METADATA_BYTES:
        raise _error(PROVIDER_RESPONSE_UNEXPECTED)
    try:
        body = response.json()
    except (ValueError, UnicodeDecodeError):
        raise _error(PROVIDER_RESPONSE_UNEXPECTED) from None
    if not isinstance(body, dict):
        raise _error(PROVIDER_RESPONSE_UNEXPECTED)
    return body


class GitHubRepositoryClient:
    def __init__(
        self,
        *,
        auth: GitHubTokenAuth,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_seconds: float = 15.0,
        policy: GitHubRequestPolicy | None = None,
    ) -> None:
        self._auth = auth
        self._transport = transport
        self._timeout = httpx.Timeout(timeout_seconds, connect=5.0)
        self._policy = policy or GitHubRequestPolicy()

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=API_BASE,
            transport=self._transport,
            timeout=self._timeout,
            follow_redirects=False,
        )

    async def _get(self, owner: str, name: str) -> httpx.Response:
        """One `GET /repos/{owner}/{name}` (no redirects followed); httpx errors propagate."""
        async with self._client() as client:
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
            async with self._client() as client:
                response = await self._policy.send(
                    client, "GET", f"/repos/{owner}/{name}", headers=self._auth.headers()
                )
                status = response.status_code
                if status in (301, 302, 307, 308):
                    raise _error(
                        REPOSITORY_IDENTITY_CHANGED, hint=await self._moved_to(client, response)
                    )
        except GitHubRateLimitedError as exc:
            raise _error(
                GITHUB_RATE_LIMITED, exc.retry_after_seconds, reset_at=exc.reset_at
            ) from None
        except GitHubRequestBudgetError:
            raise _error(GITHUB_REQUEST_BUDGET_EXCEEDED) from None
        except httpx.HTTPError:  # timeouts, DNS, TLS and transport failures (after retries)
            raise _error(GITHUB_UNAVAILABLE) from None
        if status == 401:
            raise _error(GITHUB_AUTHENTICATION_FAILED)
        if status >= 500:
            raise _error(GITHUB_UNAVAILABLE)
        if status == 403:
            raise _forbidden(response)
        if status in (404, 410, 451):  # 404: missing and not granted look the same, by design
            raise _error(GITHUB_REPOSITORY_INACCESSIBLE, advice=_STATUS_ADVICE.get(status))
        if status != 200:  # 422, other 4xx, 1xx/2xx oddities
            raise _error(PROVIDER_RESPONSE_UNEXPECTED)
        body = _body(response)
        state = _state(body)
        if state.owner.lower() != owner.lower() or state.name.lower() != name.lower():
            # GitHub answered for another repository than the one asked for (never followed)
            raise _error(REPOSITORY_IDENTITY_CHANGED, hint=_safe_name(body.get("full_name")))
        return state

    async def _moved_to(self, client: httpx.AsyncClient, response: httpx.Response) -> str:
        """The new owner/name of a renamed or transferred repository, for the Jira hint only: one
        read of the id GitHub redirects to (never followed further, never used as a target)."""
        try:
            location = httpx.URL(response.headers.get("location", ""))
        except (httpx.InvalidURL, TypeError, ValueError):
            return ""
        moved = _MOVED.fullmatch(location.path)
        if location.scheme != "https" or location.host != "api.github.com" or moved is None:
            return ""
        try:
            answer = await self._policy.send(
                client, "GET", f"/repositories/{moved.group(1)}", headers=self._auth.headers()
            )
        except (httpx.HTTPError, GitHubRateLimitedError, GitHubRequestBudgetError):
            return ""
        if answer.status_code != 200:
            return ""
        try:
            body = answer.json()
        except (ValueError, UnicodeDecodeError):
            return ""
        return _safe_name(body.get("full_name") if isinstance(body, dict) else None)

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


def _safe_name(value: object) -> str:
    """A validated owner/name for a Jira hint, or '' (never an arbitrary provider string)."""
    if not isinstance(value, str):
        return ""
    try:
        return parse_reference(value).full_name
    except RepositorySelectionError:
        return ""


def _forbidden(response: httpx.Response) -> RepositoryAccessError:
    """A 403 that is not a rate limit: organisation SSO or token approval, a missing token
    permission, or a plain refusal (each with what to fix)."""
    message = response_message(response)
    sso = response.headers.get("x-github-sso", "")
    if sso or "saml" in message or "single sign-on" in message or "approv" in message:
        return _error(GITHUB_ACCESS_DENIED, advice=SSO_ADVICE, hint="organisation SSO or approval")
    if "resource not accessible by personal access token" in message:
        return _error(GITHUB_REQUIRED_PERMISSION_MISSING)
    return _error(GITHUB_ACCESS_DENIED)


def _state(body: dict[str, object]) -> ProviderRepositoryState:
    """The repository fields ACCA relies on; anything missing or malformed is unexpected (a
    proxy page, a truncated body or a schema change), never guessed."""
    try:
        full_owner, full_name = str(body["full_name"]).split("/", 1)
        repository_id = body["id"]
        permissions = body["permissions"]
        language = body.get("language")
        branch = body.get("default_branch")
        if (
            not isinstance(repository_id, int)
            or isinstance(repository_id, bool)
            or repository_id < 1
            or not isinstance(permissions, dict)
            or not isinstance(body.get("archived"), bool)
        ):
            raise ValueError("malformed repository")
    except (ValueError, KeyError, TypeError, AttributeError):
        raise _error(PROVIDER_RESPONSE_UNEXPECTED) from None
    if branch is None or branch == "":
        raise _error(REPOSITORY_EMPTY)  # GitHub names no default branch: nothing to branch from
    if not isinstance(branch, str) or not valid_default_branch(branch):
        raise _error(PROVIDER_RESPONSE_UNEXPECTED)
    if permissions.get("pull") is False:
        raise _error(GITHUB_ACCESS_DENIED)
    return ProviderRepositoryState(
        provider=PROVIDER,
        provider_repository_id=str(repository_id),
        owner=full_owner,
        name=full_name,
        default_branch=branch,
        archived=body.get("archived") is True,
        disabled=body.get("disabled") is True,
        primary_language=language if isinstance(language, str) and language else None,
        fork=body.get("fork") is True,
    )
