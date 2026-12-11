"""Durable job queue port. Adapter: `DynamoSqsJobQueue` (DynamoDB state, SQS delivery, outbox
relayed by the worker's dispatcher role)."""

import contextlib
import uuid
from collections.abc import Iterator
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol

MAX_SHUTDOWN_REFUNDS = 3  # shutdown cancellations that give a job its attempt back


class JobStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    DEAD = "DEAD"


@dataclass(frozen=True)
class Job:
    id: uuid.UUID
    kind: str
    payload: dict[str, Any]
    attempts: int  # including the current one
    max_attempts: int
    last_error: str | None = None  # the code a DEAD job ended with (on_dead hooks only)


@dataclass(frozen=True)
class JobClaim:
    """The job a handler runs for and the worker's lease owner token (`Worker.owner`)."""

    job_id: uuid.UUID
    owner: str


_CLAIM: ContextVar[JobClaim | None] = ContextVar("acca_job_claim", default=None)


def current_claim() -> JobClaim | None:
    """The claim of the job the current task runs for (None outside a worker handler)."""
    return _CLAIM.get()


@contextlib.contextmanager
def claimed(claim: JobClaim) -> Iterator[None]:
    """Set the current claim for the code inside (the worker wraps each handler run)."""
    token = _CLAIM.set(claim)
    try:
        yield
    finally:
        _CLAIM.reset(token)


@dataclass(frozen=True)
class JobLease:
    """The authoritative lease of one job, read strongly consistent from the job item."""

    status: JobStatus
    owner: str | None
    expires_at: datetime | None


class JobLeaseReader(Protocol):
    async def job_lease(self, job_id: uuid.UUID) -> JobLease | None:
        """The job's status and lease (None when the job item does not exist). Never decided by
        the item's TTL: the caller compares `expires_at` itself."""
        ...


class JobRetryableError(Exception):
    """A temporary failure: the job is retried with backoff while attempts remain.

    Any other exception is retried too. One that carries a positive `retry_after_seconds`
    attribute (for example `JiraRateLimitError`) makes the worker wait at least that long, up
    to its 900 s maximum backoff."""

    def __init__(self, code: str, *, retry_after_seconds: float | None = None) -> None:
        self.code = code
        self.retry_after_seconds = retry_after_seconds
        super().__init__(code)


class JobFailedError(Exception):
    """A permanent failure: the job is not retried."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class JobQueue(Protocol):
    async def enqueue(
        self, kind: str, payload: dict[str, Any], *, dedupe_key: str, max_attempts: int
    ) -> bool:
        """True when a new job was created; False when the dedupe key already exists."""
        ...

    async def claim(self, owner: str, lease_seconds: int) -> Job | None:
        """Claim one runnable job: queued and due, or running with an expired lease (a crashed
        worker). Jobs whose attempts are exhausted are never claimed again."""
        ...

    async def heartbeat(self, job_id: uuid.UUID, owner: str, lease_seconds: int) -> bool:
        """Extend the lease. False means the lease was lost (another worker may own it)."""
        ...

    async def complete(self, job_id: uuid.UUID, owner: str) -> bool: ...

    def release(self, job_id: uuid.UUID, owner: str) -> None:
        """Drop what this process keeps in memory for `owner`'s claim of the job (the SQS receipt).
        Never touches the stored job. Idempotent; the worker calls it once the job left its hands,
        whatever the outcome (completed, failed, lease lost)."""
        ...

    async def fail(
        self, job_id: uuid.UUID, owner: str, code: str, *, retry_in_seconds: int | None
    ) -> JobStatus:
        """Record a failure. With retry_in_seconds and attempts left the job is re-queued;
        otherwise it becomes DEAD. Returns the new status."""
        ...

    async def dispatch_pending(self) -> int:
        """Relay: deliver jobs whose creation committed but whose message was never sent (the
        transactional outbox). Returns how many were sent; a queue without an outbox returns 0."""
        ...

    async def sweep(self) -> int:
        """Re-deliver non-terminal jobs whose message was lost (overdue by more than a grace
        period). Returns how many were re-sent; a queue that cannot lose messages returns 0."""
        ...

    async def release_lease(
        self, job_id: uuid.UUID, owner: str, *, refund: bool, bounded: bool = False
    ) -> bool:
        """Give a claimed job back at once (worker shutdown): its lease ends now, so the next
        receipt reclaims it instead of waiting for the lease to run out. `refund` also returns
        the attempt the claim counted: unconditionally for a job claimed during the stop (its
        handler never started); with `bounded` (a handler cancelled after the grace) only while
        the job was refunded fewer than MAX_SHUTDOWN_REFUNDS times, else the lease is released and
        the attempt counts. False when `owner` no longer holds it."""
        ...

    async def dead_pending(self) -> list[Job]:
        """DEAD jobs whose kind's on_dead hook has not run yet, whichever path recorded them DEAD
        (the worker's last failure, or a claim that found the last attempt's lease expired), with
        `last_error` set. Each listed job is claimed for the caller (a second caller does not get
        it until the claim lapses). A job recorded DEAD by this worker's own `fail` is claimed by
        that write (the worker runs its hook at once) and listed only after it lapses."""
        ...

    async def dead_settled(self, job_id: uuid.UUID, *, failed: bool = False) -> None:
        """The DEAD job's hook ran (or it has none): it leaves `dead_pending`. With `failed` the
        hook raised: it is listed again after a backoff, at most a bounded number of times."""
        ...
