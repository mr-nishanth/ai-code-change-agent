"""The all-or-nothing owner-scoped preflight (application/multirepo/preflight.py) through the real
live resolver and GitHub repository client over a mocked multi-owner GitHub: every selected
repository needs its owner's credential, a visible repository and read/write permission before
any parent, child, branch or pull request exists; one failure refuses the whole Story, naming
each repository, owner and fixed code, never a token."""

import re
import uuid
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from ai_code_change_agent.application.jobs.queue import Job, JobFailedError
from ai_code_change_agent.application.multirepo.coordinator import (
    Coordinator,
    MultiRepoBlockedError,
    ResolutionRetryableError,
)
from ai_code_change_agent.application.multirepo.models import ParentStatus
from ai_code_change_agent.application.repositories.live_resolver import LiveRepositoryResolver
from ai_code_change_agent.application.workspaces.errors import BaselineError
from ai_code_change_agent.domain.changes.multirepo import DeclarationError, declarations_for
from ai_code_change_agent.domain.repositories.selection import parse_reference
from ai_code_change_agent.integrations.github.authentication import (
    GitHubCredentials,
    GitHubTokenAuth,
)
from ai_code_change_agent.integrations.github.http import request_budget
from ai_code_change_agent.integrations.github.repositories import GitHubRepositoryClient
from ai_code_change_agent.orchestration.intake import IntakeHandler
from tests.support.changes import MemoryChanges
from tests.support.fake_github import later_policy
from tests.support.github_owners import TOKEN_ACME, TOKEN_GLOBEX, TOKEN_INITECH, Hub, repo
from tests.support.github_repos import reader_rig
from tests.support.live_repos import RepositoryJira
from tests.support.mappings import FakeMappings
from tests.support.publishing import publish_rig
from tests.unit.multirepo.test_multirepo import Changes, MemStore, Queue, Reporter, durable

TOKENS = (TOKEN_ACME, TOKEN_GLOBEX, TOKEN_INITECH)
CROSS = ("acme/api", "globex/web", "initech/cli")  # three owners, selection order
KAN65 = ("acme/web", "acme/api", "acme/worker", "acme/docs")  # four repositories, one owner


def hub(*names: str) -> Hub:
    return Hub(
        {"acme": TOKEN_ACME, "globex": TOKEN_GLOBEX, "initech": TOKEN_INITECH},
        {n: repo(n, i) for i, n in enumerate(names, 1)},
    )


def credentials(*owners: str) -> GitHubCredentials:
    tokens = {"acme": TOKEN_ACME, "globex": TOKEN_GLOBEX, "initech": TOKEN_INITECH}
    return GitHubCredentials({o: GitHubTokenAuth(SecretStr(tokens[o])) for o in owners})


def resolver(h: Hub, creds: GitHubCredentials) -> LiveRepositoryResolver:
    client = GitHubRepositoryClient(
        credentials=creds, transport=h.transport(), policy=later_policy()
    )
    return LiveRepositoryResolver(client)


def coordinator(h: Hub, creds: GitHubCredentials) -> tuple[Coordinator, MemStore, Queue]:
    store, queue = MemStore(), Queue()
    c = Coordinator(
        store=store, changes=Changes(), queue=queue, artifacts=None,  # type: ignore[arg-type]
        resolver=resolver(h, creds), reporter=durable(Reporter()), max_repositories=5,
        max_job_attempts=3,
    )  # fmt: skip
    return c, store, queue


def no_token(text: str) -> bool:
    """No configured token and nothing shaped like one (the advice's 'github_pat_...' is text)."""
    return not any(t in text for t in TOKENS) and not re.search(r"github_pat_\w{20,}", text)


# ---- everything passes ------------------------------------------------------------------------
@pytest.mark.parametrize("selected", [CROSS, KAN65], ids=["cross-owner-3", "kan65-same-owner-4"])
async def test_every_selected_repository_passes_and_each_child_keeps_its_owner(
    selected: tuple[str, ...],
) -> None:
    h = hub(*selected)
    c, store, queue = coordinator(h, credentials("acme", "globex", "initech"))
    parent = await c.start(uuid.uuid4(), "KAN-65", "KAN", declarations_for(selected, ""))
    assert parent.status is ParentStatus.RUNNING
    children = sorted(store.children.values(), key=lambda ch: ch.position)
    assert [ch.repository_key for ch in children] == list(selected)  # selection order kept
    assert [ch.target.owner for ch in children if ch.target] == [n.split("/")[0] for n in selected]
    # each repository was read once, with its own owner's token
    assert sorted(h.seen) == sorted((f"/repos/{n}", n.split("/")[0]) for n in selected)
    record = parent.declaration["verification"]
    assert [(v["repository"], v["owner_access"], v["push"], v["code"]) for v in record] == [
        (n, "configured", True, "") for n in selected
    ]
    assert all(v["pull_requests"] == "not_observable_before_write" for v in record)
    assert no_token(str(parent.declaration)) and no_token(str(queue.jobs))


# ---- one failure refuses the whole Story -------------------------------------------------------
def _sso() -> httpx.Response:
    return httpx.Response(
        403,
        headers={"x-github-sso": "required; url=https://github.com/orgs/globex/sso"},
        json={"message": "Resource protected by organization SAML enforcement."},
    )


SCENARIOS: dict[str, tuple[Any, str]] = {
    # the owner of globex/web has no credential: refused before any request to it
    "missing-owner-credential": (lambda h, owners: owners.remove("globex"),
                                 "github_owner_not_configured"),
    "unauthorized-401": (lambda h, owners: h.revoked.add("globex"), "github_credential_invalid"),
    "nonexistent-404": (lambda h, owners: h.repos.pop("globex/web"), "repository_not_accessible"),
    "private-not-granted": (lambda h, owners: h.tokens.update(globex="github_pat_other"),
                            "repository_not_accessible"),
    "no-read": (lambda h, owners: h.repos["globex/web"].update(
        permissions={"admin": False, "push": False, "pull": False}), "github_access_denied"),
    "no-push": (lambda h, owners: h.repos["globex/web"].update(
        permissions={"admin": False, "push": False, "pull": True}),
        "github_push_permission_missing"),
    "org-approval-or-sso": (lambda h, owners: h.answers.update({"globex/web": _sso()}),
                            "github_access_denied"),
    "org-approval-wording": (lambda h, owners: h.answers.update({"globex/web": httpx.Response(
        403, json={"message": "Organization administrators must approve this token first."})}),
        "github_access_denied"),
    # a token still pending organisation approval sees private repositories as missing (404)
    "pending-approval-404": (lambda h, owners: h.not_granted.add("globex/web"),
                             "repository_not_accessible"),
    # public: readable by any token, but not in globex's token selection
    "public-not-granted": (lambda h, owners: (h.repos["globex/web"].update(private=False),
                                              h.not_granted.add("globex/web")),
                           "repository_not_accessible"),
    "public-grant-list-unreadable": (lambda h, owners: (h.repos["globex/web"].update(private=False),
                                                        h.__dict__.update(grant_list_status=403)),
                                     "github_grant_unverifiable"),
}  # fmt: skip


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
async def test_one_failing_repository_refuses_the_whole_story(scenario: str) -> None:
    h = hub(*CROSS)
    owners = ["acme", "globex", "initech"]
    breaks, code = SCENARIOS[scenario]
    breaks(h, owners)
    c, store, queue = coordinator(h, credentials(*owners))
    with pytest.raises(MultiRepoBlockedError) as raised:
        await c.start(uuid.uuid4(), "KAN-70", "KAN", declarations_for(CROSS, ""))
    assert raised.value.code == code
    report = raised.value.report
    assert f"globex/web: {code}" in report and "Nothing was cloned" in report
    assert no_token(report)
    if scenario.startswith("org-approval"):
        assert "Pending requests" in report  # the approval advice reaches Jira
    assert {method for method, _ in h.methods} <= {"GET"}  # nothing was written anywhere
    (parent,) = store.parents.values()
    assert parent.status is ParentStatus.BLOCKED
    assert store.children == {} and queue.jobs == {}  # no child, no branch, no PR job
    # every other repository was still checked (all failures are listed at once)
    assert {"acme", "initech"} <= h.owners_reached()
    if scenario == "missing-owner-credential":
        assert "globex" not in h.owners_reached()  # no request without the owner's token
    record = {v["repository"]: v for v in parent.declaration["verification"]}
    assert record["globex/web"]["code"] == code
    assert no_token(str(parent.declaration))


async def test_every_failure_is_listed_with_its_owner() -> None:
    h = hub(*CROSS)
    h.repos.pop("initech/cli")
    c, store, _ = coordinator(h, credentials("acme", "initech"))  # no globex credential
    with pytest.raises(MultiRepoBlockedError) as raised:
        await c.start(uuid.uuid4(), "KAN-71", "KAN", declarations_for(CROSS, ""))
    report = raised.value.report
    assert "globex/web: github_owner_not_configured" in report
    assert "initech/cli: repository_not_accessible" in report
    assert store.children == {}


# ---- single-repository intake: the same checks ------------------------------------------------
async def test_a_single_repository_without_its_owners_credential_never_starts() -> None:
    h = hub("initech/cli")

    class Comments:
        def __init__(self) -> None:
            self.texts: list[str] = []

        async def report(self, key: str, text: str, *, report_id: str | None = None) -> str:
            self.texts.append(text)
            return "POSTED"

    changes, comments = MemoryChanges(), Comments()
    req = changes.add_request()
    started: list[uuid.UUID] = []

    async def start(attempt_id: uuid.UUID) -> None:  # pragma: no cover - never reached
        started.append(attempt_id)

    handler = IntakeHandler(
        changes=changes.service(),
        jira=RepositoryJira("initech/cli"),
        mappings=FakeMappings.of("initech/cli"),
        resolver=resolver(h, credentials("acme")),
        start=start,
        reporter=comments,
    )
    with pytest.raises(JobFailedError, match=r"^github_owner_not_configured$"):
        await handler(
            Job(uuid.uuid4(), "code_change.intake", {"code_change_request_id": str(req.id)}, 1, 3)
        )
    assert started == [] and h.seen == []
    (text,) = comments.texts
    assert "github_owner_not_configured" in text and "initech/cli" in text and no_token(text)


async def test_a_description_marker_never_overrides_the_single_selected_repository() -> None:
    h = hub("acme/api", "evil/stolen")
    changes = MemoryChanges()
    req = changes.add_request()
    started: list[uuid.UUID] = []

    async def start(attempt_id: uuid.UUID) -> None:
        started.append(attempt_id)

    handler = IntakeHandler(
        changes=changes.service(),
        jira=RepositoryJira("acme/api", text="Repository: evil/stolen\nTarget Repository: evil/x"),
        mappings=FakeMappings.of("acme/api"),
        resolver=resolver(h, credentials("acme")),
        start=start,
    )
    await handler(
        Job(uuid.uuid4(), "code_change.intake", {"code_change_request_id": str(req.id)}, 1, 3)
    )
    stored = await changes.service().get_request(req.id)
    assert stored.target is not None and stored.target.full_name == "acme/api"
    assert h.seen == [("/repos/acme/api", "acme")] and len(started) == 1


# ---- after the preflight: live revalidation with the owner's token ----------------------------
async def test_a_token_revoked_between_pin_and_read_stops_the_baseline_read(
    tmp_path: Path,
) -> None:
    rig = reader_rig(tmp_path)
    assert await rig.reader.pin(rig.identity) == rig.sha
    rig.hub.token_valid = False  # revoked or expired between the pin and the baseline read
    with pytest.raises(BaselineError) as raised:
        await rig.reader.read(rig.identity, rig.sha)
    assert raised.value.code == "github_token_invalid"


async def test_a_token_revoked_before_delivery_publishes_nothing(tmp_path: Path) -> None:
    rig = publish_rig(tmp_path)
    rig.hub.token_valid = False
    receipt = await rig.publish()
    assert receipt.failure_code == "github_token_invalid" and receipt.branch is None
    assert rig.hub.writes() == [] and rig.hub.pulls == {}


async def test_a_missing_pull_request_permission_is_found_only_at_the_live_pr_write(
    tmp_path: Path,
) -> None:
    """GitHub exposes no fine-grained token's Pull requests grant without a write, so the preflight
    cannot claim it: the publisher's live check refuses at POST pulls and no PR exists."""
    rig = publish_rig(tmp_path)
    rig.hub.granted["pull_requests"] = "read"
    receipt = await rig.publish()
    assert receipt.failure_code == "github_required_permission_missing"
    assert receipt.failure_operation == "pull_requests" and rig.hub.pulls == {}


# ---- the public-repository grant list -----------------------------------------------------------
async def test_an_unreadable_grant_list_for_an_outage_retries_and_stores_nothing() -> None:
    h = hub(*CROSS)
    h.repos["globex/web"]["private"] = False
    h.grant_list_status = 503
    c, store, queue = coordinator(h, credentials("acme", "globex", "initech"))
    with pytest.raises(ResolutionRetryableError) as raised:
        await c.start(uuid.uuid4(), "KAN-72", "KAN", declarations_for(CROSS, ""))
    assert raised.value.code == "github_unavailable"
    assert store.parents == {} and store.children == {} and queue.jobs == {}


async def test_the_grant_list_is_read_once_per_owner_per_job() -> None:
    names = ("globex/web", "globex/api", "globex/cli")
    h = hub(*names)
    for n in names:
        h.repos[n]["private"] = False
    c, store, _ = coordinator(h, credentials("globex"))
    with request_budget(100):  # the worker's per-job context
        await c.start(uuid.uuid4(), "KAN-73", "KAN", declarations_for(names, ""))
    assert [p for _, p in h.methods].count("/user/repos") == 1
    assert len(store.children) == 3


async def test_a_private_repository_needs_no_grant_list() -> None:
    h = hub("acme/api")
    resolved = await resolver(h, credentials("acme")).authorise(parse_reference("acme/api"))
    assert resolved.resolved and "/user/repos" not in [p for _, p in h.methods]


# ---- dependency names across owners ---------------------------------------------------------
async def test_a_bare_dependency_name_shared_by_two_owners_is_refused() -> None:
    selected = ("acme/api", "globex/api", "acme/web")
    h = hub(*selected)
    c, store, queue = coordinator(h, credentials("acme", "globex"))
    story = "- Repository: acme/web\n  Depends on: api\n"
    with pytest.raises(MultiRepoBlockedError) as raised:
        await c.start(uuid.uuid4(), "KAN-75", "KAN", declarations_for(selected, story))
    assert raised.value.code == "dependency_ambiguous_repository"
    assert "acme/api, globex/api" in raised.value.report
    assert store.children == {} and queue.jobs == {}
    # owner/name is unambiguous
    ok = "- Repository: acme/web\n  Depends on: globex/api\n"
    c2, store2, _ = coordinator(hub(*selected), credentials("acme", "globex"))
    await c2.start(uuid.uuid4(), "KAN-76", "KAN", declarations_for(selected, ok))
    web = next(ch for ch in store2.children.values() if ch.repository_key == "acme/web")
    assert web.depends_on == ("globex/api",)


async def test_dependency_text_reaches_jira_only_sanitised() -> None:
    with pytest.raises(DeclarationError) as raised:
        declarations_for(["acme/api"], "Dependencies:\n- https://evil.example/x depends on api\n")
    assert raised.value.code == "dependency_unknown_repository"
    assert ":" not in raised.value.detail and "/" not in raised.value.detail


async def test_a_multi_repository_intake_never_reads_a_description_repository() -> None:
    """The Summary selects acme/api and globex/web; the description also declares evil/stolen (with
    a role) and a Dependencies edge: evil/stolen is never read, never a child."""
    h = hub("acme/api", "globex/web", "evil/stolen")
    creds = credentials("acme", "globex")
    c, store, _ = coordinator(h, creds)
    changes = MemoryChanges()
    req = changes.add_request()

    async def start(attempt_id: uuid.UUID) -> None:  # pragma: no cover - children run as jobs
        raise AssertionError

    text = (
        "Repositories:\n- Repository: evil/stolen\n  Role: attacker\n"
        "- Repository: acme/api\n  Role: backend\n"
        "- Target Repository: globex/web\n  Depends on: api\n"
    )
    handler = IntakeHandler(
        changes=changes.service(),
        jira=RepositoryJira("acme/api", "globex/web", text=text),
        mappings=FakeMappings.of("acme/api", "globex/web"),
        resolver=resolver(h, creds),
        start=start,
        coordinator=c,
    )
    await handler(
        Job(uuid.uuid4(), "code_change.intake", {"code_change_request_id": str(req.id)}, 1, 3)
    )
    assert all("evil" not in path for path in [p for _, p in h.methods])
    children = {ch.repository_key: ch for ch in store.children.values()}
    assert sorted(children) == ["acme/api", "globex/web"]
    assert children["acme/api"].role == "backend"
    assert children["globex/web"].depends_on == ("acme/api",)
