"""Same-PR review revision job (`code_change.revise`, ADR-022, rulings R4-R11).

The webhook recorded an authorised `/acca` comment as a revision record and this job. The handler
trusts nothing from the webhook beyond the ids:

1. it re-reads the comment from Jira (deleted or no longer visible: refused; a role/group
   restricted or edited comment: refused), drops the platform account's own comments (`/myself`,
   report marker), authorises the author dynamically (only the issue's reporter or assignee, read
   from Jira REST at revision time; anyone else: `revision_not_authorized`, a short reply that
   names no account), then parses the command from that authoritative text. Any issue type;
2. it resolves the Story's request (single repository only; a multi-repository Story is refused
   with `revision_multirepo_unsupported`) and the latest COMPLETED attempt that recorded a pull
   request pointer (none: `revision_pr_missing`); any active attempt refuses it
   (`revision_already_running`);
3. it reads the pull request live with the owner's own credential: closed or merged is
   `revision_pr_closed`; a head that moved away from the recorded head is `pr_head_changed`
   (AWAITING_HUMAN_INTERVENTION, nothing is touched);
4. it reserves the next revision slot (its own reservation from an earlier run first; a stale
   reservation of a finished revision is released first; AGENT_MAX_REVIEW_REVISIONS reached:
   REVISION_LIMIT_REACHED), stores the feedback on the record (REVISION_QUEUED), starts a NEW
   attempt linked to the delivered one with the pull request's head as its baseline
   (`start_attempt(revision=...)`, REVISION_RUNNING) and runs the normal workflow (plan, gates,
   implement, validation, final gate, fast-forward delivery to the same branch, report).

A slot is consumed only when the agent actually starts: the steps re-run `precheck` (the comment,
its author and text, the pull request) immediately before every agent run and only then mark the
slot started (`RevisionStore.start_slot`). Until then the reservation is releasable: a refusal
after the claim, a dead job, or an attempt that ended before any agent ran gives it back
(`release_slot`) before the record's terminal transition.

Refusals are reported once (`revision-<id>-rejected`); only the bot's own comment is recorded
silently. Transient Jira/GitHub failures retry the
job; when its attempts run out, `on_dead` refuses the revision (or ends its attempt) and reports.
Every write is idempotent: a redelivered job resumes the revision's attempt, never starts a second
one (an attempt started before the record named it is adopted, never refused as
`revision_already_running`), and a terminal revision is never re-run. Two runs of the same job can
overlap (lease expiry): a run whose record moved on under it, or that finds the revision's own
attempt, adopts that attempt or stops; it never releases or refuses the other run's reservation.
Resuming an attempt that already ended undelivered re-runs the workflow's idempotent cleanup, so a
release or a failure report a crashed run did not finish is not lost."""

import contextlib
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from ai_code_change_agent.application.changes.service import CodeChangeService
from ai_code_change_agent.application.delivery.errors import DeliveryError
from ai_code_change_agent.application.jira.errors import (
    JiraIntegrationError,
    JiraIssueNotFoundError,
    JiraPermissionError,
)
from ai_code_change_agent.application.jobs.queue import Job, JobFailedError, JobRetryableError
from ai_code_change_agent.application.revisions.ports import (
    CommentReader,
    PullRequestReader,
    RevisionConflictError,
    RevisionStore,
)
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.domain.changes.errors import (
    ActiveAttemptError,
    ChangeNotFoundError,
    ChangeValidationError,
)
from ai_code_change_agent.domain.changes.models import CodeChangeAttempt
from ai_code_change_agent.domain.changes.revisions import (
    REVISION_TERMINAL,
    SILENT_REJECTIONS,
    Revision,
    RevisionLink,
    RevisionRejection,
    RevisionStatus,
    newest_delivered,
)
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.domain.webhooks.revision_command import (
    MAX_FEEDBACK_CHARS,
    CommandError,
    is_platform_report,
    parse_revise,
)
from ai_code_change_agent.orchestration.steps import end_revision_record
from ai_code_change_agent.orchestration.transient import GITHUB_TRANSIENT_CODES

REVISE = "code_change.revise"
Launch = Callable[[uuid.UUID], Awaitable[Any]]
_log = get_logger("revision")
Rj = RevisionRejection
_EXPLAIN: dict[str, str] = {
    Rj.COMMAND_INVALID: "the comment is not a valid '/acca revise <feedback>' command",
    Rj.COMMENT_UNAVAILABLE: "the comment was deleted or is not visible to ACCA's Jira account",
    Rj.NOT_AUTHORIZED: (
        "only the issue's reporter or assignee may request a revision; ask one of them to post "
        "the '/acca revise <feedback>' comment"
    ),
    Rj.COMMENT_EDITED: (
        "the comment was edited after it was posted; post a new '/acca revise <feedback>' "
        "comment instead of editing one"
    ),
    Rj.PARENT_STALE: (
        "another revision of this pull request was delivered while this one was being checked; "
        "post the request again if it is still needed"
    ),
    Rj.COMMENT_RESTRICTED: (
        "the comment is restricted to a role or group; a revision request must be visible to "
        "everyone who can see the Story"
    ),
    Rj.MULTIREPO_UNSUPPORTED: (
        "review revisions are supported for single-repository Stories only (this Story changed "
        "several repositories); file a new Story for the follow-up"
    ),
    Rj.PR_MISSING: "no draft pull request delivered by ACCA is recorded for this Story",
    Rj.PR_CLOSED: "the pull request is closed or merged; file a new Story for further changes",
    Rj.PR_HEAD_CHANGED: (
        "the pull request's branch no longer points at the commit ACCA delivered (someone pushed "
        "to it); a person must review it first. Nothing was changed"
    ),
    Rj.ALREADY_RUNNING: "another attempt or revision for this Story is still running; try again "
    "after it finishes",
    Rj.REPOSITORY_NOT_ASSIGNED: "the Story never got a repository, so there is no pull request",
    Rj.GITHUB_ACCESS: "GitHub refused access to the pull request with the owner's token",
    Rj.JOB_DEAD: "the revision job failed on every automatic retry (Jira or GitHub unavailable)",
}
_COMMAND_DETAIL = {
    CommandError.UNKNOWN_COMMAND: "unknown /acca command; use '/acca revise <feedback>'",
    CommandError.FEEDBACK_MISSING: "feedback is required after '/acca revise'",
    CommandError.FEEDBACK_TOO_LONG: f"the feedback is longer than {MAX_FEEDBACK_CHARS} characters",
    CommandError.NOT_A_COMMAND: "the comment does not start with /acca",
}


def rejection_report_id(revision_id: uuid.UUID) -> str:
    return f"revision-{revision_id}-rejected"


def _uuid(job: Job, field: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(job.payload[field]))
    except (KeyError, ValueError):
        return None


class _Refuse(Exception):  # noqa: N818 - internal control flow
    def __init__(
        self,
        reason: RevisionRejection,
        status: RevisionStatus = RevisionStatus.REVISION_REJECTED,
        detail: str | None = None,
    ) -> None:
        super().__init__(reason.value)
        self.reason = reason
        self.status = status
        self.detail = detail


class _OvertakenError(JobRetryableError):
    """An overlapping run of this job moved the still-live record on under this run."""


_UNSTARTED = frozenset({RevisionStatus.REVIEW_FEEDBACK_RECEIVED, RevisionStatus.REVISION_QUEUED})


class ReviseHandler:
    def __init__(
        self,
        *,
        changes: CodeChangeService,
        revisions: RevisionStore,
        comments: CommentReader,
        pull_requests: PullRequestReader | None,
        start: Launch,
        reporter: Any,
        max_revisions: int,
        recovery: Any = None,  # dead_jobs.AttemptRecovery
    ) -> None:
        if not 1 <= max_revisions <= 10:
            raise ValueError("max_revisions must be 1..10")
        self._changes = changes
        self._revisions = revisions
        self._comments = comments
        self._prs = pull_requests
        self._start = start
        self._reporter = reporter
        self._max = max_revisions
        self._recovery = recovery

    async def __call__(self, job: Job) -> None:
        request_id = _uuid(job, "code_change_request_id")
        revision_id = _uuid(job, "revision_id")
        if request_id is None or revision_id is None:
            raise JobFailedError("payload_invalid")
        revision = await self._revisions.get(request_id, revision_id)
        if revision is None:
            raise JobFailedError("revision_not_found")
        if revision.terminal:
            return  # processed already: a processed comment is never re-run
        try:
            await self._process(revision)
        except _OvertakenError:
            if job.attempts < job.max_attempts:
                raise  # the retry reads the other run's record and resumes its attempt
            # Out of attempts: a DEAD job's on_dead would end the other run's attempt, and
            # succeeding without driving it would strand it if that run died. Resume it here.
            _log.warning("revision_overtaken", revision_id=str(revision.id))
            stored = await self._revisions.get(request_id, revision_id)
            if stored is not None and not stored.terminal and stored.attempt_id is not None:
                await self._resume(stored, stored.attempt_id)

    async def _process(self, revision: Revision) -> None:
        revision = await self._adopt(revision)
        if revision.attempt_id is not None:
            await self._resume(revision, revision.attempt_id)
            return
        try:
            await self._run(revision)
        except _Refuse as refused:
            await self._refuse(revision, refused.reason, refused.status, refused.detail)

    async def _run(self, revision: Revision) -> None:
        request = await self._changes.get_request(revision.request_id)
        attempts = await self._changes.list_attempts(revision.request_id)
        if request.repository_id is None:
            # a multi-repository parent's children run as attempts of this request
            raise _Refuse(Rj.MULTIREPO_UNSUPPORTED if attempts else Rj.REPOSITORY_NOT_ASSIGNED)
        feedback = await self._authoritative_feedback(revision)
        await self._sync_stale(attempts)
        if await self._adopt_own(revision, attempts):
            return  # another run of this job started this revision's attempt: resumed, not refused
        if any(not a.terminal for a in attempts):
            raise _Refuse(Rj.ALREADY_RUNNING)
        delivered = newest_delivered(attempts)
        if delivered is None or request.target is None:
            raise _Refuse(Rj.PR_MISSING)
        assert delivered.pr_number and delivered.pr_branch and delivered.pr_head_sha  # noqa: S101
        await self._check_pull_request(
            request.target, delivered.pr_number, delivered.pr_branch, delivered.pr_head_sha
        )
        number = await self._claim_slot(revision)
        assert delivered.pr_number and delivered.pr_url and delivered.pr_branch  # noqa: S101
        assert delivered.pr_head_sha  # noqa: S101 - _delivered checked the pointer
        revision = await self._move(
            revision,
            RevisionStatus.REVISION_QUEUED,
            number=number,
            feedback=feedback,
            parent_attempt_id=delivered.id,
        )
        link = RevisionLink(
            revision_id=revision.id,
            revision_number=number,
            parent_attempt_id=delivered.id,
            pr_number=delivered.pr_number,
            pr_url=delivered.pr_url,
            pr_branch=delivered.pr_branch,
            head_sha=delivered.pr_head_sha,
        )
        try:
            attempt = await self._changes.start_attempt(revision.request_id, revision=link)
        except ActiveAttemptError:
            # an overlapping run of this job may have started this revision's own attempt
            if await self._adopt_own(
                revision, await self._changes.list_attempts(revision.request_id)
            ):
                return
            raise _Refuse(Rj.ALREADY_RUNNING) from None
        except ChangeValidationError as exc:
            if str(exc) == Rj.PARENT_STALE.value:
                raise _Refuse(Rj.PARENT_STALE) from None
            raise
        revision = await self._move(
            revision, RevisionStatus.REVISION_RUNNING, attempt_id=attempt.id
        )
        _log.info("revision_started", revision_id=str(revision.id), attempt_id=str(attempt.id),
                  number=number, pr_number=link.pr_number)  # fmt: skip
        await self._resume(revision, attempt.id)

    async def _resume(self, revision: Revision, attempt_id: uuid.UUID) -> None:
        attempt = await self._changes.get_attempt(attempt_id)
        if not attempt.terminal:
            await self._start(attempt_id)  # resumes from its checkpoint after a crash
            attempt = await self._changes.get_attempt(attempt_id)
        elif attempt.status is not AttemptStatus.COMPLETED and self._recovery is not None:
            # an earlier run may have died in the workflow's cleanup: release the reservation and
            # send the failure report now (idempotent: report id and release are once only)
            await self._recovery.end_attempt(attempt_id)
            attempt = await self._changes.get_attempt(attempt_id)
        await self._finish(attempt)

    async def _adopt_own(self, revision: Revision, attempts: list[CodeChangeAttempt]) -> bool:
        """This revision's own attempt (an overlapping run of the same job started it after this
        run read the record): name it on the record and resume it. False when there is none."""
        own = next((a for a in attempts if a.revision_id == revision.id), None)
        if own is None:
            return False
        revision = await self._name_attempt(revision, own.id)
        await self._resume(revision, own.id)
        return True

    async def _adopt(self, revision: Revision) -> Revision:
        """A run that crashed after `start_attempt` but before the record named the attempt left
        the revision's own attempt behind: name it on the record (REVISION_RUNNING) so it is
        resumed or ended, never refused as another running attempt."""
        if revision.attempt_id is not None:
            return revision
        attempts = await self._changes.list_attempts(revision.request_id)
        own = next((a for a in attempts if a.revision_id == revision.id), None)
        if own is None:
            return revision
        return await self._name_attempt(revision, own.id)

    async def _name_attempt(self, revision: Revision, attempt_id: uuid.UUID) -> Revision:
        """Record the revision's own attempt. A record that already names it is left as it is:
        the other run may be at REVISION_VALIDATING, never moved back to REVISION_RUNNING."""
        stored = await self._revisions.get(revision.request_id, revision.id)
        if stored is not None and stored.attempt_id == attempt_id:
            return stored
        _log.warning("revision_attempt_adopted", revision_id=str(revision.id),
                     attempt_id=str(attempt_id))  # fmt: skip
        return await self._move(revision, RevisionStatus.REVISION_RUNNING, attempt_id=attempt_id)

    async def _finish(self, attempt: CodeChangeAttempt) -> None:
        """Mirror a terminal revision attempt on its record (the steps do it too; idempotent): an
        undelivered one first gives back a reservation no agent used."""
        with contextlib.suppress(RevisionConflictError):  # already final
            await end_revision_record(self._revisions, attempt)

    async def _sync_stale(self, attempts: list[CodeChangeAttempt]) -> None:
        for attempt in attempts:
            if attempt.revision_id is not None and attempt.terminal:
                stored = await self._revisions.get(attempt.request_id, attempt.revision_id)
                if stored is not None and not stored.terminal:
                    await self._finish(attempt)

    async def _authoritative_feedback(self, revision: Revision) -> str:
        try:
            comment = await self._comments.get_comment(revision.jira_issue_key, revision.comment_id)
        except (JiraIssueNotFoundError, JiraPermissionError):
            raise _Refuse(Rj.COMMENT_UNAVAILABLE) from None
        except JiraIntegrationError as exc:
            if exc.retryable:
                raise JobRetryableError(exc.code) from None
            raise JobFailedError(exc.code) from None
        try:
            bot = await self._comments.get_current_account_id()
        except JiraIntegrationError as exc:
            if exc.retryable:
                raise JobRetryableError(exc.code) from None
            raise JobFailedError(exc.code) from None
        author = comment.author.account_id if comment.author else None
        text = comment.body.text if comment.body else ""
        if author is None or author == bot or is_platform_report(text):
            raise _Refuse(Rj.COMMENT_FROM_BOT)
        if author != revision.author_account_id:
            raise _Refuse(Rj.NOT_AUTHORIZED)  # not the author the signed event named
        await self._authorise(revision, author)
        if comment.restricted:
            raise _Refuse(Rj.COMMENT_RESTRICTED)
        if comment.created_at is None or comment.updated_at is None:
            raise JobFailedError("jira_response_invalid")  # never fail open on malformed data
        if comment.updated_at != comment.created_at:
            raise _Refuse(Rj.COMMENT_EDITED)  # never run text the signed event did not carry
        parsed = parse_revise(text, max_chars=MAX_FEEDBACK_CHARS)
        if isinstance(parsed, CommandError):
            raise _Refuse(Rj.COMMAND_INVALID, detail=_COMMAND_DETAIL[parsed])
        return parsed.feedback

    async def _authorise(self, revision: Revision, author: str) -> None:
        """Dynamic authorisation (ADR-022 ruling R13): the author must be the issue's current
        reporter or assignee, read from Jira REST now (and again right before the push). No
        configured list; the comment text is never authorisation."""
        try:
            issue = await self._comments.get_issue(revision.jira_issue_key)
        except (JiraIssueNotFoundError, JiraPermissionError):
            raise _Refuse(Rj.COMMENT_UNAVAILABLE) from None
        except JiraIntegrationError as exc:
            if exc.retryable:
                raise JobRetryableError(exc.code) from None
            raise JobFailedError(exc.code) from None
        owners = {
            user.account_id
            for user in (issue.reporter, issue.assignee)
            if user is not None and user.account_id
        }
        if author not in owners:
            raise _Refuse(Rj.NOT_AUTHORIZED)

    async def _check_pull_request(self, target: Any, number: int, branch: str, head: str) -> None:
        """The pull request is open and still exactly where ACCA left it: `branch` of the target
        repository against its default branch, at `head`."""
        if self._prs is None:
            raise _Refuse(Rj.GITHUB_ACCESS, detail="pull request creation is disabled")
        try:
            pr = await self._prs.pull_request(target, number)
        except DeliveryError as exc:
            if exc.code in GITHUB_TRANSIENT_CODES:
                raise JobRetryableError(
                    exc.code, retry_after_seconds=exc.retry_after_seconds
                ) from None
            raise _Refuse(Rj.GITHUB_ACCESS, detail=exc.code) from None
        if not pr.open:
            raise _Refuse(Rj.PR_CLOSED)
        if (
            pr.head_ref != branch
            or pr.head_sha != head
            or pr.head_repository_id != target.provider_repository_id
            or pr.base_ref != target.default_branch
        ):
            raise _Refuse(Rj.PR_HEAD_CHANGED, RevisionStatus.AWAITING_HUMAN_INTERVENTION)

    async def _claim_slot(self, revision: Revision) -> int:
        """The revision's own reservation from an earlier run, else the lowest free revision
        number of the request, claimed durably (state "reserved"). A reservation still held by a
        finished revision whose agent never started is released first. A slot held by a revision
        that has not finished means one is running; all slots used: the limit."""
        owners = await self._revisions.slot_owners(revision.request_id)
        for number, owner in sorted(owners.items()):
            if owner == revision.id:
                return number
        for owner in sorted(set(owners.values())):
            other = await self._revisions.get(revision.request_id, owner)
            if other is not None and other.terminal and other.agent_started_at is None:
                await self._revisions.release_slot(revision.request_id, owner, None)
        for number in range(1, self._max + 1):
            owner = await self._revisions.claim_slot(revision.request_id, number, revision.id)
            if owner == revision.id:
                return number
            other = await self._revisions.get(revision.request_id, owner)
            if other is not None and not other.terminal:
                raise _Refuse(Rj.ALREADY_RUNNING)
        raise _Refuse(Rj.LIMIT_REACHED, RevisionStatus.REVISION_LIMIT_REACHED)

    async def _move(self, revision: Revision, status: RevisionStatus, **fields: Any) -> Revision:
        try:
            return await self._revisions.transition(
                revision.request_id, revision.id, status, **fields
            )
        except RevisionConflictError as exc:
            # the record moved under this run. Finished: give back a reservation no agent used.
            # Still live: an overlapping run of this job owns it, so it is left alone.
            if exc.current is not None and exc.current not in REVISION_TERMINAL:
                raise _OvertakenError(f"revision_conflict:{exc.current}"[:64]) from None
            if exc.current is not None:
                await self._revisions.release_slot(revision.request_id, revision.id, None)
            raise JobFailedError(f"revision_conflict:{exc.current}"[:64]) from None

    async def _refuse(
        self,
        revision: Revision,
        reason: RevisionRejection,
        status: RevisionStatus = RevisionStatus.REVISION_REJECTED,
        detail: str | None = None,
    ) -> None:
        # an overlapping run of this job may have started the revision's attempt (or ended the
        # record): then this refusal is moot, and the reservation is that run's, never released
        current = await self._revisions.get(revision.request_id, revision.id)
        if current is None or current.attempt_id is not None or current.status not in _UNSTARTED:
            return
        # the reservation (if this revision claimed one) goes back before the record ends
        await self._revisions.release_slot(revision.request_id, revision.id, reason.value)
        try:
            await self._revisions.transition(
                revision.request_id, revision.id, status, reason=reason.value
            )
        except RevisionConflictError:
            return  # finished meanwhile (another run): it reported its own outcome
        _log.warning("revision_refused", revision_id=str(revision.id), reason=reason.value,
                     status=status.value)  # fmt: skip
        if reason in SILENT_REJECTIONS or self._reporter is None:
            return
        text = self._refusal_text(revision, reason, status, detail)
        await self._reporter.report(
            revision.jira_issue_key, text, report_id=rejection_report_id(revision.id)
        )

    def _refusal_text(
        self,
        revision: Revision,
        reason: RevisionRejection,
        status: RevisionStatus,
        detail: str | None,
    ) -> str:
        if status is RevisionStatus.REVISION_LIMIT_REACHED:
            why = (
                f"the revision limit for this pull request is reached ({self._max} revisions, "
                "AGENT_MAX_REVIEW_REVISIONS); a person must take it from here"
            )
            code = "revision_limit_reached"
        else:
            why = _EXPLAIN.get(reason, reason.value)
            code = reason.value
        extra = f" ({detail})" if detail else ""
        return (
            f"AI Code Change Agent did not run the review revision requested in comment "
            f"{revision.comment_id} on {revision.jira_issue_key}.\n"
            f"Reason: {code}: {why}{extra}.\n"
            "The pull request was not changed."
        )

    async def precheck(self, attempt: CodeChangeAttempt) -> str | None:
        """Re-checked immediately before every agent run and before a revision attempt's push
        (steps `_revision_agent_start`, `_publish`): the comment (still there, same allowed
        author, not edited or restricted, still a valid command with the stored feedback) and
        the pull request (open, same branch, still at this attempt's baseline). A
        gate may have held the attempt for days. Returns the refusal code, or None to go on.
        Temporary Jira/GitHub failures raise JobRetryableError (the job is retried)."""
        if attempt.revision_id is None:
            return None
        revision = await self._revisions.get(attempt.request_id, attempt.revision_id)
        if revision is None:
            return "revision_not_found"
        request = await self._changes.get_request(attempt.request_id)
        try:
            feedback = await self._authoritative_feedback(revision)
            if revision.feedback is not None and feedback != revision.feedback:
                raise _Refuse(Rj.COMMENT_EDITED)  # the text the claim stored is not the comment's
            if request.target is None or not (
                attempt.pr_number and attempt.pr_branch and attempt.base_commit_sha
            ):
                raise _Refuse(Rj.PR_MISSING)
            await self._check_pull_request(
                request.target, attempt.pr_number, attempt.pr_branch, attempt.base_commit_sha
            )
        except _Refuse as refused:
            _log.warning("revision_precheck_refused", attempt_id=str(attempt.id),
                         reason=refused.reason.value)  # fmt: skip
            return refused.reason.value
        return None

    async def on_dead(self, job: Job) -> None:
        """The revise job ended DEAD: a started attempt ends (and reports through the workflow's
        once-per-attempt report); a revision that never started is refused and reported."""
        request_id = _uuid(job, "code_change_request_id")
        revision_id = _uuid(job, "revision_id")
        if request_id is None or revision_id is None:
            return
        revision = await self._revisions.get(request_id, revision_id)
        if revision is None or revision.terminal:
            return
        revision = await self._adopt(revision)
        if revision.attempt_id is not None:
            if self._recovery is not None:
                await self._recovery.end_attempt(revision.attempt_id, job.last_error)
            try:
                attempt = await self._changes.get_attempt(revision.attempt_id)
            except ChangeNotFoundError:
                return
            await self._finish(attempt)
            return
        await self._refuse(revision, Rj.JOB_DEAD, detail=(job.last_error or "job_dead")[:64])


__all__ = ["REVISE", "ReviseHandler", "rejection_report_id"]
