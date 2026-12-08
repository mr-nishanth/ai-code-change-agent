"""ADR-022 persistence against Floci: the webhook's revision transaction, the revision record's
conditional status writes and slots, and the attempt's revision link and pull request pointer.

Each test runs on its own table (schema `acca-app`); counts come from a consistent scan."""

import asyncio
import json
import uuid
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest

from ai_code_change_agent.application.changes.service import CodeChangeService
from ai_code_change_agent.application.revisions.ports import RevisionConflictError
from ai_code_change_agent.domain.changes.errors import ActiveAttemptError
from ai_code_change_agent.domain.changes.models import CodeChangeRequest
from ai_code_change_agent.domain.changes.revisions import (
    RevisionLink,
    RevisionStatus,
    revision_id_for,
)
from ai_code_change_agent.domain.changes.states import AttemptStatus as S
from ai_code_change_agent.domain.webhooks.models import (
    CommentRef,
    IssueRef,
    Outcome,
    ProcessingStatus,
    ReceivedDelivery,
)
from ai_code_change_agent.persistence.dynamodb import Table, keys
from ai_code_change_agent.persistence.dynamodb.change_store import (
    AttemptPointers,
    DynamoChangeUnitOfWork,
    request_item,
)
from ai_code_change_agent.persistence.dynamodb.revision_store import DynamoRevisionStore
from ai_code_change_agent.persistence.dynamodb.table import deserialize_item
from ai_code_change_agent.persistence.dynamodb.webhook_repository import (
    REVISE_JOB_KIND,
    DynamoWebhookRepository,
)
from tests.support.changes import _default_target

pytestmark = [pytest.mark.floci, pytest.mark.integration]
R = RevisionStatus
ISSUE = IssueRef(issue_id="10001", issue_key="TST-10001", project_key="TST", issue_type="Story")
HEAD = "e" * 40


def story(delivery_id: str = "d-story") -> ReceivedDelivery:
    return ReceivedDelivery(
        delivery_id=delivery_id, payload_sha256="a" * 64, event_type="jira:issue_created",
        retry_count=0, flow="Primary", status=ProcessingStatus.ACCEPTED, ignore_reason=None,
        issue=ISSUE,
    )  # fmt: skip


def revision_delivery(
    delivery_id: str = "d-c1", *, text: str = "/acca revise fix", issue: IssueRef = ISSUE
) -> ReceivedDelivery:
    return ReceivedDelivery(
        delivery_id=delivery_id, payload_sha256=f"{delivery_id:0>64}"[:64].replace("-", "0"),
        event_type="comment_created", retry_count=0, flow="Primary",
        status=ProcessingStatus.ACCEPTED, ignore_reason=None, issue=issue,
        comment=CommentRef("20001", "557058:aaaa", text, (text.encode().hex() * 64)[:64]),
    )  # fmt: skip


def items(table: Table) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for page in table._client.get_paginator("scan").paginate(
        TableName=table.name, ConsistentRead=True
    ):
        found.extend(deserialize_item(raw) or {} for raw in page["Items"])
    return found


def by_entity(table: Table) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in items(table):
        grouped.setdefault(str(item["entity"]), []).append(item)
    return grouped


@pytest.fixture
def repo(app_table: Table) -> DynamoWebhookRepository:
    return DynamoWebhookRepository(app_table)


# ----- the webhook's revision transaction ---------------------------------------------------


async def test_a_revision_comment_writes_guard_record_and_job_and_leaves_the_story_alone(
    repo: DynamoWebhookRepository, app_table: Table
) -> None:
    assert await repo.record(story()) is Outcome.ACCEPTED
    assert await repo.record(revision_delivery()) is Outcome.ACCEPTED
    grouped = by_entity(app_table)
    (request,) = grouped["code_change_request"]  # never a second request, never DUPLICATE_ISSUE
    rid = request["id"]
    revision_id = str(revision_id_for("10001", "20001"))
    (guard,) = grouped["jira_comment_guard"]
    assert (guard["PK"], guard["SK"], guard["request_id"], guard["revision_id"]) == (
        "JIRACOMMENT#20001", "GUARD", rid, revision_id
    )  # fmt: skip
    (revision,) = grouped["revision"]
    assert revision["PK"] == f"REQ#{rid}" and revision["SK"] == f"REV#{revision_id}"
    assert revision["status"] == "REVIEW_FEEDBACK_RECEIVED"
    assert revision["author_account_id"] == "557058:aaaa" and "feedback" not in revision
    jobs = {j["kind"]: j for j in grouped["job"]}
    revise = jobs[REVISE_JOB_KIND]
    assert revise["dedupe_key"] == f"{REVISE_JOB_KIND}:{revision_id}"
    # the revise job is in the outbox (GSI3 DISPATCH) and QUEUED, so the relay sends it
    assert revise["GSI3PK"] == keys.GSI_DISPATCH and revise["status"] == "QUEUED"
    assert str(revise["GSI3SK"]).endswith(f"#{revise['id']}")
    assert revision["job_id"] == revise["id"]
    assert json.loads(revise["payload_json"]) == {
        "code_change_request_id": rid, "revision_id": revision_id,
        "jira_issue_key": "TST-10001", "jira_comment_id": "20001",
    }  # fmt: skip
    results = sorted(d["processing_result"] for d in grouped["jira_delivery"])
    assert results == ["ACCEPTED", "ACCEPTED_REVISION"]
    assert len(grouped["jira_issue_guard"]) == 1


async def test_a_redelivered_comment_is_a_duplicate_and_another_body_a_conflict(
    repo: DynamoWebhookRepository, app_table: Table
) -> None:
    await repo.record(story())
    assert await repo.record(revision_delivery("d-c1")) is Outcome.ACCEPTED
    assert await repo.record(revision_delivery("d-c1")) is Outcome.DUPLICATE  # same delivery
    assert await repo.record(revision_delivery("d-c2")) is Outcome.DUPLICATE  # Jira retry
    edited = revision_delivery("d-c3", text="/acca revise something else")
    assert await repo.record(edited) is Outcome.CONFLICT
    grouped = by_entity(app_table)
    assert len([j for j in grouped["job"] if j["kind"] == REVISE_JOB_KIND]) == 1
    assert len(grouped["revision"]) == 1
    results = sorted(d["processing_result"] for d in grouped["jira_delivery"])
    assert results == ["ACCEPTED", "ACCEPTED_REVISION", "COMMENT_CONFLICT", "DUPLICATE_COMMENT"]


async def test_concurrent_deliveries_of_one_comment_create_one_job(
    repo: DynamoWebhookRepository, app_table: Table
) -> None:
    await repo.record(story())
    outcomes = await asyncio.gather(*(repo.record(revision_delivery(f"d-c{i}")) for i in range(6)))
    assert sorted(o.value for o in outcomes) == ["accepted"] + ["duplicate"] * 5
    grouped = by_entity(app_table)
    assert len([j for j in grouped["job"] if j["kind"] == REVISE_JOB_KIND]) == 1


async def test_a_comment_on_an_unknown_story_is_recorded_ignored_only(
    repo: DynamoWebhookRepository, app_table: Table
) -> None:
    assert await repo.record(revision_delivery()) is Outcome.IGNORED
    grouped = by_entity(app_table)
    assert set(grouped) == {"jira_delivery"}
    (delivery,) = grouped["jira_delivery"]
    assert delivery["ignore_reason"] == "revision_request_unknown"


# ----- the revision record ------------------------------------------------------------------


async def seeded(repo: DynamoWebhookRepository, app_table: Table) -> tuple[uuid.UUID, uuid.UUID]:
    await repo.record(story())
    await repo.record(revision_delivery())
    (request,) = by_entity(app_table)["code_change_request"]
    return uuid.UUID(request["id"]), revision_id_for("10001", "20001")


async def test_status_writes_are_conditional_and_idempotent(
    repo: DynamoWebhookRepository, app_table: Table
) -> None:
    rid, rev = await seeded(repo, app_table)
    store = DynamoRevisionStore(app_table)
    queued = await store.transition(rid, rev, R.REVISION_QUEUED, number=1, feedback="fix it")
    assert (queued.status, queued.number, queued.feedback) == (R.REVISION_QUEUED, 1, "fix it")
    again = await store.transition(rid, rev, R.REVISION_QUEUED, number=1)
    assert again.status is R.REVISION_QUEUED  # a repeat is a no-op
    with pytest.raises(RevisionConflictError) as exc:
        await store.transition(rid, rev, R.REVISION_DELIVERED)  # QUEUED cannot jump there
    assert exc.value.current is R.REVISION_QUEUED
    aid = uuid.uuid4()
    running = await store.transition(rid, rev, R.REVISION_RUNNING, attempt_id=aid)
    assert running.attempt_id == aid
    await store.transition(rid, rev, R.REVISION_VALIDATING)
    await store.transition(rid, rev, R.REVISION_RUNNING)  # a repair cycle
    await store.transition(rid, rev, R.REVISION_VALIDATING)
    done = await store.transition(rid, rev, R.REVISION_DELIVERED)
    assert done.terminal
    for target in (R.REVISION_FAILED, R.REVISION_RUNNING, R.REVISION_REJECTED):
        with pytest.raises(RevisionConflictError):
            await store.transition(rid, rev, target)  # terminal never changes
    assert [r.status for r in await store.list(rid)] == [R.REVISION_DELIVERED]
    with pytest.raises(RevisionConflictError) as missing:
        await store.transition(rid, uuid.uuid4(), R.REVISION_QUEUED)
    assert missing.value.current is None


async def test_one_revision_wins_a_slot_under_concurrency(app_table: Table) -> None:
    store = DynamoRevisionStore(app_table)
    rid = uuid.uuid4()
    contenders = [uuid.uuid4() for _ in range(6)]
    owners = await asyncio.gather(*(store.claim_slot(rid, 1, c) for c in contenders))
    assert len(set(owners)) == 1 and owners[0] in contenders
    assert await store.claim_slot(rid, 1, owners[0]) == owners[0]  # the owner may re-claim
    assert await store.claim_slot(rid, 2, contenders[-1]) == contenders[-1]


# ----- slot reservation: consumed only when the agent starts --------------------------------


async def record(
    table: Table, rid: uuid.UUID, status: R = R.REVISION_QUEUED, comment_id: str = "20001"
) -> uuid.UUID:
    """A revision record as the webhook writes it, then moved to `status` (no slot fields)."""
    rev = revision_id_for("10001", comment_id)
    await table.put(
        {
            **keys.revision(rid, rev).as_dict(), "entity": "revision", "id": str(rev),
            "request_id": str(rid), "jira_issue_key": "TST-10001", "jira_comment_id": comment_id,
            "author_account_id": "557058:aaaa", "payload_sha256": "0" * 64, "status": status.value,
        }
    )  # fmt: skip
    return rev


def slot(table: Table, rid: uuid.UUID, number: int) -> dict[str, Any] | None:
    key = keys.revision_slot(rid, number)
    found = [i for i in items(table) if (i["PK"], i["SK"]) == (key.pk, key.sk)]
    return found[0] if found else None


async def test_a_reserved_slot_is_started_once_and_then_never_released(app_table: Table) -> None:
    store, rid = DynamoRevisionStore(app_table), uuid.uuid4()
    rev = await record(app_table, rid)
    assert await store.claim_slot(rid, 1, rev) == rev
    assert (slot(app_table, rid, 1) or {})["state"] == "reserved"
    assert await store.slot_owners(rid) == {1: rev}
    assert await store.start_slot(rid, rev)
    first = await store.get(rid, rev)
    assert first is not None and first.agent_started_at and first.slot_released_at is None
    assert await store.start_slot(rid, rev)  # idempotent: the first start time stays
    again = await store.get(rid, rev)
    assert again is not None and again.agent_started_at == first.agent_started_at
    assert (slot(app_table, rid, 1) or {})["state"] == "started"
    assert not await store.release_slot(rid, rev, "x")  # a started slot is consumed
    assert await store.slot_owners(rid) == {1: rev}
    stored = await store.get(rid, rev)
    assert stored is not None and stored.slot_released_at is None and stored.reason is None


async def test_a_reservation_is_released_once_and_cannot_start_after(app_table: Table) -> None:
    store, rid = DynamoRevisionStore(app_table), uuid.uuid4()
    rev = await record(app_table, rid)
    await store.claim_slot(rid, 1, rev)
    assert await store.release_slot(rid, rev, "revision_comment_edited")
    assert await store.slot_owners(rid) == {} and slot(app_table, rid, 1) is None
    released = await store.get(rid, rev)
    assert released is not None and released.slot_released_at
    assert released.reason == "revision_comment_edited" and released.agent_started_at is None
    assert not await store.release_slot(rid, rev, "other")  # idempotent: nothing to release
    assert (await store.get(rid, rev)) == released
    assert not await store.start_slot(rid, rev)  # no own slot: the agent must not start
    other = await record(app_table, rid, comment_id="20002")
    assert await store.claim_slot(rid, 1, other) == other  # the number is free again


async def test_a_released_reservation_reclaimed_by_its_revision_starts(app_table: Table) -> None:
    store, rid = DynamoRevisionStore(app_table), uuid.uuid4()
    rev = await record(app_table, rid)
    await store.claim_slot(rid, 1, rev)
    assert await store.release_slot(rid, rev, None)
    assert await store.claim_slot(rid, 1, rev) == rev
    assert await store.start_slot(rid, rev)
    stored = await store.get(rid, rev)
    assert stored is not None and stored.agent_started_at and stored.slot_released_at is None
    assert (slot(app_table, rid, 1) or {})["state"] == "started"
    assert not await store.release_slot(rid, rev, "x")  # started: consumed


async def test_a_legacy_slot_without_state_is_never_released(app_table: Table) -> None:
    store, rid = DynamoRevisionStore(app_table), uuid.uuid4()
    rev = await record(app_table, rid)
    await app_table.put(
        {**keys.revision_slot(rid, 1).as_dict(), "entity": "revision_slot",
         "revision_id": str(rev), "number": 1, "created_at": "2026-01-01T00:00:00Z"}
    )  # fmt: skip
    assert await store.slot_owners(rid) == {1: rev}
    assert not await store.release_slot(rid, rev, "x")
    assert slot(app_table, rid, 1) is not None
    assert await store.start_slot(rid, rev)  # it may still be marked started
    assert (slot(app_table, rid, 1) or {})["state"] == "started"


async def test_a_terminal_record_never_starts_its_slot(app_table: Table) -> None:
    store, rid = DynamoRevisionStore(app_table), uuid.uuid4()
    rev = await record(app_table, rid, R.REVISION_REJECTED)
    await store.claim_slot(rid, 1, rev)
    assert not await store.start_slot(rid, rev)
    assert (slot(app_table, rid, 1) or {})["state"] == "reserved"
    assert await store.release_slot(rid, rev, None)  # a stale reservation is reclaimable
    stored = await store.get(rid, rev)
    assert stored is not None and stored.reason is None and stored.slot_released_at


async def test_a_concurrent_release_and_start_have_exactly_one_winner(app_table: Table) -> None:
    store = DynamoRevisionStore(app_table)
    for _ in range(5):
        rid = uuid.uuid4()
        rev = await record(app_table, rid)
        await store.claim_slot(rid, 1, rev)
        started, released = await asyncio.gather(
            store.start_slot(rid, rev), store.release_slot(rid, rev, "x")
        )
        assert started != released
        stored = await store.get(rid, rev)
        assert stored is not None
        if started:
            assert stored.agent_started_at and stored.slot_released_at is None
            assert (slot(app_table, rid, 1) or {})["state"] == "started"
        else:
            assert stored.slot_released_at and stored.agent_started_at is None
            assert slot(app_table, rid, 1) is None


async def test_concurrent_claims_of_a_released_number_have_one_owner(app_table: Table) -> None:
    store, rid = DynamoRevisionStore(app_table), uuid.uuid4()
    first = await record(app_table, rid)
    await store.claim_slot(rid, 1, first)
    assert await store.release_slot(rid, first, None)
    contenders = [await record(app_table, rid, comment_id=f"2010{i}") for i in range(5)]
    owners = await asyncio.gather(*(store.claim_slot(rid, 1, c) for c in contenders))
    assert len(set(owners)) == 1 and owners[0] in contenders
    assert await store.slot_owners(rid) == {1: owners[0]}


async def test_the_slot_fields_are_durable_and_absent_ones_read_none(app_table: Table) -> None:
    store, rid = DynamoRevisionStore(app_table), uuid.uuid4()
    rev = await record(app_table, rid)
    fresh = await store.get(rid, rev)
    assert fresh is not None and (fresh.agent_started_at, fresh.slot_released_at) == (None, None)
    await store.claim_slot(rid, 2, rev)
    await store.start_slot(rid, rev)
    (row,) = [
        i
        for i in items(app_table)
        if i["PK"] == keys.request_pk(rid) and i["SK"] == keys.revision(rid, rev).sk
    ]
    assert isinstance(row["agent_started_at"], str) and "slot_released_at" not in row
    moved = await store.transition(rid, rev, R.REVISION_RUNNING, attempt_id=uuid.uuid4())
    assert moved.agent_started_at == row["agent_started_at"]  # status writes keep it
    listed = {r.id: r for r in await store.list(rid)}
    assert listed[rev].agent_started_at == row["agent_started_at"]


# ----- the attempt's revision link and pull request pointer --------------------------------


def service(table: Table) -> CodeChangeService:
    return CodeChangeService(
        lambda: DynamoChangeUnitOfWork(table, pointers=AttemptPointers()), max_repairs=1
    )


async def delivered_attempt(table: Table) -> tuple[CodeChangeService, uuid.UUID, uuid.UUID]:
    svc = service(table)
    target = _default_target()
    request = CodeChangeRequest(
        uuid.uuid4(), "10001", "SHOP-1", "SHOP", target.repository_id, uuid.uuid4(), target=target
    )
    await table.put(request_item(request, created_at=datetime.now(UTC)))
    aid = (await svc.start_attempt(request.id)).id
    first = await svc.get_attempt(aid)
    assert first.pr_number is None and first.revision_id is None  # absent attributes read None
    await svc.transition(aid, S.PREPARING)
    return svc, request.id, aid


async def test_the_pointer_and_the_revision_link_round_trip(app_table: Table) -> None:
    svc, rid, aid = await delivered_attempt(app_table)
    # walk the first attempt to DELIVERING without the workflow, then record the pointer
    async with DynamoChangeUnitOfWork(app_table, pointers=AttemptPointers()) as uow:
        attempt = await uow.store.lock_attempt(aid)
        assert attempt is not None
        await uow.store.update_attempt(
            replace(attempt, status=S.DELIVERING, base_commit_sha="c" * 40,
                    row_version=attempt.row_version + 1),
            expected_version=attempt.row_version,
        )  # fmt: skip
        await uow.commit()
    url = "https://github.com/acme/shop-service/pull/7"
    branch = "aica/shop-1-a1-0123456789ab"
    recorded = await svc.record_delivery(aid, pr_number=7, pr_url=url, branch=branch, head_sha=HEAD)
    assert (recorded.pr_number, recorded.pr_branch, recorded.pr_head_sha) == (7, branch, HEAD)
    await svc.transition(aid, S.REPORTING)
    await svc.transition(aid, S.COMPLETED)
    stored = await svc.get_attempt(aid)
    assert (stored.pr_number, stored.pr_url, stored.pr_branch, stored.pr_head_sha) == (
        7, url, branch, HEAD
    )  # fmt: skip
    link = RevisionLink(uuid.uuid4(), 1, aid, 7, url, branch, HEAD)
    revision = await svc.start_attempt(rid, revision=link)
    again = await svc.start_attempt(rid, revision=link)  # a re-run returns the same attempt
    assert again.id == revision.id
    fresh = await svc.get_attempt(revision.id)
    assert fresh.number == 2 and fresh.base_commit_sha == HEAD
    assert (fresh.parent_attempt_id, fresh.revision_id, fresh.revision_number) == (
        aid, link.revision_id, 1
    )  # fmt: skip
    assert (fresh.pr_number, fresh.pr_branch, fresh.pr_head_sha) == (7, branch, None)
    other = RevisionLink(uuid.uuid4(), 2, aid, 7, url, branch, HEAD)
    with pytest.raises(ActiveAttemptError):
        await svc.start_attempt(rid, revision=other)  # one revision at a time


@pytest.mark.parametrize("issue_type", ["Bug", "Task", "Feature", "Epic"])
async def test_every_issue_type_records_intake_and_a_revision(
    repo: DynamoWebhookRepository, app_table: Table, issue_type: str
) -> None:
    typed = replace(ISSUE, issue_type=issue_type)
    assert await repo.record(replace(story(), issue=typed)) is Outcome.ACCEPTED
    assert await repo.record(revision_delivery(issue=typed)) is Outcome.ACCEPTED
    grouped = by_entity(app_table)
    assert len(grouped["revision"]) == 1 and len(grouped["job"]) == 2
    assert {d["jira_issue_type"] for d in grouped["jira_delivery"]} == {issue_type}
