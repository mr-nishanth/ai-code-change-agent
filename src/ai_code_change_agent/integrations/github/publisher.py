"""GitHub publisher: verified branch, commit and draft pull request through the Git Database
and Pulls REST APIs, behind the existing DeliveryPublisher port.

Only verified inputs arrive here (the stored target identity, approved base commit, the patch's file
changes, the pinned snapshot, the deterministic branch and commit message, platform-generated PR
text). Every object GitHub creates is compared with a locally computed expectation. The only write
calls are POST to git/blobs, git/trees, git/commits, git/refs (create only) and pulls, plus ONE
exception for a same-PR review revision (ADR-022, `update_existing_branch`): PATCH of the recorded
pull request's own `aica/` branch ref with `force: false`, to a commit whose parent is the
branch's current head (a fast-forward; GitHub refuses anything else). There is no force, no
history rewrite, no merge, no delete, no second pull request and no write to the default branch.
Remote state is re-read before every write so a retry after an unknown outcome reconciles instead
of duplicating.
The repository is re-checked live (id, default branch, archived, access) before the first write
and again immediately before the pull request is created: a grant revoked in between stops the
delivery (`repository_operation_not_authorized`). A write refused with 403 is
`github_required_permission_missing` with the operation whose permission is missing
(`contents` or `pull_requests`); write access is never probed with a test branch or PR.
Every request carries the fine-grained PAT of the target's owner (`CredentialProvider.for_owner`,
chosen by the stored target's owner before any request; an owner without one fails with
`github_owner_not_configured`); a 401 means the token is invalid, expired or revoked and fails at
once (a write that got a 401 was not applied).
"""

import base64
import hashlib
import re
from datetime import UTC
from typing import Any, NamedTuple

import httpx

from ai_code_change_agent.application.delivery.errors import (
    OPERATION_NOT_AUTHORIZED,
    REQUIRED_PERMISSION_MISSING,
    UNKNOWN_OUTCOME_CODE,
    DeliveryError,
)
from ai_code_change_agent.application.delivery.naming import BRANCH
from ai_code_change_agent.application.git_providers.delivery import (
    DeliveryOutcome,
    DeliveryReceipt,
    DeliveryRequest,
    DeliveryStep,
)
from ai_code_change_agent.application.revisions.ports import PullRequestState
from ai_code_change_agent.application.workspaces.errors import UnsafePathError
from ai_code_change_agent.application.workspaces.models import ChangeOp
from ai_code_change_agent.application.workspaces.paths import (
    is_protected,
    tree_hash,
    validate_relative_path,
)
from ai_code_change_agent.domain.repositories.target import valid_default_branch
from ai_code_change_agent.integrations.github.authentication import (
    API_BASE,
    INVALID_TOKEN,
    UNEXPECTED_RESPONSE,
    CredentialProvider,
    GitHubAuthError,
    GitHubTokenAuth,
)
from ai_code_change_agent.integrations.github.gitobj import (
    blob_sha,
    commit_sha,
    tree_sha,
)
from ai_code_change_agent.integrations.github.http import (
    GITHUB_REQUEST_BUDGET_EXCEEDED,
    GitHubRateLimitedError,
    GitHubRequestBudgetError,
    GitHubRequestPolicy,
    response_message,
)

PROVIDER_KEY = "github"
_OWNER_NAME = re.compile(r"[A-Za-z0-9_.-]{1,100}")
_SHA1 = re.compile(r"[0-9a-f]{40}")
_HEX64 = re.compile(r"[0-9a-f]{64}")
_REGULAR = {"100644": False, "100755": True}
_WRITE_PATHS = re.compile(r"/repos/[^/]+/[^/]+/(git/(blobs|trees|commits|refs)|pulls)")
# The one ref update: a fast-forward of a platform branch (never the default branch, never force).
_FAST_FORWARD_PATH = re.compile(r"/repos/[^/]+/[^/]+/git/refs/heads/aica/[a-z0-9][a-z0-9_-]{0,60}"
                                r"-a[0-9]{1,4}-[0-9a-f]{12}")  # fmt: skip
PR_HEAD_CHANGED = "pr_head_changed"
PR_CLOSED = "revision_pr_closed"


class _Api:
    """One authenticated client for one repository, through the shared request policy
    (integrations/github/http.py). Reads are retried there on 5xx and transport failures, then
    are retryable; writes that time out, fail at transport level or return 5xx have an unknown
    outcome. A rate-limited request (read or write) was not applied: `provider_rate_limited`
    with GitHub's wait; it is never re-sent here, and the job's retry re-reads the branch and the
    open pull request before any write, so no duplicate pull request can result."""

    def __init__(
        self, client: httpx.AsyncClient, auth: GitHubTokenAuth, policy: GitHubRequestPolicy
    ) -> None:
        self._client = client
        self._auth = auth
        self._policy = policy

    async def call(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> httpx.Response:
        write = method != "GET"
        fast_forward = (
            method == "PATCH"
            and _FAST_FORWARD_PATH.fullmatch(path) is not None
            and isinstance(json, dict)
            and set(json) == {"sha", "force"}
            and json["force"] is False
        )
        if write and not fast_forward and (method != "POST" or not _WRITE_PATHS.fullmatch(path)):
            raise DeliveryError("delivery_request_invalid")  # no other write exists
        try:
            response = await self._policy.send(
                self._client, method, path, json=json, params=params, headers=self._auth.headers()
            )
        except GitHubRateLimitedError as exc:  # not applied, write or read
            raise DeliveryError(
                "provider_rate_limited", retry_after_seconds=exc.retry_after_seconds
            ) from None
        except GitHubRequestBudgetError:  # nothing was sent
            raise DeliveryError(GITHUB_REQUEST_BUDGET_EXCEEDED) from None
        except httpx.TimeoutException:
            raise DeliveryError(UNKNOWN_OUTCOME_CODE if write else "provider_timeout") from None
        except httpx.HTTPError:
            raise DeliveryError(UNKNOWN_OUTCOME_CODE if write else "provider_unavailable") from None
        if response.status_code == 401:
            raise DeliveryError(INVALID_TOKEN)  # a static token: retrying cannot help
        if response.status_code >= 500:
            raise DeliveryError(UNKNOWN_OUTCOME_CODE if write else "provider_unavailable")
        return response


def _json(response: httpx.Response, *, written: bool = False) -> Any:
    """The JSON body. An unusable body (HTML, truncated, not JSON) of a read is terminal
    (`provider_response_unexpected`); of a write GitHub accepted, the outcome is unknown (the
    write happened: the next run reconciles from re-reads)."""
    try:
        return response.json()
    except (ValueError, UnicodeDecodeError):
        raise DeliveryError(UNKNOWN_OUTCOME_CODE if written else UNEXPECTED_RESPONSE) from None


def _forbidden_code(response: httpx.Response) -> str:
    """A 403 on a read that is not a rate limit: organisation SSO or token approval, else the
    token's grant was removed."""
    message = response_message(response)
    if response.headers.get("x-github-sso") or "saml" in message or "approv" in message:
        return "github_access_denied"
    return OPERATION_NOT_AUTHORIZED


def _created_number(response: httpx.Response) -> int:
    """The number of the pull request GitHub just created; an unusable body leaves the outcome
    unknown (the next run finds the open pull request for the branch instead of posting again)."""
    body = _json(response, written=True)
    number = body.get("number") if isinstance(body, dict) else None
    if not isinstance(number, int) or isinstance(number, bool) or number < 1:
        raise DeliveryError(UNKNOWN_OUTCOME_CODE)
    return number


class CommitIdentity(NamedTuple):
    """The author and committer of every commit ACCA creates (GIT_COMMIT_IDENTITY_*)."""

    name: str
    email: str


class GitHubPublisher:
    def __init__(
        self,
        *,
        credentials: CredentialProvider,
        identity: CommitIdentity,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_seconds: float = 15.0,
        policy: GitHubRequestPolicy | None = None,
    ) -> None:
        self._credentials = credentials
        self._identity = identity
        self._transport = transport
        self._timeout = httpx.Timeout(timeout_seconds, connect=5.0)
        self._policy = policy or GitHubRequestPolicy()

    # ----- entry point -------------------------------------------------------------------
    async def publish(self, request: DeliveryRequest) -> DeliveryReceipt:
        self._preflight(request)  # no I/O before every local rule passes
        steps: list[DeliveryStep] = []
        try:
            try:  # the stored owner's credential, before any request; never another owner's
                auth = await self._credentials.for_owner(request.target.owner)
            except GitHubAuthError as exc:
                raise DeliveryError(exc.code) from None
            async with httpx.AsyncClient(
                base_url=API_BASE,
                transport=self._transport,
                timeout=self._timeout,
                follow_redirects=False,
            ) as client:
                api = _Api(client, auth, self._policy)
                return await self._deliver(api, request, steps)
        except DeliveryError as exc:
            branch_exists = any(s.name == "ref" and s.status != "UNKNOWN" for s in steps)
            outcome = (
                DeliveryOutcome.DELIVERY_OUTCOME_UNKNOWN
                if exc.code == UNKNOWN_OUTCOME_CODE
                else DeliveryOutcome.GITHUB_BRANCH_PUBLISHED
                if branch_exists
                else DeliveryOutcome.DELIVERY_FAILED
            )
            return DeliveryReceipt(
                outcome,
                branch=request.branch if branch_exists else None,
                failure_code=exc.code,
                progress=tuple(steps),
                failure_operation=exc.operation,
                retry_after_seconds=exc.retry_after_seconds,
            )

    def _preflight(self, request: DeliveryRequest, *, update: bool = False) -> None:
        t = request.target
        if t.git_provider != PROVIDER_KEY:
            raise DeliveryError("target_identity_invalid")  # no silent provider fallback
        if not (_OWNER_NAME.fullmatch(t.owner) and _OWNER_NAME.fullmatch(t.name)):
            raise DeliveryError("target_identity_invalid")
        if not t.provider_repository_id.isdigit() or not valid_default_branch(t.default_branch):
            raise DeliveryError("target_identity_invalid")
        if not BRANCH.fullmatch(request.branch) or not _SHA1.fullmatch(request.base_commit_sha):
            raise DeliveryError("delivery_request_invalid")
        if (request.pull_request is None and not update) or not request.baseline:
            raise DeliveryError("delivery_request_invalid")
        if not request.changes:
            raise DeliveryError("delivery_request_invalid")
        if update and request.branch == t.default_branch:
            raise DeliveryError("delivery_request_invalid")  # never the default branch
        if not _HEX64.fullmatch(request.result_tree_hash):
            raise DeliveryError("delivery_request_invalid")
        for change in request.changes:
            try:
                if validate_relative_path(change.path) != change.path:
                    raise DeliveryError("unsafe_path")
            except UnsafePathError:
                raise DeliveryError("unsafe_path") from None
            if is_protected(change.path):
                raise DeliveryError("protected_path")
            if (change.op is ChangeOp.DELETE) != (change.content is None):
                raise DeliveryError("delivery_request_invalid")

    # ----- the delivery ------------------------------------------------------------------
    async def _deliver(
        self, api: _Api, request: DeliveryRequest, steps: list[DeliveryStep]
    ) -> DeliveryReceipt:
        t = request.target
        repo = f"/repos/{t.owner}/{t.name}"
        await self._verify_repository(api, repo, request)
        steps.append(DeliveryStep("repository", "VERIFIED", t.provider_repository_id))
        base_tree, entries = await self._verify_base(api, repo, request)
        steps.append(DeliveryStep("base", "VERIFIED", request.base_commit_sha))

        result = dict(entries)
        platform = {b.path: (b.executable, b.sha256) for b in request.baseline}
        for c in request.changes:
            if c.op is ChangeOp.DELETE:
                result.pop(c.path)
                platform.pop(c.path)
                continue
            data = c.content or b""
            mode = entries[c.path][0] if c.op is ChangeOp.MODIFY else "100644"
            result[c.path] = (mode, blob_sha(data))
            platform[c.path] = (mode == "100755", hashlib.sha256(data).hexdigest())
        if tree_hash((p, e, s) for p, (e, s) in platform.items()) != request.result_tree_hash:
            raise DeliveryError("delivery_tree_mismatch")  # the approved result, before any write
        expected_tree = tree_sha(result)
        expected_commit = commit_sha(
            tree=expected_tree,
            parent=request.base_commit_sha,
            name=self._identity.name,
            email=self._identity.email,
            timestamp=int(request.commit_time.timestamp()),
            message=request.commit_message,
        )

        existing = await self._get_ref(api, repo, request.branch)
        if existing is not None:
            if existing != expected_commit:
                raise DeliveryError("branch_conflict")  # never overwritten
            steps.append(DeliveryStep("ref", "REUSED", expected_commit))
        else:
            await self._write_objects(
                api, repo, request, entries, base_tree, expected_tree, expected_commit, steps
            )
            await self._create_ref(api, repo, request.branch, expected_commit, steps)

        number, url, head, created = await self._pull_request(
            api, repo, request, expected_commit, steps
        )
        return DeliveryReceipt(
            DeliveryOutcome.PULL_REQUEST_CREATED,
            branch=request.branch,
            commit_sha=expected_commit,
            tree_hash=request.result_tree_hash,
            created=created,
            pr_id=str(number),
            pr_url=url,
            pr_number=number,
            pr_head_sha=head,
            base_branch=t.default_branch,
            progress=tuple(steps),
        )

    async def _verify_repository(self, api: _Api, repo: str, request: DeliveryRequest) -> None:
        t = request.target
        response = await api.call("GET", repo)
        if response.status_code == 403:
            raise DeliveryError(_forbidden_code(response))
        if response.status_code in (404, 410, 451):
            raise DeliveryError(OPERATION_NOT_AUTHORIZED)  # the token's grant was removed
        if response.status_code in (301, 302, 307, 308):
            raise DeliveryError("repository_identity_changed")  # renamed or moved: never followed
        if response.status_code != 200:
            raise DeliveryError(UNEXPECTED_RESPONSE)
        body = _json(response)
        if not isinstance(body, dict):
            raise DeliveryError(UNEXPECTED_RESPONSE)
        if str(body.get("id")) != t.provider_repository_id:
            raise DeliveryError("target_identity_invalid")
        if body.get("archived") is not False:
            raise DeliveryError("repository_archived")
        if body.get("disabled") is True:
            raise DeliveryError("repository_disabled")
        if body.get("default_branch") != t.default_branch:
            raise DeliveryError("base_branch_not_allowed")  # only the stored default branch

    async def _verify_base(
        self, api: _Api, repo: str, request: DeliveryRequest
    ) -> tuple[str, dict[str, tuple[str, str]]]:
        response = await api.call("GET", f"{repo}/git/commits/{request.base_commit_sha}")
        if response.status_code in (404, 422):
            raise DeliveryError("base_commit_missing")
        if response.status_code != 200:
            raise DeliveryError(UNEXPECTED_RESPONSE)
        commit = _json(response)
        base_tree = str((commit.get("tree") or {}).get("sha", ""))
        if commit.get("sha") != request.base_commit_sha or not _SHA1.fullmatch(base_tree):
            raise DeliveryError("baseline_mismatch")
        response = await api.call("GET", f"{repo}/git/trees/{base_tree}", params={"recursive": "1"})
        if response.status_code != 200:
            raise DeliveryError(UNEXPECTED_RESPONSE)
        listing = _json(response)
        if listing.get("truncated") is not False:
            raise DeliveryError("baseline_too_large")
        entries: dict[str, tuple[str, str]] = {}
        for item in listing.get("tree") or []:
            if item.get("type") == "tree":
                continue
            mode, sha = str(item.get("mode")), str(item.get("sha"))
            if item.get("type") != "blob" or mode not in _REGULAR or not _SHA1.fullmatch(sha):
                raise DeliveryError("baseline_mismatch")  # symlinks, submodules: not in Gate C
            entries[str(item.get("path"))] = (mode, sha)
        baseline = {b.path: b for b in request.baseline}
        if set(entries) != set(baseline) or any(
            _REGULAR[entries[p][0]] != baseline[p].executable for p in entries
        ):
            raise DeliveryError("baseline_mismatch")
        for c in request.changes:  # the bytes the patch was validated against
            if c.op is ChangeOp.CREATE:
                if c.path in entries:
                    raise DeliveryError("baseline_mismatch")
                continue
            if c.path not in entries:
                raise DeliveryError("baseline_mismatch")
            blob = await api.call("GET", f"{repo}/git/blobs/{entries[c.path][1]}")
            if blob.status_code != 200:
                raise DeliveryError(UNEXPECTED_RESPONSE)
            body = _json(blob)
            try:
                data = base64.b64decode(str(body.get("content", "")), validate=False)
            except ValueError:
                raise DeliveryError("baseline_mismatch") from None
            if (
                body.get("encoding") != "base64"
                or blob_sha(data) != entries[c.path][1]
                or hashlib.sha256(data).hexdigest() != baseline[c.path].sha256
            ):
                raise DeliveryError("baseline_mismatch")
        return base_tree, entries

    async def _write(
        self, api: _Api, name: str, path: str, body: dict[str, Any], steps: list[DeliveryStep]
    ) -> httpx.Response:
        try:
            response = await api.call("POST", path, json=body)
        except DeliveryError as exc:
            if exc.code == UNKNOWN_OUTCOME_CODE:
                steps.append(DeliveryStep(name, "UNKNOWN"))
            raise
        if response.status_code == 403:  # not applied: the token lacks this write permission
            raise DeliveryError(
                REQUIRED_PERMISSION_MISSING,
                operation="pull_requests" if name == "pull_request" else "contents",
            )
        if response.status_code in (404, 410, 451):  # GitHub hides a repository the token lost
            raise DeliveryError(OPERATION_NOT_AUTHORIZED)
        if response.status_code == 422 and name in ("blobs", "tree", "commit"):
            raise DeliveryError(UNEXPECTED_RESPONSE)  # refused as invalid: not a content mismatch
        return response

    async def _write_objects(
        self,
        api: _Api,
        repo: str,
        request: DeliveryRequest,
        entries: dict[str, tuple[str, str]],
        base_tree: str,
        expected_tree: str,
        expected_commit: str,
        steps: list[DeliveryStep],
    ) -> None:
        items: list[dict[str, Any]] = []
        for c in request.changes:
            if c.op is ChangeOp.DELETE:
                items.append(
                    {"path": c.path, "mode": entries[c.path][0], "type": "blob", "sha": None}
                )
                continue
            data = c.content or b""
            response = await self._write(
                api,
                "blobs",
                f"{repo}/git/blobs",
                {"content": base64.b64encode(data).decode(), "encoding": "base64"},
                steps,
            )
            if response.status_code != 201 or _json(response, written=True).get("sha") != blob_sha(
                data
            ):
                raise DeliveryError("delivery_tree_mismatch")
            mode = entries[c.path][0] if c.op is ChangeOp.MODIFY else "100644"
            items.append({"path": c.path, "mode": mode, "type": "blob", "sha": blob_sha(data)})
        steps.append(DeliveryStep("blobs", "CREATED", str(len(items))))
        response = await self._write(
            api, "tree", f"{repo}/git/trees", {"base_tree": base_tree, "tree": items}, steps
        )
        if response.status_code != 201 or _json(response, written=True).get("sha") != expected_tree:
            raise DeliveryError("delivery_tree_mismatch")
        steps.append(DeliveryStep("tree", "CREATED", expected_tree))
        who = {
            "name": self._identity.name,
            "email": self._identity.email,
            "date": request.commit_time.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        response = await self._write(
            api,
            "commit",
            f"{repo}/git/commits",
            {
                "message": request.commit_message,
                "tree": expected_tree,
                "parents": [request.base_commit_sha],
                "author": who,
                "committer": who,
            },
            steps,
        )
        body = _json(response, written=True) if response.status_code == 201 else {}
        if (body.get("tree") or {}).get("sha") != expected_tree:
            raise DeliveryError("delivery_tree_mismatch")
        if body.get("sha") != expected_commit:
            raise DeliveryError("commit_mismatch")  # metadata differs; no ref is created
        steps.append(DeliveryStep("commit", "CREATED", expected_commit))

    async def _get_ref(self, api: _Api, repo: str, branch: str) -> str | None:
        response = await api.call("GET", f"{repo}/git/ref/heads/{branch}")
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise DeliveryError(UNEXPECTED_RESPONSE)
        body = _json(response)
        if body.get("ref") != f"refs/heads/{branch}":
            raise DeliveryError("branch_conflict")
        return str((body.get("object") or {}).get("sha"))

    async def _create_ref(
        self, api: _Api, repo: str, branch: str, commit: str, steps: list[DeliveryStep]
    ) -> None:
        response = await self._write(
            api, "ref", f"{repo}/git/refs", {"ref": f"refs/heads/{branch}", "sha": commit}, steps
        )
        if response.status_code == 201:
            if (_json(response, written=True).get("object") or {}).get("sha") != commit:
                raise DeliveryError("branch_conflict")
            steps.append(DeliveryStep("ref", "CREATED", commit))
            return
        if response.status_code == 422:  # created meanwhile: reuse only the identical commit
            existing = await self._get_ref(api, repo, branch)
            if existing != commit:
                raise DeliveryError("branch_conflict")
            steps.append(DeliveryStep("ref", "REUSED", commit))
            return
        raise DeliveryError(UNEXPECTED_RESPONSE)

    async def _find_pull_request(
        self, api: _Api, repo: str, request: DeliveryRequest, commit: str
    ) -> int | None:
        t = request.target
        response = await api.call(
            "GET",
            f"{repo}/pulls",
            params={
                "head": f"{t.owner}:{request.branch}",
                "base": t.default_branch,
                "state": "all",
                "per_page": "100",
            },
        )
        if response.status_code == 404:  # the repository itself is no longer readable
            raise DeliveryError(OPERATION_NOT_AUTHORIZED)
        if response.status_code == 403:  # no Pull requests read permission
            raise DeliveryError(REQUIRED_PERMISSION_MISSING, operation="pull_requests")
        if response.status_code != 200:
            raise DeliveryError(UNEXPECTED_RESPONSE)
        listing = _json(response)
        if not isinstance(listing, list) or not all(isinstance(p, dict) for p in listing):
            raise DeliveryError(UNEXPECTED_RESPONSE)
        found = [p for p in listing if (p.get("head") or {}).get("ref") == request.branch]
        if not found:
            return None
        for pr in found:
            if self._matches(pr, request, commit):
                return int(pr["number"])
        raise DeliveryError("pull_request_conflict")  # closed, merged or another head: not reused

    @staticmethod
    def _matches(pr: dict[str, Any], request: DeliveryRequest, commit: str) -> bool:
        head, base = pr.get("head") or {}, pr.get("base") or {}
        return (
            pr.get("state") == "open"
            and pr.get("merged_at") is None
            and head.get("ref") == request.branch
            and head.get("sha") == commit
            and str((head.get("repo") or {}).get("id")) == request.target.provider_repository_id
            and base.get("ref") == request.target.default_branch
        )

    async def _pull_request(
        self,
        api: _Api,
        repo: str,
        request: DeliveryRequest,
        commit: str,
        steps: list[DeliveryStep],
    ) -> tuple[int, str, str, bool]:
        spec = request.pull_request
        if spec is None:  # pragma: no cover - rejected in preflight
            raise DeliveryError("delivery_request_invalid")
        number = await self._find_pull_request(api, repo, request, commit)
        created = False
        if number is None:
            # A fresh live check immediately before the pull request is created: access revoked
            # (or the repository changed) since the branch was written stops here, before the POST.
            await self._verify_repository(api, repo, request)
            response = await self._write(
                api,
                "pull_request",
                f"{repo}/pulls",
                {
                    "title": spec.title,
                    "body": spec.body,
                    "head": request.branch,
                    "base": request.target.default_branch,
                    "draft": spec.draft,
                    "maintainer_can_modify": False,
                },
                steps,
            )
            if response.status_code == 201:
                number, created = _created_number(response), True
            elif response.status_code == 422:  # an open PR may already exist for this head
                number = await self._find_pull_request(api, repo, request, commit)
                if number is None:
                    raise DeliveryError("pull_request_rejected")  # e.g. drafts not available
            else:
                raise DeliveryError("pull_request_rejected")
        steps.append(DeliveryStep("pull_request", "CREATED" if created else "REUSED", str(number)))
        # Only a re-read proves what exists now.
        response = await api.call("GET", f"{repo}/pulls/{number}")
        if response.status_code != 200:
            raise DeliveryError(UNKNOWN_OUTCOME_CODE if created else UNEXPECTED_RESPONSE)
        pr = _json(response)
        if not self._matches(pr, request, commit) or pr.get("merged") is True:
            raise DeliveryError("pull_request_conflict")
        t = request.target
        url = str(pr.get("html_url", ""))
        if url.lower() != f"https://github.com/{t.owner}/{t.name}/pull/{number}".lower():
            raise DeliveryError("delivery_receipt_invalid")
        return number, url, commit, created

    # ----- same-PR review revision (ADR-022) ---------------------------------------------
    async def pull_request(self, target: Any, number: int) -> PullRequestState:
        """The live state of pull request `number` (read-only), with the owner's credential."""
        if isinstance(number, bool) or not isinstance(number, int) or number < 1:
            raise DeliveryError("delivery_request_invalid")
        if not (_OWNER_NAME.fullmatch(target.owner) and _OWNER_NAME.fullmatch(target.name)):
            raise DeliveryError("target_identity_invalid")
        try:
            auth = await self._credentials.for_owner(target.owner)
        except GitHubAuthError as exc:
            raise DeliveryError(exc.code) from None
        async with httpx.AsyncClient(
            base_url=API_BASE, transport=self._transport, timeout=self._timeout,
            follow_redirects=False,
        ) as client:  # fmt: skip
            api = _Api(client, auth, self._policy)
            return await self._read_pull_request(
                api, f"/repos/{target.owner}/{target.name}", number
            )

    async def _read_pull_request(self, api: _Api, repo: str, number: int) -> PullRequestState:
        response = await api.call("GET", f"{repo}/pulls/{number}")
        if response.status_code == 403:
            raise DeliveryError(_forbidden_code(response))
        if response.status_code in (404, 410, 451):
            raise DeliveryError(OPERATION_NOT_AUTHORIZED)
        if response.status_code != 200:
            raise DeliveryError(UNEXPECTED_RESPONSE)
        pr = _json(response)
        if not isinstance(pr, dict) or pr.get("number") != number:
            raise DeliveryError(UNEXPECTED_RESPONSE)
        head, base = pr.get("head") or {}, pr.get("base") or {}
        sha = str(head.get("sha", ""))
        if not _SHA1.fullmatch(sha):
            raise DeliveryError(UNEXPECTED_RESPONSE)
        return PullRequestState(
            number=number,
            state=str(pr.get("state", "")),
            merged=pr.get("merged") is True or pr.get("merged_at") is not None,
            head_ref=str(head.get("ref", "")),
            head_sha=sha,
            head_repository_id=str((head.get("repo") or {}).get("id")),
            base_ref=str(base.get("ref", "")),
            url=str(pr.get("html_url", "")),
        )

    async def update_existing_branch(
        self, request: DeliveryRequest, *, pr_number: int
    ) -> DeliveryReceipt:
        """Add one commit to the recorded pull request's branch (ADR-022): `request.base_commit_sha`
        is the head the revision started from (its baseline) and `request.branch` the pull
        request's branch. Requires the pull request open (not merged), on that branch of the same
        repository against the default branch, and the branch still at that head; then writes the
        commit (parent = that head) and fast-forwards the ref with `force: false`. Anything else
        stops before or instead of the ref update: a moved head is `pr_head_changed` (never
        overwritten), a closed or merged pull request `revision_pr_closed`. A retry finds its own
        commit already on the branch and reconciles. Never a second pull request."""
        self._preflight(request, update=True)
        steps: list[DeliveryStep] = []
        try:
            try:
                auth = await self._credentials.for_owner(request.target.owner)
            except GitHubAuthError as exc:
                raise DeliveryError(exc.code) from None
            async with httpx.AsyncClient(
                base_url=API_BASE, transport=self._transport, timeout=self._timeout,
                follow_redirects=False,
            ) as client:  # fmt: skip
                api = _Api(client, auth, self._policy)
                return await self._update(api, request, pr_number, steps)
        except DeliveryError as exc:
            return DeliveryReceipt(
                DeliveryOutcome.DELIVERY_OUTCOME_UNKNOWN
                if exc.code == UNKNOWN_OUTCOME_CODE
                else DeliveryOutcome.DELIVERY_FAILED,
                failure_code=exc.code,
                progress=tuple(steps),
                failure_operation=exc.operation,
                retry_after_seconds=exc.retry_after_seconds,
            )

    def _pr_usable(self, pr: PullRequestState, request: DeliveryRequest) -> None:
        t = request.target
        if not pr.open:
            raise DeliveryError(PR_CLOSED)
        if (
            pr.head_ref != request.branch
            or pr.head_repository_id != t.provider_repository_id
            or pr.base_ref != t.default_branch
        ):
            raise DeliveryError(PR_HEAD_CHANGED)

    async def _update(
        self, api: _Api, request: DeliveryRequest, pr_number: int, steps: list[DeliveryStep]
    ) -> DeliveryReceipt:
        t = request.target
        repo = f"/repos/{t.owner}/{t.name}"
        await self._verify_repository(api, repo, request)  # the owner's PAT, re-checked live
        steps.append(DeliveryStep("repository", "VERIFIED", t.provider_repository_id))
        pr = await self._read_pull_request(api, repo, pr_number)
        self._pr_usable(pr, request)
        expected_head = request.base_commit_sha
        base_tree, entries = await self._verify_base(api, repo, request)
        steps.append(DeliveryStep("base", "VERIFIED", expected_head))
        result = dict(entries)
        platform = {b.path: (b.executable, b.sha256) for b in request.baseline}
        for c in request.changes:
            if c.op is ChangeOp.DELETE:
                result.pop(c.path)
                platform.pop(c.path)
                continue
            data = c.content or b""
            mode = entries[c.path][0] if c.op is ChangeOp.MODIFY else "100644"
            result[c.path] = (mode, blob_sha(data))
            platform[c.path] = (mode == "100755", hashlib.sha256(data).hexdigest())
        if tree_hash((p, e, s) for p, (e, s) in platform.items()) != request.result_tree_hash:
            raise DeliveryError("delivery_tree_mismatch")
        expected_tree = tree_sha(result)
        expected_commit = commit_sha(
            tree=expected_tree,
            parent=expected_head,
            name=self._identity.name,
            email=self._identity.email,
            timestamp=int(request.commit_time.timestamp()),
            message=request.commit_message,
        )
        current = await self._get_ref(api, repo, request.branch)
        if current == expected_commit:
            steps.append(DeliveryStep("ref", "REUSED", expected_commit))  # a retry: already done
        elif current != expected_head or pr.head_sha != expected_head:
            raise DeliveryError(PR_HEAD_CHANGED)  # someone pushed: never overwritten
        else:
            await self._write_objects(
                api, repo, request, entries, base_tree, expected_tree, expected_commit, steps
            )
            await self._fast_forward(
                api, repo, request.branch, expected_head, expected_commit, steps
            )
        # Only a re-read proves what the pull request now points at.
        after = await self._read_pull_request(api, repo, pr_number)
        if not after.open:
            raise DeliveryError(PR_CLOSED)
        if after.head_sha != expected_commit or after.head_ref != request.branch:
            raise DeliveryError(PR_HEAD_CHANGED)
        url = after.url
        if url.lower() != f"https://github.com/{t.owner}/{t.name}/pull/{pr_number}".lower():
            raise DeliveryError("delivery_receipt_invalid")
        steps.append(DeliveryStep("pull_request", "UPDATED", str(pr_number)))
        return DeliveryReceipt(
            DeliveryOutcome.PULL_REQUEST_UPDATED,
            branch=request.branch,
            commit_sha=expected_commit,
            tree_hash=request.result_tree_hash,
            created=False,
            pr_id=str(pr_number),
            pr_url=url,
            pr_number=pr_number,
            pr_head_sha=expected_commit,
            base_branch=t.default_branch,
            progress=tuple(steps),
        )

    async def _fast_forward(
        self,
        api: _Api,
        repo: str,
        branch: str,
        expected_head: str,
        commit: str,
        steps: list[DeliveryStep],
    ) -> None:
        path = f"{repo}/git/refs/heads/{branch}"
        try:
            response = await api.call("PATCH", path, json={"sha": commit, "force": False})
        except DeliveryError as exc:
            if exc.code == UNKNOWN_OUTCOME_CODE:
                steps.append(DeliveryStep("ref", "UNKNOWN"))
            raise
        if response.status_code == 403:
            raise DeliveryError(REQUIRED_PERMISSION_MISSING, operation="contents")
        if response.status_code in (404, 410, 451):
            raise DeliveryError(OPERATION_NOT_AUTHORIZED)
        if response.status_code == 422:  # not a fast-forward: the branch moved meanwhile
            if await self._get_ref(api, repo, branch) == commit:
                steps.append(DeliveryStep("ref", "REUSED", commit))
                return
            raise DeliveryError(PR_HEAD_CHANGED)
        if response.status_code != 200:
            raise DeliveryError(UNEXPECTED_RESPONSE)
        if (_json(response, written=True).get("object") or {}).get("sha") != commit:
            raise DeliveryError(UNKNOWN_OUTCOME_CODE)
        steps.append(DeliveryStep("ref", "UPDATED", commit))
