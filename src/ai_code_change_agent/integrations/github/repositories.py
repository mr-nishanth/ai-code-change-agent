"""Read-only repository checks with the owner's fine-grained PAT: `GET /repos/{owner}/{name}`.

`read_repository` is the runtime live check (the RepositoryAccess port): the intake resolves each
selected `owner/repo` through it. The credential is chosen by the repository's owner
(`CredentialProvider.for_owner`); an owner without one is refused as
`github_owner_not_configured` before any request. A private repository the token was not granted
answers 404. A PUBLIC repository is readable by any token, so for a repository that is not private
the owner's token must also list it in `GET /user/repos` (paginated, read once per owner per job):
absent from a list read in full is `repository_not_accessible`; a list that cannot be read fails
closed (`github_grant_unverifiable`, or the retryable rate-limit/outage codes). Whether
`/user/repos` lists exactly a fine-grained token's selection is LIVE_ENVIRONMENT_UNVERIFIED.

Status mapping: 401 `github_credential_invalid`, 403 `github_access_denied` (SSO or approval
advice when GitHub hints at it: heuristic), 429 or a rate-limited 403 `github_rate_limited`
(retryable, Retry-After honoured), 404 and other refusals `repository_not_accessible` (missing
and not granted look the same, by GitHub's design), 5xx, timeouts, transport failures
`github_unavailable` (retryable).

Every error is a fixed code: never the token, a header or a response body.
"""

import math
import re
import time
from datetime import datetime

import httpx

from ai_code_change_agent.application.git_providers.ports import (
    ProviderRepositoryState,
    RepositoryAccessError,
)
from ai_code_change_agent.domain.repositories.selection import (
    REPOSITORY_IDENTITY_CHANGED,
    RepositorySelectionError,
    parse_reference,
)
from ai_code_change_agent.domain.repositories.target import valid_default_branch
from ai_code_change_agent.integrations.github.authentication import (
    API_BASE,
    GITHUB_CREDENTIAL_INVALID,
    GITHUB_OWNER_CONFIGURED_TWICE,
    GITHUB_OWNER_NOT_CONFIGURED,
    UNEXPECTED_RESPONSE,
    CredentialProvider,
    GitHubAuthError,
    GitHubTokenAuth,
)
from ai_code_change_agent.integrations.github.http import (
    GITHUB_REQUEST_BUDGET_EXCEEDED,
    GitHubRateLimitedError,
    GitHubRequestBudgetError,
    GitHubRequestPolicy,
    classify,
    http_date_epoch,
    job_grants,
    response_message,
)

PROVIDER = "github"  # the provider key (same as the baseline reader's PROVIDER_KEY)
_OWNER_NAME = re.compile(r"[A-Za-z0-9_.-]{1,100}")
_MOVED = re.compile(r"/repositories/([0-9]{1,20})")
_SECONDS = re.compile(r"[0-9]{1,10}")  # ASCII only: str.isdigit() accepts "²"
_MAX_RETRY_AFTER_SECONDS = 900.0

# Fixed codes of the live check (lowercase, like every other workflow code).
GITHUB_ACCESS_DENIED = "github_access_denied"
GITHUB_RATE_LIMITED = "github_rate_limited"
REPOSITORY_NOT_ACCESSIBLE = "repository_not_accessible"  # 404, or a public repo not granted
GITHUB_GRANT_UNVERIFIABLE = "github_grant_unverifiable"  # the token's grant list is unreadable
_MAX_GRANT_PAGES = 100  # 100 x 100 repositories; more is refused, never truncated
GITHUB_UNAVAILABLE = "github_unavailable"
GITHUB_REQUIRED_PERMISSION_MISSING = "github_required_permission_missing"
GITHUB_PUSH_PERMISSION_MISSING = "github_push_permission_missing"  # permissions.push is false
PROVIDER_RESPONSE_UNEXPECTED = UNEXPECTED_RESPONSE  # "provider_response_unexpected": terminal
REPOSITORY_EMPTY = "repository_empty"
GITHUB_RETRYABLE_CODES = frozenset({GITHUB_RATE_LIMITED, GITHUB_UNAVAILABLE})
_SELECTION = (
    "fine-grained personal access token for this repository's owner (GITHUB_PAT_TOKENS): its "
    "'Repository access' must list this repository under 'Only select repositories', with "
    "Metadata read, Contents read and write, and Pull requests read and write"
)
_CLASSIC_SCOPE_ADVICE = (
    "ACCA's classic GitHub token for this repository's owner lacks the 'repo' scope "
    "('public_repo' is enough for a public repository). An operator must issue a token with it."
)
SSO_ADVICE = (
    "GitHub refused the token for this organisation: the organisation enforces SAML single "
    "sign-on or must approve fine-grained personal access tokens. An organisation owner must "
    "approve ACCA's token (Organisation settings > Personal access tokens > Pending requests), "
    "or the token owner must authorise it for SSO; then file the issue again."
)
ADVICE = {
    GITHUB_OWNER_NOT_CONFIGURED: "ACCA has no GitHub credential for this repository's owner. An "
    "operator must add a fine-grained personal access token created for that owner to "
    'GITHUB_PAT_TOKENS ({"owner": "github_pat_..."}); ACCA never uses another owner\'s token.',
    GITHUB_OWNER_CONFIGURED_TWICE: "The same GitHub owner has two credentials (GITHUB_PAT_TOKENS "
    "and GITHUB_PAT_TOKEN's owner); ACCA never picks one. An operator must keep exactly one.",
    GITHUB_GRANT_UNVERIFIABLE: "ACCA could not read the list of repositories the owner's token "
    "was granted (GET /user/repos), so it cannot prove this public repository is in the token's "
    "selection. An operator should check the token (organisation approval, SSO) and file the "
    "issue again.",
    GITHUB_CREDENTIAL_INVALID: "GitHub rejected the access token for this repository's owner "
    "(expired, revoked or mistyped). An operator must issue a new fine-grained personal access "
    "token for that owner and update GITHUB_PAT_TOKENS (or GITHUB_PAT_TOKEN).",
    GITHUB_PUSH_PERMISSION_MISSING: "GitHub reports no write (push) permission on this repository "
    "for the owner's token user, so ACCA could not publish a branch. Grant write access, then "
    "file the issue again.",
    GITHUB_ACCESS_DENIED: f"GitHub refused access to this repository. Check ACCA's {_SELECTION}; "
    "an organisation may also need to approve the token.",
    GITHUB_REQUIRED_PERMISSION_MISSING: "GitHub answered 'Resource not accessible by personal "
    f"access token': the token lacks a repository permission. Check ACCA's {_SELECTION}.",
    REPOSITORY_NOT_ACCESSIBLE: "The repository does not exist under this name or is not "
    f"granted to the owner's token (GitHub answers the same for both). Check the keyword's "
    f"repository mapping, then ACCA's {_SELECTION}.",
    GITHUB_RATE_LIMITED: "GitHub's API rate limit for ACCA's token was reached; the check is "
    "retried automatically after the limit resets.",
    GITHUB_UNAVAILABLE: "GitHub could not be reached (timeout, DNS, TLS or connection error) or "
    "answered with a server error; the check is retried automatically.",
    REPOSITORY_IDENTITY_CHANGED: "The repository was renamed or transferred: GitHub redirects "
    "this name to another repository. ACCA never follows a redirect to another name; update the "
    "keyword's repository mapping to the current owner/name and file the issue again.",
    PROVIDER_RESPONSE_UNEXPECTED: "GitHub (or a proxy in between) answered with a response ACCA "
    "cannot use (an unexpected status, an HTML page, truncated JSON or missing fields). An "
    "operator should check the network path to api.github.com.",
    GITHUB_REQUEST_BUDGET_EXCEEDED: "This job sent as many GitHub requests as one job may "
    "(ACCA_GITHUB_MAX_REQUESTS_PER_JOB). An operator should check why, or raise the limit.",
    REPOSITORY_EMPTY: "The repository is empty (no default branch or no commit). Push an initial "
    "commit to its default branch, then file the issue again.",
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
        credentials: CredentialProvider,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_seconds: float = 15.0,
        policy: GitHubRequestPolicy | None = None,
    ) -> None:
        self._credentials = credentials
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

    async def read_repository(self, *, owner: str, name: str) -> ProviderRepositoryState:
        """The live check (RepositoryAccess port). Owner and name must already be validated
        Story references; checked again here because they become a URL path."""
        if not (_OWNER_NAME.fullmatch(owner) and _OWNER_NAME.fullmatch(name)) or {
            owner,
            name,
        } & {".", ".."}:
            raise _error(REPOSITORY_NOT_ACCESSIBLE)
        auth = await credential(self._credentials, owner)  # before any request to the repository
        try:
            async with self._client() as client:
                response = await self._policy.send(
                    client, "GET", f"/repos/{owner}/{name}", headers=auth.headers()
                )
                status = response.status_code
                if status in (301, 302, 307, 308):
                    raise _error(
                        REPOSITORY_IDENTITY_CHANGED,
                        hint=await self._moved_to(client, response, auth),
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
            raise _error(GITHUB_CREDENTIAL_INVALID)
        if status >= 500:
            raise _error(GITHUB_UNAVAILABLE)
        if status == 403:
            raise _forbidden(response)
        if status in (404, 410, 451):  # 404: missing and not granted look the same, by design
            raise _error(REPOSITORY_NOT_ACCESSIBLE, advice=_STATUS_ADVICE.get(status))
        if status != 200:  # 422, other 4xx, 1xx/2xx oddities
            raise _error(PROVIDER_RESPONSE_UNEXPECTED)
        body = _body(response)
        state = _state(body)
        if auth.classic:
            _require_scope(response, public=state.private is False)
        if state.owner.lower() != owner.lower() or state.name.lower() != name.lower():
            # GitHub answered for another repository than the one asked for (never followed)
            raise _error(REPOSITORY_IDENTITY_CHANGED, hint=_safe_name(body.get("full_name")))
        if state.private is not True:  # public: readable by any token, so prove the grant
            granted = await self._granted(owner, auth)
            if int(state.provider_repository_id) not in granted:
                raise _error(
                    REPOSITORY_NOT_ACCESSIBLE,
                    advice="The repository is public but not in the owner's token's 'Only select "
                    f"repositories' list. Add it there. Check ACCA's {_SELECTION}.",
                    hint="public, not granted",
                )
        return state

    async def _granted(self, owner: str, auth: GitHubTokenAuth) -> frozenset[int]:
        """The ids of every repository the owner's token lists (`GET /user/repos`, all pages),
        cached per owner for the current job. Fails closed: never a partial list."""
        cache = job_grants()
        key = owner.lower()
        if cache is not None and key in cache:
            return cache[key]
        ids: set[int] = set()
        try:
            async with self._client() as client:
                for page in range(1, _MAX_GRANT_PAGES + 1):
                    response = await self._policy.send(
                        client,
                        "GET",
                        "/user/repos",
                        headers=auth.headers(),
                        params={"per_page": "100", "page": str(page)},
                    )
                    status = response.status_code
                    if status == 401:
                        raise _error(GITHUB_CREDENTIAL_INVALID)
                    if status >= 500:
                        raise _error(GITHUB_UNAVAILABLE)
                    if status != 200:
                        raise _error(GITHUB_GRANT_UNVERIFIABLE)
                    items = _grant_page(response)
                    ids.update(items)
                    if len(items) < 100:
                        break
                else:
                    raise _error(GITHUB_GRANT_UNVERIFIABLE)  # too many to read in full
        except GitHubRateLimitedError as exc:
            raise _error(
                GITHUB_RATE_LIMITED, exc.retry_after_seconds, reset_at=exc.reset_at
            ) from None
        except GitHubRequestBudgetError:
            raise _error(GITHUB_REQUEST_BUDGET_EXCEEDED) from None
        except httpx.HTTPError:
            raise _error(GITHUB_UNAVAILABLE) from None
        found = frozenset(ids)
        if cache is not None:
            cache[key] = found
        return found

    async def _moved_to(
        self, client: httpx.AsyncClient, response: httpx.Response, auth: GitHubTokenAuth
    ) -> str:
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
                client, "GET", f"/repositories/{moved.group(1)}", headers=auth.headers()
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


async def credential(credentials: CredentialProvider, owner: str) -> GitHubTokenAuth:
    """The owner's credential, or the fixed RepositoryAccessError (never another owner's token)."""
    try:
        return await credentials.for_owner(owner)
    except GitHubAuthError as exc:
        code = exc.code if exc.code in ADVICE else GITHUB_OWNER_NOT_CONFIGURED
        raise _error(code, hint=f"owner {owner}") from None


def _grant_page(response: httpx.Response) -> list[int]:
    """The repository ids of one `GET /user/repos` page; anything malformed fails closed."""
    if len(response.content) > 8 * _MAX_METADATA_BYTES:
        raise _error(GITHUB_GRANT_UNVERIFIABLE)
    try:
        body = response.json()
    except (ValueError, UnicodeDecodeError):
        raise _error(GITHUB_GRANT_UNVERIFIABLE) from None
    if not isinstance(body, list):
        raise _error(GITHUB_GRANT_UNVERIFIABLE)
    ids: list[int] = []
    for item in body:
        value = item.get("id") if isinstance(item, dict) else None
        if not isinstance(value, int) or isinstance(value, bool):
            raise _error(GITHUB_GRANT_UNVERIFIABLE)
        ids.append(value)
    return ids


def _safe_name(value: object) -> str:
    """A validated owner/name for a Jira hint, or '' (never an arbitrary provider string)."""
    if not isinstance(value, str):
        return ""
    try:
        return parse_reference(value).full_name
    except RepositorySelectionError:
        return ""


def _require_scope(response: httpx.Response, *, public: bool) -> None:
    """A classic token's scopes (`X-OAuth-Scopes`) must allow pushing and opening a pull request:
    `repo`, or `public_repo` for a public repository. A missing header fails closed."""
    scopes = {s.strip() for s in response.headers.get("x-oauth-scopes", "").split(",")}
    if "repo" not in scopes and not (public and "public_repo" in scopes):
        raise _error(GITHUB_REQUIRED_PERMISSION_MISSING, advice=_CLASSIC_SCOPE_ADVICE)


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
    pull, push = permissions.get("pull"), permissions.get("push")
    private = body.get("private")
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
        private=private if isinstance(private, bool) else None,
        pull=pull if isinstance(pull, bool) else None,
        push=push if isinstance(push, bool) else None,
    )
