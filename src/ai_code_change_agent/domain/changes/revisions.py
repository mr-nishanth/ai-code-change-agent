"""Same-PR review revisions (ADR-022): the revision record's statuses and their legal transitions.

A revision is one authorised `/acca revise <feedback>` Jira comment on a Story whose single
repository already has an open draft pull request from the platform. It never reopens an attempt:
the work runs as a NEW attempt linked to the delivered one (`CodeChangeAttempt.parent_attempt_id`,
`revision_id`, `revision_number`). These statuses live on the revision record
(`REQ#<rid>/REV#<revision_id>`), never on the attempt state machine.

Legal transitions (a write to the current status is an idempotent no-op; terminal statuses never
change):

    REVIEW_FEEDBACK_RECEIVED -> REVISION_QUEUED | REVISION_REJECTED | REVISION_LIMIT_REACHED
                                | AWAITING_HUMAN_INTERVENTION
    REVISION_QUEUED          -> REVISION_RUNNING | REVISION_REJECTED | REVISION_LIMIT_REACHED
                                | AWAITING_HUMAN_INTERVENTION
    REVISION_RUNNING         -> REVISION_VALIDATING | REVISION_DELIVERED | REVISION_FAILED
                                | AWAITING_HUMAN_INTERVENTION
    REVISION_VALIDATING      -> REVISION_RUNNING (a repair cycle) | REVISION_DELIVERED
                                | REVISION_FAILED | AWAITING_HUMAN_INTERVENTION

Terminal: REVISION_DELIVERED, REVISION_FAILED, REVISION_LIMIT_REACHED, REVISION_REJECTED,
AWAITING_HUMAN_INTERVENTION (the pull request changed under the revision, or it needs a person)."""

import re
import uuid
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from ai_code_change_agent.domain.changes.errors import ChangeValidationError


class RevisionStatus(StrEnum):
    REVIEW_FEEDBACK_RECEIVED = "REVIEW_FEEDBACK_RECEIVED"
    REVISION_QUEUED = "REVISION_QUEUED"
    REVISION_RUNNING = "REVISION_RUNNING"
    REVISION_VALIDATING = "REVISION_VALIDATING"
    REVISION_FAILED = "REVISION_FAILED"
    REVISION_LIMIT_REACHED = "REVISION_LIMIT_REACHED"
    REVISION_DELIVERED = "REVISION_DELIVERED"
    AWAITING_HUMAN_INTERVENTION = "AWAITING_HUMAN_INTERVENTION"
    REVISION_REJECTED = "REVISION_REJECTED"


R = RevisionStatus
REVISION_TERMINAL = frozenset(
    {
        R.REVISION_FAILED,
        R.REVISION_LIMIT_REACHED,
        R.REVISION_DELIVERED,
        R.AWAITING_HUMAN_INTERVENTION,
        R.REVISION_REJECTED,
    }
)
_REFUSED = frozenset({R.REVISION_REJECTED, R.REVISION_LIMIT_REACHED, R.AWAITING_HUMAN_INTERVENTION})
_ENDED = frozenset({R.REVISION_DELIVERED, R.REVISION_FAILED, R.AWAITING_HUMAN_INTERVENTION})
TRANSITIONS: dict[RevisionStatus, frozenset[RevisionStatus]] = {
    R.REVIEW_FEEDBACK_RECEIVED: frozenset({R.REVISION_QUEUED}) | _REFUSED,
    R.REVISION_QUEUED: frozenset({R.REVISION_RUNNING}) | _REFUSED,
    R.REVISION_RUNNING: frozenset({R.REVISION_VALIDATING}) | _ENDED,
    R.REVISION_VALIDATING: frozenset({R.REVISION_RUNNING}) | _ENDED,
    **{status: frozenset() for status in REVISION_TERMINAL},
}


def can_transition(current: RevisionStatus, target: RevisionStatus) -> bool:
    return target in TRANSITIONS[current]


def predecessors(target: RevisionStatus) -> frozenset[RevisionStatus]:
    """Every status a write of `target` may start from (used as the store's condition)."""
    return frozenset(s for s, nexts in TRANSITIONS.items() if target in nexts)


class RevisionRejection(StrEnum):
    """Why a revision was refused (REVISION_REJECTED / AWAITING_HUMAN_INTERVENTION reasons). Fixed
    codes: never comment text or a provider message."""

    COMMAND_INVALID = "revision_command_invalid"
    # The comment's author is neither the issue's reporter nor its assignee (Jira REST, ADR-022
    # ruling R13), or is not the author the signed event named.
    NOT_AUTHORIZED = "revision_not_authorized"
    COMMENT_FROM_BOT = "revision_comment_from_bot"
    COMMENT_UNAVAILABLE = "revision_comment_unavailable"  # deleted, or not visible to the bot
    COMMENT_RESTRICTED = "revision_comment_restricted"  # a role/group-restricted comment
    # Edited after it was posted (Jira's updated != created): the text the signed event carried
    # is no longer what the comment says, and whoever edited it may not be its author.
    COMMENT_EDITED = "revision_comment_edited"
    MULTIREPO_UNSUPPORTED = "revision_multirepo_unsupported"
    PR_MISSING = "revision_pr_missing"  # no delivered pull request recorded for the Story
    PR_CLOSED = "revision_pr_closed"  # closed or merged
    PR_HEAD_CHANGED = "pr_head_changed"  # the branch moved away from the recorded head
    ALREADY_RUNNING = "revision_already_running"
    LIMIT_REACHED = "revision_limit_reached"  # AGENT_MAX_REVIEW_REVISIONS slots used
    # Another revision was delivered after this one was checked: its parent is no longer the
    # pull request's newest delivered attempt (refused before any model run).
    PARENT_STALE = "revision_parent_stale"
    REPOSITORY_NOT_ASSIGNED = "revision_repository_not_assigned"
    GITHUB_ACCESS = "revision_github_access_failed"
    JOB_DEAD = "revision_job_failed"


# Codes the comment author is told about: an authorised command that was refused. Never the
# silent ones (unauthorised author, the bot's own comment).
SILENT_REJECTIONS = frozenset({RevisionRejection.COMMENT_FROM_BOT})

_REVISION_NAMESPACE = uuid.UUID("6f1d8a52-0f7e-4c58-9a3b-1d2c4e5f6a7b")
_COMMENT_ID = re.compile(r"[0-9]{1,20}")
ACCOUNT_ID = re.compile(r"[A-Za-z0-9:_-]{1,128}")


def revision_id_for(jira_issue_id: str, comment_id: str) -> uuid.UUID:
    """Deterministic: one revision per Jira comment, so every redelivery names the same record."""
    if not _COMMENT_ID.fullmatch(comment_id) or not _COMMENT_ID.fullmatch(jira_issue_id):
        raise ChangeValidationError("comment_id_invalid")
    return uuid.uuid5(_REVISION_NAMESPACE, f"jira-comment:{jira_issue_id}:{comment_id}")


@dataclass(frozen=True)
class Revision:
    """One revision record. `feedback` is the authoritative comment text the worker re-read from
    Jira (untrusted data, bounded); None until then. `number` is its slot (1..max) once claimed.
    `agent_started_at` is set when its attempt's agent first started (the slot is then consumed);
    `slot_released_at` when its reservation was given back before any agent ran. Records written
    before these fields existed read None for both."""

    id: uuid.UUID
    request_id: uuid.UUID
    jira_issue_key: str
    comment_id: str
    author_account_id: str
    payload_sha256: str
    status: RevisionStatus = R.REVIEW_FEEDBACK_RECEIVED
    number: int | None = None
    feedback: str | None = None
    attempt_id: uuid.UUID | None = None
    parent_attempt_id: uuid.UUID | None = None
    reason: str | None = None
    agent_started_at: str | None = None
    slot_released_at: str | None = None

    @property
    def terminal(self) -> bool:
        return self.status in REVISION_TERMINAL


@dataclass(frozen=True)
class RevisionLink:
    """What links a new revision attempt to the attempt that delivered the pull request: the PR it
    updates and the head it must start from (the attempt's baseline, verified live first)."""

    revision_id: uuid.UUID
    revision_number: int
    parent_attempt_id: uuid.UUID
    pr_number: int
    pr_url: str
    pr_branch: str
    head_sha: str


def newest_delivered(attempts: "list[Any]") -> "Any | None":
    """The newest COMPLETED attempt with a complete pull request pointer (the original delivery or
    the latest delivered revision): the only valid parent of the next revision."""
    done = [
        a
        for a in attempts
        if getattr(a.status, "value", a.status) == "COMPLETED"
        and a.pr_number
        and a.pr_url
        and a.pr_branch
        and a.pr_head_sha
    ]
    return max(done, key=lambda a: a.number, default=None)
