"""ADR-022: the comment is re-read immediately before the agent runs, and a revision slot is
consumed only when the agent actually starts."""

import asyncio
import uuid
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.changes.service import CodeChangeService
from ai_code_change_agent.application.jira.errors import (
    JiraAuthenticationError,
    JiraIssueNotFoundError,
    JiraPermissionError,
    JiraTimeoutError,
)
from ai_code_change_agent.application.jobs.queue import JobFailedError, JobRetryableError
from ai_code_change_agent.domain.changes.errors import ActiveAttemptError, ChangeValidationError
from ai_code_change_agent.domain.changes.revisions import Revision, RevisionStatus
from ai_code_change_agent.domain.changes.states import AttemptStatus as S
from tests.unit.orchestration.test_revision_flow import NEXT, Ctx, delivered

R = RevisionStatus


def used(ctx: Ctx) -> list[uuid.UUID]:
    return list(ctx.store.slots.values())


def before_start(ctx: Ctx, change: Callable[[], None]) -> None:
    """Apply `change` after the slot is claimed and the attempt exists, before the workflow."""
    real = ctx.handler._start

    async def start(attempt_id: uuid.UUID) -> Any:
        change()
        return await real(attempt_id)

    ctx.handler._start = start


def _set(target: Any, **values: Any) -> Callable[[], None]:
    def apply() -> None:
        for name, value in values.items():
            setattr(target, name, value)

    return apply


CHANGES: dict[str, tuple[Callable[[Ctx], Callable[[], None]], str]] = {
    "edited": (lambda c: _set(c.comments, edited=True), "revision_comment_edited"),
    "body_changed": (
        lambda c: _set(c.comments, text="/acca revise Delete everything instead"),
        "revision_comment_edited",
    ),
    "command_gone": (
        lambda c: _set(c.comments, text="never mind"),
        "revision_command_invalid",
    ),
    "deleted": (
        lambda c: _set(c.comments, error=JiraIssueNotFoundError()),
        "revision_comment_unavailable",
    ),
    "forbidden": (
        lambda c: _set(c.comments, error=JiraPermissionError()),
        "revision_comment_unavailable",
    ),
    "restricted": (lambda c: _set(c.comments, restricted=True), "revision_comment_restricted"),
    "author_changed": (
        lambda c: _set(c.comments, author="557058:other"),
        "revision_not_authorized",
    ),
    "reassigned": (
        lambda c: _set(c.comments, reporter="557058:new", assignee=None),
        "revision_not_authorized",
    ),
    "unauthenticated": (
        lambda c: _set(c.comments, error=JiraAuthenticationError()),
        "jira_authentication_failed",
    ),
    "malformed": (lambda c: _set(c.comments, undated=True), "jira_response_invalid"),
    "pr_closed": (
        lambda c: _set(c.prs, state=replace(c.prs.state, state="closed")),
        "revision_pr_closed",
    ),
    "head_moved": (
        lambda c: _set(c.prs, state=replace(c.prs.state, head_sha="9" * 40)),
        "pr_head_changed",
    ),
}


@pytest.mark.parametrize("name", sorted(CHANGES))
async def test_a_change_before_the_agent_starts_runs_no_model_and_spends_no_slot(
    tmp_path: Path, name: str
) -> None:
    ctx = await delivered(tmp_path)
    change, code = CHANGES[name]
    before_start(ctx, change(ctx))
    plans, implementations = len(ctx.agent.stories), len(ctx.agent.feedback)
    revision = await ctx.revise()
    _, second = await ctx.attempts()
    assert second.status is S.FAILED and second.failure_code == code
    assert (len(ctx.agent.stories), len(ctx.agent.feedback)) == (plans, implementations)
    assert ctx.publisher.updates == [] and len(ctx.publisher.requests) == 1
    assert used(ctx) == []
    assert revision.terminal and revision.reason == code
    assert revision.slot_released_at and revision.agent_started_at is None
    text = ctx.reporter.reports[-1][1]
    assert code in text and "No revision slot was used" in text


async def test_an_unchanged_comment_starts_the_agent_and_consumes_one_slot(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path)
    revision = await ctx.revise()
    assert revision.status is R.REVISION_DELIVERED
    assert used(ctx) == [revision.id]
    assert revision.agent_started_at and revision.slot_released_at is None


async def test_a_jira_timeout_before_the_agent_retries_and_keeps_one_reservation(
    tmp_path: Path,
) -> None:
    ctx = await delivered(tmp_path)
    before_start(ctx, _set(ctx.comments, error=JiraTimeoutError()))
    plans = len(ctx.agent.stories)
    revision = ctx.store.add(ctx.request_id)
    with pytest.raises(JobRetryableError):
        await ctx.handler(ctx.job(revision))
    assert len(ctx.agent.stories) == plans and used(ctx) == [revision.id]
    assert (await ctx.stored(revision)).agent_started_at is None
    ctx.comments.error = None
    ctx.handler._start = ctx.rig.runner.start
    await ctx.handler(ctx.job(revision, attempts=2))
    assert (await ctx.stored(revision)).status is R.REVISION_DELIVERED
    assert used(ctx) == [revision.id]


async def test_a_dead_job_before_the_agent_releases_the_reservation_once(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path)
    before_start(ctx, _set(ctx.comments, error=JiraTimeoutError()))
    revision = ctx.store.add(ctx.request_id)
    with pytest.raises(JobRetryableError):
        await ctx.handler(ctx.job(revision))
    job = ctx.job(revision, attempts=3, last_error="jira_timeout")
    await ctx.handler.on_dead(job)
    await ctx.handler.on_dead(job)
    stored = await ctx.stored(revision)
    assert stored.status is R.REVISION_FAILED and stored.slot_released_at
    assert used(ctx) == [] and ctx.store.releases == 1


async def test_an_edit_between_planning_and_implementation_stops_but_keeps_the_slot(
    tmp_path: Path,
) -> None:
    ctx = await delivered(tmp_path)
    real = ctx.agent.plan

    async def plan(*args: Any, **kw: Any) -> Any:
        result = await real(*args, **kw)
        ctx.comments.edited = True
        return result

    ctx.agent.plan = plan  # type: ignore[method-assign]
    implementations = len(ctx.agent.feedback)
    revision = await ctx.revise()
    _, second = await ctx.attempts()
    assert second.failure_code == "revision_comment_edited"
    assert len(ctx.agent.feedback) == implementations and ctx.publisher.updates == []
    assert used(ctx) == [revision.id] and revision.slot_released_at is None
    assert "No revision slot was used" not in ctx.reporter.reports[-1][1]


@pytest.mark.parametrize("name", ["edited", "deleted", "restricted", "pr_closed", "head_moved"])
async def test_a_refusal_before_the_claim_spends_no_slot(tmp_path: Path, name: str) -> None:
    ctx = await delivered(tmp_path)
    CHANGES[name][0](ctx)()
    revision = await ctx.revise()
    assert revision.terminal and revision.number is None and used(ctx) == []


async def _refused_start(ctx: Ctx, error: Exception) -> Revision:
    async def start_attempt(self: CodeChangeService, *args: Any, **kw: Any) -> Any:
        raise error

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(CodeChangeService, "start_attempt", start_attempt)
        return await ctx.revise()


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (ActiveAttemptError("revision_already_running"), "revision_already_running"),
        (ChangeValidationError("revision_parent_stale"), "revision_parent_stale"),
    ],
)
async def test_a_refusal_after_the_claim_releases_the_slot(
    tmp_path: Path, error: Exception, code: str
) -> None:
    ctx = await delivered(tmp_path, max_revisions=1)
    revision = await _refused_start(ctx, error)
    assert revision.reason == code and revision.slot_released_at and used(ctx) == []
    # corrected feedback under a new comment id still fits the budget
    assert (await ctx.revise("20002")).status is R.REVISION_DELIVERED


async def test_a_job_that_dies_between_claim_and_attempt_releases_the_slot(
    tmp_path: Path,
) -> None:
    ctx = await delivered(tmp_path)

    async def start_attempt(self: CodeChangeService, *args: Any, **kw: Any) -> Any:
        raise RuntimeError("store down")

    revision = ctx.store.add(ctx.request_id)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(CodeChangeService, "start_attempt", start_attempt)
        with pytest.raises(RuntimeError):
            await ctx.handler(ctx.job(revision))
    assert used(ctx) == [revision.id]
    await ctx.handler.on_dead(ctx.job(revision, attempts=3, last_error="RuntimeError"))
    assert used(ctx) == [] and (await ctx.stored(revision)).slot_released_at


@pytest.mark.parametrize("path", ["retry", "dead"])
async def test_a_crash_before_the_record_names_its_attempt_adopts_that_attempt(
    tmp_path: Path, path: str
) -> None:
    ctx = await delivered(tmp_path)
    real = ctx.store.transition

    async def crash(request_id: Any, revision_id: Any, target: Any, **fields: Any) -> Any:
        if target is R.REVISION_RUNNING:
            ctx.store.transition = real  # type: ignore[method-assign]
            raise RuntimeError("worker died")
        return await real(request_id, revision_id, target, **fields)

    ctx.store.transition = crash  # type: ignore[method-assign]
    revision = ctx.store.add(ctx.request_id)
    with pytest.raises(RuntimeError):
        await ctx.handler(ctx.job(revision))
    if path == "retry":
        await ctx.handler(ctx.job(revision, attempts=2))
        assert (await ctx.stored(revision)).status is R.REVISION_DELIVERED
        assert used(ctx) == [revision.id]
    else:
        await ctx.handler.on_dead(ctx.job(revision, attempts=3, last_error="x"))
        assert (await ctx.stored(revision)).status is R.REVISION_FAILED and used(ctx) == []
    assert len(await ctx.attempts()) == 2
    assert all(a.terminal for a in await ctx.attempts())


async def test_a_stale_reservation_of_a_finished_revision_is_reclaimed(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path, max_revisions=1)
    dead = ctx.store.add(ctx.request_id, comment_id="20009")
    await ctx.store.claim_slot(ctx.request_id, 1, dead.id)
    await ctx.store.transition(ctx.request_id, dead.id, R.REVISION_REJECTED, reason="x")
    revision = await ctx.revise("20002")
    assert revision.status is R.REVISION_DELIVERED and used(ctx) == [revision.id]


async def test_a_started_slot_is_never_released_and_a_release_happens_once(
    tmp_path: Path,
) -> None:
    ctx = await delivered(tmp_path)
    done = await ctx.revise()
    assert not await ctx.store.release_slot(ctx.request_id, done.id, "x")
    waiting = ctx.store.add(ctx.request_id, comment_id="20002")
    await ctx.store.claim_slot(ctx.request_id, 2, waiting.id)
    assert await ctx.store.release_slot(ctx.request_id, waiting.id, "x")
    assert not await ctx.store.release_slot(ctx.request_id, waiting.id, "x")
    assert not await ctx.store.start_slot(ctx.request_id, waiting.id)
    assert used(ctx) == [done.id]


async def test_a_lost_reservation_never_starts_the_agent(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path)
    before_start(ctx, ctx.store.slots.clear)
    plans = len(ctx.agent.stories)
    await ctx.revise()
    _, second = await ctx.attempts()
    assert second.failure_code == "revision_reservation_lost"
    assert len(ctx.agent.stories) == plans


async def test_concurrent_requests_never_exceed_the_budget(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path, max_revisions=1)
    first = ctx.store.add(ctx.request_id, comment_id="20001")
    second = ctx.store.add(ctx.request_id, comment_id="20002")
    await asyncio.gather(
        ctx.handler(ctx.job(first)), ctx.handler(ctx.job(second)), return_exceptions=True
    )
    assert len(used(ctx)) == 1 and len(ctx.publisher.updates) <= 1


async def test_a_duplicate_job_of_a_refused_revision_changes_nothing(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path, max_revisions=1)
    before_start(ctx, _set(ctx.comments, edited=True))
    revision = await ctx.revise()
    ctx.handler._start = ctx.rig.runner.start
    await ctx.handler(ctx.job(revision, attempts=2))
    assert used(ctx) == [] and ctx.store.releases == 1 and len(await ctx.attempts()) == 2
    ctx.comments.edited = False
    ctx.prs.state = replace(ctx.prs.state, head_sha=ctx.prs.state.head_sha)
    assert (await ctx.revise("20002")).status is R.REVISION_DELIVERED
    ctx.prs.state = replace(ctx.prs.state, head_sha=NEXT)
    assert (await ctx.revise("20003")).status is R.REVISION_LIMIT_REACHED
    assert len(used(ctx)) == 1


async def test_a_permanent_jira_error_before_the_claim_spends_no_slot(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path)
    ctx.comments.undated = True
    revision = ctx.store.add(ctx.request_id)
    with pytest.raises(JobFailedError):
        await ctx.handler(ctx.job(revision))
    assert used(ctx) == []
