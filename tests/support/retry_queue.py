"""A real `Worker` over a one-job in-memory queue that re-queues retryable failures, for tests of
job retries, exhaustion and the dead-job hook of a workflow rig (tests.support.workflow)."""

import uuid
from dataclasses import replace

from ai_code_change_agent.application.jobs.queue import Job, JobStatus
from ai_code_change_agent.application.jobs.worker import Worker
from ai_code_change_agent.orchestration.dead_jobs import AttemptRecovery
from ai_code_change_agent.orchestration.steps import CodeChangeSteps
from tests.support.workflow import Rig

KIND = "code_change.intake"


class RetryQueue:
    """One job, re-queued on a retryable failure while attempts remain, else DEAD."""

    def __init__(self, job: Job) -> None:
        self.ready: list[Job] = [job]
        self.failed: list[tuple[str, int | None]] = []
        self.completed: list[uuid.UUID] = []
        self.settled: list[bool] = []

    async def claim(self, owner: str, lease_seconds: int) -> Job | None:
        if not self.ready:
            return None
        job = self.ready.pop(0)
        return replace(job, attempts=job.attempts + 1)

    async def heartbeat(self, job_id: uuid.UUID, owner: str, lease_seconds: int) -> bool:
        return True

    async def complete(self, job_id: uuid.UUID, owner: str) -> bool:
        self.completed.append(job_id)
        return True

    def release(self, job_id: uuid.UUID, owner: str) -> None:
        return None

    async def fail(
        self, job_id: uuid.UUID, owner: str, code: str, *, retry_in_seconds: int | None
    ) -> JobStatus:
        self.failed.append((code, retry_in_seconds))
        if retry_in_seconds is None or self._attempts >= self._max:
            return JobStatus.DEAD
        self.ready.append(Job(job_id, KIND, {}, self._attempts, self._max))
        return JobStatus.QUEUED

    async def dead_settled(self, job_id: uuid.UUID, *, failed: bool = False) -> None:
        self.settled.append(failed)

    _attempts = 0
    _max = 3


def worker_for(rig: Rig, queue: RetryQueue, recovery: AttemptRecovery) -> Worker:
    async def handler(job: Job) -> None:
        queue._attempts = job.attempts
        await rig.runner.start(rig.attempt_id)  # what the intake job's _start runs

    async def on_dead(job: Job) -> None:
        await recovery.end_attempt(rig.attempt_id, job.last_error)

    return Worker(
        queue,  # type: ignore[arg-type]
        {KIND: handler},
        lease_seconds=60,
        heartbeat_seconds=30,
        on_dead={KIND: on_dead},
    )


def recovery_for(rig: Rig) -> AttemptRecovery:
    steps = CodeChangeSteps(rig.deps)
    return AttemptRecovery(
        changes=rig.deps.changes,
        report=steps.cleanup,
        complete=steps.report,
        delivered=steps.pull_request_created,
    )
