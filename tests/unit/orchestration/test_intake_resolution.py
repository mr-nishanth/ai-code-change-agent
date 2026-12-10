"""Intake and the repository resolution snapshot (ADR-023): the Summary's keywords resolve through
the mapping table once, the snapshot is stored only for authorised repositories, and a retry uses
what is stored."""

import uuid
from typing import Any

import pytest

from ai_code_change_agent.application.jobs.queue import Job, JobFailedError, JobRetryableError
from ai_code_change_agent.application.multirepo.coordinator import Coordinator
from ai_code_change_agent.application.multirepo.models import ParentStatus
from ai_code_change_agent.domain.webhooks.models import PersistenceError
from ai_code_change_agent.orchestration.intake import IntakeHandler
from tests.support.changes import MemoryChanges
from tests.support.live_repos import RepositoryJira, ScriptedAccess, live_resolver, repo_state
from tests.support.mappings import FakeMappings, mapping_item
from tests.unit.multirepo.test_multirepo import live_coordinator

SHOP = "acme/shop-service"
API, WEB = "acme/backend-api", "acme/web-app"


class Jira(RepositoryJira):
    """A Story with exactly this Summary."""

    def __init__(self, summary: str) -> None:
        super().__init__()
        self.summary = summary

    async def get_issue(self, issue_ref: str) -> Any:
        issue = await super().get_issue(issue_ref)
        return issue.model_copy(update={"summary": self.summary})


class Comments:
    def __init__(self) -> None:
        self.texts: list[str] = []

    async def report(self, key: str, text: str, *, report_id: str | None = None) -> str:
        self.texts.append(text)
        return "POSTED"


class Intake:
    def __init__(
        self,
        summary: str,
        mappings: dict[str, str],
        *,
        coordinator: Coordinator | None = None,
    ) -> None:
        self.changes = MemoryChanges()
        self.service = self.changes.service()
        self.request = self.changes.add_request()
        self.jira = Jira(summary)
        self.mappings = FakeMappings(mappings)
        self.access = ScriptedAccess(
            repo_state("acme", "shop-service", repo_id=1),
            repo_state("acme", "backend-api", repo_id=11),
            repo_state("acme", "web-app", repo_id=22),
        )
        self.resolver = live_resolver()
        self.resolver._access = self.access
        self.comments = Comments()
        self.started: list[uuid.UUID] = []
        self.handler = IntakeHandler(
            changes=self.service,
            jira=self.jira,
            resolver=self.resolver,
            mappings=self.mappings,
            start=self._start,
            reporter=self.comments,
            coordinator=coordinator,
        )

    async def _start(self, attempt_id: uuid.UUID) -> None:
        self.started.append(attempt_id)

    async def run(self) -> None:
        payload = {"code_change_request_id": str(self.request.id)}
        await self.handler(Job(uuid.uuid4(), "code_change.intake", payload, 1, 3))

    async def stored(self) -> Any:
        return await self.service.get_request(self.request.id)


def repositories(snapshot: Any) -> list[str]:
    return [r["repository"] for r in snapshot["repositories"]]


async def test_a_single_repository_story_stores_the_snapshot_and_assigns_the_target() -> None:
    intake = Intake("[shop] Say goodbye", {"shop": SHOP})
    await intake.run()
    stored = await intake.stored()
    assert stored.target is not None and stored.target.full_name == SHOP
    assert stored.resolution is not None
    assert stored.resolution["summary"] == "[shop] Say goodbye"
    assert stored.resolution["keywords"] == ["shop"]
    assert stored.resolution["repositories"] == [
        {
            "repository": SHOP,
            "keywords": ["shop"],
            "description": "What shop is responsible for",
            "role": "shop service",
        }
    ]
    assert len(intake.started) == 1


async def test_two_aliases_of_one_repository_are_a_single_repository_run() -> None:
    coordinator, parents, _ = live_coordinator(ScriptedAccess())
    intake = Intake(
        "[shop, store] Say goodbye",
        {"shop": SHOP, "store": "ACME/Shop-Service"},
        coordinator=coordinator,
    )
    await intake.run()
    stored = await intake.stored()
    assert parents.parents == {} and len(intake.started) == 1
    assert stored.target is not None and stored.target.full_name == SHOP
    (only,) = stored.resolution["repositories"]
    assert only["repository"] == SHOP and only["keywords"] == ["shop", "store"]


async def test_a_duplicate_delivery_reuses_the_attempt() -> None:
    intake = Intake("[shop] Say goodbye", {"shop": SHOP})
    await intake.run()
    await intake.run()
    assert len(intake.started) == 2 and len(set(intake.started)) == 1
    assert len(intake.changes.state.attempts) == 1
    assert intake.mappings.calls == [("shop",)]  # the table was read once


async def test_a_multi_repository_story_stores_the_snapshot_after_the_preflight() -> None:
    access = ScriptedAccess(
        repo_state("acme", "backend-api", repo_id=11), repo_state("acme", "web-app", repo_id=22)
    )
    coordinator, parents, queue = live_coordinator(access)
    intake = Intake("[api, web] Say goodbye", {"api": API, "web": WEB}, coordinator=coordinator)
    await intake.run()
    stored = await intake.stored()
    assert repositories(stored.resolution) == [API, WEB] and stored.target is None
    (parent,) = parents.parents.values()
    assert parent.status is ParentStatus.RUNNING and queue.jobs


async def test_an_unauthorised_repository_stores_no_snapshot_and_starts_nothing() -> None:
    intake = Intake("[other] Say goodbye", {"other": "acme/not-granted"})
    with pytest.raises(JobFailedError, match=r"^repository_not_accessible$"):
        await intake.run()
    stored = await intake.stored()
    assert stored.status == "BLOCKED" and stored.resolution is None and stored.target is None
    assert intake.changes.state.attempts == {} and intake.started == []


async def test_one_unauthorised_repository_of_two_stores_no_snapshot() -> None:
    access = ScriptedAccess(repo_state("acme", "backend-api", repo_id=11))  # web is not granted
    coordinator, _, queue = live_coordinator(access)
    intake = Intake("[api, web] Say goodbye", {"api": API, "web": WEB}, coordinator=coordinator)
    with pytest.raises(JobFailedError, match=r"^repository_not_accessible$"):
        await intake.run()
    stored = await intake.stored()
    assert stored.status == "BLOCKED" and stored.resolution is None
    assert queue.jobs == {} and intake.changes.state.attempts == {}


@pytest.mark.parametrize(
    ("summary", "item", "code"),
    [
        ("[nothing] Say goodbye", {}, "repository_keyword_unknown"),
        ("[shop] Say goodbye", {"enabled": False}, "repository_mapping_disabled"),
        ("[shop] Say goodbye", {"role": ""}, "repository_mapping_invalid"),
        ("[shop] Say goodbye", {"repository": "https://x.invalid/a"}, "repository_mapping_invalid"),
        ("Say goodbye [shop]", {}, "repository_declaration_missing"),
    ],
    ids=["unknown", "disabled", "incomplete", "bad-repository", "no-declaration"],
)
async def test_an_unusable_selection_is_refused_once_before_any_repository_check(
    summary: str, item: dict[str, Any], code: str
) -> None:
    intake = Intake(summary, {})
    intake.mappings.items["shop"] = mapping_item("shop", SHOP) | item
    for _ in range(2):
        with pytest.raises(JobFailedError, match=f"^{code}$"):
            await intake.run()
    stored = await intake.stored()
    assert stored.status == "BLOCKED" and stored.resolution is None
    assert intake.changes.state.attempts == {} and intake.access.calls == []
    (text,) = intake.comments.texts
    assert code in text and "x.invalid" not in text  # an invalid value is never echoed


async def test_a_storage_error_reading_the_mappings_propagates_so_the_job_is_retried() -> None:
    intake = Intake("[shop] Say goodbye", {"shop": SHOP})

    async def down(keywords: Any) -> Any:
        raise PersistenceError("ThrottlingException")

    intake.mappings.get_many = down  # type: ignore[method-assign]
    with pytest.raises(PersistenceError):
        await intake.run()
    stored = await intake.stored()
    assert stored.status == "RECEIVED" and stored.resolution is None
    assert intake.comments.texts == [] and intake.access.calls == []


async def test_a_retry_after_the_target_was_stored_ignores_a_changed_summary_and_table() -> None:
    intake = Intake("[shop] Say goodbye", {"shop": SHOP})
    real = intake.service.start_attempt

    async def crash(request_id: uuid.UUID) -> Any:
        intake.service.start_attempt = real  # type: ignore[method-assign]
        raise RuntimeError("worker died")

    intake.service.start_attempt = crash  # type: ignore[method-assign,assignment]
    with pytest.raises(RuntimeError):
        await intake.run()
    first = await intake.stored()
    intake.jira.summary = "[web] Something else"
    intake.mappings.items = {"web": mapping_item("web", WEB)}
    await intake.run()
    after = await intake.stored()
    assert after.resolution == first.resolution and after.target == first.target
    assert intake.mappings.calls == [("shop",)] and len(intake.started) == 1


async def test_a_retry_with_only_a_snapshot_runs_on_the_snapshot() -> None:
    """A multi-repository intake that died after storing the snapshot and before the parent."""
    access = ScriptedAccess(
        repo_state("acme", "backend-api", repo_id=11), repo_state("acme", "web-app", repo_id=22)
    )
    coordinator, parents, _ = live_coordinator(access)
    intake = Intake("[api, web] Say goodbye", {"api": API, "web": WEB}, coordinator=coordinator)
    real = parents.create

    async def crash(*args: Any) -> Any:
        parents.create = real  # type: ignore[method-assign]
        raise RuntimeError("worker died")

    parents.create = crash  # type: ignore[method-assign,assignment]
    with pytest.raises(RuntimeError):
        await intake.run()
    first = await intake.stored()
    assert repositories(first.resolution) == [API, WEB] and parents.parents == {}
    intake.jira.summary = "[shop] Something else"
    intake.mappings.items = {"shop": mapping_item("shop", SHOP)}
    await intake.run()
    assert sorted(c.repository_key for c in parents.children.values()) == [API, WEB]
    assert (await intake.stored()).resolution == first.resolution
    assert intake.mappings.calls == [("api", "web")]


async def test_a_run_that_lost_to_another_workers_different_snapshot_is_retried() -> None:
    """Two workers hold the job (an expired lease) and the table changed in between: the loser
    creates nothing, and its retry runs on the stored snapshot."""
    access = ScriptedAccess(
        repo_state("acme", "backend-api", repo_id=11),
        repo_state("acme", "web-app", repo_id=22),
        repo_state("acme", "shop-service", repo_id=1),
    )
    coordinator, parents, queue = live_coordinator(access)
    intake = Intake("[api, web] Say goodbye", {"api": API, "web": WEB}, coordinator=coordinator)
    winner = Intake("[api, shop] Say goodbye", {"api": API, "shop": SHOP})
    real = intake.mappings.get_many

    async def other_worker_stores_first(keywords: Any) -> Any:
        found = await real(keywords)
        document = {
            "status": "RESOLVED",
            "summary": winner.jira.summary,
            "keywords": ["api", "shop"],
            "repositories": [
                {"repository": r, "keywords": [k], "description": "d", "role": "r"}
                for k, r in (("api", API), ("shop", SHOP))
            ],
            "resolved_at": "2026-12-10T00:00:00Z",
        }
        await intake.service.record_resolution(intake.request.id, document)
        return found

    intake.mappings.get_many = other_worker_stores_first  # type: ignore[method-assign]
    with pytest.raises(JobRetryableError) as raised:
        await intake.run()
    assert raised.value.code == "repository_resolution_changed"
    assert parents.parents == {} and queue.jobs == {}
    await intake.run()
    assert sorted(c.repository_key for c in parents.children.values()) == [API, SHOP]
    assert repositories((await intake.stored()).resolution) == [API, SHOP]


async def test_a_damaged_stored_snapshot_is_refused_once_and_never_re_resolved() -> None:
    intake = Intake("[shop] Say goodbye", {"shop": SHOP})
    await intake.service.record_resolution(intake.request.id, {"status": "RESOLVED"})
    for _ in range(2):
        with pytest.raises(JobFailedError, match=r"^repository_mapping_invalid$"):
            await intake.run()
    assert (await intake.stored()).status == "BLOCKED"
    assert intake.mappings.calls == [] and intake.access.calls == []
    assert len(intake.comments.texts) == 1
