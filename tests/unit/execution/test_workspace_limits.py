"""Layer-1 workspace limits: the shared tree measurement, the live monitor, the atomic meta.json
write and the verified, quarantining destroy (fake docker client; real files in tmp_path)."""

import asyncio
import json
import os
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.jobs.queue import JobClaim, claimed
from ai_code_change_agent.application.workspaces import errors as e
from ai_code_change_agent.application.workspaces.models import BaselineFile
from ai_code_change_agent.execution import fs
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.execution.docker.runtime import ContainerLimits
from ai_code_change_agent.execution.docker.sandbox import DockerSandbox, SandboxLimits
from ai_code_change_agent.execution.docker.workspace_monitor import (
    LimitBreach,
    WorkspaceMonitor,
    WorkspaceQuota,
    evaluate,
    measure,
)
from tests.unit.execution.fakes import FILES, ListBaseline, created, make_runtime, spec

BIG = 10**12
QUOTA = WorkspaceQuota(max_bytes=BIG, max_entries=10**6, min_free_bytes=0, interval_seconds=0.01)


# ---- measurement ---------------------------------------------------------------------------
def test_bytes_are_blocks_on_disk_and_below_at_above_the_limit(tmp_path: Path) -> None:
    (tmp_path / "a.bin").write_bytes(b"x" * 100_000)
    usage = fs.measure_tree(tmp_path)
    blocks = os.lstat(tmp_path / "a.bin").st_blocks * 512
    assert usage.entries == 1 and usage.bytes >= blocks >= 100_000
    at = WorkspaceQuota(usage.bytes, 10, 0)
    assert evaluate(at, usage, 1) is None  # exactly at the limit is allowed
    below = WorkspaceQuota(usage.bytes - 1, 10, 0)
    breach = evaluate(below, usage, 1)
    assert breach is not None and breach.code == "workspace_limit_exceeded"
    assert breach.reason == "bytes" and breach.measured == usage.bytes


def test_a_sparse_file_counts_what_it_allocates_not_its_apparent_size(tmp_path: Path) -> None:
    with (tmp_path / "sparse").open("wb") as handle:
        handle.truncate(1024**3)  # 1 GiB apparent, (almost) nothing allocated
    assert fs.measure_tree(tmp_path).bytes < 1024**3 // 2


def test_nested_growth_and_many_empty_files_are_counted(tmp_path: Path) -> None:
    deep = tmp_path / "a" / "b" / "c"
    deep.mkdir(parents=True)
    for i in range(300):
        (deep / f"f{i}").touch()
    usage = fs.measure_tree(tmp_path)
    assert usage.entries == 303  # 3 directories + 300 empty files
    breach = evaluate(WorkspaceQuota(BIG, 100, 0), usage, 1)
    assert breach is not None and breach.code == "workspace_file_count_exceeded"
    stopped = fs.measure_tree(tmp_path, stop_after_entries=50)
    assert not stopped.complete and stopped.entries == 51  # a huge tree is never scanned whole


def test_hard_links_count_once_and_symlinks_are_never_followed(tmp_path: Path) -> None:
    work, outside = tmp_path / "work", tmp_path / "outside"
    work.mkdir()
    outside.mkdir()
    (outside / "big.bin").write_bytes(b"y" * 500_000)
    (work / "a.bin").write_bytes(b"x" * 200_000)
    os.link(work / "a.bin", work / "b.bin")
    (work / "out").symlink_to(outside)  # a link out of the workspace
    (work / "big").symlink_to(outside / "big.bin")
    usage = fs.measure_tree(work)
    one = os.lstat(work / "a.bin").st_blocks * 512
    assert usage.entries == 4
    assert one <= usage.bytes < one + 200_000  # the linked inode once; nothing outside counted


def test_an_unmeasurable_tree_is_a_breach(tmp_path: Path) -> None:
    locked = tmp_path / "locked"
    locked.mkdir()
    (locked / "f").write_bytes(b"z")
    locked.chmod(0)
    try:
        breach, usage = measure(tmp_path, QUOTA)
    finally:
        locked.chmod(0o700)
    if os.geteuid() == 0:  # pragma: no cover - root reads anything
        pytest.skip("root ignores directory permissions")
    assert usage is None and breach is not None
    assert (breach.code, breach.reason) == ("workspace_limit_exceeded", "measurement_failed")
    gone, _ = measure(tmp_path / "missing", QUOTA)
    assert gone is not None and gone.reason == "measurement_failed"


def test_low_free_space_is_its_own_code() -> None:
    usage = fs.TreeUsage(10, 1)
    breach = evaluate(WorkspaceQuota(BIG, 10, 1000), usage, 999)
    assert breach is not None and breach.code == "workspace_disk_space_low"
    assert isinstance(breach.error(), e.WorkspaceDiskSpaceLowError)
    assert isinstance(breach.error(), e.WorkspaceLimitError)  # one family, one classification


# ---- monitor -------------------------------------------------------------------------------
async def test_rapid_growth_during_a_command_is_killed_within_about_one_interval(
    tmp_path: Path,
) -> None:
    killed: list[LimitBreach] = []
    quota = WorkspaceQuota(max_bytes=2_000_000, max_entries=10**6, min_free_bytes=0,
                           interval_seconds=0.05)  # fmt: skip

    async def kill(breach: LimitBreach) -> None:
        killed.append(breach)

    async def writer() -> None:  # a command writing fast, forever
        i = 0
        while True:
            (tmp_path / f"chunk{i}").write_bytes(b"x" * 200_000)
            i += 1
            await asyncio.sleep(0.005)

    loop = asyncio.get_running_loop()
    async with WorkspaceMonitor(tmp_path, quota, on_breach=kill, ids={"workspace_id": "w"}) as m:
        started = loop.time()
        with pytest.raises(e.WorkspaceLimitError):
            await m.guard(writer())
        elapsed = loop.time() - started
    assert killed and killed[0].code == "workspace_limit_exceeded" and m.breached.is_set()
    # 2 MB at ~40 MB/s is reached in ~0.05 s; detection within interval + scan + epsilon
    assert elapsed < 2.0
    assert fs.measure_tree(tmp_path).bytes < 2_000_000 + 40_000_000 * (0.05 + 1.0)


async def test_the_monitor_uses_an_injected_clock_and_measurement() -> None:
    sleeps: list[float] = []
    readings = iter([None, None, LimitBreach("workspace_file_count_exceeded", "entries", 5, 9)])

    def fake_measure(_work: Path, _quota: WorkspaceQuota) -> tuple[Any, Any]:
        return next(readings), fs.TreeUsage(1, 1)

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        await asyncio.sleep(0)

    kills: list[str] = []

    async def kill(b: LimitBreach) -> None:
        kills.append(b.code)

    m = WorkspaceMonitor(Path("/nonexistent"), QUOTA, on_breach=kill, measure_fn=fake_measure,
                         free_fn=lambda _p: 10**15, sleep=fake_sleep, clock=lambda: 0.0)  # fmt: skip
    async with m:
        await asyncio.wait_for(m.breached.wait(), 2)
    assert sleeps == [QUOTA.interval_seconds] * 2 and kills == ["workspace_file_count_exceeded"]
    with pytest.raises(e.WorkspaceFileCountError):
        await m.guard(asyncio.sleep(0))  # a finished phase after a breach is never a success


async def test_a_phase_that_finishes_cleanly_returns_its_result(tmp_path: Path) -> None:
    async def noop(_b: LimitBreach) -> None:
        return None

    async def phase() -> str:
        return "done"

    async with WorkspaceMonitor(tmp_path, QUOTA, on_breach=noop) as m:
        assert await m.guard(phase()) == "done"
    assert m.breach is None


async def test_a_failing_kill_still_stops_the_phase(tmp_path: Path) -> None:
    async def broken(_b: LimitBreach) -> None:
        raise RuntimeError("docker gone")

    m = WorkspaceMonitor(tmp_path, QUOTA, on_breach=broken)
    await m.report(LimitBreach("workspace_limit_exceeded", "bytes", 1, 2))
    assert m.breached.is_set() and m.breach is not None
    await m.report(LimitBreach("workspace_disk_space_low", "free_space", 1, 0))  # sticky
    assert m.breach.code == "workspace_limit_exceeded"


# ---- validation commands --------------------------------------------------------------------
async def test_a_validation_command_growing_past_the_limit_is_killed_by_name(
    tmp_path: Path,
) -> None:
    from tests.unit.execution.test_docker_runtime_unit import PYTEST

    limits = ContainerLimits(max_workspace_bytes=1_000_000, monitor_interval_seconds=0.02)
    runtime, fake, h = await created(tmp_path, limits=limits)
    work = runtime.tree_path(h)

    async def slow_fill(argv: list[str]) -> ProcessResult:
        for i in range(200):
            if any(c[1] == "rm" for c in fake.removals()):
                return ProcessResult(137, b"", b"", False, False)  # killed
            (work / f"f{i}").write_bytes(b"0" * 100_000)
            await asyncio.sleep(0.01)
        return ProcessResult(0, b"", b"", False, False)

    async def run(argv: Any, *, deadline: float, max_output: int, **kw: Any) -> ProcessResult:
        fake.calls.append(list(argv))
        if argv[1] == "run":
            return await slow_fill(list(argv))
        return ProcessResult(0, b"", b"", False, False)

    fake.run = run  # type: ignore[method-assign]
    result = await runtime.run_command(h, PYTEST)
    assert result.reason == "workspace_limit_exceeded"
    name = fake.runs()[0][fake.runs()[0].index("--name") + 1]
    assert ["docker", "rm", "-f", name] in fake.removals()
    assert len(list(work.glob("f*"))) < 60  # stopped long before the command's 200 writes


async def test_fsize_is_the_per_file_setting_not_the_total(tmp_path: Path) -> None:
    from tests.unit.execution.test_docker_runtime_unit import PYTEST

    limits = ContainerLimits(max_workspace_bytes=50 * 1024**2, file_size_bytes=8 * 1024**2)
    runtime, fake, h = await created(tmp_path, limits=limits)
    await runtime.run_command(h, PYTEST)
    argv = fake.runs()[0]
    assert f"fsize={8 * 1024**2}:{8 * 1024**2}" in argv
    assert any(a.startswith("aica.root=") for a in argv)


# ---- meta.json ------------------------------------------------------------------------------
async def test_meta_json_is_written_first_and_names_the_job_and_lease_owner(
    tmp_path: Path,
) -> None:
    runtime, _ = make_runtime(tmp_path)
    seen: list[dict[str, Any]] = []

    class Spy(ListBaseline):
        async def files(self) -> AsyncIterator[BaselineFile]:
            metas = list((tmp_path / "ws").glob("*/ws_*/meta.json"))
            seen.append(json.loads(metas[0].read_text()))  # already there before any file
            async for item in super().files():  # type: ignore[no-untyped-call]
                yield item

    job = uuid.uuid4()
    with claimed(JobClaim(job, "host-a:abc123")):
        handle = await runtime.create(spec(), Spy(FILES))
    assert seen[0]["status"] == "CREATING" and seen[0]["job_id"] == str(job)
    final = json.loads((runtime.tree_path(handle).parent / "meta.json").read_text())
    assert final["status"] == "ACTIVE" and final["lease_owner"] == "host-a:abc123"
    assert final["schema_version"] == 2 and final["baseline_tree_hash"]
    assert not list(runtime.tree_path(handle).parent.glob(".meta.json.tmp-*"))


def test_a_crash_mid_write_leaves_no_partial_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fs.write_atomic(tmp_path, "meta.json", b'{"v": 1}')

    def crash(*_a: object, **_k: object) -> None:
        raise OSError("power cut")

    monkeypatch.setattr(os, "replace", crash)
    with pytest.raises(OSError, match="power cut"):
        fs.write_atomic(tmp_path, "meta.json", b'{"v": 2, "partial')
    assert (tmp_path / "meta.json").read_bytes() == b'{"v": 1}'  # the old file, whole
    assert sorted(p.name for p in tmp_path.iterdir()) == ["meta.json"]  # no temp file left
    with pytest.raises(e.UnsafePathError):
        fs.write_atomic(tmp_path, "../x", b"")


async def test_create_refuses_when_the_disk_is_below_the_floor(tmp_path: Path) -> None:
    runtime, _ = make_runtime(tmp_path, limits=ContainerLimits(min_free_bytes=2**62))
    s = spec()
    with pytest.raises(e.WorkspaceDiskSpaceLowError):
        await runtime.create(s, ListBaseline(FILES))
    assert list((tmp_path / "ws" / str(s.attempt_id)).iterdir()) == []


# ---- destroy --------------------------------------------------------------------------------
async def test_destroy_removes_read_only_directories_and_is_idempotent(tmp_path: Path) -> None:
    runtime, _, h = await created(tmp_path)
    work = runtime.tree_path(h)
    (work / "ro" / "inner").mkdir(parents=True)
    (work / "ro" / "inner" / "f").write_text("x")
    (work / "ro" / "inner").chmod(0o500)
    (work / "ro").chmod(0)
    first = await runtime.destroy(h)
    assert first.directory_removed and first.clean and not first.quarantined
    second = await runtime.destroy(h)
    assert second.directory_removed and second.containers_removed == 0  # a clean no-op


async def test_a_failed_delete_is_quarantined_and_never_reported_clean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime, _, h = await created(tmp_path)
    base = runtime.tree_path(h).parent
    monkeypatch.setattr(fs, "remove_tree", lambda *_a, **_k: False)
    result = await runtime.destroy(h)
    assert not result.directory_removed and not result.clean and result.quarantined
    assert not base.exists()  # moved aside: the attempt is not blocked
    q = tmp_path / "ws" / ".quarantine"
    record = json.loads((q / f"{h.id}.json").read_text())
    assert record["reason"] == "delete_failed" and record["attempt_id"] == str(h.attempt_id)
    assert str(tmp_path) not in json.dumps(record)  # no host path in the reason file
    again = await runtime.destroy(h)
    assert not again.directory_removed and again.quarantined  # still honest on the second call
    await runtime.create(spec(h.attempt_id), ListBaseline(FILES))  # the attempt can go on


async def test_remove_tree_never_follows_a_symlink(tmp_path: Path) -> None:
    target = tmp_path / "keep"
    target.mkdir()
    (target / "f").write_text("x")
    link = tmp_path / "link"
    link.symlink_to(target)
    assert fs.remove_tree(link) and target.is_dir() and (target / "f").exists()
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / "out").symlink_to(target)
    assert fs.remove_tree(tree) and (target / "f").exists()
    assert fs.remove_tree(tmp_path / "absent")


# ---- the agent sandbox -----------------------------------------------------------------------
def _sandbox(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **limits: Any
) -> tuple[DockerSandbox, list[list[str]]]:
    calls: list[list[str]] = []
    sb = DockerSandbox(name="aica-sbx-00000000-000000000000", work=tmp_path, writable=True,
                       limits=SandboxLimits(**limits), uid=1, gid=1, keeper_pid=7)  # fmt: skip

    def fake(argv: list[str], timeout: float, cap: int) -> tuple[int | None, bytes, bool]:
        calls.append(argv)
        if "/bin/sh" in argv and "sh" in argv[-2:]:
            return 0, b"2\n", False  # the background reaper killed two processes
        return 0, b"ok", False

    import ai_code_change_agent.execution.docker.sandbox as module

    monkeypatch.setattr(module, "_run_capped", fake)
    return sb, calls


def test_background_processes_are_killed_after_each_command_sparing_init_and_keeper(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sb, calls = _sandbox(tmp_path, monkeypatch)
    assert sb.execute("nohup sh -c 'sleep 9; dd ...' &").exit_code == 0
    reap = calls[-1]
    assert reap[:4] == ["docker", "exec", "--user", "1:1"] and reap[-1] == "7"
    script = reap[reap.index("-c") + 1]
    assert 'case "$p" in 1|"$1"|"$$") continue' in script and "kill -KILL" in script


def test_a_post_command_breach_refuses_every_later_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sb, calls = _sandbox(tmp_path, monkeypatch, disk_bytes=1)
    (tmp_path / "f").write_bytes(b"x" * 10_000)
    first = sb.execute("true")
    assert first.exit_code == 1 and "workspace_limit_exceeded" in first.output
    assert sb.disk_limit_exceeded and sb.breach is not None
    assert ["docker", "rm", "-f", sb.id] in calls  # no monitor bound: it kills itself
    n = len(calls)
    assert sb.execute("echo again").exit_code == 1 and len(calls) == n  # nothing runs


# ---- monitor isolation, stall watchdog, free-space fairness (review H1, M1) ------------------
async def test_the_monitor_still_breaches_with_the_default_executor_saturated(
    tmp_path: Path,
) -> None:
    import threading
    from concurrent.futures import ThreadPoolExecutor

    loop = asyncio.get_running_loop()
    busy = ThreadPoolExecutor(1)
    loop.set_default_executor(busy)
    release = threading.Event()
    blockers = [loop.run_in_executor(None, release.wait) for _ in range(4)]  # 300 s commands
    try:
        (tmp_path / "big").write_bytes(b"x" * 300_000)

        async def noop(_b: LimitBreach) -> None:
            return None

        quota = WorkspaceQuota(100_000, 10**6, 0, interval_seconds=0.05)
        async with WorkspaceMonitor(tmp_path, quota, on_breach=noop) as m:
            await asyncio.wait_for(m.breached.wait(), 5)
        assert m.breach is not None and m.breach.reason == "bytes"
    finally:
        release.set()
        await asyncio.gather(*blockers)
        busy.shutdown()


async def test_a_stalled_scan_is_a_breach(tmp_path: Path) -> None:
    import threading

    hang = threading.Event()

    def stuck(_work: Path, _quota: WorkspaceQuota) -> tuple[Any, Any]:
        hang.wait(10)
        return None, None

    async def noop(_b: LimitBreach) -> None:
        return None

    quota = WorkspaceQuota(BIG, 10**6, 0, interval_seconds=0.05, stall_seconds=0.3)
    try:
        async with WorkspaceMonitor(tmp_path, quota, on_breach=noop, measure_fn=stuck) as m:
            await asyncio.wait_for(m.breached.wait(), 5)
        assert m.breach is not None and m.breach.reason == "monitor_stalled"
        assert isinstance(m.breach.error(), e.WorkspaceLimitError)
    finally:
        hang.set()


async def test_low_free_space_stops_only_the_growing_workspace(tmp_path: Path) -> None:
    from ai_code_change_agent.execution.docker.workspace_monitor import _SpaceArbiter

    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    (b / "steady").write_bytes(b"s" * 50_000)
    free = {"value": 10**12}
    killed: list[str] = []
    arbiter = _SpaceArbiter()
    quota = WorkspaceQuota(BIG, 10**6, min_free_bytes=10**9, interval_seconds=0.02)

    def monitor(path: Path, name: str) -> WorkspaceMonitor:
        async def kill(_b: LimitBreach) -> None:
            killed.append(name)

        return WorkspaceMonitor(path, quota, on_breach=kill, free_fn=lambda _p: free["value"],
                                arbiter=arbiter)  # fmt: skip

    async with monitor(a, "a") as ma, monitor(b, "b") as mb:
        await asyncio.sleep(0.1)  # both have a baseline
        (a / "grow").write_bytes(b"g" * 400_000)  # only A grows...
        await asyncio.sleep(0.1)
        free["value"] = 10**6  # ...and the disk runs low
        await asyncio.wait_for(ma.breached.wait(), 5)
        await asyncio.sleep(0.2)
        assert killed == ["a"] and mb.breach is None  # B keeps running
        assert ma.breach is not None and ma.breach.code == "workspace_disk_space_low"
    assert not arbiter.monitors


async def test_low_free_space_without_a_growing_workspace_stops_nobody(tmp_path: Path) -> None:
    from ai_code_change_agent.execution.docker.workspace_monitor import _SpaceArbiter

    arbiter = _SpaceArbiter()
    quota = WorkspaceQuota(BIG, 10**6, min_free_bytes=10**9, interval_seconds=0.02)

    async def kill(_b: LimitBreach) -> None:
        raise AssertionError("nobody grew: nobody is stopped")

    async with WorkspaceMonitor(tmp_path, quota, on_breach=kill, free_fn=lambda _p: 1,
                                arbiter=arbiter) as m:  # fmt: skip
        await asyncio.sleep(0.2)
    assert m.breach is None


# ---- symlink swaps (review M3) and churn (L7) ------------------------------------------------
def _swap_on_open(monkeypatch: pytest.MonkeyPatch, work: Path, outside: Path) -> None:
    real_open = os.open
    swapped = {"done": False}

    def racing_open(path: Any, flags: int, *args: Any, **kwargs: Any) -> int:
        if path == "d" and kwargs.get("dir_fd") is not None and not swapped["done"]:
            swapped["done"] = True  # the container swaps the directory for a symlink right now
            (work / "d").rename(work / "x")
            (work / "d").symlink_to(outside)
        return real_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", racing_open)


def test_a_directory_swapped_for_a_symlink_mid_scan_is_never_followed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work, outside = tmp_path / "work", tmp_path / "outside"
    (work / "d").mkdir(parents=True)
    outside.mkdir()
    for i in range(50):
        (outside / f"secret{i}").write_bytes(b"s" * 100_000)
    _swap_on_open(monkeypatch, work, outside)
    usage = fs.measure_tree(work)  # no error: a changed entry is skipped, not a failure
    assert usage.bytes < 1_000_000  # nothing of the 5 MB outside was counted


def test_a_directory_replaced_by_a_file_mid_scan_is_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "build").mkdir()
    real_open = os.open

    def churn(path: Any, flags: int, *args: Any, **kwargs: Any) -> int:
        if path == "build" and kwargs.get("dir_fd") is not None and (tmp_path / "build").is_dir():
            (tmp_path / "build").rmdir()
            (tmp_path / "build").write_text("now a file")
        return real_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", churn)
    breach, usage = measure(tmp_path, QUOTA)
    assert breach is None and usage is not None


def test_the_unlock_walk_never_chmods_through_a_swapped_symlink(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work, outside = tmp_path / "work", tmp_path / "outside"
    (work / "d").mkdir(parents=True)
    (work / "d").chmod(0o500)
    outside.mkdir()
    outside.chmod(0o500)
    real_chmod = os.chmod

    def racing_chmod(path: Any, mode: int, *args: Any, **kwargs: Any) -> None:
        if path == "d" and (work / "d").is_dir() and not (work / "d").is_symlink():
            (work / "d").chmod(0o700)
            (work / "d").rename(work / "x")
            (work / "d").symlink_to(outside)
        real_chmod(path, mode, *args, **kwargs)

    monkeypatch.setattr(os, "chmod", racing_chmod)
    try:
        fs._unlock_directories(os.fspath(work))
        assert os.lstat(outside).st_mode & 0o777 == 0o500  # never reached through the link
    finally:
        monkeypatch.undo()
        outside.chmod(0o700)


def test_an_upload_into_tmp_counts_as_in_flight(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import subprocess

    sb, _ = _sandbox(tmp_path, monkeypatch)
    seen: list[int] = []

    def fake_run(*_a: Any, **_k: Any) -> Any:
        seen.append(sb._in_flight)  # the background-process kill waits for this to reach 0
        return subprocess.CompletedProcess([], 0, b"", b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert sb._write_container_tmp("/tmp/stage.txt", b"data")  # noqa: S108
    assert seen == [1] and sb._in_flight == 0


# ---- re-review N1-N7 -----------------------------------------------------------------------------
def test_the_sandbox_post_command_check_leaves_free_space_to_the_arbiter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sb, _ = _sandbox(tmp_path, monkeypatch, min_free_bytes=10**18)  # the disk is "full"
    (tmp_path / "f").write_bytes(b"x")
    assert sb.execute("true").exit_code == 0 and sb.breach is None


async def test_one_floor_stop_at_a_time_until_its_workspace_is_destroyed(tmp_path: Path) -> None:
    from ai_code_change_agent.execution.docker.workspace_monitor import _SpaceArbiter

    arbiter = _SpaceArbiter()
    quota = WorkspaceQuota(BIG, 10**6, min_free_bytes=10**9, interval_seconds=0.02)
    free = {"value": 10**12}
    killed: list[str] = []
    monitors: dict[str, WorkspaceMonitor] = {}
    for name in ("a", "b", "c"):
        path = tmp_path / name
        path.mkdir()

        async def kill(_b: LimitBreach, name: str = name) -> None:
            killed.append(name)
            await monitors[name].stop()  # the phase ends at once, the workspace is not gone yet

        monitors[name] = WorkspaceMonitor(path, quota, on_breach=kill, arbiter=arbiter,
                                          free_fn=lambda _p: free["value"])  # fmt: skip
    for m in monitors.values():
        await m.__aenter__()
    try:
        await asyncio.sleep(0.1)
        for i, name in enumerate(("a", "b", "c")):
            (tmp_path / name / "grow").write_bytes(b"g" * (100_000 * (i + 1)))
        await asyncio.sleep(0.1)
        free["value"] = 1  # held low: deleting takes a while
        await asyncio.sleep(0.5)
        assert killed == ["c"]  # the biggest grower only, never all of them
        arbiter.release(tmp_path / "c")  # its workspace was destroyed
        await asyncio.sleep(0.3)
        assert killed == ["c", "b"]
        free["value"] = 10**12  # space recovered: the floor stop is over
        await asyncio.sleep(0.1)
        assert arbiter.in_progress is None
    finally:
        for m in monitors.values():
            await m.stop()


async def test_an_unexpected_error_in_a_scan_fails_closed(tmp_path: Path) -> None:
    def broken(_work: Path, _quota: WorkspaceQuota) -> tuple[Any, Any]:
        raise ValueError("bug")

    async def noop(_b: LimitBreach) -> None:
        return None

    async with WorkspaceMonitor(tmp_path, QUOTA, on_breach=noop, measure_fn=broken) as m:
        await asyncio.wait_for(m.breached.wait(), 5)
    assert m.breach is not None and m.breach.reason == "measurement_failed"


def _open_fds() -> int:
    for where in ("/dev/fd", "/proc/self/fd"):
        if os.path.isdir(where):
            return len(os.listdir(where))
    pytest.skip("no fd listing on this platform")


def test_a_scan_stopped_at_the_root_leaks_no_descriptor(tmp_path: Path) -> None:
    for i in range(5):
        (tmp_path / f"f{i}").touch()
    before = _open_fds()
    for _ in range(20):
        assert not fs.measure_tree(tmp_path, stop_after_entries=1).complete
    assert _open_fds() == before


def test_the_unlock_walk_keeps_few_descriptors_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for i in range(600):
        (tmp_path / f"d{i}" / "inner").mkdir(parents=True)
    (tmp_path / "d0").chmod(0o500)
    live, peak = {"n": 0}, {"n": 0}
    real_open, real_close = os.open, os.close

    def counting_open(*a: Any, **k: Any) -> int:
        fd = real_open(*a, **k)
        live["n"] += 1
        peak["n"] = max(peak["n"], live["n"])
        return fd

    def counting_close(fd: int) -> None:
        live["n"] -= 1
        real_close(fd)

    monkeypatch.setattr(os, "open", counting_open)
    monkeypatch.setattr(os, "close", counting_close)
    fs._unlock_directories(os.fspath(tmp_path))
    monkeypatch.undo()
    assert peak["n"] <= fs.MAX_SCAN_DEPTH + 2 and peak["n"] < 10  # depth-first, one per level
    assert os.lstat(tmp_path / "d0").st_mode & 0o700 == 0o700


async def test_scans_run_on_daemon_threads(tmp_path: Path) -> None:
    import threading

    seen: list[bool] = []

    def spy(work: Path, quota: WorkspaceQuota) -> tuple[Any, Any]:
        seen.append(threading.current_thread().daemon)  # a hung scan never blocks exit
        return measure(work, quota)

    async def noop(_b: LimitBreach) -> None:
        return None

    async with WorkspaceMonitor(tmp_path, QUOTA, on_breach=noop, measure_fn=spy):
        await asyncio.sleep(0.05)
    assert seen and all(seen)
