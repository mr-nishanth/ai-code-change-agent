"""Ports of the revision flow. Adapters: persistence/dynamodb/revision_store.py (records),
integrations/jira/issues.py (authoritative comment), the Git host publisher (pull request state)."""

import uuid
from dataclasses import dataclass
from typing import Any, Protocol

from ai_code_change_agent.application.jira.models import JiraComment, JiraIssue
from ai_code_change_agent.domain.changes.revisions import Revision, RevisionStatus
from ai_code_change_agent.domain.repositories.target import RepositoryTarget


class RevisionConflictError(Exception):
    """A revision status write lost: the record is in a status the transition cannot start from
    (carries that status), or the record does not exist (None)."""

    def __init__(self, current: RevisionStatus | None) -> None:
        super().__init__("revision_conflict")
        self.current = current


class RevisionStore(Protocol):
    async def get(self, request_id: uuid.UUID, revision_id: uuid.UUID) -> Revision | None: ...

    async def list(self, request_id: uuid.UUID) -> list[Revision]: ...

    async def transition(
        self,
        request_id: uuid.UUID,
        revision_id: uuid.UUID,
        target: RevisionStatus,
        **fields: Any,
    ) -> Revision:
        """Move the record to `target` (idempotent when it is already there) under a condition on
        its current status (`predecessors(target)`), setting `fields` (number, feedback,
        attempt_id, parent_attempt_id, reason). Raises RevisionConflictError otherwise."""
        ...

    async def claim_slot(
        self, request_id: uuid.UUID, number: int, revision_id: uuid.UUID
    ) -> uuid.UUID:
        """Create the request's revision slot `number` for `revision_id` (conditional, state
        "reserved"); returns the revision that owns the slot (this one, or another that claimed
        it first)."""
        ...

    async def slot_owners(self, request_id: uuid.UUID) -> dict[int, uuid.UUID]:
        """Every claimed revision slot of the request: number -> owning revision (consistent)."""
        ...

    async def start_slot(self, request_id: uuid.UUID, revision_id: uuid.UUID) -> bool:
        """Consume the revision's own slot: the agent is about to start. One transaction marks
        the slot "started" (it must still be this revision's) and sets the record's
        `agent_started_at` once (the record must exist and not be terminal). Idempotent. False
        when the revision holds no slot or a condition fails: the agent must not start."""
        ...

    async def release_slot(
        self, request_id: uuid.UUID, revision_id: uuid.UUID, reason: str | None
    ) -> bool:
        """Give back the revision's reservation: deletes its slot (still this revision's and still
        "reserved") and sets the record's `slot_released_at` (and `reason` when given), only
        while the record has no `agent_started_at`. A started slot, or a slot written before
        slot states existed, is never released. False when nothing was released."""
        ...


class CommentReader(Protocol):
    """Jira REST reads of the revision flow: the comment, its issue (reporter and assignee are the
    only accounts that may request a revision) and the platform's own account."""

    async def get_comment(self, issue_ref: str, comment_id: str) -> JiraComment: ...

    async def get_issue(self, issue_ref: str) -> JiraIssue: ...

    async def get_current_account_id(self) -> str: ...


@dataclass(frozen=True)
class PullRequestState:
    number: int
    state: str  # "open" / "closed"
    merged: bool
    head_ref: str
    head_sha: str
    head_repository_id: str
    base_ref: str
    url: str

    @property
    def open(self) -> bool:
        return self.state == "open" and not self.merged


class PullRequestReader(Protocol):
    async def pull_request(self, target: RepositoryTarget, number: int) -> PullRequestState: ...
