"""Linux sandbox acceptance: what the kernel actually enforces on the platform's own containers.

Runs real containers started by the production code paths (SandboxManager, the validation runner and
the dependency containers' argv). Nothing here proves a Linux host by itself: scripts/
linux_sandbox_acceptance.py records the Docker engine, kernel and security modules it ran on, and
only a run on a genuine Linux Docker Engine counts as Linux acceptance (docs/architecture/LLD.md
7.8.1). On macOS Docker Desktop these tests run in its Linux VM and prove less.

Every container is removed by its test and carries this test's own aica.root label.
Run with: uv run pytest -m docker tests/integration/test_linux_sandbox_acceptance.py -rs"""

import asyncio
import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.workspaces.models import CommandStatus, WorkspaceHandle
from ai_code_change_agent.domain.repositories.command_policy import CommandPolicy
from ai_code_change_agent.execution.docker.dependencies import DockerDependencyPreparer
from ai_code_change_agent.execution.docker.image_identity import image_identity_state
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
FSIZE = 8 * MB
TMPFS_MB = 16
EVIDENCE = os.environ.get("ACCEPTANCE_EVIDENCE")  # a json file the harness script reads


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed docker argv in a test helper
        ["docker", *args],  # noqa: S607
        capture_output=True, text=True, timeout=120, check=False,
    )  # fmt: skip


@pytest.fixture(scope="module", autouse=True)
def docker_ready() -> None:
    if shutil.which("docker") is None:
        pytest.skip("docker CLI not found")
    if _docker("version", "--format", "{{.Server.Version}}").returncode != 0:
        pytest.skip("docker daemon not reachable")
    if _docker("image", "inspect", IMAGE).returncode != 0:
        pytest.skip(f"execution image '{IMAGE}' is not built (make image-build)")
    if os.getuid() == 0:
        pytest.skip("must not run as root")


class Box:
    def __init__(self, root: Path, image: str = IMAGE, command_timeout: int = 60) -> None:
        self.label = workspace_root_label(root)
        self.runtime = DockerWorkspaceRuntime(
            root=root, images={"python": image}, policy=CommandPolicy(),
            limits=ContainerLimits(
                memory_mb=256, pids=64, max_workspace_bytes=64 * MB, file_size_bytes=FSIZE,
                max_entries=2000, min_free_bytes=1 * MB, monitor_interval_seconds=0.2,
            ),
        )  # fmt: skip
        self.manager = SandboxManager(
            image=image, runner=SubprocessRunner(), root_label=self.label,
            limits=SandboxLimits(
                memory_mb=256, pids=64, tmpfs_mb=TMPFS_MB, command_timeout_seconds=command_timeout,
                disk_bytes=64 * MB, file_size_bytes=FSIZE, max_entries=2000,
                min_free_bytes=1 * MB, lifetime_seconds=180,
            ),
        )  # fmt: skip
        self.image = image

    def mine(self) -> list[str]:
        return _docker("ps", "-aq", "--filter", f"label=aica.root={self.label}").stdout.split()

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
        b.remove_all()
        assert left == [], "a test container was left behind"


async def started(b: Box) -> tuple[WorkspaceHandle, DockerSandbox]:
    h = await b.runtime.create(spec(), ListBaseline({"app/a.py": b"x = 1\n"}))
    return h, await b.manager.start(h, b.runtime.tree_path(h), writable=True)


async def finish(b: Box, h: WorkspaceHandle, sb: DockerSandbox) -> None:
    await b.manager.stop(sb)
    await b.runtime.destroy(h)


def status_field(sb: DockerSandbox, name: str) -> str:
    out = sb.execute(f"grep '^{name}:' /proc/self/status").output
    return out.split(":", 1)[1].strip()


# ---- identity and privileges -----------------------------------------------------------------


async def test_the_container_is_unprivileged_with_no_capabilities_and_no_extra_groups(
    box: Box,
) -> None:
    h, sb = await started(box)
    try:
        assert sb.execute("id -u").output.strip() != "0"
        assert status_field(sb, "CapEff") == "0000000000000000"  # no effective capability
        assert status_field(sb, "CapBnd") == "0000000000000000"  # none can ever be regained
        assert status_field(sb, "NoNewPrivs") == "1"
        assert status_field(sb, "Seccomp") == "2"  # a seccomp filter is active, not just allowed
        groups = status_field(sb, "Groups")
        assert len(groups.split()) <= 1, f"unexpected supplementary groups: {groups!r}"
        host = json.loads(_docker("inspect", sb.id).stdout)[0]["HostConfig"]
        assert host["Privileged"] is False and host["PidMode"] == ""
        assert host["IpcMode"] in {"private", ""} and host["UsernsMode"] == ""
        assert not host.get("Devices") and not host.get("Binds")
        if EVIDENCE:
            _record("sandbox", {
                "uid": sb.execute("id -u").output.strip(),
                "CapEff": status_field(sb, "CapEff"), "CapBnd": status_field(sb, "CapBnd"),
                "NoNewPrivs": status_field(sb, "NoNewPrivs"), "Seccomp": status_field(sb, "Seccomp"),
                "Groups": groups,
                "lsm_profile": sb.execute("cat /proc/self/attr/current 2>&1").output.strip(),
                "cgroup_memory_max": sb.execute("cat /sys/fs/cgroup/memory.max 2>&1").output.strip(),
                "cgroup_pids_max": sb.execute("cat /sys/fs/cgroup/pids.max 2>&1").output.strip(),
                "cgroup_cpu_max": sb.execute("cat /sys/fs/cgroup/cpu.max 2>&1").output.strip(),
                "security_opt": host["SecurityOpt"],
            })  # fmt: skip
    finally:
        await finish(box, h, sb)


def same_path(a: str | Path, b: str | Path) -> bool:
    return os.path.realpath(a) == os.path.realpath(b)


def _record(key: str, value: dict[str, Any]) -> None:
    assert EVIDENCE
    path = Path(EVIDENCE)
    data = json.loads(path.read_text()) if path.exists() else {}
    data[key] = value
    path.write_text(json.dumps(data, indent=2, sort_keys=True))


# ---- filesystem ------------------------------------------------------------------------------


async def test_no_docker_socket_and_no_host_path_is_reachable(box: Box, tmp_path: Path) -> None:
    h, sb = await started(box)
    work = box.runtime.tree_path(h)
    sentinel = tmp_path / "host-secret.txt"  # outside the job workspace, on the host
    sentinel.write_text("TOP-SECRET-HOST-DATA")
    (work / "escape").symlink_to(sentinel)  # a repository-planted link to a host file
    try:
        probe = (
            "for p in /var/run/docker.sock /run/docker.sock /docker.sock /host /Users /home/host; do "
            "test -e $p && echo FOUND:$p; done; echo done"
        )
        assert sb.execute(probe).output.strip() == "done"
        assert sb.execute(f"cat {sentinel}").exit_code != 0
        linked = sb.execute("cat /workspace/escape")
        assert linked.exit_code != 0 and "TOP-SECRET" not in linked.output
        assert sb.execute(f"ls {tmp_path}").exit_code != 0
        # the repository's own parent directories are not mounted: only the one job workspace is
        mounts = json.loads(_docker("inspect", sb.id).stdout)[0]["Mounts"]
        assert [m["Destination"] for m in mounts] == ["/workspace"]
        assert same_path(mounts[0]["Source"], work)
        # traversal from the workspace stays inside the container's own, empty-of-host filesystem
        assert "TOP-SECRET" not in sb.execute("cat /workspace/../../../" + str(sentinel)).output
        assert "workspaces" not in sb.execute("ls /workspace/..").output
    finally:
        await finish(box, h, sb)


async def test_only_the_workspace_and_tmpfs_are_writable_and_tmpfs_is_bounded(box: Box) -> None:
    h, sb = await started(box)
    try:
        for target in ("/usr/x", "/etc/x", "/opt/x", "/proc/x", "/sys/x", "/home/x", "/var/x"):
            assert sb.execute(f"touch {target}").exit_code != 0, target
        info = json.loads(_docker("inspect", sb.id).stdout)[0]
        assert info["HostConfig"]["ReadonlyRootfs"] is True  # not merely unwritable by this uid
        assert re.search(r" / \S+ ro[, ]", sb.execute("grep ' / ' /proc/mounts").output)
        assert sb.execute("touch /workspace/ok && test -f /workspace/ok").exit_code == 0
        assert sb.execute("touch /tmp/ok").exit_code == 0
        # tmpfs capacity: 3 files of 7 MB (each under fsize) cannot fit in 16 MB
        fill = "; ".join(f"head -c 7000000 /dev/zero > /tmp/f{i}" for i in range(3))
        sb.execute(fill)
        used = sb.execute("du -sk /tmp | cut -f1").output.strip()
        assert int(used) <= TMPFS_MB * 1024, used
        opts = sb.execute("grep ' /tmp ' /proc/mounts").output
        assert "nosuid" in opts and "size=16384k" in opts
    finally:
        await finish(box, h, sb)


# ---- network ---------------------------------------------------------------------------------


async def test_a_repository_command_has_no_network_at_all(box: Box) -> None:
    h, sb = await started(box)
    try:
        # /proc/net is the container's own network namespace (sysfs can show another one). The
        # kernel's unconfigured tunnel stubs (tunl0, gre0, ...) may exist; a route cannot.
        routes = sb.execute("tail -n +2 /proc/net/route").output.strip()
        assert routes == "", f"the container has an IPv4 route: {routes!r}"
        assert sb.execute(
            "cat /proc/net/ipv6_route | grep -v ' lo$' | grep -c ."
        ).output.strip() in {"0", ""}
        probe = (
            "import socket, sys\n"
            "for host, port in (('1.1.1.1', 53), ('169.254.169.254', 80), ('93.184.216.34', 443)):\n"
            "    s = socket.socket(); s.settimeout(2)\n"
            "    try:\n        s.connect((host, port)); print('CONNECTED', host)\n"
            "    except OSError as err:\n        print('blocked', host, err.errno)\n"
            "try:\n    socket.getaddrinfo('example.com', 443); print('DNS-RESOLVED')\n"
            "except OSError:\n    print('dns-blocked')\n"
        )
        out = sb.execute(f'python -c "{probe}"').output
        assert "CONNECTED" not in out and "DNS-RESOLVED" not in out, out
        assert out.count("blocked") >= 3 and "dns-blocked" in out
    finally:
        await finish(box, h, sb)


# ---- resource limits -------------------------------------------------------------------------


async def test_the_kernel_stops_a_file_larger_than_the_limit(box: Box) -> None:
    h, sb = await started(box)
    work = box.runtime.tree_path(h)
    try:
        sb.execute("head -c 20000000 /dev/zero > /workspace/big")  # twice the limit
        assert (work / "big").stat().st_size <= FSIZE
        limit = sb.execute(
            "python -c 'import resource;print(resource.getrlimit(resource.RLIMIT_FSIZE))'"
        )
        assert str(FSIZE) in limit.output
    finally:
        await finish(box, h, sb)


async def test_the_open_file_limit_is_applied_to_the_sandbox(box: Box) -> None:
    h, sb = await started(box)
    try:
        limit = sb.execute(
            "python -c 'import resource;print(resource.getrlimit(resource.RLIMIT_NOFILE))'"
        )
        assert "(1024, 1024)" in limit.output  # --ulimit nofile=1024:1024, soft and hard
    finally:
        await finish(box, h, sb)


async def test_a_process_flood_is_bounded_by_the_pids_limit(box: Box) -> None:
    h, sb = await started(box)
    try:
        flood = (
            "import subprocess, sys\n"
            "kids = []\n"
            "for _ in range(300):\n"
            "    try: kids.append(subprocess.Popen(['sleep', '4']))\n"
            "    except OSError: break\n"
            "print('SPAWNED', len(kids))\n"
            "[k.kill() for k in kids]\n"
        )
        out = sb.execute(f'python -c "{flood}"').output
        spawned = int(re.search(r"SPAWNED (\d+)", out).group(1))  # type: ignore[union-attr]
        assert 0 < spawned < 64, f"a pids limit of 64 let {spawned} processes start"
        assert sb.execute("echo alive").output.strip() == "alive"  # the container survived
    finally:
        await finish(box, h, sb)


async def test_exceeding_the_memory_limit_kills_the_command_not_the_host(box: Box) -> None:
    h = await box.runtime.create(spec(), ListBaseline({"a.py": b"x = 1\n"}))
    try:
        record = await box.runtime._execute(
            h, command_id="oom", image=IMAGE, cwd=".", deadline_seconds=60, env={},
            argv=["python", "-c", "x = bytearray(1024 * 1024 * 1024); print('allocated')"],
        )  # fmt: skip
        assert record.status is not CommandStatus.PASSED
        assert record.exit_code == 137, record  # SIGKILL from the cgroup OOM killer, not a bug
        assert box.mine() == []  # a --rm container, gone
    finally:
        await box.runtime.destroy(h)


async def test_cpu_use_is_capped_at_the_configured_quota(box: Box) -> None:
    h, sb = await started(box)
    try:
        if "No such file" in sb.execute("cat /sys/fs/cgroup/cpu.stat 2>&1").output:
            pytest.skip("cgroup v2 cpu.stat unavailable: cpu quota not measurable here")
        burn = (
            "import subprocess, sys, time\n"
            "def used():\n"
            "    for line in open('/sys/fs/cgroup/cpu.stat'):\n"
            "        if line.startswith('usage_usec'): return int(line.split()[1]) / 1e6\n"
            "t0, c0 = time.time(), used()\n"
            "ps = [subprocess.Popen([sys.executable, '-c', 'import time\\nt=time.time()\\n"
            "while time.time()-t<4: pass']) for _ in range(3)]\n"
            "[p.wait() for p in ps]\n"
            "print('RATIO', (used() - c0) / (time.time() - t0))\n"
        )
        out = sb.execute(f'python -c "{burn}"', timeout=60).output
        ratio = float(re.search(r"RATIO ([0-9.]+)", out).group(1))  # type: ignore[union-attr]
        assert ratio <= 1.35, f"3 busy processes used {ratio:.2f} CPUs against a quota of 1.0"
    finally:
        await finish(box, h, sb)


async def test_a_command_beyond_the_timeout_is_killed_and_leaves_nothing(tmp_path: Path) -> None:
    b = Box(tmp_path / "workspaces", command_timeout=3)
    h, sb = await started(b)
    work = b.runtime.tree_path(h)
    try:
        t0 = time.monotonic()
        # a foreground sleep beyond the timeout, and a background job that would write at 8 s
        sb.execute("sh -c 'sleep 8; echo late > /workspace/late' & sleep 30")
        assert time.monotonic() - t0 < 20
        await asyncio.sleep(10)  # past the background job's own deadline
        assert sb.execute("echo alive").output.strip() == "alive"
        assert not (work / "late").exists(), "a background process survived the timeout"
    finally:
        await finish(b, h, sb)
        b.remove_all()


async def test_no_worker_secret_reaches_the_sandbox_or_a_dependency_container(
    box: Box, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secrets = {
        "APP_GITHUB_TOKEN": "ghp-secret-0001", "JIRA_API_TOKEN": "jira-secret-0002",
        "AWS_SECRET_ACCESS_KEY": "aws-secret-0003", "ANTHROPIC_API_KEY": "key-secret-0004",
    }  # fmt: skip
    for key, value in secrets.items():
        monkeypatch.setenv(key, value)
    h, sb = await started(box)
    try:
        env_out = sb.execute("env").output
        assert "PATH=" in env_out, env_out  # the command ran and printed its environment
        assert not any(v in env_out for v in secrets.values())
        assert not any(k in env_out for k in secrets)
    finally:
        await finish(box, h, sb)
    name = f"aica-resolver-env{os.getpid()}"
    done = await asyncio.to_thread(
        subprocess.run,
        _dependency_argv(tmp_path, name, ["env"]),
        capture_output=True, text=True, timeout=120, check=False,
    )  # fmt: skip
    assert done.returncode == 0 and "HOME=/tmp" in done.stdout
    assert not any(v in done.stdout for v in secrets.values())
    _docker("rm", "-f", name)


# ---- dependency containers: the same kernel-level limits ---------------------------------------


def _dependency_argv(
    tmp_path: Path, name: str, argv: list[str], fsize: int | None = None
) -> list[str]:
    prep = DockerDependencyPreparer(
        root=tmp_path / "deps", image=IMAGE, index_url="https://pypi.org/simple",
        runner=SubprocessRunner(), egress=None,  # type: ignore[arg-type]
        verifier=None,  # type: ignore[arg-type]
        max_bytes=4 * MB, cpus=0.5,
    )  # fmt: skip
    return prep._container(name, network="none", mounts=[], argv=argv, fsize=fsize)


def test_the_resolver_and_installer_containers_enforce_cpu_nofile_and_fsize(tmp_path: Path) -> None:
    probe = (
        "import resource\n"
        "print('FSIZE', resource.getrlimit(resource.RLIMIT_FSIZE))\n"
        "print('NOFILE', resource.getrlimit(resource.RLIMIT_NOFILE))\n"
        "try:\n    open('/tmp/big', 'wb').write(b'0' * (8 * 1024 * 1024)); print('WROTE-8MB')\n"
        "except OSError as err:\n    print('EFBIG', err.errno)\n"
    )
    for role, factor in (("resolver", 1), ("installer", 4)):  # the installed tree may be 4x
        name = f"aica-{role}-accept{os.getpid()}"
        argv = _dependency_argv(
            tmp_path, name, ["python", "-I", "-c", probe], fsize=factor * 4 * MB
        )
        done = subprocess.run(  # noqa: S603 - argv built by the production code, run for real
            argv, capture_output=True, text=True, timeout=120, check=False
        )
        assert done.returncode == 0, done.stderr
        assert f"FSIZE ({factor * 4 * MB}, {factor * 4 * MB})" in done.stdout, done.stdout
        assert "NOFILE (1024, 1024)" in done.stdout
        wrote = "WROTE-8MB" in done.stdout  # 8 MB fits only under the installer's 16 MB cap
        assert wrote == (factor == 4) and ("EFBIG" in done.stdout) == (factor == 1), done.stdout
        _docker("rm", "-f", name)


def test_the_dependency_container_cpu_quota_is_applied_by_the_engine(tmp_path: Path) -> None:
    name = f"aica-resolver-cpu{os.getpid()}"
    argv = _dependency_argv(tmp_path, name, ["sleep", "20"])
    argv.insert(argv.index("run") + 1, "--detach")
    argv.remove("--rm")
    created = subprocess.run(argv, capture_output=True, text=True, timeout=120, check=False)  # noqa: S603
    try:
        assert created.returncode == 0, created.stderr
        host = json.loads(_docker("inspect", name).stdout)[0]["HostConfig"]
        assert host["NanoCpus"] == 500_000_000
        assert host["PidsLimit"] == 256 and host["Memory"] == host["MemorySwap"] == 1024 * MB
        assert host["NetworkMode"] == "none" and host["ReadonlyRootfs"] is True
        assert host["CapDrop"] == ["ALL"] and "no-new-privileges" in host["SecurityOpt"]
    finally:
        _docker("rm", "-f", name)


# ---- image identity ----------------------------------------------------------------------------


async def test_a_pinned_image_id_is_verified_and_the_container_runs_by_that_id(
    tmp_path: Path,
) -> None:
    image_id = _docker("image", "inspect", "--format", "{{.Id}}", IMAGE).stdout.strip()
    assert image_identity_state(IMAGE, image_id) == "verified"
    assert image_identity_state(IMAGE, "sha256:" + "0" * 64) == "missing"  # nothing is pulled
    # a mutable tag alone is unpinned; a name@sha256:<digest> reference is itself a pin
    assert image_identity_state(IMAGE, None) == ("verified" if "@sha256:" in IMAGE else "unpinned")
    b = Box(tmp_path / "workspaces", image=image_id)
    h, sb = await started(b)
    try:
        info = json.loads(_docker("inspect", sb.id).stdout)[0]
        assert info["Image"] == image_id  # the running container is exactly the pinned image
        assert sb.execute("echo pinned").output.strip() == "pinned"
    finally:
        await finish(b, h, sb)
        b.remove_all()
