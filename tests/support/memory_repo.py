"""In-memory WebhookRepository double with the same duplicate semantics as the DB adapter
(Story guard per issue; for revision comments, a guard per comment id with its content hash)."""

from ai_code_change_agent.domain.webhooks.models import (
    DeliveryIdReused,
    Outcome,
    PersistenceError,
    ProcessingStatus,
    ReceivedDelivery,
)


class InMemoryWebhookRepository:
    def __init__(self, *, fail: bool = False) -> None:
        self.deliveries: dict[str, ReceivedDelivery] = {}
        self.code_change_requests: dict[str, str] = {}
        self.jobs: list[str] = []
        self.comments: dict[str, str] = {}  # comment id -> content hash (JIRACOMMENT# guard)
        self.revision_jobs: list[str] = []  # comment ids that became revise jobs
        self.fail = fail
        self.calls = 0

    async def record(self, delivery: ReceivedDelivery) -> Outcome:
        self.calls += 1
        if self.fail:
            raise PersistenceError("boom")
        if delivery.delivery_id in self.deliveries:
            stored = self.deliveries[delivery.delivery_id].payload_sha256
            if stored != delivery.payload_sha256:
                raise DeliveryIdReused(stored)
            return Outcome.DUPLICATE
        self.deliveries[delivery.delivery_id] = delivery
        if delivery.status is ProcessingStatus.IGNORED:
            return Outcome.IGNORED
        assert delivery.issue is not None
        if delivery.comment is not None:
            if delivery.issue.issue_id not in self.code_change_requests:
                return Outcome.IGNORED  # revision_request_unknown
            known = self.comments.get(delivery.comment.comment_id)
            if known is not None:
                same = known == delivery.comment.content_sha256
                return Outcome.DUPLICATE if same else Outcome.CONFLICT
            self.comments[delivery.comment.comment_id] = delivery.comment.content_sha256
            self.revision_jobs.append(delivery.comment.comment_id)
            return Outcome.ACCEPTED
        if delivery.issue.issue_id in self.code_change_requests:
            return Outcome.DUPLICATE
        self.code_change_requests[delivery.issue.issue_id] = delivery.delivery_id
        self.jobs.append(delivery.issue.issue_id)
        return Outcome.ACCEPTED
