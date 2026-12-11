"""In-memory revision store and fakes for the same-PR revision flow (ADR-022, unit tests only).
Same conditional semantics as persistence/dynamodb/revision_store.py."""

import builtins
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

from ai_code_change_agent.application.delivery.errors import DeliveryError
from ai_code_change_agent.application.jira.errors import JiraIntegrationError
from ai_code_change_agent.application.jira.models import (
    JiraComment,
    JiraIssue,
    JiraRichText,
    JiraUser,
)
from ai_code_change_agent.application.revisions.ports import PullRequestState, RevisionConflictError
from ai_code_change_agent.domain.changes.revisions import (
    Revision,
    RevisionStatus,
    predecessors,
    revision_id_for,
)
from tests.support.workflow import add_tests_fields

ALLOWED = "557058:aaaa-bbbb-cccc"  # the issue's reporter in these fakes
ASSIGNEE = "557058:assignee-0001"
BOT = "557058:bot-0000"
POSTED = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)


class MemoryRevisionStore:
    def __init__(self) -> None:
        self.items: dict[tuple[uuid.UUID, uuid.UUID], Revision] = {}
        self.slots: dict[tuple[uuid.UUID, int], uuid.UUID] = {}
        self.history: list[tuple[uuid.UUID, RevisionStatus]] = []
        self.started: set[tuple[uuid.UUID, int]] = set()
        self.releases = 0

    def add(
        self,
        request_id: uuid.UUID,
        *,
        comment_id: str = "20001",
        author: str = ALLOWED,
        issue_key: str = "SHOP-1",
    ) -> Revision:
        revision = Revision(
            id=revision_id_for("10001", comment_id),
            request_id=request_id,
            jira_issue_key=issue_key,
            comment_id=comment_id,
            author_account_id=author,
            payload_sha256="0" * 64,
        )
        self.items[(request_id, revision.id)] = revision
        return revision

    async def get(self, request_id: uuid.UUID, revision_id: uuid.UUID) -> Revision | None:
        return self.items.get((request_id, revision_id))

    async def list(self, request_id: uuid.UUID) -> list[Revision]:
        return [r for (rid, _), r in self.items.items() if rid == request_id]

    async def transition(
        self, request_id: uuid.UUID, revision_id: uuid.UUID, target: RevisionStatus, **fields: Any
    ) -> Revision:
        current = self.items.get((request_id, revision_id))
        if current is None:
            raise RevisionConflictError(None)
        if current.status is not target and current.status not in predecessors(target):
            raise RevisionConflictError(current.status)
        updated = replace(
            current, status=target, **{k: v for k, v in fields.items() if v is not None}
        )
        self.items[(request_id, revision_id)] = updated
        self.history.append((revision_id, target))
        return updated

    async def claim_slot(
        self, request_id: uuid.UUID, number: int, revision_id: uuid.UUID
    ) -> uuid.UUID:
        return self.slots.setdefault((request_id, number), revision_id)

    async def slot_owners(self, request_id: uuid.UUID) -> dict[int, uuid.UUID]:
        return {n: owner for (rid, n), owner in self.slots.items() if rid == request_id}

    def _own(self, request_id: uuid.UUID, revision_id: uuid.UUID) -> builtins.list[int]:
        return [n for (rid, n), o in self.slots.items() if rid == request_id and o == revision_id]

    async def start_slot(self, request_id: uuid.UUID, revision_id: uuid.UUID) -> bool:
        record = self.items.get((request_id, revision_id))
        own = self._own(request_id, revision_id)
        if record is None or record.terminal or not own:
            return False
        self.started.add((request_id, own[0]))
        self.items[(request_id, revision_id)] = replace(
            record, agent_started_at=record.agent_started_at or "now", slot_released_at=None
        )
        return True

    async def release_slot(
        self, request_id: uuid.UUID, revision_id: uuid.UUID, reason: str | None
    ) -> bool:
        record = self.items.get((request_id, revision_id))
        own = [n for n in self._own(request_id, revision_id) if (request_id, n) not in self.started]
        if record is None or record.agent_started_at is not None or not own:
            return False
        for number in own:
            del self.slots[(request_id, number)]
        self.items[(request_id, revision_id)] = replace(
            record, slot_released_at="now", reason=reason or record.reason
        )
        self.releases += 1
        return True


class FakeComments:
    """Jira's authoritative comment (`get_comment`), its issue (`get_issue`: reporter and assignee,
    the only accounts allowed to request a revision) and the platform account (`/myself`)."""

    def __init__(self, text: str = "/revise Say Bye instead", author: str = ALLOWED) -> None:
        self.text = text
        self.author = author
        self.restricted = False
        self.edited = False  # Jira's updated != created
        self.undated = False  # Jira answered without created/updated
        self.reporter: str | None = ALLOWED
        self.assignee: str | None = ASSIGNEE
        self.issue_type = "Story"
        self.issue_error: JiraIntegrationError | None = None
        self.error: JiraIntegrationError | None = None
        self.calls = 0

    async def get_comment(self, issue_ref: str, comment_id: str) -> JiraComment:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return JiraComment(
            id=comment_id,
            author=JiraUser(account_id=self.author),
            body=JiraRichText(text=self.text),
            restricted=self.restricted,
            created_at=None if self.undated else POSTED,
            updated_at=POSTED + timedelta(minutes=5) if self.edited else POSTED,
        )

    async def get_issue(self, issue_ref: str) -> JiraIssue:
        if self.issue_error is not None:
            raise self.issue_error
        return JiraIssue(
            custom_fields=add_tests_fields(),
            id="10001",
            key=issue_ref,
            issue_type=self.issue_type,
            reporter=JiraUser(account_id=self.reporter) if self.reporter else None,
            assignee=JiraUser(account_id=self.assignee) if self.assignee else None,
        )

    async def get_current_account_id(self) -> str:
        return BOT


class FakePullRequests:
    def __init__(self, head_sha: str, branch: str) -> None:
        self.state = PullRequestState(
            number=7,
            state="open",
            merged=False,
            head_ref=branch,
            head_sha=head_sha,
            head_repository_id="424242",
            base_ref="main",
            url="https://github.com/acme/shop-service/pull/7",
        )
        self.error: DeliveryError | None = None

    async def pull_request(self, target: Any, number: int) -> PullRequestState:
        if self.error is not None:
            raise self.error
        return self.state


class RecordingReporter:
    def __init__(self) -> None:
        self.reports: list[tuple[str, str, str | None]] = []

    async def report(self, issue_key: str, text: str, *, report_id: str | None = None) -> str:
        self.reports.append((issue_key, text, report_id))
        return "POSTED"
