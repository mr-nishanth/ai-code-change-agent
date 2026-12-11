"""A mocked GitHub with repositories of several owners (unit tests only, no network), reached
with one token. A repository outside the token's selection answers 404, the same answer as a
missing one."""

from typing import Any

import httpx

TOKEN = "github_pat_" + "A1" * 20


def repo(full_name: str, repo_id: int, **over: Any) -> dict[str, Any]:
    """The `GET /repos/{owner}/{name}` body ACCA reads."""
    return {
        "id": repo_id, "full_name": full_name, "default_branch": "main", "archived": False,
        "disabled": False, "language": "Python", "private": True,
        "permissions": {"admin": False, "push": True, "pull": True}, **over,
    }  # fmt: skip


class Hub:
    """Records the path of every `GET /repos/...`. `answers` overrides one repository's answer
    (a status, headers and body)."""

    def __init__(self, repos: dict[str, dict[str, Any]]) -> None:
        self.token = TOKEN
        self.repos = {k.lower(): v for k, v in repos.items()}
        self.answers: dict[str, httpx.Response] = {}
        self.revoked: set[str] = set()  # owners whose repositories now answer 401
        # repositories outside the token's selection (still readable when public)
        self.not_granted: set[str] = set()
        self.grant_list_status: int = 200  # GET /user/repos answer (e.g. 403 or 500)
        self.seen: list[str] = []  # GET /repos/... only
        self.methods: list[tuple[str, str]] = []  # every request: (HTTP method, path)
        self.hosts: set[str] = set()
        self.unauthenticated = 0

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.hosts.add(request.url.host)
        self.methods.append((request.method, request.url.path))
        if request.headers.get("Authorization") != f"Bearer {self.token}":
            self.unauthenticated += 1
            return httpx.Response(401, json={"message": "Bad credentials"})
        if request.url.path == "/user/repos":
            if self.grant_list_status != 200:
                return httpx.Response(self.grant_list_status, json={"message": "nope"})
            page = int(request.url.params.get("page", "1"))
            granted = [
                {"id": body["id"], "full_name": body["full_name"]}
                for full, body in self.repos.items()
                if full not in self.not_granted
            ]
            return httpx.Response(200, json=granted if page == 1 else [])
        self.seen.append(request.url.path)
        full = request.url.path.removeprefix("/repos/").lower()
        if full.split("/")[0] in self.revoked:
            return httpx.Response(401, json={"message": "Bad credentials"})
        if full in self.answers:
            return self.answers[full]
        body = self.repos.get(full)
        public = body is not None and body.get("private") is False
        if body is None or (full in self.not_granted and not public):
            return httpx.Response(404, json={"message": "Not Found"})
        return httpx.Response(200, json=body)

    def owners_reached(self) -> set[str]:
        return {path.removeprefix("/repos/").split("/")[0].lower() for path in self.seen}
