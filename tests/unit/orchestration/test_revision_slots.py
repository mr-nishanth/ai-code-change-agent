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
from ai_code_change_agent.application.dependencies import python as python_dependencies
from ai_code_change_agent.application.jira.errors import (
    JiraAuthenticationError,
    JiraIssueNotFoundError,
    JiraPermissionError,
    JiraTimeoutError,
)
from ai_code_change_agent.application.jobs.queue import JobFailedError, JobRetryableError
from ai_code_change_agent.domain.changes.errors import ActiveAttemptError, ChangeValidationError
from ai_code_change_agent.domain.changes.revisions import (
    Revision,
    RevisionRejection,
    RevisionStatus,
)
from ai_code_change_agent.domain.changes.states import AttemptStatus as S
from ai_code_change_agent.domain.dependencies.policy import DependencyPolicyError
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
    results = await asyncio.gather(
        ctx.handler(ctx.job(first)), ctx.handler(ctx.job(second)), return_exceptions=True
    )
    assert list(results) == [None, None]
    ended = [await ctx.stored(first), await ctx.stored(second)]
    assert sorted(r.status for r in ended) == sorted([R.REVISION_DELIVERED, R.REVISION_REJECTED])
    (refused,) = [r for r in ended if r.status is R.REVISION_REJECTED]
    (winner,) = [r for r in ended if r.status is R.REVISION_DELIVERED]
    assert refused.reason == "revision_already_running"
    assert used(ctx) == [winner.id] and len(ctx.publisher.updates) == 1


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


# ----- fix wave: overlapping runs, failed releases, missing wiring, preparation failures --------


async def test_a_released_reservation_reclaimed_by_its_revision_can_start(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path)
    revision = ctx.store.add(ctx.request_id)
    await ctx.store.claim_slot(ctx.request_id, 1, revision.id)
    assert await ctx.store.release_slot(ctx.request_id, revision.id, None)
    assert await ctx.store.claim_slot(ctx.request_id, 1, revision.id) == revision.id
    assert await ctx.store.start_slot(ctx.request_id, revision.id)
    stored = await ctx.stored(revision)
    assert stored.agent_started_at and stored.slot_released_at is None
    assert not await ctx.store.release_slot(ctx.request_id, revision.id, None)


async def _overlapped(ctx: Ctx) -> Revision:
    """Another run of the same job holds the reservation and moved the record to RUNNING."""
    revision = ctx.store.add(ctx.request_id)
    await ctx.store.claim_slot(ctx.request_id, 1, revision.id)
    await ctx.store.transition(ctx.request_id, revision.id, R.REVISION_QUEUED, number=1)
    await ctx.store.transition(ctx.request_id, revision.id, R.REVISION_RUNNING)
    return revision


async def test_a_move_conflict_with_a_live_run_keeps_its_reservation(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path)
    stale = await _overlapped(ctx)
    with pytest.raises(JobRetryableError):
        await ctx.handler._move(stale, R.REVISION_QUEUED, number=1)
    assert used(ctx) == [stale.id] and ctx.store.releases == 0
    assert (await ctx.stored(stale)).status is R.REVISION_RUNNING


async def test_a_move_conflict_with_a_finished_record_releases_the_reservation(
    tmp_path: Path,
) -> None:
    ctx = await delivered(tmp_path)
    stale = ctx.store.add(ctx.request_id)
    await ctx.store.claim_slot(ctx.request_id, 1, stale.id)
    await ctx.store.transition(ctx.request_id, stale.id, R.REVISION_REJECTED, reason="x")
    with pytest.raises(JobFailedError):
        await ctx.handler._move(stale, R.REVISION_QUEUED, number=1)
    assert used(ctx) == [] and (await ctx.stored(stale)).slot_released_at


async def test_a_refusal_by_an_overlapping_run_never_touches_the_live_run(
    tmp_path: Path,
) -> None:
    ctx = await delivered(tmp_path)
    stale = await _overlapped(ctx)
    reports = len(ctx.reporter.reports)
    await ctx.handler._refuse(stale, RevisionRejection.ALREADY_RUNNING)
    stored = await ctx.stored(stale)
    assert stored.status is R.REVISION_RUNNING and stored.slot_released_at is None
    assert used(ctx) == [stale.id] and ctx.store.releases == 0
    assert len(ctx.reporter.reports) == reports


async def test_a_refusal_of_a_finished_record_releases_nothing(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path)
    done = await ctx.revise()
    reports = len(ctx.reporter.reports)
    await ctx.handler._refuse(done, RevisionRejection.JOB_DEAD)
    assert (await ctx.stored(done)) == done and ctx.store.releases == 0
    assert len(ctx.reporter.reports) == reports


def _crash_naming_the_attempt(ctx: Ctx) -> None:
    real = ctx.store.transition

    async def crash(request_id: Any, revision_id: Any, target: Any, **fields: Any) -> Any:
        if target is R.REVISION_RUNNING:
            ctx.store.transition = real  # type: ignore[method-assign]
            raise RuntimeError("worker died")
        return await real(request_id, revision_id, target, **fields)

    ctx.store.transition = crash  # type: ignore[method-assign]


async def test_an_overlapping_run_adopts_the_attempt_the_other_run_started(
    tmp_path: Path,
) -> None:
    ctx = await delivered(tmp_path)
    _crash_naming_the_attempt(ctx)
    revision = ctx.store.add(ctx.request_id)
    with pytest.raises(RuntimeError):
        await ctx.handler(ctx.job(revision))
    # this run read the record before the attempt existed: it must adopt, never refuse itself
    await ctx.handler._run(await ctx.stored(revision))
    stored = await ctx.stored(revision)
    assert stored.status is R.REVISION_DELIVERED and used(ctx) == [revision.id]
    assert len(await ctx.attempts()) == 2 and len(ctx.publisher.updates) == 1


async def test_an_attempt_started_by_the_other_run_meanwhile_is_adopted(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path)
    real = CodeChangeService.start_attempt

    async def start_attempt(self: CodeChangeService, *args: Any, **kw: Any) -> Any:
        await real(self, *args, **kw)  # the other run won the race
        raise ActiveAttemptError("revision_already_running")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(CodeChangeService, "start_attempt", start_attempt)
        revision = await ctx.revise()
    assert revision.status is R.REVISION_DELIVERED and used(ctx) == [revision.id]
    assert len(await ctx.attempts()) == 2 and len(ctx.publisher.updates) == 1


def _failing_release(ctx: Ctx, calls: set[int]) -> list[int]:
    """release_slot raises on the given 1-based calls."""
    real, seen = ctx.store.release_slot, [0]

    async def release(request_id: Any, revision_id: Any, reason: Any) -> bool:
        seen[0] += 1
        if seen[0] in calls:
            raise RuntimeError("store down")
        return await real(request_id, revision_id, reason)

    ctx.store.release_slot = release  # type: ignore[method-assign]
    return seen


@pytest.mark.parametrize(("path", "calls"), [("cleanup", {1}), ("finish", {2, 3})])
async def test_a_failed_release_leaves_the_record_open_and_a_rerun_ends_it(
    tmp_path: Path, path: str, calls: set[int]
) -> None:
    ctx = await delivered(tmp_path)
    before_start(ctx, _set(ctx.comments, edited=True))
    _failing_release(ctx, calls)
    revision = ctx.store.add(ctx.request_id)
    with pytest.raises(Exception):  # noqa: B017 - the store outage surfaces
        await ctx.handler(ctx.job(revision))
    stored = await ctx.stored(revision)
    # cleanup: nothing released yet; finish: cleanup released, the record's end failed
    assert not stored.terminal and used(ctx) == ([revision.id] if path == "cleanup" else [])
    ctx.handler._start = ctx.rig.runner.start
    await ctx.handler(ctx.job(revision, attempts=2))
    stored = await ctx.stored(revision)
    assert stored.status is R.REVISION_FAILED and stored.reason == "revision_comment_edited"
    assert stored.slot_released_at and used(ctx) == []
    _, second = await ctx.attempts()
    assert ctx.ids().count(f"revision-{revision.id}-result") == 1
    text = next(t for _, t, rid in ctx.reporter.reports if rid == f"revision-{revision.id}-result")
    assert "revision_comment_edited" in text and "No revision slot was used" in text
    assert second.status is S.FAILED


async def test_a_failed_attempt_whose_report_was_lost_is_reported_on_resume(
    tmp_path: Path,
) -> None:
    ctx = await delivered(tmp_path)
    before_start(ctx, _set(ctx.comments, edited=True))
    real, failed = ctx.reporter.report, [False]

    async def report(issue_key: str, text: str, *, report_id: str | None = None) -> str:
        if not failed[0]:
            failed[0] = True
            raise RuntimeError("jira down")
        return await real(issue_key, text, report_id=report_id)

    ctx.reporter.report = report  # type: ignore[method-assign]
    revision = ctx.store.add(ctx.request_id)
    with pytest.raises(Exception):  # noqa: B017 - the report failure surfaces
        await ctx.handler(ctx.job(revision))
    ctx.handler._start = ctx.rig.runner.start
    await ctx.handler(ctx.job(revision, attempts=2))
    assert f"revision-{revision.id}-result" in ctx.ids()
    assert (await ctx.stored(revision)).status is R.REVISION_FAILED


async def test_no_revision_check_wired_fails_closed_before_the_agent(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path)
    ctx.rig.deps.revision_check = None
    plans = len(ctx.agent.stories)
    revision = await ctx.revise()
    _, second = await ctx.attempts()
    assert second.status is S.FAILED and second.failure_code == "revision_check_unavailable"
    assert len(ctx.agent.stories) == plans and ctx.publisher.updates == []
    assert used(ctx) == [] and revision.slot_released_at and revision.agent_started_at is None


async def test_no_revision_check_wired_fails_closed_before_the_push(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path)
    real = ctx.agent.implement

    async def implement(*args: Any, **kw: Any) -> Any:
        result = await real(*args, **kw)
        ctx.rig.deps.revision_check = None
        return result

    ctx.agent.implement = implement  # type: ignore[method-assign]
    revision = await ctx.revise()
    _, second = await ctx.attempts()
    assert second.status is S.FAILED and second.failure_code == "revision_check_unavailable"
    assert ctx.publisher.updates == [] and used(ctx) == [revision.id]


async def test_a_preparation_failure_before_the_agent_spends_no_slot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx = await delivered(tmp_path)

    def refuse(*args: Any, **kw: Any) -> Any:
        raise DependencyPolicyError("dependency_request_invalid")

    monkeypatch.setattr(python_dependencies, "discover_repository_dependencies", refuse)
    plans = len(ctx.agent.stories)
    revision = await ctx.revise()
    _, second = await ctx.attempts()
    assert second.terminal and second.failure_code == "dependency_request_invalid"
    assert len(ctx.agent.stories) == plans
    assert used(ctx) == [] and revision.slot_released_at and revision.agent_started_at is None
    assert revision.status is R.REVISION_FAILED
    assert "No revision slot was used" in ctx.reporter.reports[-1][1]


@pytest.mark.parametrize("status", [R.REVISION_RUNNING, R.REVISION_VALIDATING, R.REVISION_QUEUED])
async def test_a_stale_refusal_never_ends_a_record_another_run_owns(
    tmp_path: Path, status: RevisionStatus
) -> None:
    ctx = await delivered(tmp_path)
    stale = ctx.store.add(ctx.request_id)
    await ctx.store.claim_slot(ctx.request_id, 1, stale.id)
    await ctx.store.transition(ctx.request_id, stale.id, R.REVISION_QUEUED, number=1)
    if status is R.REVISION_QUEUED:  # the record already names the other run's attempt
        await ctx.store.transition(ctx.request_id, stale.id, status, attempt_id=uuid.uuid4())
    else:
        await ctx.store.transition(ctx.request_id, stale.id, R.REVISION_RUNNING)
        await ctx.store.transition(ctx.request_id, stale.id, status)
    before, reports = await ctx.stored(stale), len(ctx.reporter.reports)
    # AWAITING_HUMAN_INTERVENTION is also legal from RUNNING and VALIDATING
    await ctx.handler._refuse(
        stale, RevisionRejection.PR_HEAD_CHANGED, R.AWAITING_HUMAN_INTERVENTION
    )
    assert await ctx.stored(stale) == before
    assert used(ctx) == [stale.id] and ctx.store.releases == 0
    assert len(ctx.reporter.reports) == reports


async def test_adopting_an_attempt_the_record_names_never_moves_it_back(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path)
    _crash_naming_the_attempt(ctx)
    stale = ctx.store.add(ctx.request_id)
    with pytest.raises(RuntimeError):
        await ctx.handler(ctx.job(stale))
    _, own = await ctx.attempts()
    await ctx.store.transition(ctx.request_id, stale.id, R.REVISION_RUNNING, attempt_id=own.id)
    await ctx.store.transition(ctx.request_id, stale.id, R.REVISION_VALIDATING)

    async def start(attempt_id: uuid.UUID) -> Any:
        return None  # the other run is still working on it

    ctx.handler._start = start
    assert await ctx.handler._adopt_own(stale, await ctx.attempts())
    assert (await ctx.stored(stale)).status is R.REVISION_VALIDATING


@pytest.mark.parametrize("last", [False, True])
async def test_a_run_overtaken_by_a_live_run_never_makes_the_job_dead(
    tmp_path: Path, last: bool
) -> None:
    ctx = await delivered(tmp_path)
    real = ctx.handler._claim_slot

    async def claim(revision: Revision) -> int:
        number = await real(revision)  # then the other run of this job overtakes this one
        await ctx.store.transition(ctx.request_id, revision.id, R.REVISION_QUEUED, number=number)
        await ctx.store.transition(ctx.request_id, revision.id, R.REVISION_RUNNING)
        return number

    ctx.handler._claim_slot = claim  # type: ignore[method-assign]
    revision = ctx.store.add(ctx.request_id)
    if last:  # out of attempts: a DEAD job would let on_dead end the other run's attempt
        job = ctx.job(revision)
        await ctx.handler(replace(job, attempts=job.max_attempts))
    else:
        with pytest.raises(JobRetryableError):
            await ctx.handler(ctx.job(revision))
    assert (await ctx.stored(revision)).status is R.REVISION_RUNNING
    assert used(ctx) == [revision.id] and ctx.store.releases == 0


async def test_an_overtaken_last_attempt_resumes_the_recorded_attempt(tmp_path: Path) -> None:
    """The other run may have died: succeeding here without resuming would strand its attempt."""
    ctx = await delivered(tmp_path)
    real = ctx.handler._claim_slot
    other = uuid.uuid4()
    resumed: list[uuid.UUID] = []

    async def claim(revision: Revision) -> int:
        number = await real(revision)
        await ctx.store.transition(ctx.request_id, revision.id, R.REVISION_QUEUED, number=number)
        await ctx.store.transition(
            ctx.request_id, revision.id, R.REVISION_RUNNING, attempt_id=other
        )
        return number

    async def resume(revision: Revision, attempt_id: uuid.UUID) -> None:
        resumed.append(attempt_id)

    ctx.handler._claim_slot = claim  # type: ignore[method-assign]
    ctx.handler._resume = resume  # type: ignore[method-assign]
    job = ctx.job(ctx.store.add(ctx.request_id))
    await ctx.handler(replace(job, attempts=job.max_attempts))
    assert resumed == [other]
