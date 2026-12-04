"""Scope policy. All values are configuration; nothing is hardcoded."""

from dataclasses import dataclass, field
from enum import StrEnum

from ai_code_change_agent.domain.webhooks.models import IgnoreReason, IssueRef

# Comment events that are recorded but never executed (ADR-022): a processed comment is never
# re-run, so an edit or a deletion of it changes nothing.
IGNORED_COMMENT_EVENTS = frozenset({"comment_updated", "comment_deleted"})


class EventKind(StrEnum):
    STORY = "story"  # the configured Story event (JIRA_WEBHOOK_EVENT)
    REVISION = "revision"  # the configured comment event (JIRA_REVISION_EVENT)
    COMMENT_IGNORED = "comment_ignored"  # comment_updated / comment_deleted
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class ScopePolicy:
    supported_event: str
    allowed_project_keys: frozenset[str]
    allowed_issue_types: frozenset[str]
    # Same-PR review revisions (ADR-022). Fail closed: an empty list of allowed accounts lets
    # nobody run one.
    revision_event: str | None = "comment_created"
    revision_allowed_account_ids: frozenset[str] = field(default_factory=frozenset)
    revision_max_feedback_chars: int = 4000

    def classify(self, event: str) -> EventKind:
        if event == self.supported_event:
            return EventKind.STORY
        if self.revision_event is not None and event == self.revision_event:
            return EventKind.REVISION
        if event in IGNORED_COMMENT_EVENTS:
            return EventKind.COMMENT_IGNORED
        return EventKind.UNSUPPORTED

    def check_event(self, event: str) -> IgnoreReason | None:
        return None if event == self.supported_event else IgnoreReason.EVENT_NOT_SUPPORTED

    def check_issue(self, issue: IssueRef) -> IgnoreReason | None:
        if issue.project_key not in self.allowed_project_keys:
            return IgnoreReason.PROJECT_OUT_OF_SCOPE
        if issue.issue_type not in self.allowed_issue_types:
            return IgnoreReason.ISSUE_TYPE_OUT_OF_SCOPE
        return None

    def check_comment_issue(self, project_key: str, issue_type: str | None) -> IgnoreReason | None:
        """A comment event's issue: its project must be in scope; its type too when the payload
        names it (the Story's request must exist as well, checked when it is recorded)."""
        if project_key not in self.allowed_project_keys:
            return IgnoreReason.PROJECT_OUT_OF_SCOPE
        if issue_type is not None and issue_type not in self.allowed_issue_types:
            return IgnoreReason.ISSUE_TYPE_OUT_OF_SCOPE
        return None

    def author_allowed(self, account_id: str) -> bool:
        return account_id in self.revision_allowed_account_ids
