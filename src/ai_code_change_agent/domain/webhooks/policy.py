"""Scope policy. The Story event and the project keys are configuration; every Jira issue type is
accepted (Story, Bug, Task, Epic, custom types such as Feature): there is no issue-type filter."""

from dataclasses import dataclass
from enum import StrEnum

from ai_code_change_agent.domain.webhooks.models import IgnoreReason, IssueRef

# The only comment event that may carry an `/acca revise` command (ADR-022). Fixed: an edit or a
# deletion must never execute, so it is not configurable.
REVISION_EVENT = "comment_created"
# Comment events that are recorded but never executed (ADR-022): a processed comment is never
# re-run, so an edit or a deletion of it changes nothing.
IGNORED_COMMENT_EVENTS = frozenset({"comment_updated", "comment_deleted"})


class EventKind(StrEnum):
    STORY = "story"  # the configured issue-created event (JIRA_WEBHOOK_EVENT), any issue type
    REVISION = "revision"  # comment_created (REVISION_EVENT)
    COMMENT_IGNORED = "comment_ignored"  # comment_updated / comment_deleted
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class ScopePolicy:
    supported_event: str
    allowed_project_keys: frozenset[str]

    def classify(self, event: str) -> EventKind:
        if event == self.supported_event:
            return EventKind.STORY
        if event == REVISION_EVENT:
            return EventKind.REVISION
        if event in IGNORED_COMMENT_EVENTS:
            return EventKind.COMMENT_IGNORED
        return EventKind.UNSUPPORTED

    def check_event(self, event: str) -> IgnoreReason | None:
        return None if event == self.supported_event else IgnoreReason.EVENT_NOT_SUPPORTED

    def check_issue(self, issue: IssueRef) -> IgnoreReason | None:
        """Only the project is scoped; any issue type is accepted."""
        return self.check_project(issue.project_key)

    def check_project(self, project_key: str) -> IgnoreReason | None:
        if project_key not in self.allowed_project_keys:
            return IgnoreReason.PROJECT_OUT_OF_SCOPE
        return None
