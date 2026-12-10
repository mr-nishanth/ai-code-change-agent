"""A fake GitHub REST API (and its codeload download host) for Gate D.1 and D.2 tests, served
through httpx.MockTransport.

Git objects are real: blobs, trees, commits and refs are created with the git CLI in a local bare
repository, so every SHA the adapter computes is checked against Git itself, not against a second
copy of the adapter's own arithmetic. Authentication is a fine-grained personal access token:
every api.github.com request must carry exactly `Authorization: Bearer <PAT>` plus the GitHub
media type and API version headers; the token's repository selection and permissions are modelled
(`accessible`, `granted`). Nothing here opens a socket.
"""

import base64
import gzip
import itertools
import os
import re
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from pydantic import SecretStr

from ai_code_change_agent.integrations.github.authentication import (
    GitHubCredentials,
    GitHubTokenAuth,
)
from ai_code_change_agent.integrations.github.http import GitHubRequestPolicy

ZERO = "0" * 40
DOWNLOAD_HOST = "codeload.github.com"
# A syntactically valid, obviously fake fine-grained PAT (never a real credential).
FAKE_PAT = "github_pat_" + "FAKE0TEST0TOKEN0" * 5
GRANTED = {"metadata": "read", "contents": "write", "pull_requests": "write"}
_RANK = {"none": 0, "read": 1, "write": 2}


def pat_auth(token: str = FAKE_PAT) -> GitHubTokenAuth:
    return GitHubTokenAuth(SecretStr(token))


async def _no_sleep(_: float) -> None:
    return None


def later_policy(*, inline_wait_cap_seconds: float = 0.0) -> GitHubRequestPolicy:
    """The real request policy for tests whose next call stands for a later job run: its clock
    jumps an hour at every reading (so a rate limit's gate has always reset by the retry), there
    are no real sleeps and no jitter, and no rate limit is waited out inline by default."""
    ticks = itertools.count(1_800_000_000, 3600)
    return GitHubRequestPolicy(
        inline_wait_cap_seconds=inline_wait_cap_seconds,
        sleep=_no_sleep,
        clock=lambda: float(next(ticks)),
        rand=lambda: 0.0,
    )


@dataclass
class Fault:
    """Make one matching request fail. when="before": nothing is applied; "after": the request
    is applied, then the response is replaced (or a timeout raised)."""

    method: str
    path: str  # regex, searched in the request path
    when: str = "before"
    status: int | None = None
    body: dict[str, Any] | None = None
    headers: dict[str, str] = field(default_factory=dict)
    timeout: bool = False
    times: int = 1


class FakeGitHub:
    def __init__(
        self,
        bare: Path,
        *,
        token: str = FAKE_PAT,
        owner: str = "acme",
        name: str = "shop-service",
        repo_id: int = 424242,
        default_branch: str = "main",
    ) -> None:
        self.bare = bare
        self.token = token
        self.token_valid = True  # False: revoked or expired (GitHub answers 401)
        self.owner, self.name, self.repo_id = owner, name, repo_id
        self.default_branch = default_branch
        self.granted = dict(GRANTED)  # the PAT's repository permissions
        self.accessible = {repo_id}  # the PAT's repository selection
        self.archived = False
        self.drafts_supported = True
        self.hidden_commits: set[str] = set()
        self.extra_tree_entries: list[dict[str, Any]] = []
        self.faults: list[Fault] = []
        self.calls: list[tuple[str, str]] = []
        self.requests: list[httpx.Request] = []  # every api.github.com request, headers included
        self.pulls: dict[int, dict[str, Any]] = {}
        self.patches: list[dict[str, Any]] = []  # every PATCH git/refs body (ADR-022)
        # Gate D.2 (reads)
        self.full_name: str | None = None  # override to simulate a rename or transfer
        self.truncate_recursive = False  # simulate a truncated recursive tree listing
        self.download_location: str | None = None  # override the tarball redirect target
        self.download_status = 302
        self.archive_mutator: Callable[[bytes], bytes] | None = None  # tamper with the tar
        self.downloads: list[httpx.Request] = []
        self.foreign_requests: list[httpx.Request] = []
        # `github verify`: the token owner, its expiry header and extra listed repositories
        self.login = "acme-bot"
        self.token_expiry: str | None = None
        self.other_repositories: list[dict[str, Any]] = []
        self.page_size: int | None = None  # force pagination of GET /user/repos

    # ----- transport ---------------------------------------------------------------------
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def writes(self) -> list[tuple[str, str]]:
        return [c for c in self.calls if c[0] != "GET"]

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.url.host == DOWNLOAD_HOST:
            self.downloads.append(request)
            return self._download(request)
        if request.url.host != "api.github.com":
            self.foreign_requests.append(request)
            return httpx.Response(404)
        self.calls.append((request.method, path))
        self.requests.append(request)
        fault = self._fault(request.method, path)
        if fault is not None and fault.when == "before":
            return self._fail(fault, request)
        response = self._route(request)
        if fault is not None:
            return self._fail(fault, request)
        return response

    def _fault(self, method: str, path: str) -> Fault | None:
        for f in self.faults:
            if f.times > 0 and f.method == method and re.search(f.path, path):
                f.times -= 1
                return f
        return None

    @staticmethod
    def _fail(fault: Fault, request: httpx.Request) -> httpx.Response:
        if fault.timeout:
            raise httpx.ReadTimeout("timeout", request=request)
        return httpx.Response(fault.status or 500, json=fault.body or {}, headers=fault.headers)

    # ----- routing -----------------------------------------------------------------------
    def _authorised(self, request: httpx.Request) -> bool:
        h = request.headers
        return (
            self.token_valid
            and h.get("authorization") == f"Bearer {self.token}"
            and h.get("accept") == "application/vnd.github+json"
            and h.get("x-github-api-version") == "2022-11-28"
        )

    def _allowed(self, permission: str, level: str) -> bool:
        return _RANK.get(self.granted.get(permission, "none"), 0) >= _RANK[level]

    def _route(self, request: httpx.Request) -> httpx.Response:
        m, path = request.method, request.url.path
        if not self._authorised(request):
            return httpx.Response(401, json={"message": "Bad credentials"})
        forbidden = httpx.Response(
            403, json={"message": "Resource not accessible by personal access token"}
        )
        if path == "/user" and m == "GET":
            headers = {"github-authentication-token-expiration": self.token_expiry}
            return httpx.Response(
                200,
                json={"login": self.login, "type": "User"},
                headers={k: v for k, v in headers.items() if v},
            )
        if path == "/user/repos" and m == "GET":
            return self._user_repos(request)
        by_id = re.fullmatch(r"/repositories/(\d+)", path)
        if by_id and m == "GET":
            if int(by_id.group(1)) != self.repo_id or self.repo_id not in self.accessible:
                return httpx.Response(404, json={"message": "Not Found"})
            return self._repo()
        repo = f"/repos/{self.owner}/{self.name}"
        if path.lower() == repo.lower() and m == "GET":
            if self.repo_id not in self.accessible:
                return httpx.Response(404, json={"message": "Not Found"})
            return self._repo()
        if not path.startswith(repo) or self.repo_id not in self.accessible:
            return httpx.Response(404, json={"message": "Not Found"})
        if not self._allowed("metadata", "read"):
            return forbidden
        rest = path[len(repo) :]
        if m in ("POST", "PATCH"):
            needed = "pull_requests" if rest == "/pulls" else "contents"
            if not self._allowed(needed, "write"):
                return forbidden
        elif not self._allowed(
            "pull_requests" if rest.startswith("/pulls") else "contents", "read"
        ):
            return forbidden
        body = request.read()
        data: dict[str, Any] = {} if not body else httpx.Response(200, content=body).json()
        routes: list[tuple[str, str, Callable[..., httpx.Response]]] = [
            ("GET", r"/git/commits/([0-9a-f]{40})", self._get_commit),
            ("GET", r"/git/trees/([0-9a-f]{40})", self._get_tree),
            ("GET", r"/git/blobs/([0-9a-f]{40})", self._get_blob),
            ("POST", r"/git/blobs", self._post_blob),
            ("POST", r"/git/trees", self._post_tree),
            ("POST", r"/git/commits", self._post_commit),
            ("POST", r"/git/refs", self._post_ref),
            ("GET", r"/git/ref/heads/(.+)", self._get_ref),
            ("PATCH", r"/git/refs/heads/(.+)", self._patch_ref),
            ("GET", r"/pulls", self._list_pulls),
            ("POST", r"/pulls", self._post_pull),
            ("GET", r"/pulls/(\d+)", self._get_pull),
            ("GET", r"/tarball/([0-9a-f]{40})", self._tarball),
        ]
        for method, pattern, fn in routes:
            hit = re.fullmatch(pattern, rest)
            if hit and method == m:
                return fn(request, data, *hit.groups())
        return httpx.Response(405, json={"message": "not supported by the fake"})

    def _user_repos(self, request: httpx.Request) -> httpx.Response:
        own = {"full_name": f"{self.owner}/{self.name}", "private": True,
               "default_branch": self.default_branch,
               "permissions": {"admin": True, "push": True, "pull": True}}  # fmt: skip
        listed = ([own] if self.repo_id in self.accessible else []) + self.other_repositories
        size = self.page_size or int(request.url.params.get("per_page", "30"))
        page = int(request.url.params.get("page", "1"))
        chunk = listed[(page - 1) * size : page * size]
        headers = {}
        if page * size < len(listed):
            nxt = request.url.copy_merge_params({"page": str(page + 1)})
            headers["link"] = f'<{nxt}>; rel="next"'
        return httpx.Response(200, json=chunk, headers=headers)

    # ----- repository and git database ---------------------------------------------------
    def _repo(self, *_: Any) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "id": self.repo_id, "full_name": self.full_name or f"{self.owner}/{self.name}",
                "archived": self.archived, "disabled": False,
                "default_branch": self.default_branch, "private": True,
                "permissions": {"admin": False, "push": True, "pull": True},
            },
        )  # fmt: skip

    def git(self, *args: str, data: bytes | None = None, env: dict[str, str] | None = None) -> str:
        full = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": "/nonexistent",
            "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", **(env or {}),
        }  # fmt: skip
        out = subprocess.run(  # noqa: S603 - test helper, fixed git argv
            ["git", f"--git-dir={self.bare}", *args],  # noqa: S607
            input=data,
            env=full,
            capture_output=True,
            check=True,
        )
        return out.stdout.decode().strip()

    def _exists(self, sha: str, kind: str) -> bool:
        try:
            return self.git("cat-file", "-t", sha) == kind
        except subprocess.CalledProcessError:
            return False

    def _get_commit(self, _r: Any, _d: Any, sha: str) -> httpx.Response:
        if sha in self.hidden_commits or not self._exists(sha, "commit"):
            return httpx.Response(404, json={"message": "Not Found"})
        tree = self.git("rev-parse", f"{sha}^{{tree}}")
        parents = self.git("rev-list", "--parents", "-n1", sha).split()[1:]
        return httpx.Response(
            200, json={"sha": sha, "tree": {"sha": tree}, "parents": [{"sha": p} for p in parents]}
        )

    def _get_tree(self, request: httpx.Request, _d: Any, sha: str) -> httpx.Response:
        if not self._exists(sha, "tree"):
            return httpx.Response(404, json={"message": "Not Found"})
        recursive = request.url.params.get("recursive") == "1"
        out = self.git("ls-tree", *(["-r", "-t"] if recursive else []), "-l", "-z", sha)
        items: list[dict[str, Any]] = []
        for line in filter(None, out.split("\0")):
            meta, path = line.split("\t", 1)
            mode, kind, obj, size = meta.split()
            item: dict[str, Any] = {"path": path, "mode": mode, "type": kind, "sha": obj}
            if kind == "blob":
                item["size"] = int(size)
            items.append(item)
        items += self.extra_tree_entries
        if recursive and self.truncate_recursive:
            return httpx.Response(200, json={"sha": sha, "tree": items[:1], "truncated": True})
        return httpx.Response(200, json={"sha": sha, "tree": items, "truncated": False})

    def _tarball(self, _r: Any, _d: Any, sha: str) -> httpx.Response:
        if not self._exists(sha, "commit"):
            return httpx.Response(404, json={"message": "Not Found"})
        location = (
            self.download_location
            if self.download_location is not None
            else (
                f"https://{DOWNLOAD_HOST}/{self.owner}/{self.name}/legacy.tar.gz/{sha}?token=GRANT"
            )
        )
        return httpx.Response(self.download_status, headers={"location": location})

    def archive(self, sha: str) -> bytes:
        """The tarball exactly as git archive builds it (GitHub's tarballs come from it too)."""
        prefix = f"{self.owner}-{self.name}-{sha[:7]}/"
        raw = subprocess.run(  # noqa: S603 - test helper, fixed git argv
            ["git", f"--git-dir={self.bare}", "archive", "--format=tar", f"--prefix={prefix}", sha],  # noqa: S607
            capture_output=True, check=True, env={"PATH": os.environ.get("PATH", "")},
        ).stdout  # fmt: skip
        if self.archive_mutator is not None:
            raw = self.archive_mutator(raw)
        return gzip.compress(raw, mtime=0)

    def _download(self, request: httpx.Request) -> httpx.Response:
        hit = re.fullmatch(rf"/{self.owner}/{self.name}/legacy\.tar\.gz/([0-9a-f]{{40}})",
                           request.url.path)  # fmt: skip
        if hit is None or request.url.params.get("token") != "GRANT":
            return httpx.Response(404)
        fault = self._fault("GET", "codeload")
        if fault is not None:
            return self._fail(fault, request)
        return httpx.Response(200, content=self.archive(hit.group(1)))

    def _get_blob(self, _r: Any, _d: Any, sha: str) -> httpx.Response:
        if not self._exists(sha, "blob"):
            return httpx.Response(404, json={"message": "Not Found"})
        raw = subprocess.run(  # noqa: S603
            ["git", f"--git-dir={self.bare}", "cat-file", "blob", sha],  # noqa: S607
            capture_output=True,
            check=True,
            env={"PATH": os.environ.get("PATH", "")},
        ).stdout
        return httpx.Response(
            200, json={"sha": sha, "encoding": "base64", "content": base64.b64encode(raw).decode()}
        )

    def _post_blob(self, _r: Any, data: dict[str, Any]) -> httpx.Response:
        raw = base64.b64decode(data["content"])
        sha = self.git("hash-object", "-w", "--no-filters", "--stdin", data=raw)
        return httpx.Response(201, json={"sha": sha})

    def _post_tree(self, _r: Any, data: dict[str, Any]) -> httpx.Response:
        with tempfile.TemporaryDirectory() as tmp:
            env = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
            self.git("read-tree", data["base_tree"], env=env)
            lines = []
            for item in data["tree"]:
                if item["sha"] is None:
                    lines.append(f"0 {ZERO}\t{item['path']}")
                elif not self._exists(item["sha"], "blob"):
                    return httpx.Response(422, json={"message": "blob missing"})
                else:
                    lines.append(f"{item['mode']} {item['sha']}\t{item['path']}")
            self.git(
                "update-index", "--index-info", data=("\n".join(lines) + "\n").encode(), env=env
            )
            sha = self.git("write-tree", env=env)
        return httpx.Response(201, json={"sha": sha})

    def _post_commit(self, _r: Any, data: dict[str, Any]) -> httpx.Response:
        author, committer = data["author"], data["committer"]

        def stamp(who: dict[str, str]) -> str:
            moment = datetime.strptime(who["date"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
            return f"@{int(moment.timestamp())} +0000"

        env = {
            "GIT_AUTHOR_NAME": author["name"], "GIT_AUTHOR_EMAIL": author["email"],
            "GIT_AUTHOR_DATE": stamp(author), "GIT_COMMITTER_NAME": committer["name"],
            "GIT_COMMITTER_EMAIL": committer["email"], "GIT_COMMITTER_DATE": stamp(committer),
        }  # fmt: skip
        parents = [a for p in data["parents"] for a in ("-p", p)]
        sha = self.git(
            "commit-tree", data["tree"], *parents, data=data["message"].encode(), env=env
        )
        return httpx.Response(201, json={"sha": sha, "tree": {"sha": data["tree"]}})

    def ref(self, branch: str) -> str | None:
        try:
            return self.git("rev-parse", "--verify", "-q", f"refs/heads/{branch}")
        except subprocess.CalledProcessError:
            return None

    def _post_ref(self, _r: Any, data: dict[str, Any]) -> httpx.Response:
        try:
            self.git("update-ref", data["ref"], data["sha"], ZERO)
        except subprocess.CalledProcessError:
            return httpx.Response(422, json={"message": "Reference already exists"})
        return httpx.Response(201, json={"ref": data["ref"], "object": {"sha": data["sha"]}})

    def _get_ref(self, _r: Any, _d: Any, branch: str) -> httpx.Response:
        sha = self.ref(branch)
        if sha is None:
            return httpx.Response(404, json={"message": "Not Found"})
        return httpx.Response(
            200, json={"ref": f"refs/heads/{branch}", "object": {"sha": sha, "type": "commit"}}
        )

    def _patch_ref(self, _r: Any, data: dict[str, Any], branch: str) -> httpx.Response:
        """GitHub's ref update: with `force: false` only a fast-forward (the new commit descends
        from the current one); the fake records every PATCH body in `patches`."""
        self.patches.append(dict(data))
        current = self.ref(branch)
        if current is None:
            return httpx.Response(422, json={"message": "Reference does not exist"})
        new = str(data.get("sha", ""))
        if not self._exists(new, "commit"):
            return httpx.Response(422, json={"message": "Object does not exist"})
        if data.get("force") is not True:
            try:
                self.git("merge-base", "--is-ancestor", current, new)
            except subprocess.CalledProcessError:
                return httpx.Response(422, json={"message": "Update is not a fast forward"})
        self.git("update-ref", f"refs/heads/{branch}", new, current)
        for pr in self.pulls.values():  # an open pull request follows its head branch
            if pr["head"]["ref"] == branch and pr["state"] == "open":
                pr["head"]["sha"] = new
        return httpx.Response(
            200, json={"ref": f"refs/heads/{branch}", "object": {"sha": new, "type": "commit"}}
        )

    def push(self, branch: str, files: dict[str, bytes], message: str = "human") -> str:
        """Someone else pushes a commit on top of `branch` (outside the platform)."""
        current = self.ref(branch)
        assert current is not None
        with tempfile.TemporaryDirectory() as tmp:
            env = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
            self.git("read-tree", current, env=env)
            lines = []
            for path, content in files.items():
                blob = self.git("hash-object", "-w", "--no-filters", "--stdin", data=content)
                lines.append(f"100644 {blob}\t{path}")
            self.git("update-index", "--index-info", data=("\n".join(lines) + "\n").encode(),
                     env=env)  # fmt: skip
            tree = self.git("write-tree", env=env)
        who = {"GIT_AUTHOR_NAME": "h", "GIT_AUTHOR_EMAIL": "h@x", "GIT_COMMITTER_NAME": "h",
               "GIT_COMMITTER_EMAIL": "h@x"}  # fmt: skip
        sha = self.git("commit-tree", tree, "-p", current, data=message.encode(), env=who)
        self.git("update-ref", f"refs/heads/{branch}", sha, current)
        for pr in self.pulls.values():
            if pr["head"]["ref"] == branch and pr["state"] == "open":
                pr["head"]["sha"] = sha
        return sha

    # ----- pull requests -----------------------------------------------------------------
    def add_pull(self, branch: str, *, state: str = "open", head_sha: str | None = None) -> int:
        number = len(self.pulls) + 1
        self.pulls[number] = {
            "number": number, "state": state, "draft": False, "title": "t", "body": "b",
            "head": {"ref": branch, "sha": head_sha or self.ref(branch), "repo": {"id": self.repo_id}},
            "base": {"ref": self.default_branch}, "merged_at": None, "merged": False,
            "html_url": f"https://github.com/{self.owner}/{self.name}/pull/{number}",
        }  # fmt: skip
        return number

    def _list_pulls(self, request: httpx.Request, _d: Any) -> httpx.Response:
        q = request.url.params
        head = q.get("head", "")
        branch = head.split(":", 1)[1] if ":" in head else head
        found = [
            p for p in self.pulls.values()
            if p["head"]["ref"] == branch and p["base"]["ref"] == q.get("base")
            and (q.get("state") == "all" or p["state"] == q.get("state", "open"))
        ]  # fmt: skip
        return httpx.Response(200, json=found)

    def _post_pull(self, _r: Any, data: dict[str, Any]) -> httpx.Response:
        if self.ref(data["head"]) is None:
            return httpx.Response(422, json={"message": "head invalid"})
        if any(
            p["head"]["ref"] == data["head"] and p["state"] == "open" for p in self.pulls.values()
        ):
            return httpx.Response(422, json={"message": "A pull request already exists"})
        if data.get("draft") and not self.drafts_supported:
            return httpx.Response(422, json={"message": "Draft pull requests are not supported"})
        number = self.add_pull(data["head"])
        self.pulls[number].update(
            {"draft": bool(data.get("draft")), "title": data["title"], "body": data["body"],
             "maintainer_can_modify": data.get("maintainer_can_modify")}
        )  # fmt: skip
        return httpx.Response(201, json=self.pulls[number])

    def _get_pull(self, _r: Any, _d: Any, number: str) -> httpx.Response:
        pr = self.pulls.get(int(number))
        if pr is None:
            return httpx.Response(404, json={"message": "Not Found"})
        return httpx.Response(200, json=pr)


def single_owner(owner: str, auth: GitHubTokenAuth) -> GitHubCredentials:
    """Credentials holding one owner's token."""
    return GitHubCredentials({owner: auth})
