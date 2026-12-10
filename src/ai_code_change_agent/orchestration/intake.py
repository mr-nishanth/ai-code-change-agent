"""Job handlers: intake of an accepted Jira Story, and resuming a paused workflow.

Intake never trusts the webhook payload: it re-reads the Story from Jira and takes its repositories
ONLY from the Summary's leading `[keyword, ...]` declaration, looked up in the repository mapping
table (one repository: a single-repository run; several: the multi-repository fan-out in declared
order; never from the description, never a default). Every
repository is authorised before anything starts by a live check with its owner's own credential
(application/repositories/live_resolver.py, application/multirepo/preflight.py); the canonical
target and the resolution snapshot are stored on the request, the single active attempt is created
(or re-used) and the workflow starts. A retried intake reuses what is stored (never re-reads a
possibly edited Summary or mapping) and only re-checks it live."""

import contextlib
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC
from functools import partial
from typing import Any

from ai_code_change_agent.application.changes.service import CodeChangeService
from ai_code_change_agent.application.jira.errors import (
    JiraIntegrationError,
    JiraIssueNotFoundError,
    JiraResponseError,
)
from ai_code_change_agent.application.jira.ports import JiraIssueReader
from ai_code_change_agent.application.jobs.queue import Job, JobFailedError, JobRetryableError
from ai_code_change_agent.application.multirepo.coordinator import (
    CHILD_JOB,
    REPORT_JOB,
    Coordinator,
    MultiRepoBlockedError,
    ReportRetryableError,
    ResolutionRetryableError,
)
from ai_code_change_agent.application.multirepo.models import ChildStatus, ReportState
from ai_code_change_agent.application.repositories.live_resolver import (
    SELECTION_ADVICE,
    LiveRepositoryResolver,
    selection_failure,
    story_text,
)
from ai_code_change_agent.application.repositories.summary_selection import (
    RepositoryMappingReader,
    declarations_of,
    resolve_summary,
)
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.domain.changes.errors import ChangeNotFoundError, InvalidTransitionError
from ai_code_change_agent.domain.changes.models import CodeChangeRequest
from ai_code_change_agent.domain.changes.multirepo import DeclarationError
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.domain.repositories.mapping import RepositoryResolution
from ai_code_change_agent.domain.repositories.resolution import ResolutionResult
from ai_code_change_agent.domain.repositories.selection import (
    REPOSITORY_IDENTITY_CHANGED,
    REPOSITORY_SELECTION_AMBIGUOUS,
    RepositorySelectionError,
)
from ai_code_change_agent.orchestration.langgraph.runner import CheckpointExpiredError

INTAKE = "code_change.intake"
RESUME = "code_change.resume"
CHILD = CHILD_JOB
PARENT_REPORT = REPORT_JOB
Launch = Callable[[uuid.UUID], Awaitable[Any]]
# Responses the client treats as unusable that are usually transient (a proxy or maintenance page,
# a truncated body, 408 Request Timeout, 425 Too Early): retried within the job's attempts.
_TRANSIENT_RESPONSES = frozenset({"unexpected_content_type", "malformed_json"})
_TRANSIENT_STATUSES = frozenset({408, 425})
_log = get_logger("intake")


def _transient(exc: JiraIntegrationError) -> bool:
    return isinstance(exc, JiraResponseError) and (
        str(exc) in _TRANSIENT_RESPONSES or exc.status_code in _TRANSIENT_STATUSES
    )


class IntakeHandler:
    def __init__(
        self,
        *,
        changes: CodeChangeService,
        jira: JiraIssueReader,
        resolver: LiveRepositoryResolver,
        mappings: RepositoryMappingReader,
        start: Launch,
        reporter: Any = None,  # DurableJiraReporter: one comment when no attempt can start
        coordinator: Coordinator | None = None,  # multi-repository Stories
        recovery: Any = None,  # dead_jobs.AttemptRecovery: ends an attempt a dead intake left
    ) -> None:
        self._coordinator = coordinator
        self._recovery = recovery
        self._reporter = reporter
        self._changes = changes
        self._jira = jira
        self._resolver = resolver
        self._mappings = mappings
        self._start = start

    async def __call__(self, job: Job) -> None:
        try:
            request_id = uuid.UUID(str(job.payload["code_change_request_id"]))
        except (KeyError, ValueError):
            raise JobFailedError("payload_invalid") from None
        request = await self._changes.get_request(request_id)
        if request.repository_id is not None and request.current_attempt_id is not None:
            # A re-run of this intake after it started its attempt (a retryable workflow error such
            # as an unknown delivery outcome or an unsaved failure report, or a crashed worker):
            # resume that attempt's workflow from its checkpoint. Jira is not read and the
            # repository is not resolved again, and a second attempt never starts. With an expired
            # checkpoint `start` runs the graph afresh; every step short-circuits on the attempt's
            # persisted status, so an ended attempt only reaches cleanup (reported once).
            await self._start(request.current_attempt_id)
            return
        try:
            issue = await self._jira.get_issue(request.jira_issue_key)
        except JiraIssueNotFoundError:
            raise await self._refused(request, "jira_issue_not_found") from None
        except JiraIntegrationError as exc:
            # Authentication, permission, a bad request or an unusable response will not fix
            # itself on a retry: dead at once, with the fixed code. Transient errors (429, 5xx
            # outages, timeouts) propagate unchanged, so the queue backs off and retries them.
            if _transient(exc):
                raise JobRetryableError(exc.code) from None
            if not exc.retryable:
                raise await self._refused(request, exc.code) from None
            raise
        if issue.project is None or issue.project.key != request.jira_project_key:
            raise await self._refused(request, "jira_project_changed")
        stored = request.target
        if stored is None and request.repository_id is not None:
            # assigned by an earlier release, before targets were stored: no identity to re-check,
            # and the Story is never read again to pick one
            raise await self._refused(request, "repository_target_missing", issue.key)
        if stored is None:
            try:  # the Summary declaration is the only selection (ADR-023)
                # A snapshot stored by an earlier delivery of this job is final: the Summary and
                # the mapping table are not read again.
                resolution = (
                    RepositoryResolution.from_document(request.resolution)
                    if request.resolution is not None
                    else await resolve_summary(issue.summary, self._mappings)
                )
            except RepositorySelectionError as exc:
                failed = selection_failure(exc)
                text = _repository_text(issue.key, exc.code, failed.detail, failed.advice)
                raise await self._refused(request, exc.code, issue.key, text) from None
            references = [r.reference for r in resolution.repositories]
            if len(references) > 1:
                # Two or more repositories declared: the multi-repository contract
                # (docs/MULTI-REPOSITORY.md), in declared order; the description only annotates
                # them (role, dependencies). Without a coordinator: ambiguous.
                if self._coordinator is None:
                    text = _repository_text(
                        issue.key,
                        REPOSITORY_SELECTION_AMBIGUOUS,
                        f"{len(references)} repositories",
                        SELECTION_ADVICE[REPOSITORY_SELECTION_AMBIGUOUS],
                    )
                    raise await self._refused(
                        request, REPOSITORY_SELECTION_AMBIGUOUS, issue.key, text
                    )
                try:
                    declarations = declarations_of(resolution, story_text(issue))
                except DeclarationError as exc:
                    text = _not_started(issue.key, f"invalid repository dependencies: {exc}")
                    raise await self._refused(request, exc.code, issue.key, text) from None
                try:
                    await self._coordinator.start(
                        request_id,
                        issue.key,
                        request.jira_project_key,
                        declarations,
                        on_authorised=partial(self._record, request_id, resolution),
                    )
                except ResolutionRetryableError as exc:  # nothing was stored: retry the whole check
                    await self._unless_resolved(job, request, issue.key, exc.result)
                except MultiRepoBlockedError as exc:
                    raise await self._refused(request, exc.code, issue.key, exc.report) from None
                return
            result = await self._resolver.authorise(references[0])
            if result.verification is not None:  # the safe preflight record, never a secret
                _log.info("repository_preflight", issue_key=issue.key, **_record(result))
            await self._unless_resolved(job, request, issue.key, result)
            assert result.repository_id and result.profile_version_id  # noqa: S101 - resolved
            await self._changes.assign_repository(
                request_id,
                result.repository_id,
                result.profile_version_id,
                target=result.target,
                resolution=resolution.as_document(),
            )
        else:
            # A retry after the target was stored but before the attempt started: the stored
            # identity is reused (the Story is not read for a repository again) and re-checked
            # live; the provider's immutable id must still be the one stored.
            result = await self._resolver.recheck(stored)
            await self._unless_resolved(job, request, issue.key, result)
            assert result.target is not None  # noqa: S101 - resolved
            if not result.target.same_repository(stored):
                text = _repository_text(
                    issue.key,
                    REPOSITORY_IDENTITY_CHANGED,
                    stored.full_name,
                    f"{stored.full_name} now names another repository than the one this Story "
                    "was started for; file a new Story to work on it.",
                )
                raise await self._refused(request, REPOSITORY_IDENTITY_CHANGED, issue.key, text)
        attempt = await self._changes.start_attempt(request_id)
        await self._start(attempt.id)

    async def _record(self, request_id: uuid.UUID, resolution: RepositoryResolution) -> None:
        """Store the snapshot before a multi-repository parent is created. When another worker
        stored a different one first (an expired lease), this run stops and the retry uses it, so
        the snapshot always names the repositories the children run on."""
        mine = resolution.as_document()
        stored = await self._changes.record_resolution(request_id, mine)
        if stored.resolution is None or stored.resolution["repositories"] != mine["repositories"]:
            raise JobRetryableError("repository_resolution_changed")

    async def _unless_resolved(
        self, job: Job, request: CodeChangeRequest, issue_key: str, result: ResolutionResult
    ) -> None:
        """A rate limit or an outage retries the job: it is rescheduled through the queue after
        the provider's wait (never waited out in the worker slot), within the job's attempts
        (JOB_MAX_ATTEMPTS). On the last attempt the Story is refused with that code and when the
        limit resets. Any other failure refuses the Story once with its fixed code and what to
        fix."""
        if result.resolved:
            return
        code = result.failure_code
        if result.retryable:
            _log.warning(
                "repository_check_retryable",
                code=code,
                attempt=job.attempts,
                max_attempts=job.max_attempts,
                retry_after_seconds=result.retry_after_seconds,
            )
            if job.attempts < job.max_attempts:
                raise JobRetryableError(code, retry_after_seconds=result.retry_after_seconds)
            text = _retries_exhausted_text(issue_key, code, result, job.attempts)
            raise await self._refused(request, code, issue_key, text)
        text = _repository_text(issue_key, code, result.detail, result.advice)
        raise await self._refused(request, code, issue_key, text)

    async def on_dead(self, job: Job) -> None:
        """The worker's hook for an intake job that ended DEAD by any path (a refusal, a transient
        Jira error or an unexpected exception on the last attempt, or a worker that died on the
        last attempt). Idempotent:

        * no attempt was started: the request ends BLOCKED instead of RECEIVED; when this hook is
          what blocked it (not a refusal, which reported itself), Jira gets one "could not start"
          comment with the job's code, through the same per-request report as a refusal;
        * the intake died while running the workflow it started: that attempt ends
          (`AttemptRecovery.end_attempt`: FAILED with `job_attempts_exhausted`, reported once);
        * a multi-repository parent it created advances (children run as their own jobs)."""
        try:
            request_id = uuid.UUID(str(job.payload["code_change_request_id"]))
        except (KeyError, ValueError):
            return
        try:
            request = await self._changes.get_request(request_id)
        except ChangeNotFoundError:
            return
        if request.current_attempt_id is not None:
            if self._recovery is not None:
                await self._recovery.end_attempt(request.current_attempt_id, job.last_error)
            return
        if self._coordinator is not None:
            found = await self._coordinator.store.find_by_request(request_id)
            if found is not None:
                await self._coordinator.advance(found[0].id)
                return
        if request.status != "RECEIVED":
            return  # refused (and reported) already
        code = job.last_error or "job_dead"
        text = _not_started(
            request.jira_issue_key,
            f"intake failed on every attempt ({code}); no attempt was started",
            advice="not automatically; an operator must check the cause and resubmit",
        )
        report_id = intake_report_id(request_id)
        # the report is stored before the request is blocked: a failure in between leaves either
        # nothing changed (the hook runs again) or a stored report the worker's retry delivers
        await self._prepare(request.jira_issue_key, text, report_id)
        if await self._changes.refuse_request(request_id):
            if self._reporter is not None:
                await self._reporter.report(request.jira_issue_key, text, report_id=report_id)
        else:
            await self._cancel_unless_blocked(request_id, report_id)

    async def _cancel_unless_blocked(self, request_id: uuid.UUID, report_id: str) -> bool:
        """Blocking was refused: when the request is not BLOCKED either, an attempt started
        meanwhile, so the stored "no attempt was started" report must never be delivered (a
        BLOCKED request was refused by another run, whose report keeps the same id)."""
        if (await self._changes.get_request(request_id)).status == AttemptStatus.BLOCKED.value:
            return False
        cancel = getattr(self._reporter, "cancel", None)
        if cancel is not None:
            await cancel(report_id)
        return True  # an attempt exists: nothing may say none was started

    async def _prepare(self, issue_key: str, text: str, report_id: str) -> None:
        prepare = getattr(self._reporter, "prepare", None)
        if prepare is not None:
            await prepare(issue_key, text, report_id=report_id)

    async def _refused(
        self,
        request: CodeChangeRequest,
        code: str,
        issue_key: str | None = None,
        text: str | None = None,
    ) -> JobFailedError:
        """The intake job ends DEAD with `code`, so no attempt will start from it: the report is
        stored (not posted), then the request becomes BLOCKED (idempotent), then Jira is told, so
        a failure at any point either retries the job or leaves a stored report the worker's retry
        delivers; it is never lost. A request already BLOCKED when this run began was refused
        and reported by an earlier run (its lease expired before the job failed): no second
        comment. The report is durable and keyed per request (`intake-<rid>`): a transient Jira
        failure is retried and an overlapping run never posts it twice."""
        report_id = intake_report_id(request.id)
        tells = text is not None and issue_key is not None and self._reporter is not None
        if tells and request.status != AttemptStatus.BLOCKED.value:
            assert text is not None and issue_key is not None  # noqa: S101 - checked above
            await self._prepare(issue_key, text, report_id)  # stored before BLOCKED is written
        changed = await self._changes.refuse_request(request.id)
        unchanged = not changed and tells and request.status != AttemptStatus.BLOCKED.value
        if unchanged and await self._cancel_unless_blocked(request.id, report_id):
            return JobFailedError(code)
        first = changed or request.status != AttemptStatus.BLOCKED.value
        if first and tells:
            assert text is not None and issue_key is not None  # noqa: S101 - checked above
            await self._reporter.report(issue_key, text, report_id=report_id)
        return JobFailedError(code)


def _record(result: ResolutionResult) -> dict[str, object]:
    return result.verification.as_dict() if result.verification is not None else {}


def intake_report_id(request_id: uuid.UUID) -> str:
    """The one report a Story gets when no attempt starts from its intake (refusal or DEAD job)."""
    return f"intake-{request_id}"


def _repository_text(issue_key: str, code: str, detail: str, advice: str | None) -> str:
    """The Jira report of a refused repository selection: the fixed code, the (validated) detail
    and what to fix. Never Story text that failed validation, never a token."""
    reason = f"{code} ({detail})" if detail and detail != code else code
    return (
        f"AI Code Change Agent could not start {issue_key}.\nReason: {reason}.\n"
        f"Fix: {advice or 'start the Summary with [keyword], then the task title'}\n"
        "Retryable: no, the cause must be fixed first."
    )


def _retries_exhausted_text(
    issue_key: str, code: str, result: ResolutionResult, attempts: int
) -> str:
    """The Jira report of a repository check that failed for a temporary cause on every attempt:
    what happened, when GitHub's rate limit resets (when known) and what to do."""
    if result.reset_at is not None:
        when = result.reset_at.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
        reason = (
            f"GitHub's API rate limit for the owner's token was still exhausted after {attempts} "
            f"attempts; it resets at {when}"
        )
    else:
        reason = f"GitHub's API was still unavailable or rate limited after {attempts} attempts"
    return (
        f"AI Code Change Agent could not start {issue_key}.\nReason: {code} ({result.detail}): "
        f"{reason}.\nFix: {result.advice or 'wait, then file the Story again'} File a new Story "
        "after that time (this one will not start again). If this repeats, run fewer Stories at "
        "once or lower ACCA_GITHUB_MAX_REQUESTS_PER_JOB.\n"
        "Retryable: not automatically; its automatic retries were used up."
    )


def _not_started(
    issue_key: str, reason: str, *, advice: str = "no, the cause must be fixed first"
) -> str:
    return (
        f"AI Code Change Agent could not start {issue_key}.\nReason: {reason}.\n"
        f"Retryable: {advice}."
    )


class ChildHandler:
    """Runs one multi-repository child: its own attempt, workspace, agent context, validation
    and draft PR. Re-running the job (crash, lease expiry) resumes the same attempt."""

    def __init__(
        self, *, coordinator: Coordinator, changes: CodeChangeService, start: Launch
    ) -> None:
        self._coordinator = coordinator
        self._changes = changes
        self._start = start

    async def __call__(self, job: Job) -> None:
        try:
            child_id = uuid.UUID(str(job.payload["child_id"]))
        except (KeyError, ValueError):
            raise JobFailedError("payload_invalid") from None
        store = self._coordinator.store
        child = await store.child(child_id)
        if child is None:
            raise JobFailedError("child_not_found")
        if child.terminal:
            await self._coordinator.advance(child.parent_id)
            return
        if child.attempt_id is not None:
            previous = await self._changes.get_attempt(child.attempt_id)
            if previous.terminal:  # finished before the worker could record it
                await self._coordinator.child_finished(child.id, previous)
                return
        parent, _ = await store.load(child.parent_id)
        attempt = await self._changes.start_repository_attempt(
            parent.request_id,
            child.repository_id,
            child.profile_version_id,
            target=child.target,  # authorised at start; re-checked live before every use
        )
        await store.update_child(
            child.id,
            frozenset({ChildStatus.QUEUED, ChildStatus.RUNNING}),
            status=ChildStatus.RUNNING,
            attempt_id=attempt.id,
        )
        await self._start(attempt.id)
        finished = await self._changes.get_attempt(attempt.id)
        if finished.terminal:
            await self._coordinator.child_finished(child.id, finished)


class ParentReportHandler:
    """Retries the aggregated Jira comment of a multi-repository parent (never re-runs a child).
    A retryable outcome raises, so the job queue backs off and runs it again; a worker crash
    leaves the job leased, and the next claim reconciles with Jira before any new POST."""

    def __init__(self, *, coordinator: Coordinator) -> None:
        self._coordinator = coordinator

    async def __call__(self, job: Job) -> None:
        try:
            parent_id = uuid.UUID(str(job.payload["parent_id"]))
        except (KeyError, ValueError):
            raise JobFailedError("payload_invalid") from None
        state = await self._coordinator.report(parent_id)
        if state is ReportState.RETRYABLE_FAILURE:
            raise ReportRetryableError("jira_report_retryable")


class ResumeHandler:
    """Resumes an attempt after an approval. When the workflow's checkpoint has expired
    (ACCA_CHECKPOINT_TTL_DAYS) the attempt cannot resume: it becomes FAILED with
    `checkpoint_expired`, which releases its active guard, is reported to Jira through the
    workflow's own once-per-attempt report (`report`, the cleanup step), and the job ends with
    that code.

    A multi-repository child that paused at a gate is finished here: once the resumed (or
    expired) attempt is terminal the coordinator records the child and advances its parent, so
    the parent never stays RUNNING after its last child. Children report only through the
    parent's aggregated comment, including an old attempt that retry-child unlinked from its
    child (its request still has the parent). `around` wraps the run (the cost report), so it
    already sees the expired attempt as FAILED."""

    def __init__(
        self,
        resume: Launch,
        *,
        changes: CodeChangeService | None = None,
        coordinator: Coordinator | None = None,
        report: Launch | None = None,
        around: Callable[[Launch], Launch] | None = None,
    ) -> None:
        self._resume = resume
        self._changes = changes
        self._coordinator = coordinator
        self._report = report
        self._run = (around or (lambda launch: launch))(self._resume_or_expire)

    async def __call__(self, job: Job) -> None:
        try:
            attempt_id = uuid.UUID(str(job.payload["attempt_id"]))
        except (KeyError, ValueError):
            raise JobFailedError("payload_invalid") from None
        try:
            await self._run(attempt_id)
        except CheckpointExpiredError as exc:
            _log.warning("attempt_checkpoint_expired", attempt_id=str(attempt_id))
            if (
                not await self._child_finished(attempt_id)
                and self._report is not None
                and not await self._of_multi_repo_request(attempt_id)
            ):
                await self._report(attempt_id)
            raise JobFailedError(exc.code) from None
        await self._child_finished(attempt_id)

    async def _resume_or_expire(self, attempt_id: uuid.UUID) -> Any:
        try:
            return await self._resume(attempt_id)
        except CheckpointExpiredError as exc:
            if self._changes is not None:
                with contextlib.suppress(InvalidTransitionError):  # already terminal
                    await self._changes.transition(
                        attempt_id, AttemptStatus.FAILED, failure_code=exc.code
                    )
            raise

    async def _of_multi_repo_request(self, attempt_id: uuid.UUID) -> bool:
        """True when the attempt's request has a multi-repository parent. Covers an attempt no
        child links any more (retry-child cleared the link): it was a child's, so it is reported
        only through the parent's aggregated comment, never as a single-repository failure."""
        if self._coordinator is None or self._changes is None:
            return False
        attempt = await self._changes.get_attempt(attempt_id)
        return await self._coordinator.store.find_by_request(attempt.request_id) is not None

    async def _child_finished(self, attempt_id: uuid.UUID) -> bool:
        """True when the attempt belongs to a multi-repository child (notified if terminal)."""
        if self._coordinator is None or self._changes is None:
            return False
        child = await self._coordinator.store.child_by_attempt(attempt_id)
        if child is None:
            return False
        attempt = await self._changes.get_attempt(attempt_id)
        if attempt.terminal:  # still at a gate: nothing to record yet (manual approval)
            await self._coordinator.child_finished(child.id, attempt)
        return True
