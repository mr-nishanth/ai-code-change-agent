"""ReceiveJiraWebhook: verify -> validate -> scope -> record. Never starts agents.

Two event kinds execute anything (both only through a recorded job, never here), for every Jira
issue type (Story, Bug, Task, Epic, custom types such as Feature; only the project is scoped):

- the issue-created event (JIRA_WEBHOOK_EVENT, `jira:issue_created`): one change request per issue;
- `comment_created` (ADR-022): a comment whose text is a valid `/acca revise <feedback>` command,
  not the platform's own report, on an issue ACCA already has a request for (checked when it is
  recorded) becomes a revision job. The Lambda does not authorise the author: the worker allows
  only the issue's reporter or assignee, from Jira REST, and replies to anyone else. Ordinary
  comments, invalid commands, `comment_updated` and `comment_deleted` are recorded IGNORED and
  never executed."""

import hashlib
import re
from collections.abc import Mapping
from typing import overload

from ai_code_change_agent.application.webhooks.payload import (
    comment_event,
    envelope_event,
    issue_ref,
    load_json,
)
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.domain.webhooks.models import (
    CommentRef,
    DeliveryIdReused,
    IgnoreReason,
    IssueRef,
    Outcome,
    ProcessingStatus,
    ReceivedDelivery,
    RejectionCode,
    WebhookRejected,
    WebhookResult,
)
from ai_code_change_agent.domain.webhooks.policy import EventKind, ScopePolicy
from ai_code_change_agent.domain.webhooks.ports import WebhookRepository, WebhookVerifier
from ai_code_change_agent.domain.webhooks.revision_command import (
    CommandError,
    is_command,
    is_platform_report,
    parse_revise,
)

DELIVERY_ID_HEADER = "x-atlassian-webhook-identifier"
RETRY_HEADER = "x-atlassian-webhook-retry"
FLOW_HEADER = "x-atlassian-webhook-flow"
_DELIVERY_ID = re.compile(r"[!-~]{1,255}")
_FLOWS = frozenset({"Primary", "Secondary"})
_log = get_logger("webhook")


@overload
def _printable(value: None, limit: int = 100) -> None: ...


@overload
def _printable(value: str, limit: int = 100) -> str: ...


def _printable(value: str | None, limit: int = 100) -> str | None:
    if value is None:
        return None
    return re.sub(r"[^ -~]", "?", value)[:limit]


# Public name for other adapters (the Lambda handler) that log header values the same way.
printable = _printable


def _retry_count(value: str | None) -> int:
    if value is not None and value.isascii() and value.isdigit() and int(value) < 1000:
        return int(value)
    return 0


class ReceiveJiraWebhook:
    def __init__(
        self, verifier: WebhookVerifier, repository: WebhookRepository, policy: ScopePolicy
    ) -> None:
        self._verifier = verifier
        self._repository = repository
        self._policy = policy

    async def handle(self, raw_body: bytes, headers: Mapping[str, str]) -> WebhookResult:
        h = {k.lower(): v for k, v in headers.items()}
        if h.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            raise WebhookRejected(RejectionCode.CONTENT_TYPE_UNSUPPORTED)

        verification = self._verifier.verify(raw_body, h)  # over the exact raw bytes
        if not verification.ok:
            raise WebhookRejected(verification.failure or RejectionCode.SIGNATURE_MISMATCH)
        if not raw_body:
            raise WebhookRejected(RejectionCode.BODY_MISSING)

        delivery_id = h.get(DELIVERY_ID_HEADER)
        if delivery_id is None or not _DELIVERY_ID.fullmatch(delivery_id):
            raise WebhookRejected(RejectionCode.DELIVERY_ID_INVALID)

        data = load_json(raw_body)
        event = envelope_event(data)
        flow = h.get(FLOW_HEADER)
        common = {
            "delivery_id": delivery_id,
            "payload_sha256": hashlib.sha256(raw_body).hexdigest(),
            "event_type": event,
            "retry_count": _retry_count(h.get(RETRY_HEADER)),
            "flow": flow if flow in _FLOWS else None,
        }

        issue: IssueRef | None = None
        comment: CommentRef | None = None
        kind = self._policy.classify(event)
        if kind is EventKind.STORY:
            issue = issue_ref(data)
            ignore = self._policy.check_issue(issue)
        elif kind is EventKind.REVISION:
            issue, comment, ignore = self._revision(data)
        elif kind is EventKind.COMMENT_IGNORED:
            ignore = IgnoreReason.COMMENT_EVENT_NOT_EXECUTED  # recorded, never executed
        else:
            ignore = IgnoreReason.EVENT_NOT_SUPPORTED

        delivery = ReceivedDelivery(
            **common,  # type: ignore[arg-type]
            status=ProcessingStatus.IGNORED if ignore else ProcessingStatus.ACCEPTED,
            ignore_reason=ignore,
            issue=issue,
            comment=comment if ignore is None else None,
        )
        try:
            outcome = await self._repository.record(delivery)
        except DeliveryIdReused as reused:
            _log.warning(
                "webhook_delivery_id_reused",
                delivery_id=delivery_id,
                issue_key=issue.issue_key if issue else None,
                stored_sha256=reused.stored_sha256[:12],
                received_sha256=str(common["payload_sha256"])[:12],
            )
            raise WebhookRejected(RejectionCode.DELIVERY_ID_CONFLICT) from None
        reason = ignore.value if (outcome is Outcome.IGNORED and ignore) else None
        if outcome is Outcome.IGNORED and reason is None and comment is not None:
            reason = IgnoreReason.REVISION_REQUEST_UNKNOWN.value  # no request for this Story
        if outcome is Outcome.CONFLICT:
            _log.warning(
                "webhook_comment_conflict",
                delivery_id=delivery_id,
                issue_key=issue.issue_key if issue else None,
                comment_id=comment.comment_id if comment else None,
            )
        _log.info(
            "webhook_processed",
            outcome=outcome.value,
            reason=reason,
            delivery_id=delivery_id,
            event_type=_printable(event),
            issue_key=issue.issue_key if issue else None,
            project_key=_printable(issue.project_key, 64) if issue else None,
            comment_id=comment.comment_id if comment else None,
        )
        return WebhookResult(outcome=outcome, delivery_id=delivery_id, reason=reason)

    def _revision(self, data: object) -> tuple[IssueRef, CommentRef, IgnoreReason | None]:
        """A `comment_created` delivery: the project of its issue, the platform's own report
        marker and a valid `/acca revise` command. No author check here (the worker authorises
        against the issue's reporter and assignee); never authorises by the comment's text."""
        parsed = comment_event(data)
        issue = IssueRef(
            issue_id=parsed.issue_id,
            issue_key=parsed.issue_key,
            project_key=parsed.project_key,
            issue_type=parsed.issue_type or "",
        )
        comment = parsed.comment
        ignore = self._policy.check_project(parsed.project_key)
        if ignore is None and is_platform_report(comment.text):
            ignore = IgnoreReason.COMMENT_FROM_BOT
        if ignore is None and not is_command(comment.text):
            ignore = IgnoreReason.COMMENT_NOT_A_COMMAND
        if ignore is None and isinstance(parse_revise(comment.text), CommandError):
            ignore = IgnoreReason.COMMENT_COMMAND_INVALID
        return issue, comment, ignore
