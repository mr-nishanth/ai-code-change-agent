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
        """Create the request's revision slot `number` for `revision_id` (conditional); returns
        the revision that owns the slot (this one, or another that claimed it first)."""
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
