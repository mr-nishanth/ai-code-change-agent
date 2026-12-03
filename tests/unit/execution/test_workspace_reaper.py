"""The workspace reaper: the decision table and the runtime acting on it (fail closed, atomic claim,
quarantine, idempotent, safe beside a running worker). Fake docker client and ownership state."""

import asyncio
import json
import os
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from ai_code_change_agent.application.jobs.queue import JobClaim, JobLease, JobStatus, claimed
from ai_code_change_agent.application.workspaces import errors as e
from ai_code_change_agent.application.workspaces.models import WorkspaceHandle
from ai_code_change_agent.application.workspaces.reaper import (
    Evidence,
    LeaseState,
    OwnerState,
    ReapDecision,
    ReapPolicy,
    StoreOwnershipReader,
    decide,
    quarantine_removable,
)
from ai_code_change_agent.domain.repositories.command_policy import CommandPolicy
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.execution.docker.runtime import (
    DockerWorkspaceRuntime,
    workspace_root_label,
)
from tests.unit.execution.fakes import FILES, IMAGE, ListBaseline, spec

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
POLICY = ReapPolicy(grace_seconds=900, ambiguous_after_seconds=8100,
                    quarantine_retention_seconds=86_400)  # fmt: skip
OLD, YOUNG = 100_000.0, 10.0


# ---- the decision table (pure) ----------------------------------------------------------------
def ev(running: bool | None = False, age: float = OLD, meta: bool = True) -> Evidence:
    return Evidence(meta_valid=meta, containers_running=running, age_seconds=age)


def st(terminal: bool | None, lease: LeaseState, expires: datetime | None = None) -> OwnerState:
    return OwnerState(terminal, lease, "w1:abc", expires)


CASES = [
    # (evidence, state, decision, reason)
    (ev(), st(False, LeaseState.ACTIVE), ReapDecision.KEEP, "lease_active"),
    (ev(), st(True, LeaseState.ACTIVE), ReapDecision.KEEP, "lease_active"),  # lease wins
    (ev(), st(True, LeaseState.RELEASED), ReapDecision.REMOVE, "attempt_terminal"),  # completed
    (ev(), st(True, LeaseState.MISSING), ReapDecision.REMOVE, "attempt_terminal"),  # failed, TTL'd
    (ev(running=True), st(True, LeaseState.RELEASED), ReapDecision.REMOVE, "attempt_terminal"),
    (ev(), st(False, LeaseState.RELEASED), ReapDecision.REMOVE, "lease_released"),
    (ev(), st(False, LeaseState.EXPIRED, NOW - timedelta(hours=1)), ReapDecision.REMOVE,
     "lease_expired"),  # stale without container
    (ev(), st(False, LeaseState.EXPIRED, NOW - timedelta(seconds=60)), ReapDecision.KEEP,
     "lease_expired_within_grace"),
    (ev(age=YOUNG), st(True, LeaseState.RELEASED), ReapDecision.KEEP, "within_grace"),
    (ev(meta=False), st(False, LeaseState.UNKNOWN), ReapDecision.QUARANTINE, "owner_unknown"),
    (ev(meta=False), st(None, LeaseState.UNKNOWN), ReapDecision.QUARANTINE, "owner_unknown"),
    (ev(), st(False, LeaseState.MISSING), ReapDecision.QUARANTINE, "owner_unknown"),  # unknown job
    (ev(meta=False, running=True), st(False, LeaseState.UNKNOWN), ReapDecision.KEEP,
     "owner_unknown_container_running"),
    (ev(meta=False, age=3600), st(False, LeaseState.UNKNOWN), ReapDecision.KEEP,
     "owner_unknown_recent"),
    (ev(meta=False), st(True, LeaseState.UNKNOWN), ReapDecision.REMOVE, "attempt_terminal"),
    (ev(running=None), st(True, LeaseState.RELEASED), ReapDecision.SKIP, "runtime_unavailable"),
    (ev(), None, ReapDecision.SKIP, "state_unavailable"),
]  # fmt: skip


@pytest.mark.parametrize(("evidence", "state", "decision", "reason"), CASES)
def test_the_decision_table(
    evidence: Evidence, state: OwnerState | None, decision: ReapDecision, reason: str
) -> None:
    assert decide(evidence, state, NOW, POLICY) == (decision, reason)


def test_age_alone_never_removes() -> None:
    ancient = ev(age=10**9)
    assert decide(ancient, st(False, LeaseState.ACTIVE), NOW, POLICY)[0] is ReapDecision.KEEP
    assert decide(ancient, None, NOW, POLICY)[0] is ReapDecision.SKIP
    assert (
        decide(ev(running=True, age=10**9), st(False, LeaseState.UNKNOWN), NOW, POLICY)[0]
        is ReapDecision.KEEP
    )


def test_quarantine_release_needs_an_unambiguous_owner() -> None:
    assert quarantine_removable(st(True, LeaseState.MISSING))
    assert quarantine_removable(st(False, LeaseState.RELEASED))
    for state in (None, st(False, LeaseState.EXPIRED, NOW), st(None, LeaseState.MISSING)):
        assert not quarantine_removable(state)


class Leases:
    def __init__(self, lease: JobLease | None) -> None:
        self.lease = lease

    async def job_lease(self, job_id: uuid.UUID) -> JobLease | None:
        return self.lease


class Attempts:
    def __init__(self, terminal: bool | None) -> None:
        self.terminal = terminal

    async def attempt_terminal(self, attempt_id: uuid.UUID) -> bool | None:
        return self.terminal


async def test_the_store_reader_compares_lease_expiry_itself() -> None:
    a, j = uuid.uuid4(), uuid.uuid4()

    def reader(lease: JobLease | None) -> StoreOwnershipReader:
        return StoreOwnershipReader(Leases(lease), Attempts(False), lambda: NOW)

    later, earlier = NOW + timedelta(seconds=30), NOW - timedelta(seconds=1)
    assert (await reader(JobLease(JobStatus.RUNNING, "w", later)).owner_state(a, j)).lease is (
        LeaseState.ACTIVE
    )
    expired = await reader(JobLease(JobStatus.RUNNING, "w", earlier)).owner_state(a, j)
    assert expired.lease is LeaseState.EXPIRED and expired.lease_expires_at == earlier
    for status in (JobStatus.QUEUED, JobStatus.SUCCEEDED, JobStatus.DEAD):
        state = await reader(JobLease(status, None, None)).owner_state(a, j)
        assert state.lease is LeaseState.RELEASED
    assert (await reader(None).owner_state(a, j)).lease is LeaseState.MISSING
    assert (await reader(None).owner_state(a, None)).lease is LeaseState.UNKNOWN


# ---- the runtime acting on decisions ------------------------------------------------------------
class Docker:
    """A scripted docker client: containers per workspace id, running or stopped."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []
        self.running: dict[str, list[str]] = {}
        self.stopped: dict[str, list[str]] = {}
        self.orphans: list[str] = []  # "id\tattempt\tworkspace" lines for the orphan query
        self.down = False

    async def run(self, argv: Sequence[str], *, deadline: float, max_output: int) -> ProcessResult:
        cli = list(argv)
        self.calls.append(cli)
        if self.down:
            return ProcessResult(1, b"", b"Cannot connect", False, False)
        if cli[1] == "ps":
            if "--format" in cli:
                return ProcessResult(0, "\n".join(self.orphans).encode(), b"", False, False)
            ws = next(a.split("=", 2)[2] for a in cli if a.startswith("label=aica.workspace="))
            ids = list(self.running.get(ws, []))
            if "status=running" not in cli:
                ids += self.stopped.get(ws, [])
            return ProcessResult(0, "\n".join(ids).encode(), b"", False, False)
        if cli[1] == "rm":
            for table in (self.running, self.stopped):
                for ws in table:
                    table[ws] = [c for c in table[ws] if c not in cli[3:]]
        return ProcessResult(0, b"", b"", False, False)

    def removed(self) -> list[str]:
        return [c for call in self.calls if call[1] == "rm" for c in call[3:]]


class Ownership:
    def __init__(self, state: OwnerState | None = None) -> None:
        self.state = state
        self.per_attempt: dict[uuid.UUID, OwnerState] = {}
        self.calls = 0
        self.fail = False
        self.before: list[object] = []

    async def owner_state(self, attempt_id: uuid.UUID, job_id: uuid.UUID | None) -> OwnerState:
        self.calls += 1
        for hook in self.before:
            hook()  # type: ignore[operator]
        if self.fail:
            raise ConnectionError("store down")
        state = self.per_attempt.get(attempt_id, self.state)
        assert state is not None
        return state


class Clock:
    def __init__(self) -> None:
        self.now = datetime.now(UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


def runtime(tmp_path: Path) -> tuple[DockerWorkspaceRuntime, Docker, Clock]:
    docker, clock = Docker(), Clock()
    rt = DockerWorkspaceRuntime(root=tmp_path / "ws", images={"python": IMAGE},
                                policy=CommandPolicy(), runner=docker, clock=clock,
                                uid=1000, gid=1000)  # fmt: skip
    return rt, docker, clock


async def workspace(rt: DockerWorkspaceRuntime, job: uuid.UUID | None = None) -> WorkspaceHandle:
    if job is None:
        return await rt.create(spec(), ListBaseline(FILES))
    with claimed(JobClaim(job, "w1:abc")):
        return await rt.create(spec(), ListBaseline(FILES))


def home(rt: DockerWorkspaceRuntime, h: WorkspaceHandle) -> Path:
    return rt._root / str(h.attempt_id) / h.id


TERMINAL = OwnerState(True, LeaseState.RELEASED)
ACTIVE = OwnerState(False, LeaseState.ACTIVE, "w1:abc")
UNKNOWN = OwnerState(False, LeaseState.UNKNOWN)


async def test_an_active_lease_is_kept_and_a_completed_attempt_removed(tmp_path: Path) -> None:
    rt, docker, clock = runtime(tmp_path)
    live, done = await workspace(rt, uuid.uuid4()), await workspace(rt, uuid.uuid4())
    docker.stopped[done.id] = ["abcdef123456"]
    own = Ownership(ACTIVE)
    own.per_attempt[done.attempt_id] = TERMINAL
    clock.advance(OLD)
    assert await rt.reap_stale_workspaces(own, POLICY) == 1
    assert home(rt, live).is_dir() and not home(rt, done).exists()
    assert docker.removed() == ["abcdef123456"]
    assert not list((tmp_path / "ws" / ".reaping").iterdir())  # claim finished
    assert await rt.reap_stale_workspaces(own, POLICY) == 0  # twice: nothing more to do


async def test_without_authoritative_state_nothing_is_deleted(tmp_path: Path) -> None:
    rt, docker, clock = runtime(tmp_path)
    h = await workspace(rt, uuid.uuid4())
    clock.advance(10**7)
    own = Ownership(TERMINAL)
    own.fail = True
    assert await rt.reap_stale_workspaces(own, POLICY) == 0
    assert await rt.reap_stale_workspaces(None, POLICY) == 0  # no reader at all: skip
    assert home(rt, h).is_dir() and docker.removed() == []
    docker.down = True
    own.fail = False
    assert await rt.reap_stale_workspaces(own, POLICY) == 0  # docker unreadable: skip
    assert home(rt, h).is_dir()


@pytest.mark.parametrize("meta", ["missing", "corrupt", "partial", "forged"])
async def test_an_unreadable_meta_json_is_quarantined_once_old_and_idle(
    tmp_path: Path, meta: str
) -> None:
    rt, _, clock = runtime(tmp_path)
    h = await workspace(rt)
    path = home(rt, h) / "meta.json"
    if meta == "missing":
        path.unlink()
    elif meta == "corrupt":
        path.write_text("{not json")
    elif meta == "partial":
        path.write_text(path.read_text()[:40])
    else:
        data = json.loads(path.read_text())
        data["id"] = "ws_" + "0" * 32
        path.write_text(json.dumps(data))
    own = Ownership(UNKNOWN)
    assert await rt.reap_stale_workspaces(own, POLICY) == 0
    assert home(rt, h).is_dir()  # recent: kept
    clock.advance(OLD)
    assert await rt.reap_stale_workspaces(own, POLICY) == 0
    q = tmp_path / "ws" / ".quarantine"
    assert (q / h.id).is_dir() and not home(rt, h).exists()
    record = json.loads((q / f"{h.id}.json").read_text())
    assert record["reason"] == "owner_unknown" and record["attempt_id"] == str(h.attempt_id)
    await rt.create(spec(h.attempt_id), ListBaseline(FILES))  # the attempt is not blocked


async def test_a_running_container_without_meta_is_kept(tmp_path: Path) -> None:
    rt, docker, clock = runtime(tmp_path)
    h = await workspace(rt)
    (home(rt, h) / "meta.json").unlink()
    docker.running[h.id] = ["abcdef123456"]
    clock.advance(OLD)
    assert await rt.reap_stale_workspaces(Ownership(UNKNOWN), POLICY) == 0
    assert home(rt, h).is_dir() and docker.removed() == []


async def test_a_terminal_attempt_without_meta_is_removed_by_its_directory_name(
    tmp_path: Path,
) -> None:
    rt, _, clock = runtime(tmp_path)
    h = await workspace(rt)
    (home(rt, h) / "meta.json").unlink()
    own = Ownership(UNKNOWN)
    own.per_attempt[h.attempt_id] = OwnerState(True, LeaseState.UNKNOWN)
    clock.advance(OLD)
    assert await rt.reap_stale_workspaces(own, POLICY) == 1
    assert not home(rt, h).exists()


async def test_the_state_is_read_again_just_before_the_claim(tmp_path: Path) -> None:
    rt, _, clock = runtime(tmp_path)
    h = await workspace(rt, uuid.uuid4())
    own = Ownership(TERMINAL)
    clock.advance(OLD)
    calls = 0

    def a_worker_claims_the_job() -> None:
        nonlocal calls
        calls += 1
        if calls == 2:  # between the first decision and the claim
            own.per_attempt[h.attempt_id] = ACTIVE

    own.before.append(a_worker_claims_the_job)
    assert await rt.reap_stale_workspaces(own, POLICY) == 0
    assert home(rt, h).is_dir()


async def test_two_concurrent_reapers_remove_a_workspace_once(tmp_path: Path) -> None:
    rt, _, clock = runtime(tmp_path)
    handles = [await workspace(rt, uuid.uuid4()) for _ in range(3)]
    clock.advance(OLD)
    own = Ownership(TERMINAL)
    counts = await asyncio.gather(*(rt.reap_stale_workspaces(own, POLICY) for _ in range(3)))
    assert sum(counts) == 3 and not any(home(rt, h).exists() for h in handles)


async def test_an_interrupted_cleanup_is_finished_later(tmp_path: Path) -> None:
    rt, _, clock = runtime(tmp_path)
    claimed_at = int(clock.now.timestamp())
    attempt = uuid.uuid4()
    claimed_dir = tmp_path / "ws" / ".reaping" / f"ws_{uuid.uuid4().hex}.{claimed_at}.{attempt}"
    (claimed_dir / "work").mkdir(parents=True)
    (claimed_dir / "work" / "f").write_text("x")
    assert await rt.reap_stale_workspaces(Ownership(TERMINAL), POLICY) == 0  # maybe in progress
    clock.advance(OLD)
    assert await rt.reap_stale_workspaces(Ownership(TERMINAL), POLICY) == 1
    assert not claimed_dir.exists()


async def test_names_symlinks_and_traversal_are_never_followed(tmp_path: Path) -> None:
    rt, _, clock = runtime(tmp_path)
    outside = tmp_path / "outside"
    (outside / ("ws_" + "a" * 32)).mkdir(parents=True)
    root = tmp_path / "ws"
    (root / str(uuid.uuid4())).symlink_to(outside)  # an attempt dir that is a symlink
    attempt = root / str(uuid.uuid4())
    attempt.mkdir()
    (attempt / ("ws_" + "b" * 32)).symlink_to(outside / ("ws_" + "a" * 32))
    (attempt / "ws_..").mkdir()
    (root / "not-a-uuid").mkdir()
    (root / "not-a-uuid" / ("ws_" + "c" * 32)).mkdir()
    clock.advance(10**7)
    assert await rt.reap_stale_workspaces(Ownership(TERMINAL), POLICY) == 0
    assert (outside / ("ws_" + "a" * 32)).is_dir() and (root / "not-a-uuid").is_dir()


async def test_a_directory_vanishing_mid_scan_never_stops_the_pass(tmp_path: Path) -> None:
    rt, _, clock = runtime(tmp_path)
    a, b = await workspace(rt, uuid.uuid4()), await workspace(rt, uuid.uuid4())
    clock.advance(OLD)
    own = Ownership(TERMINAL)
    gone = home(rt, a)
    own.before.append(lambda: os.path.isdir(gone) and __import__("shutil").rmtree(gone))
    assert await rt.reap_stale_workspaces(own, POLICY) >= 1
    assert not home(rt, b).exists()


async def test_the_quarantine_is_released_only_after_retention_and_when_unambiguous(
    tmp_path: Path,
) -> None:
    rt, _, clock = runtime(tmp_path)
    h = await workspace(rt)
    (home(rt, h) / "meta.json").unlink()
    clock.advance(OLD)
    own = Ownership(UNKNOWN)
    await rt.reap_stale_workspaces(own, POLICY)
    q = tmp_path / "ws" / ".quarantine" / h.id
    assert q.is_dir()
    clock.advance(POLICY.quarantine_retention_seconds + 1)
    await rt.reap_stale_workspaces(own, POLICY)
    assert q.is_dir()  # the owner is still unknown: kept for an operator
    own.per_attempt[h.attempt_id] = OwnerState(True, LeaseState.UNKNOWN)
    assert await rt.reap_stale_workspaces(own, POLICY) == 1
    assert not q.exists() and not (q.parent / f"{h.id}.json").exists()


async def test_stopped_sandbox_containers_of_a_gone_workspace_are_removed(tmp_path: Path) -> None:
    rt, docker, _ = runtime(tmp_path)
    live = await workspace(rt)
    docker.orphans = [
        f"abcdef000001\t{uuid.uuid4()}\tws_{uuid.uuid4().hex}",  # workspace gone: orphan
        f"abcdef000002\t{live.attempt_id}\t{live.id}",  # workspace present: kept
        "not-an-id\tx\ty",
    ]
    await rt.reap_stale_workspaces(Ownership(ACTIVE), POLICY)
    assert docker.removed() == ["abcdef000001"]
    query = next(c for c in docker.calls if "--format" in c)
    assert f"label=aica.root={workspace_root_label(tmp_path / 'ws')}" in query
    assert "status=exited" in query and "status=running" not in query


async def test_a_new_run_of_the_attempt_kills_and_confirms_before_deleting(tmp_path: Path) -> None:
    rt, docker, _ = runtime(tmp_path)
    h = await workspace(rt, uuid.uuid4())
    (home(rt, h) / "meta.json").unlink()  # a crash before meta.json: still recovered
    docker.running[h.id] = ["abcdef123456"]
    docker.down = True
    with pytest.raises(e.WorkspaceRuntimeError, match="docker_unavailable"):
        await rt.destroy_attempt_workspaces(h.attempt_id)
    assert home(rt, h).is_dir()  # the lease-lost worker's sandbox may still use it
    docker.down = False
    assert await rt.destroy_attempt_workspaces(h.attempt_id) == 1
    assert docker.removed() == ["abcdef123456"] and not home(rt, h).exists()


async def test_five_concurrent_jobs_stay_isolated(tmp_path: Path) -> None:
    rt, docker, clock = runtime(tmp_path)
    jobs = [uuid.uuid4() for _ in range(5)]

    async def one(job: uuid.UUID) -> WorkspaceHandle:
        with claimed(JobClaim(job, f"w1:{job.hex[:12]}")):
            return await rt.create(spec(), ListBaseline(FILES))

    handles = await asyncio.gather(*(one(j) for j in jobs))
    homes = {home(rt, h) for h in handles}
    assert len(homes) == 5 and len({h.attempt_id for h in handles}) == 5
    for job, h in zip(jobs, handles, strict=True):
        meta = json.loads((home(rt, h) / "meta.json").read_text())
        assert meta["job_id"] == str(job) and meta["lease_owner"].endswith(job.hex[:12])
    own = Ownership(ACTIVE)
    own.per_attempt[handles[0].attempt_id] = TERMINAL
    clock.advance(OLD)
    removed, *results = await asyncio.gather(
        rt.reap_stale_workspaces(own, POLICY), *(rt.destroy(h) for h in handles[3:])
    )
    assert removed == 1 and all(getattr(r, "clean", False) for r in results)
    assert [home(rt, h).is_dir() for h in handles] == [False, True, True, False, False]
    second = await rt.create(spec(handles[3].attempt_id), ListBaseline(FILES))
    assert second.id != handles[3].id  # a retry gets its own workspace
    assert docker.removed() == []


async def test_a_failed_claimed_deletion_is_quarantined_with_its_attempt_and_releasable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ai_code_change_agent.execution import fs

    rt, _, clock = runtime(tmp_path)
    attempt = uuid.uuid4()
    ws = "ws_" + uuid.uuid4().hex
    claimed_dir = tmp_path / "ws" / ".reaping" / f"{ws}.{int(clock.now.timestamp())}.{attempt}"
    (claimed_dir / "work").mkdir(parents=True)
    q = tmp_path / "ws" / ".quarantine"
    (q / ws).mkdir(parents=True)  # an earlier quarantine of the same id: a collision
    clock.advance(OLD)
    monkeypatch.setattr(fs, "remove_tree", lambda *_a, **_k: False)
    await rt.reap_stale_workspaces(Ownership(TERMINAL), POLICY)
    monkeypatch.undo()
    moved = [p for p in q.iterdir() if p.is_dir() and p.name != ws]
    assert len(moved) == 1 and not claimed_dir.exists()  # suffixed, not retried forever
    record = json.loads((q / f"{moved[0].name}.json").read_text())
    assert record["attempt_id"] == str(attempt)  # releasable later
    clock.advance(POLICY.quarantine_retention_seconds + 1)
    await rt.reap_stale_workspaces(Ownership(TERMINAL), POLICY)
    assert not moved[0].exists()


async def test_the_pass_order_is_not_fixed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import random

    rt, _, _ = runtime(tmp_path)
    for _ in range(3):
        await workspace(rt, uuid.uuid4())
    shuffled: list[int] = []
    monkeypatch.setattr(random, "shuffle", lambda items: shuffled.append(len(items)))
    await rt.reap_stale_workspaces(Ownership(ACTIVE), POLICY)
    assert shuffled == [3]


async def test_a_suffixed_quarantine_entry_checks_containers_by_its_workspace_id(
    tmp_path: Path,
) -> None:
    rt, docker, clock = runtime(tmp_path)
    ws = "ws_" + uuid.uuid4().hex
    q = tmp_path / "ws" / ".quarantine"
    name = f"{ws}.{int(clock.now.timestamp())}"
    (q / name).mkdir(parents=True)
    record = {"workspace_id": ws, "attempt_id": str(uuid.uuid4()), "job_id": None,
              "reason": "delete_failed", "quarantined_at": clock.now.isoformat()}  # fmt: skip
    (q / f"{name}.json").write_text(json.dumps(record))
    docker.running[ws] = ["abcdef123456"]
    clock.advance(POLICY.quarantine_retention_seconds + 1)
    await rt.reap_stale_workspaces(Ownership(TERMINAL), POLICY)
    assert (q / name).is_dir()  # its sandbox still runs: kept
    docker.running[ws] = []
    assert await rt.reap_stale_workspaces(Ownership(TERMINAL), POLICY) == 1
