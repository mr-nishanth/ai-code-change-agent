"""scripts/local_status.py idle against Floci: the DynamoDB outbox, not only SQS, decides idleness.

Each test has its own `s2116-<uuid>` application table and job queue (+ `-dlq`)."""

from collections.abc import Iterator

import pytest
from scripts import local_status

from ai_code_change_agent.application.jobs.queue import JobStatus
from ai_code_change_agent.persistence.dynamodb import Table
from ai_code_change_agent.persistence.dynamodb.clock import SystemClock
from ai_code_change_agent.persistence.dynamodb.job_items import new_job
from ai_code_change_agent.persistence.dynamodb.job_queue import DynamoSqsJobQueue
from tests.support.dynamo import local_clients
from tests.support.floci import unique_name

pytestmark = [pytest.mark.floci, pytest.mark.integration]


@pytest.fixture
def jobs(
    app_table: Table, floci: str, monkeypatch: pytest.MonkeyPatch
) -> Iterator[DynamoSqsJobQueue]:
    sqs = local_clients(floci).sqs
    name = unique_name("s2116-ls")
    url = sqs.create_queue(QueueName=name)["QueueUrl"]
    dlq = sqs.create_queue(QueueName=f"{name}-dlq")["QueueUrl"]
    monkeypatch.setattr(local_status, "job_queue_name", lambda: name)
    monkeypatch.setattr(local_status, "app_table_name", lambda: app_table.name)
    try:
        yield DynamoSqsJobQueue(app_table, sqs, url, receive_wait_seconds=1)
    finally:
        sqs.delete_queue(QueueUrl=url)
        sqs.delete_queue(QueueUrl=dlq)


def idle() -> tuple[bool, str]:
    ok, lines = local_status.idle(local_status.floci())
    return ok, "\n".join(lines)


async def test_an_empty_queue_with_a_pending_outbox_item_is_not_idle(
    app_table: Table, jobs: DynamoSqsJobQueue
) -> None:
    assert idle()[0]
    job = new_job("k.test", {}, dedupe_key="d", max_attempts=3, now=SystemClock().now())
    tx = app_table.transaction()
    tx.put(job.guard, condition="attribute_not_exists(PK)")
    tx.put(job.job, condition="attribute_not_exists(PK)")
    await tx.commit()  # what the webhook Lambda leaves: nothing was sent to SQS
    ok, text = idle()
    assert not ok and "outbox DISPATCH: 1" in text and "0 waiting" not in text
    assert await jobs.dispatch_pending() == 1  # the worker's relay
    ok, text = idle()
    assert not ok and "outbox SWEEP: 1" in text and "1 waiting" in text


async def test_a_job_in_flight_is_not_idle_and_completed_and_dead_jobs_are(
    app_table: Table, jobs: DynamoSqsJobQueue
) -> None:
    await jobs.enqueue("k.test", {}, dedupe_key="done", max_attempts=3)
    await jobs.enqueue("k.test", {}, dedupe_key="dead", max_attempts=3)
    first = await jobs.claim("w", 60)
    assert first is not None
    ok, text = idle()
    assert not ok and "in flight" in text  # SQS message invisible while leased
    assert await jobs.complete(first.id, "w")
    second = await jobs.claim("w", 60)
    assert second is not None
    assert await jobs.fail(second.id, "w", "bad_input", retry_in_seconds=None) is JobStatus.DEAD
    ok, text = idle()
    assert not ok and "outbox DEADHOOK: 1" in text  # hook still to run: actionable
    await jobs.dead_settled(second.id)
    ok, text = idle()
    assert ok, text  # SUCCEEDED and DEAD-with-hook-run carry no outbox keys
