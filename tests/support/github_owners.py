"""A mocked GitHub with repositories of several owners (unit tests only, no network): each
owner's repositories answer only that owner's fine-grained token, as GitHub scopes a fine-grained
PAT to one resource owner (another token gets 404, the same answer as a missing repository)."""

from typing import Any

import httpx

TOKEN_ACME = "github_pat_" + "A1" * 20
TOKEN_GLOBEX = "github_pat_" + "B2" * 20
TOKEN_INITECH = "github_pat_" + "C3" * 20


def repo(full_name: str, repo_id: int, **over: Any) -> dict[str, Any]:
    """The `GET /repos/{owner}/{name}` body ACCA reads."""
    return {
        "id": repo_id, "full_name": full_name, "default_branch": "main", "archived": False,
        "disabled": False, "language": "Python", "private": True,
        "permissions": {"admin": False, "push": True, "pull": True}, **over,
    }  # fmt: skip


class Hub:
    """Records (path, owner whose token was sent) for every request. `answers` overrides one
    repository's answer (a status, headers and body) whatever the token."""

    def __init__(self, tokens: dict[str, str], repos: dict[str, dict[str, Any]]) -> None:
        self.tokens = tokens
        self.repos = {k.lower(): v for k, v in repos.items()}
        self.answers: dict[str, httpx.Response] = {}
        self.revoked: set[str] = set()  # owners whose token now answers 401
        # repositories outside their owner's token selection (still readable when public)
        self.not_granted: set[str] = set()
        self.grant_list_status: int = 200  # GET /user/repos answer (e.g. 403 or 500)
        self.seen: list[tuple[str, str]] = []  # GET /repos/... only: (path, owner of the token)
        self.methods: list[tuple[str, str]] = []  # every request: (HTTP method, path)

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def handle(self, request: httpx.Request) -> httpx.Response:
        sent = request.headers.get("Authorization", "").removeprefix("Bearer ")
        who = next((o for o, t in self.tokens.items() if t == sent), "?")
        self.methods.append((request.method, request.url.path))
        if who in self.revoked:
            return httpx.Response(401, json={"message": "Bad credentials"})
        if request.url.path == "/user/repos":
            if self.grant_list_status != 200:
                return httpx.Response(self.grant_list_status, json={"message": "nope"})
            page = int(request.url.params.get("page", "1"))
            granted = [
                {"id": body["id"], "full_name": body["full_name"]}
                for full, body in self.repos.items()
                if full.split("/")[0] == who and full not in self.not_granted
            ]
            return httpx.Response(200, json=granted if page == 1 else [])
        self.seen.append((request.url.path, who))
        full = request.url.path.removeprefix("/repos/").lower()
        if full in self.answers:
            return self.answers[full]
        body = self.repos.get(full)
        public = body is not None and body.get("private") is False
        if body is None or (full.split("/")[0] != who and not public):
            return httpx.Response(404, json={"message": "Not Found"})
        if full in self.not_granted and not public:
            return httpx.Response(404, json={"message": "Not Found"})
        return httpx.Response(200, json=body)

    def owners_reached(self) -> set[str]:
        return {path.removeprefix("/repos/").split("/")[0].lower() for path, _ in self.seen}
