"""DynamoDB adapter for webhook intake (docs/architecture/LLD.md section 3.2).

An accepted delivery is ONE `TransactWriteItems` (W1), every item created with
`attribute_not_exists(PK)`, in this order:

0. `DELIVERY#<delivery_id>/DELIVERY` (W2): written once, with its final `processing_result` and
   `request_id`; it already exists -> `Outcome.DUPLICATE` (a redelivery) when its stored
   `payload_sha256` equals this body's, else `DeliveryIdReused` (the id came back with another
   body: nothing is written, the old image of the failed condition carries the stored hash).
1. `JIRAISSUE#<jira_issue_id>/GUARD` (W3) -> `request_id`, one request per Story; it already exists
   -> the transaction is cancelled and the guard's `ALL_OLD` image names the existing request (W4,
   no extra read; a consistent `GetItem` only if no image came back). The delivery is then written
   alone, conditionally, as `DUPLICATE_ISSUE` linked to that request (W5) -> `Outcome.DUPLICATE`.
2. `REQ#<rid>/REQUEST` (`change_store.request_item`).
3. `JOBKEY#code_change.intake:<rid>/GUARD` and 4. `JOB#<jid>/JOB` (W6, `job_items.new_job`): the
   intake job, QUEUED, with its GSI3 outbox keys. The API never calls SQS; the dispatcher in the
   worker relays the job.

A revision comment (ADR-022, `comment_created` with an authorised `/acca` command) is the same kind
of single transaction, after one consistent `GetItem` of the Story's `JIRAISSUE#` guard (no guard:
the Story has no request, the delivery is recorded IGNORED `revision_request_unknown`):

0. the delivery item (`ACCEPTED_REVISION`), as above;
1. `JIRACOMMENT#<comment_id>/GUARD` -> revision id and the comment's content hash; it already
   exists -> `Outcome.DUPLICATE` when the stored hash equals this comment's, else
   `Outcome.CONFLICT` (the same comment id with another body: recorded `COMMENT_CONFLICT`, never
   re-run). The per-Story guard is never touched, so a comment never turns into DUPLICATE_ISSUE;
2. `REQ#<rid>/REV#<revision_id>`: the revision record, REVIEW_FEEDBACK_RECEIVED;
3. `JOBKEY#code_change.revise:<revision_id>/GUARD` and 4. `JOB#<jid>/JOB`: the revise job.

An ignored delivery is one conditional `PutItem` of the delivery item. Deliveries are never read
back (W7), so `request_id` stays a plain attribute. A delivery item only has to outlive Jira's
redelivery window (hours): it carries `expires_at` (TTL, `ACCA_JIRA_DELIVERY_RETENTION_DAYS`,
default 30 days). The Story guard and the job dedupe guard stay permanent, so a redelivery after
that still creates nothing. Every failure that is not one of these
outcomes is `PersistenceError` whose message is a code or class name, never driver text."""

import uuid
from datetime import timedelta
from typing import Any

from ai_code_change_agent.domain.changes.models import CodeChangeRequest
from ai_code_change_agent.domain.changes.revisions import RevisionStatus, revision_id_for
from ai_code_change_agent.domain.webhooks.models import (
    CommentRef,
    DeliveryIdReused,
    IssueRef,
    Outcome,
    PersistenceError,
    ProcessingStatus,
    ReceivedDelivery,
)
from ai_code_change_agent.persistence.dynamodb import keys
from ai_code_change_agent.persistence.dynamodb.change_store import request_item
from ai_code_change_agent.persistence.dynamodb.clock import Clock, SystemClock
from ai_code_change_agent.persistence.dynamodb.codec import encode_epoch_seconds, encode_timestamp
from ai_code_change_agent.persistence.dynamodb.errors import Item
from ai_code_change_agent.persistence.dynamodb.job_items import new_job
from ai_code_change_agent.persistence.dynamodb.table import Table

INTAKE_JOB_KIND = "code_change.intake"
REVISE_JOB_KIND = "code_change.revise"
DELIVERY_RETENTION_DAYS = 30  # Settings.jira_delivery_retention_days
_NEW = "attribute_not_exists(PK)"


class _DeliveryExists(Exception):  # noqa: N818 - internal signal, not an error
    """The delivery id is already recorded (with `stored_sha256`, when the old image said)."""

    def __init__(self, stored_sha256: str | None = None) -> None:
        super().__init__("delivery_exists")
        self.stored_sha256 = stored_sha256


def _delivery_exists(old: Item | None) -> BaseException:
    stored = old.get("payload_sha256") if old is not None else None
    return _DeliveryExists(stored if isinstance(stored, str) else None)


def _same_or_reused(delivery: ReceivedDelivery, exists: _DeliveryExists) -> Outcome:
    """DUPLICATE for an identical redelivery; a different body under the same id is refused. A
    record without a stored hash cannot be compared and stays a plain duplicate."""
    stored = exists.stored_sha256
    if stored is not None and stored != delivery.payload_sha256:
        raise DeliveryIdReused(stored)
    return Outcome.DUPLICATE


class _IssueTaken(Exception):  # noqa: N818 - internal signal, not an error
    """Another delivery already created this Story's request (from the guard's old image)."""

    def __init__(self, request_id: str | None) -> None:
        super().__init__("issue_taken")
        self.request_id = request_id


def _issue_taken(old: Item | None) -> BaseException:
    request_id = old.get("request_id") if old is not None else None
    return _IssueTaken(request_id if isinstance(request_id, str) else None)


class _CommentTaken(Exception):  # noqa: N818 - internal signal, not an error
    """This Jira comment was already recorded (with its stored content hash, from the old image)."""

    def __init__(self, stored_sha256: str | None) -> None:
        super().__init__("comment_taken")
        self.stored_sha256 = stored_sha256


def _comment_taken(old: Item | None) -> BaseException:
    stored = old.get("content_sha256") if old is not None else None
    return _CommentTaken(stored if isinstance(stored, str) else None)


class DynamoWebhookRepository:
    def __init__(
        self,
        table: Table,
        *,
        job_max_attempts: int = 3,
        clock: Clock | None = None,
        delivery_retention_days: int = DELIVERY_RETENTION_DAYS,
    ) -> None:
        if isinstance(delivery_retention_days, bool) or not 1 <= delivery_retention_days <= 365:
            raise ValueError("delivery_retention_days must be 1..365")
        self._table = table
        self._max_attempts = job_max_attempts
        self._clock: Clock = clock or SystemClock()
        self._retention = timedelta(days=delivery_retention_days)

    async def record(self, delivery: ReceivedDelivery) -> Outcome:
        try:
            return await self._record(delivery)
        except (PersistenceError, DeliveryIdReused):
            raise  # already a code without driver text
        except Exception as exc:
            # Expose the class name only; nothing from the driver is chained.
            raise PersistenceError(type(exc).__name__) from None

    async def _record(self, delivery: ReceivedDelivery) -> Outcome:
        issue = delivery.issue
        if delivery.status is ProcessingStatus.IGNORED or issue is None:
            item = self._delivery_item(delivery, "IGNORED", None)
            return await self._put_delivery(delivery, item, Outcome.IGNORED)
        if delivery.comment is not None:
            return await self._record_revision(delivery, issue, delivery.comment)

        now = self._clock.now()
        request = CodeChangeRequest(
            uuid.uuid4(), issue.issue_id, issue.issue_key, issue.project_key
        )
        job = new_job(
            INTAKE_JOB_KIND,
            {
                "code_change_request_id": str(request.id),
                "jira_issue_id": issue.issue_id,
                "jira_issue_key": issue.issue_key,
            },
            dedupe_key=f"{INTAKE_JOB_KIND}:{request.id}",
            max_attempts=self._max_attempts,
            now=now,
        )
        tx = self._table.transaction()
        tx.put(
            self._delivery_item(delivery, "ACCEPTED", str(request.id)),
            condition=_NEW,
            on_failed=_delivery_exists,
        )
        tx.put(
            {
                **keys.issue_guard(issue.issue_id).as_dict(),
                "entity": "jira_issue_guard",
                "request_id": str(request.id),
                "jira_issue_key": issue.issue_key,
                "created_at": encode_timestamp(now),
            },
            condition=_NEW,
            on_failed=_issue_taken,
        )
        tx.put(request_item(request, created_at=now), condition=_NEW)
        tx.put(job.guard, condition=_NEW)
        tx.put(job.job, condition=_NEW)
        try:
            await tx.commit()
        except _DeliveryExists as exists:
            return _same_or_reused(delivery, exists)
        except _IssueTaken as taken:
            existing = taken.request_id or await self._existing_request(issue.issue_id)
            item = self._delivery_item(delivery, "DUPLICATE_ISSUE", existing)
            return await self._put_delivery(delivery, item, Outcome.DUPLICATE)
        return Outcome.ACCEPTED

    async def _record_revision(
        self, delivery: ReceivedDelivery, issue: IssueRef, comment: CommentRef
    ) -> Outcome:
        guard = await self._table.get(keys.issue_guard(issue.issue_id), consistent=True)
        request_id = guard.get("request_id") if guard is not None else None
        if not isinstance(request_id, str):
            item = self._delivery_item(delivery, "IGNORED", None)
            item["ignore_reason"] = "revision_request_unknown"
            return await self._put_delivery(delivery, item, Outcome.IGNORED)
        now = self._clock.now()
        revision_id = revision_id_for(issue.issue_id, comment.comment_id)
        job = new_job(
            REVISE_JOB_KIND,
            {
                "code_change_request_id": request_id,
                "revision_id": str(revision_id),
                "jira_issue_key": issue.issue_key,
                "jira_comment_id": comment.comment_id,
            },
            dedupe_key=f"{REVISE_JOB_KIND}:{revision_id}",
            max_attempts=self._max_attempts,
            now=now,
        )
        created = encode_timestamp(now)
        delivered = self._delivery_item(delivery, "ACCEPTED_REVISION", request_id)
        delivered["jira_comment_id"] = comment.comment_id
        tx = self._table.transaction()
        tx.put(delivered, condition=_NEW, on_failed=_delivery_exists)
        tx.put(
            {
                **keys.comment_guard(comment.comment_id).as_dict(),
                "entity": "jira_comment_guard",
                "request_id": request_id,
                "revision_id": str(revision_id),
                "jira_issue_key": issue.issue_key,
                "author_account_id": comment.author_account_id,
                "content_sha256": comment.content_sha256,
                "created_at": created,
            },
            condition=_NEW,
            on_failed=_comment_taken,
        )
        tx.put(
            {
                **keys.revision(request_id, revision_id).as_dict(),
                "entity": "revision",
                "id": str(revision_id),
                "request_id": request_id,
                "jira_issue_key": issue.issue_key,
                "jira_comment_id": comment.comment_id,
                "author_account_id": comment.author_account_id,
                "payload_sha256": comment.content_sha256,
                "status": RevisionStatus.REVIEW_FEEDBACK_RECEIVED.value,
                "job_id": str(job.job_id),
                "created_at": created,
                "updated_at": created,
            },
            condition=_NEW,
        )
        tx.put(job.guard, condition=_NEW)
        tx.put(job.job, condition=_NEW)
        try:
            await tx.commit()
        except _DeliveryExists as exists:
            return _same_or_reused(delivery, exists)
        except _CommentTaken as taken:
            same = taken.stored_sha256 is None or taken.stored_sha256 == comment.content_sha256
            result = "DUPLICATE_COMMENT" if same else "COMMENT_CONFLICT"
            item = self._delivery_item(delivery, result, request_id)
            item["jira_comment_id"] = comment.comment_id
            return await self._put_delivery(
                delivery, item, Outcome.DUPLICATE if same else Outcome.CONFLICT
            )
        return Outcome.ACCEPTED

    async def _existing_request(self, jira_issue_id: str) -> str:
        guard = await self._table.get(keys.issue_guard(jira_issue_id), consistent=True)
        request_id = guard.get("request_id") if guard is not None else None
        if not isinstance(request_id, str):
            raise PersistenceError("issue_guard_missing")
        return request_id

    async def _put_delivery(
        self, delivery: ReceivedDelivery, item: Item, outcome: Outcome
    ) -> Outcome:
        try:
            await self._table.put(item, condition=_NEW, on_failed=_delivery_exists)
        except _DeliveryExists as exists:
            return _same_or_reused(delivery, exists)
        return outcome

    def _delivery_item(
        self, delivery: ReceivedDelivery, result: str, request_id: str | None
    ) -> Item:
        issue = delivery.issue
        now = self._clock.now()
        item: dict[str, Any] = {
            **keys.delivery(delivery.delivery_id).as_dict(),
            "entity": "jira_delivery",
            "delivery_id": delivery.delivery_id,
            "payload_sha256": delivery.payload_sha256,
            "event_type": delivery.event_type,
            "retry_count": delivery.retry_count,
            "verification_result": "VERIFIED",
            "processing_result": result,
            "received_at": encode_timestamp(now),
            "expires_at": encode_epoch_seconds(now + self._retention),
        }
        optional = {
            "flow": delivery.flow,
            "ignore_reason": delivery.ignore_reason.value if delivery.ignore_reason else None,
            "jira_issue_id": issue.issue_id if issue else None,
            "jira_issue_key": issue.issue_key if issue else None,
            "jira_project_key": issue.project_key if issue else None,
            "jira_issue_type": issue.issue_type if issue else None,
            "request_id": request_id,
        }
        item.update({name: value for name, value in optional.items() if value not in (None, "")})
        return item


__all__ = ["INTAKE_JOB_KIND", "REVISE_JOB_KIND", "DynamoWebhookRepository"]
