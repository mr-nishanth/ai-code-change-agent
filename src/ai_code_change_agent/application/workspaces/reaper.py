"""Who may delete a workspace: the reaper's decision, from authoritative state only.

The decision is a pure function of evidence the reaper gathered for one workspace directory and of
the authoritative records: the job item's lease (status, owner, `lease_expires_at`, read strongly
consistent from the base table) and the attempt's status. Age (directory mtime) is supporting
evidence only; it never decides on its own. Anything unreadable is SKIP: never delete on doubt.

Decisions (local to the reaper; persisted only as a quarantine reason file and in logs):

- KEEP: the job's lease is active (any owner), or the workspace is recent, or a container of it is
  running while its owner is unknown.
- REMOVE: provably stale. The attempt is terminal, or the job's lease is released/expired for at
  least the grace period, and the workspace is older than the grace period. The reaper then kills
  the workspace's containers, verifies none is left, claims the directory by an atomic rename and
  deletes it, verifying it is gone.
- QUARANTINE: ownership cannot be proven either way (no or unreadable meta.json, an unknown job,
  a non-terminal attempt without a lease) and no container runs and the workspace is older than the
  ambiguity window (one sandbox lifetime plus the grace period); or a deletion failed. The
  directory is moved (rename) under `<WORKSPACE_ROOT>/.quarantine/` with a small reason file. A
  later pass deletes it after the retention period only when the state has become unambiguous.
- SKIP: the authoritative state or the container runtime could not be read.

Transitions: a workspace is decided again on every pass (KEEP -> REMOVE once its lease is gone);
REMOVE -> QUARANTINE when the deletion fails; QUARANTINE -> removed after the retention period
when the attempt is terminal or the job's lease released. SKIP changes nothing.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Protocol

from ai_code_change_agent.application.jobs.queue import JobLeaseReader, JobStatus
from ai_code_change_agent.domain.changes.errors import ChangeNotFoundError
from ai_code_change_agent.domain.changes.models import CodeChangeAttempt


class ReapDecision(StrEnum):
    KEEP = "keep"
    REMOVE = "remove"
    QUARANTINE = "quarantine"
    SKIP = "skip"


class LeaseState(StrEnum):
    ACTIVE = "active"  # RUNNING and lease_expires_at in the future
    EXPIRED = "expired"  # RUNNING but lease_expires_at has passed
    RELEASED = "released"  # QUEUED, SUCCEEDED or DEAD: nobody holds the job
    MISSING = "missing"  # no job item (never created, or deleted by its TTL)
    UNKNOWN = "unknown"  # the workspace records no job (meta.json missing or without a job id)


@dataclass(frozen=True)
class OwnerState:
    """Authoritative state of a workspace's owner."""

    attempt_terminal: bool | None  # None: no such attempt
    lease: LeaseState
    lease_owner: str | None = None
    lease_expires_at: datetime | None = None


@dataclass(frozen=True)
class Evidence:
    """What the reaper saw for one workspace directory."""

    meta_valid: bool
    containers_running: bool | None  # None: the container runtime could not be asked
    age_seconds: float  # since the newest of the workspace's own mtimes


@dataclass(frozen=True)
class ReapPolicy:
    grace_seconds: float  # WORKSPACE_REAPER_GRACE_SECONDS
    ambiguous_after_seconds: float  # WORKSPACE_TIMEOUT_SECONDS + grace
    quarantine_retention_seconds: float  # WORKSPACE_QUARANTINE_RETENTION_SECONDS


class OwnershipReader(Protocol):
    async def owner_state(self, attempt_id: uuid.UUID, job_id: uuid.UUID | None) -> OwnerState:
        """Raises on any read failure: the reaper then skips the workspace."""
        ...


def decide(
    evidence: Evidence, state: OwnerState | None, now: datetime, policy: ReapPolicy
) -> tuple[ReapDecision, str]:
    """The decision for one workspace and its reason code."""
    if state is None:
        return ReapDecision.SKIP, "state_unavailable"
    if evidence.containers_running is None:
        return ReapDecision.SKIP, "runtime_unavailable"
    if state.lease is LeaseState.ACTIVE:
        return ReapDecision.KEEP, "lease_active"
    grace = timedelta(seconds=policy.grace_seconds)
    expired_long = (
        state.lease is LeaseState.EXPIRED
        and state.lease_expires_at is not None
        and state.lease_expires_at + grace <= now
    )
    if state.attempt_terminal is True:
        reason = "attempt_terminal"
    elif state.lease is LeaseState.RELEASED:
        reason = "lease_released"
    elif expired_long:
        reason = "lease_expired"
    elif state.lease is LeaseState.EXPIRED:
        return ReapDecision.KEEP, "lease_expired_within_grace"
    else:  # MISSING or UNKNOWN with a live or missing attempt: ownership cannot be proven
        if evidence.containers_running:
            return ReapDecision.KEEP, "owner_unknown_container_running"
        if evidence.age_seconds < policy.ambiguous_after_seconds:
            return ReapDecision.KEEP, "owner_unknown_recent"
        return ReapDecision.QUARANTINE, "owner_unknown"
    if evidence.age_seconds < policy.grace_seconds:
        return ReapDecision.KEEP, "within_grace"
    return ReapDecision.REMOVE, reason


def quarantine_removable(state: OwnerState | None) -> bool:
    """A quarantined workspace past its retention may be deleted only when its owner is provably
    gone: the attempt terminal, or the job's lease released. Expired-but-RUNNING, missing or
    unknown stays quarantined (an operator decides)."""
    if state is None:
        return False
    return state.attempt_terminal is True or state.lease is LeaseState.RELEASED


class AttemptStatusReader(Protocol):
    async def attempt_terminal(self, attempt_id: uuid.UUID) -> bool | None:
        """True/False for a known attempt, None when it does not exist."""
        ...


class AttemptGetter(Protocol):
    async def get_attempt(self, attempt_id: uuid.UUID) -> CodeChangeAttempt: ...


class ServiceAttemptStatus:
    """`AttemptStatusReader` over the change service (raises ChangeNotFoundError when absent)."""

    def __init__(self, changes: AttemptGetter) -> None:
        self._changes = changes

    async def attempt_terminal(self, attempt_id: uuid.UUID) -> bool | None:
        try:
            attempt = await self._changes.get_attempt(attempt_id)
        except ChangeNotFoundError:
            return None
        return attempt.terminal


class StoreOwnershipReader:
    """`OwnershipReader` over the existing repositories: the job queue's strongly consistent job
    item read and the change store's attempt read. The same code path on Floci and AWS."""

    def __init__(
        self, leases: JobLeaseReader, attempts: AttemptStatusReader, clock: "Clock"
    ) -> None:
        self._leases = leases
        self._attempts = attempts
        self._clock = clock

    async def owner_state(self, attempt_id: uuid.UUID, job_id: uuid.UUID | None) -> OwnerState:
        terminal = await self._attempts.attempt_terminal(attempt_id)
        if job_id is None:
            return OwnerState(terminal, LeaseState.UNKNOWN)
        lease = await self._leases.job_lease(job_id)
        if lease is None:
            return OwnerState(terminal, LeaseState.MISSING)
        if lease.status is not JobStatus.RUNNING:
            return OwnerState(terminal, LeaseState.RELEASED, lease.owner, lease.expires_at)
        if lease.expires_at is not None and lease.expires_at > self._clock():
            return OwnerState(terminal, LeaseState.ACTIVE, lease.owner, lease.expires_at)
        return OwnerState(terminal, LeaseState.EXPIRED, lease.owner, lease.expires_at)


class Clock(Protocol):
    def __call__(self) -> datetime: ...


__all__ = [
    "AttemptStatusReader",
    "Evidence",
    "LeaseState",
    "OwnerState",
    "OwnershipReader",
    "ReapDecision",
    "ReapPolicy",
    "ServiceAttemptStatus",
    "StoreOwnershipReader",
    "decide",
    "quarantine_removable",
]
