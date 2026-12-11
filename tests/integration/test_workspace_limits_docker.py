"""Real Docker: workspace limits while commands run, background processes, and the container
configuration on every execution path. Every container of these tests carries this test's own
`aica.root` label (a unique tmp root) and is removed by the test; nothing else is touched.

Run with: uv run pytest -m docker -rs. Missing Docker or image is a SKIP with a reason."""

import asyncio
import json
import os
import shutil
import subprocess
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.workspaces import errors as e
from ai_code_change_agent.application.workspaces.models import CommandStatus, WorkspaceHandle
from ai_code_change_agent.domain.repositories.command_policy import CommandPolicy
from ai_code_change_agent.execution.docker.process import SubprocessRunner
from ai_code_change_agent.execution.docker.runtime import (
    ContainerLimits,
    DockerWorkspaceRuntime,
    workspace_root_label,
)
from ai_code_change_agent.execution.docker.sandbox import (
    DockerSandbox,
    SandboxLimits,
    SandboxManager,
)
from tests.unit.execution.fakes import ListBaseline, spec

pytestmark = pytest.mark.docker
IMAGE = os.environ.get("WORKSPACE_IMAGE", "ai-code-change-agent/execution-python:0.3.0")
MB = 1024 * 1024


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed docker argv in a test helper
        ["docker", *args],  # noqa: S607
        capture_output=True, text=True, timeout=60, check=False,
    )  # fmt: skip


@pytest.fixture(scope="module", autouse=True)
def docker_ready() -> None:
    if shutil.which("docker") is None:
        pytest.skip("docker CLI not found")
    if _docker("version", "--format", "{{.Server.Version}}").returncode != 0:
        pytest.skip("docker daemon not reachable")
    if _docker("image", "inspect", IMAGE).returncode != 0:
        pytest.skip(f"execution image '{IMAGE}' is not built (see docs/GETTING-STARTED.md)")
    if os.getuid() == 0:
        pytest.skip("must not run as root")


class Box:
    def __init__(self, root: Path) -> None:
        self.label = workspace_root_label(root)
        self.runtime = DockerWorkspaceRuntime(
            root=root, images={"python": IMAGE}, policy=CommandPolicy(),
            limits=ContainerLimits(
                memory_mb=256, pids=64, max_workspace_bytes=20 * MB, file_size_bytes=8 * MB,
                max_entries=2000, min_free_bytes=1 * MB, monitor_interval_seconds=0.2,
            ),
        )  # fmt: skip
        self.manager = SandboxManager(
            image=IMAGE, runner=SubprocessRunner(), root_label=self.label,
            limits=SandboxLimits(
                memory_mb=256, pids=64, command_timeout_seconds=60, disk_bytes=20 * MB,
                file_size_bytes=8 * MB, max_entries=2000, min_free_bytes=1 * MB,
                lifetime_seconds=180,
            ),
        )  # fmt: skip

    def mine(self, *extra: str) -> list[str]:
        return _docker(
            "ps", "-aq", "--filter", f"label=aica.root={self.label}", *extra
        ).stdout.split()

    def remove_all(self) -> None:
        ids = self.mine()
        if ids:
            _docker("rm", "-f", *ids)


@pytest.fixture
async def box(tmp_path: Path) -> AsyncIterator[Box]:
    b = Box(tmp_path / "workspaces")
    try:
        yield b
    finally:
        left = b.mine()
        b.remove_all()  # never leave a container behind, even when the test failed
        assert left == [], "a test container was left behind"


async def make(b: Box) -> WorkspaceHandle:
    return await b.runtime.create(spec(), ListBaseline({"app/a.py": b"x = 1\n"}))


async def sandbox(b: Box, h: WorkspaceHandle) -> DockerSandbox:
    return await b.manager.start(h, b.runtime.tree_path(h), writable=True)


def inspect(cid: str) -> dict[str, Any]:
    data: list[dict[str, Any]] = json.loads(_docker("inspect", cid).stdout)
    return data[0]


def assert_hardened(info: dict[str, Any], work: Path, fsize: int) -> None:
    host = info["HostConfig"]
    assert host["Privileged"] is False and host["ReadonlyRootfs"] is True
    assert host["NetworkMode"] == "none" and host["CapDrop"] == ["ALL"]
    assert "no-new-privileges" in host["SecurityOpt"]
    assert host["PidsLimit"] == 64 and host["Memory"] == 256 * MB
    assert {"Name": "fsize", "Soft": fsize, "Hard": fsize} in host["Ulimits"]
    assert "/tmp" in host["Tmpfs"]  # noqa: S108
    mounts = info["Mounts"]
    assert [m["Destination"] for m in mounts] == ["/workspace"]  # nothing else mounted
    assert Path(mounts[0]["Source"]).resolve() == work.resolve()
    assert all("docker.sock" not in (m.get("Source") or "") for m in mounts)
    assert info["Config"]["Labels"]["aica.managed"] == "true"


async def test_a_fast_writer_is_killed_at_the_limit_and_the_phase_aborted(box: Box) -> None:
    h = await make(box)
    sb = await sandbox(box, h)
    work = box.runtime.tree_path(h)
    command = "i=0; while true; do i=$((i+1)); head -c 4000000 /dev/zero > /workspace/f$i; done"
    try:
        started = time.monotonic()
        async with box.runtime.watch(h, sb) as monitor:
            with pytest.raises(e.WorkspaceLimitError) as raised:
                await monitor.guard(asyncio.to_thread(sb.execute, command))
        elapsed = time.monotonic() - started
        assert raised.value.code == "workspace_limit_exceeded"
        assert monitor.breach is not None and monitor.breach.reason == "bytes"
        assert elapsed < 30
        assert box.mine("--filter", "status=running") == []  # killed by its label
        written = sum(p.stat().st_blocks * 512 for p in work.glob("f*"))
        # Overshoot = write rate x (interval + scan + kill). The rate is measured on this run
        # (a lower bound: elapsed includes start-up), and 2 s covers scan + docker ps/rm -f.
        rate = written / elapsed
        assert written <= 20 * MB + rate * (0.2 + 2.0) + 8 * MB, (written, rate, elapsed)
        assert monitor.breach.measured <= 20 * MB + rate * (0.2 + 1.0) + 8 * MB
        refused = sb.execute("echo again")
        assert refused.exit_code == 1 and "workspace_limit_exceeded" in refused.output
    finally:
        await box.manager.stop(sb)
        await box.runtime.destroy(h)


async def test_a_background_process_does_not_survive_its_command(box: Box) -> None:
    h = await make(box)
    sb = await sandbox(box, h)
    work = box.runtime.tree_path(h)
    try:
        bg = sb.execute("nohup sh -c 'sleep 3; echo late > /workspace/late.txt' >/dev/null 2>&1 &")
        assert bg.exit_code == 0
        control = work / "control.txt"  # same delay, started on the host: proves 3 s have passed
        await asyncio.sleep(3)
        control.write_text("x")
        await asyncio.sleep(3)  # generous margin after the background job's own deadline
        assert control.exists() and not (work / "late.txt").exists()
        assert sb.execute("echo alive").output.strip() == "alive"  # the container itself lives
        ps = sb.execute("ls /proc | grep -c '^[0-9]'").output.strip()
        # init, keeper, and this command's own timeout/sh/ls/grep: nothing left from before
        assert int(ps) <= 6
        assert_hardened(inspect(sb.id), work, 8 * MB)
    finally:
        await box.manager.stop(sb)
        await box.runtime.destroy(h)


async def test_validation_runs_are_bounded_and_hardened_on_every_run(box: Box) -> None:
    h = await make(box)
    work = box.runtime.tree_path(h)
    try:
        for _ in range(2):  # a retry gets the same flags
            task = asyncio.create_task(
                box.runtime._execute(
                    h, command_id="probe", image=IMAGE, argv=["sleep", "8"], cwd=".",
                    deadline_seconds=30, env={},
                )
            )  # fmt: skip
            ids: list[str] = []
            deadline = time.monotonic() + 30  # a cold Docker Desktop can take seconds to start
            while not ids and not task.done() and time.monotonic() < deadline:
                ids = box.mine("--filter", "status=running")
                await asyncio.sleep(0.1)
            assert ids, "the validation container never ran"
            assert_hardened(inspect(ids[0]), work, 8 * MB)
            assert (await task).status is CommandStatus.PASSED
        flood = await box.runtime._execute(
            h, command_id="probe", image=IMAGE, cwd=".", deadline_seconds=60, env={},
            argv=["python", "-c", "\n".join([
                "import itertools",
                "for i in itertools.count():",
                "    open(f'/workspace/g{i}', 'wb').write(b'0' * 4_000_000)",
            ])],
        )  # fmt: skip
        assert (flood.status, flood.reason) == (CommandStatus.ERROR, "workspace_limit_exceeded")
        slow = await box.runtime._execute(
            h, command_id="probe", image=IMAGE, argv=["sleep", "30"], cwd=".",
            deadline_seconds=2, env={},
        )  # fmt: skip
        assert slow.status in {CommandStatus.TIMED_OUT, CommandStatus.ERROR}
        assert box.mine() == []  # removed after the breach and after the timeout
    finally:
        await box.runtime.destroy(h)


async def test_a_cancelled_validation_run_leaves_no_container(box: Box) -> None:
    h = await make(box)
    try:
        task = asyncio.create_task(
            box.runtime._execute(
                h, command_id="probe", image=IMAGE, argv=["sleep", "30"], cwd=".",
                deadline_seconds=60, env={},
            )
        )  # fmt: skip
        await asyncio.sleep(2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert box.mine() == []
    finally:
        await box.runtime.destroy(h)


async def test_a_breach_in_one_workspace_leaves_another_running(box: Box) -> None:
    a, b = await make(box), await make(box)
    sa, sb_ = await sandbox(box, a), await sandbox(box, b)
    try:
        async with box.runtime.watch(a, sa) as monitor:
            with pytest.raises(e.WorkspaceLimitError):
                await monitor.guard(
                    asyncio.to_thread(
                        sa.execute,
                        "i=0; while true; do i=$((i+1)); head -c 4000000 /dev/zero > /workspace/f$i; done",
                    )
                )
        assert len(box.mine("--filter", "status=running")) == 1  # A's sandbox is gone
        assert inspect(sb_.id)["State"]["Running"] is True  # only A's containers were killed
        assert sb_.execute("echo alive").output.strip() == "alive"
    finally:
        await box.manager.stop(sa)
        await box.manager.stop(sb_)
        await box.runtime.destroy(a)
        await box.runtime.destroy(b)
