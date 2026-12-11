"""Layer-1 workspace limit enforcement: a host-side monitor of one workspace's writable tree.

The writable tree (`work/`) is a host directory bind-mounted into the sandbox and validation
containers. Docker has no quota for a bind mount (`--storage-opt size` covers only a container's
own writable layer), so the platform measures the tree itself: every `interval_seconds` while a
sandbox lives and while each validation command runs, the monitor measures the bytes on disk and the
number of entries of the tree (`fs.measure_tree`) and the free space of its filesystem. On the
first breach it records a sticky `LimitBreach`, calls `on_breach` (which kills the workspace's
containers) and sets `breached`, which aborts the running agent phase (`guard`).

This is monitoring, not a hard quota: a writer can exceed the limit by at most what it writes in one
interval plus one scan. The hard per-file bound is `--ulimit fsize`; `/tmp` is a sized tmpfs. A
hard per-workspace byte and inode bound needs a filesystem quota on the host (an optional Linux
production hardening, docs/OPERATIONS-RUNBOOK.md); it is not implemented here.
"""

import asyncio
import contextlib
import os
import threading
import time
from collections.abc import Awaitable, Callable, Coroutine
from concurrent.futures import Executor
from dataclasses import dataclass, replace
from pathlib import Path
from types import TracebackType
from typing import Any, TypeVar

from ai_code_change_agent.application.workspaces.errors import (
    WorkspaceDiskSpaceLowError,
    WorkspaceFileCountError,
    WorkspaceLimitError,
)
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.execution import fs

_log = get_logger("workspace_monitor")
T = TypeVar("T")
USAGE_LOG_SECONDS = 60.0  # a routine usage line at most this often per workspace


@dataclass(frozen=True)
class WorkspaceQuota:
    """The limits one workspace is held to (from WORKSPACE_* settings)."""

    max_bytes: int
    max_entries: int
    min_free_bytes: int
    interval_seconds: float = 1.0
    stall_seconds: float = 30.0  # no completed scan within this long: a breach (fail closed)


@dataclass(frozen=True)
class LimitBreach:
    """Which limit was reached, with the measurement (never a path or file content)."""

    code: str  # workspace_limit_exceeded | workspace_file_count_exceeded | workspace_disk_space_low
    reason: str  # bytes | entries | free_space | measurement_failed
    limit: int
    measured: int
    bytes: int | None = None
    entries: int | None = None
    free_bytes: int | None = None

    def error(self) -> WorkspaceLimitError:
        if self.code == WorkspaceFileCountError.code:
            return WorkspaceFileCountError()
        if self.code == WorkspaceDiskSpaceLowError.code:
            return WorkspaceDiskSpaceLowError()
        return WorkspaceLimitError()

    def fields(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "reason": self.reason,
            "limit": self.limit,
            "measured": self.measured,
            "bytes": self.bytes,
            "entries": self.entries,
            "free_bytes": self.free_bytes,
        }


def evaluate(quota: WorkspaceQuota, usage: fs.TreeUsage, free: int) -> LimitBreach | None:
    """The first limit `usage` and `free` break, in a fixed order (count, bytes, free space)."""
    if usage.entries > quota.max_entries:
        return LimitBreach(
            WorkspaceFileCountError.code, "entries", quota.max_entries, usage.entries,
            usage.bytes, usage.entries, free,
        )  # fmt: skip
    if usage.bytes > quota.max_bytes:
        return LimitBreach(
            WorkspaceLimitError.code, "bytes", quota.max_bytes, usage.bytes,
            usage.bytes, usage.entries, free,
        )  # fmt: skip
    if free < quota.min_free_bytes:
        return LimitBreach(
            WorkspaceDiskSpaceLowError.code, "free_space", quota.min_free_bytes, free,
            usage.bytes, usage.entries, free,
        )  # fmt: skip
    return None


def measure(work: Path, quota: WorkspaceQuota) -> tuple[LimitBreach | None, fs.TreeUsage | None]:
    """One measurement of `work` against `quota`. A tree that cannot be measured (an unreadable
    directory, the tree gone) is a breach: fail closed, never "probably fine". With
    `quota.min_free_bytes == 0` the free space is not looked at (the monitor judges it itself)."""
    try:
        usage = fs.measure_tree(work, stop_after_entries=quota.max_entries)
        free = fs.free_bytes(work) if quota.min_free_bytes else 0
    except OSError:
        failed = LimitBreach(WorkspaceLimitError.code, "measurement_failed", quota.max_bytes, -1)
        return failed, None
    return evaluate(quota, usage, free), usage


MONITOR_THREADS = 12  # 5 jobs x (sandbox + validation) + headroom; never shared with commands
_SLOTS = threading.BoundedSemaphore(MONITOR_THREADS)


async def _in_monitor_thread[R](fn: Callable[[], R]) -> R:
    """Run `fn` on a dedicated daemon thread, at most MONITOR_THREADS at a time per process.

    Scans never queue behind sandbox commands, model calls or storage I/O on the event loop's
    default executor. A scan stuck in the kernel (a hung filesystem) cannot be cancelled from
    Python: its thread keeps its slot until the call returns, the caller's stall limit fails the
    run closed, and because the thread is a daemon it never blocks the worker's exit."""
    loop = asyncio.get_running_loop()
    while not _SLOTS.acquire(blocking=False):  # noqa: ASYNC110 - a thread semaphore
        await asyncio.sleep(0.05)  # every slot busy (hung scans): the stall limit still applies
    result: asyncio.Future[R] = loop.create_future()

    def settle(value: R | None, error: BaseException | None) -> None:
        if result.done():
            return  # the caller gave up (stall limit, cancellation)
        if error is not None:
            result.set_exception(error)
        else:
            result.set_result(value)  # type: ignore[arg-type]

    def body() -> None:
        try:
            value, error = fn(), None
        except BaseException as exc:
            value, error = None, exc
        finally:
            _SLOTS.release()
        with contextlib.suppress(RuntimeError):  # the loop closed meanwhile
            loop.call_soon_threadsafe(settle, value, error)

    threading.Thread(target=body, name="aica-workspace-monitor", daemon=True).start()
    return await result


class _SpaceArbiter:
    """The free-space floor is a property of the whole filesystem, so it must not fail every job
    at once. When a monitor sees free space below the floor, only the workspace on that filesystem
    that grew most since its monitor started is stopped (`workspace_disk_space_low`); the others
    continue. One floor stop at a time per process: the stop stays "in progress" until that
    workspace is destroyed (`release`, from the runtime's destroy) or a scan sees free space back
    above the floor; only then may another workspace be chosen. When no workspace grew, nothing is
    stopped (the space went elsewhere: Docker images, logs) and only new workspaces are refused."""

    def __init__(self) -> None:
        self.monitors: set[WorkspaceMonitor] = set()
        self.in_progress: str | None = None  # the work tree whose floor stop is not over yet
        self._last_unattributed = -USAGE_LOG_SECONDS

    def release(self, work: Path) -> None:
        """The workspace whose work tree is `work` was destroyed (or moved aside)."""
        if self.in_progress == _key(work):
            self.in_progress = None

    def space_ok(self) -> None:
        if self.in_progress is not None:
            _log.info("workspace_disk_space_recovered")
        self.in_progress = None

    async def low_space(self, seen_by: "WorkspaceMonitor", free: int) -> None:
        if self.in_progress is not None:
            return  # a stop is in progress: let its cleanup free the space first
        candidates = [m for m in self.monitors if m.breach is None and m.device == seen_by.device]
        grower = max(candidates, key=lambda m: m.growth, default=None)
        if grower is None or grower.growth <= 0:
            now = time.monotonic()
            if now - self._last_unattributed >= USAGE_LOG_SECONDS:
                self._last_unattributed = now
                _log.warning(
                    "workspace_disk_space_low_unattributed", free_bytes=free,
                    limit=seen_by.quota.min_free_bytes, workspaces=len(candidates),
                )  # fmt: skip
            return
        self.in_progress = _key(grower.work)
        await grower.report(
            LimitBreach(
                WorkspaceDiskSpaceLowError.code, "free_space", grower.quota.min_free_bytes, free,
                grower.last_bytes, None, free,
            )
        )  # fmt: skip


def _key(work: Path) -> str:
    return os.path.abspath(work)


ARBITER = _SpaceArbiter()


class WorkspaceMonitor:
    """Polls one workspace tree until stopped or breached. Use as `async with`."""

    def __init__(
        self,
        work: Path,
        quota: WorkspaceQuota,
        *,
        on_breach: Callable[[LimitBreach], Awaitable[None]],
        ids: dict[str, str] | None = None,
        measure_fn: Callable[[Path, WorkspaceQuota], tuple[LimitBreach | None, Any]] = measure,
        free_fn: Callable[[Path], int] = fs.free_bytes,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
        executor: Executor | None = None,
        arbiter: _SpaceArbiter | None = None,
    ) -> None:
        self._work = work
        self.work = work
        self.quota = quota
        self._tree_quota = replace(quota, min_free_bytes=0)  # free space: judged by the arbiter
        self._on_breach = on_breach
        self._ids = dict(ids or {})
        self._measure = measure_fn
        self._free = free_fn
        self._sleep = sleep
        self._clock = clock
        self._executor = executor
        self._arbiter = arbiter or ARBITER
        self._task: asyncio.Task[None] | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._last_log = -USAGE_LOG_SECONDS
        self.device: int | None = None
        self.first_bytes: int | None = None
        self.last_bytes: int | None = None
        self.breach: LimitBreach | None = None
        self.breached = asyncio.Event()

    @property
    def growth(self) -> int:
        if self.first_bytes is None or self.last_bytes is None:
            return 0
        return self.last_bytes - self.first_bytes

    async def __aenter__(self) -> "WorkspaceMonitor":
        self._loop = asyncio.get_running_loop()
        with contextlib.suppress(OSError):
            self.device = os.stat(self._work).st_dev
        self._arbiter.monitors.add(self)
        self._task = asyncio.create_task(self._run())
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.stop()

    async def stop(self) -> None:
        self._arbiter.monitors.discard(self)
        task, self._task = self._task, None
        if task is None:
            return
        if not task.done():
            task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task

    def _scan_blocking(self) -> tuple[LimitBreach | None, Any, int | None]:
        breach, usage = self._measure(self._work, self._tree_quota)
        try:
            free: int | None = self._free(self._work)
        except OSError:
            free = None
        return breach, usage, free

    async def _scan(self) -> None:
        """One measurement in the monitors' own pool, bounded by `stall_seconds`: a scan that
        does not complete in time is a breach (fail closed), never silence."""
        if self._executor is not None:
            loop = asyncio.get_running_loop()
            pending: Awaitable[Any] = loop.run_in_executor(self._executor, self._scan_blocking)
        else:
            pending = _in_monitor_thread(self._scan_blocking)
        try:
            breach, usage, free = await asyncio.wait_for(pending, self.quota.stall_seconds)
        except TimeoutError:
            _log.error("workspace_monitor_stalled", **self._ids,
                       stall_seconds=self.quota.stall_seconds)  # fmt: skip
            stalled = int(self.quota.stall_seconds)
            await self.report(LimitBreach(WorkspaceLimitError.code, "monitor_stalled", stalled, -1))
            return
        except Exception as exc:  # a bug must not leave the phase unmonitored: fail closed
            _log.error("workspace_monitor_failed", **self._ids, error=type(exc).__name__)
            limit = self.quota.max_bytes
            await self.report(
                LimitBreach(WorkspaceLimitError.code, "measurement_failed", limit, -1)
            )
            return
        if breach is not None:
            await self.report(breach)
            return
        if usage is not None:
            self.last_bytes = usage.bytes
            if self.first_bytes is None:
                self.first_bytes = usage.bytes
        if free is None:
            failed = LimitBreach(
                WorkspaceLimitError.code, "measurement_failed", self.quota.max_bytes, -1
            )
            await self.report(failed)
            return
        if free < self.quota.min_free_bytes:
            await self._arbiter.low_space(self, free)
            return
        self._arbiter.space_ok()
        now = self._clock()
        if usage is not None and now - self._last_log >= USAGE_LOG_SECONDS:
            self._last_log = now
            _log.debug(
                "workspace_usage", **self._ids, bytes=usage.bytes, entries=usage.entries,
                max_bytes=self.quota.max_bytes, max_entries=self.quota.max_entries,
            )  # fmt: skip

    async def _run(self) -> None:
        while self.breach is None:
            await self._scan()
            if self.breach is not None:
                return
            await self._sleep(self.quota.interval_seconds)

    async def check(self) -> LimitBreach | None:
        """Measure once now (the post-command check); a breach is reported like a polled one."""
        if self.breach is None:
            await self._scan()
        return self.breach

    async def report(self, breach: LimitBreach) -> None:
        """Record the first breach (sticky), log it, kill the workspace's containers, and wake
        whatever waits on `breached`. Later breaches are ignored."""
        if self.breach is not None:
            return
        self.breach = breach
        _log.warning("workspace_limit_exceeded", **self._ids, **breach.fields())
        try:
            await self._on_breach(breach)
        except Exception as exc:  # the flag below still stops the phase
            _log.error("workspace_limit_kill_failed", **self._ids, error=type(exc).__name__)
        finally:
            self.breached.set()

    def report_threadsafe(self, breach: LimitBreach) -> None:
        """`report` from a worker thread (the sandbox's post-command check)."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        with contextlib.suppress(RuntimeError):
            asyncio.run_coroutine_threadsafe(self.report(breach), loop)

    async def guard(self, work: Coroutine[Any, Any, T]) -> T:
        """Run `work` (an agent phase) until it finishes or the workspace breaches a limit. On a
        breach the phase is cancelled at once and the breach's error raised; a phase that
        finished after a breach is never returned as a success."""
        task: asyncio.Task[T] = asyncio.ensure_future(work)
        waiter = asyncio.ensure_future(self.breached.wait())
        try:
            await asyncio.wait({task, waiter}, return_when=asyncio.FIRST_COMPLETED)
        except BaseException:
            task.cancel()
            waiter.cancel()
            raise
        if self.breach is None:
            waiter.cancel()
            return task.result()
        waiter.cancel()
        if not task.done():
            task.cancel()
        with contextlib.suppress(BaseException):
            await task
        raise self.breach.error()


__all__ = [
    "LimitBreach",
    "WorkspaceMonitor",
    "WorkspaceQuota",
    "evaluate",
    "measure",
]
