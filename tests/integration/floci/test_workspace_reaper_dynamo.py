"""The workspace reaper deciding from real job items and attempts on Floci, through the real
repositories (`DynamoSqsJobQueue.job_lease`: a strongly consistent GetItem on the base table;
`CodeChangeService.get_attempt`). The same code path runs against AWS. Floci keeps expired items
visible between its TTL sweeps and its GSIs are immediately consistent; neither is relied on:
the reaper reads the base table and compares `lease_expires_at` itself.

Docker is scripted here (no container); the decision is the subject."""

import asyncio
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ai_code_change_agent.application.jobs.queue import JobClaim, JobStatus, claimed
from ai_code_change_agent.application.workspaces.models import WorkspaceHandle, WorkspaceSpec
from ai_code_change_agent.application.workspaces.reaper import (
    ReapPolicy,
    ServiceAttemptStatus,
    StoreOwnershipReader,
)
from ai_code_change_agent.domain.repositories.command_policy import CommandPolicy
from ai_code_change_agent.execution.docker.runtime import DockerWorkspaceRuntime
from ai_code_change_agent.persistence.dynamodb import Table
from ai_code_change_agent.persistence.dynamodb.job_queue import DynamoSqsJobQueue
from tests.integration.floci.test_change_store_dynamo import seed_request, service
from tests.support.dynamo import JobQueues
from tests.unit.execution.fakes import IMAGE, FakeRunner, ListBaseline

pytestmark = [pytest.mark.floci, pytest.mark.integration]
POLICY = ReapPolicy(grace_seconds=0, ambiguous_after_seconds=10**6,
                    quarantine_retention_seconds=10**6)  # fmt: skip


def now() -> datetime:
    return datetime.now(UTC)


class World:
    def __init__(self, table: Table, queues: JobQueues, root: Path) -> None:
        self.queue = DynamoSqsJobQueue(table, queues.sqs, queues.url, receive_wait_seconds=1)
        self.changes = service(table)
        self.table = table
        self.runtime = DockerWorkspaceRuntime(
            root=root, images={"python": IMAGE}, policy=CommandPolicy(), runner=FakeRunner(),
            clock=now, uid=1000, gid=1000,
        )  # fmt: skip

    def ownership(self, table: Table | None = None) -> StoreOwnershipReader:
        queue = self.queue if table is None else DynamoSqsJobQueue(table, None, "unused")
        return StoreOwnershipReader(queue, ServiceAttemptStatus(self.changes), now)

    async def job(self, owner: str, lease_seconds: int) -> uuid.UUID:
        key = uuid.uuid4().hex
        assert await self.queue.enqueue("code_change.intake", {}, dedupe_key=key, max_attempts=3)
        job = await self.queue.claim(owner, lease_seconds)
        assert job is not None
        return job.id

    async def workspace(self, job_id: uuid.UUID, owner: str) -> WorkspaceHandle:
        request_id = await seed_request(self.table, repository_id=uuid.uuid4())
        attempt = await self.changes.start_attempt(request_id)
        spec = WorkspaceSpec(request_id, attempt.id, uuid.uuid4(), uuid.uuid4(), "c" * 40)
        with claimed(JobClaim(job_id, owner)):
            return await self.runtime.create(spec, ListBaseline({"a.py": b"x = 1\n"}))

    def exists(self, h: WorkspaceHandle) -> bool:
        return (self.runtime._root / str(h.attempt_id) / h.id).is_dir()


@pytest.fixture
def world(app_table: Table, job_queues: JobQueues, tmp_path: Path) -> World:
    return World(app_table, job_queues, tmp_path / "ws")


async def test_an_active_lease_keeps_and_an_expired_one_removes(world: World) -> None:
    active = await world.workspace(await world.job("w1:aaa", 300), "w1:aaa")
    expiring_job = await world.job("w1:bbb", 1)
    expired = await world.workspace(expiring_job, "w1:bbb")
    await asyncio.sleep(2.5)
    lease = await world.queue.job_lease(expiring_job)
    assert lease is not None and lease.status is JobStatus.RUNNING  # still there: not via TTL
    assert lease.expires_at is not None and lease.expires_at < now()
    assert await world.runtime.reap_stale_workspaces(world.ownership(), POLICY) == 1
    assert world.exists(active) and not world.exists(expired)


async def test_a_lease_held_by_another_worker_is_kept(world: World) -> None:
    job = await world.job("w1:ccc", 1)
    h = await world.workspace(job, "w1:ccc")
    await asyncio.sleep(2.5)
    again = await world.queue.claim("w2:ddd", 300)  # another worker took the job over
    assert again is not None and again.id == job
    assert await world.runtime.reap_stale_workspaces(world.ownership(), POLICY) == 0
    assert world.exists(h)


async def test_a_completed_job_removes_and_an_unreadable_state_skips(
    world: World, app_table: Table
) -> None:
    job = await world.job("w1:eee", 300)
    h = await world.workspace(job, "w1:eee")
    assert await world.queue.complete(job, "w1:eee")
    missing = Table(app_table._client, "s2116-does-not-exist-" + uuid.uuid4().hex[:8])
    assert await world.runtime.reap_stale_workspaces(world.ownership(missing), POLICY) == 0
    assert world.exists(h)  # the store could not be read: nothing deleted
    assert await world.runtime.reap_stale_workspaces(world.ownership(), POLICY) == 1
    assert not world.exists(h)


async def test_an_expired_lease_within_the_grace_is_kept(world: World) -> None:
    job = await world.job("w1:fff", 1)
    h = await world.workspace(job, "w1:fff")
    await asyncio.sleep(2.5)  # expired on the real store, but only seconds ago
    graceful = ReapPolicy(grace_seconds=3600, ambiguous_after_seconds=10**6,
                          quarantine_retention_seconds=10**6)  # fmt: skip
    assert await world.runtime.reap_stale_workspaces(world.ownership(), graceful) == 0
    assert world.exists(h)
    assert await world.runtime.reap_stale_workspaces(world.ownership(), POLICY) == 1
