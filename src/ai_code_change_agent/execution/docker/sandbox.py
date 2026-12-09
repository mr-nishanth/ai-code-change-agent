"""The Deep Agent's execution sandbox: one hardened, long-lived container per phase.

The Deep Agents SDK requires a `SandboxBackendProtocol` for its `execute` tool; `BaseSandbox`
implements every file tool on top of `execute`, `upload_files` and `download_files`. This
adapter provides them over `docker exec` into a container the application started and owns:

- no network (`--network none`), non-root user, read-only root filesystem, all capabilities
  dropped, `no-new-privileges`, Docker's default seccomp profile (never `unconfined`), CPU,
  memory, PID, open-file and output limits, a size-limited `/tmp` tmpfs;
- the only writable path is the attempt's workspace copy, bind-mounted at `/workspace`
  (mounted read-only for the planning phase);
- no Docker socket, no host paths, no environment from the application (credentials never
  enter the container), no image pulls;
- every command runs under `timeout -s KILL` inside the container, so a killed client never
  leaves a process running; what a command leaves in the background is killed after it returns;
- one file is bounded by `--ulimit fsize`; the workspace's total size and entry count are monitored
  by the host for the sandbox's whole life (`workspace_monitor.py`) and checked once more after
  every command; a breach kills the container and every later command is refused.

Filesystem permissions are not the security boundary: the container is.
"""

import contextlib
import os
import re
import subprocess
import threading
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from deepagents.backends.protocol import (
    ExecuteResponse,
    FileDownloadResponse,
    FileUploadResponse,
)
from deepagents.backends.sandbox import BaseSandbox

from ai_code_change_agent.application.workspaces import errors as e
from ai_code_change_agent.application.workspaces.models import WorkspaceHandle
from ai_code_change_agent.application.workspaces.paths import validate_relative_path
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.execution import fs
from ai_code_change_agent.execution.docker.dependency_mount import dependency_args
from ai_code_change_agent.execution.docker.process import ENV_PASSTHROUGH, ProcessRunner
from ai_code_change_agent.execution.docker.python_toolchain import PYTHON_CONTAINER
from ai_code_change_agent.execution.docker.toolchain import ContainerToolchain
from ai_code_change_agent.execution.docker.workspace_monitor import (
    LimitBreach,
    WorkspaceQuota,
    measure,
)

_log = get_logger("sandbox")

MOUNT_POINT = "/workspace"
# Flat file names inside the container's own /tmp tmpfs (never a host path).
_TMP = re.compile(r"/tmp/[A-Za-z0-9._-]{1,128}")  # noqa: S108
_NAME = re.compile(r"aica-sbx-[0-9a-f]{8}-[0-9a-f]{12}")
_IMAGE = re.compile(r"[a-z0-9][a-z0-9._/-]{0,200}(:[A-Za-z0-9._-]{1,128})?(@sha256:[0-9a-f]{64})?")


@dataclass(frozen=True)
class SandboxLimits:
    cpus: float = 1.0
    memory_mb: int = 2048
    pids: int = 256
    nofile: int = 1024
    tmpfs_mb: int = 256
    disk_bytes: int = 1024 * 1024 * 1024  # total bytes on disk of /workspace (monitored)
    command_timeout_seconds: int = 300
    lifetime_seconds: int = 7200
    max_output_bytes: int = 100_000
    max_file_bytes: int = 5 * 1024 * 1024  # one host-side upload
    max_entries: int = 100_000  # files + directories in /workspace (monitored)
    min_free_bytes: int = 64 * 1024 * 1024  # free space floor of the workspace filesystem
    file_size_bytes: int | None = None  # --ulimit fsize (one file, kernel-enforced); None: disk

    @property
    def fsize(self) -> int:
        return self.file_size_bytes or self.disk_bytes

    @property
    def quota(self) -> WorkspaceQuota:
        return WorkspaceQuota(self.disk_bytes, self.max_entries, self.min_free_bytes)


# Finds the sandbox's keeper process (`sleep <lifetime>`, the only child of the init process right
# after start; `docker exec` processes have no parent inside the container).
_KEEPER_SCRIPT = (
    'for d in /proc/[0-9]*; do p="${d#/proc/}"; [ "$p" = 1 ] && continue; '
    's=$(cat "$d/stat" 2>/dev/null) || continue; s="${s##*) }"; set -- $s; '
    '[ "$2" = 1 ] && echo "$p"; done; exit 0'
)
# Kills every process of the sandbox except init (1), the keeper ($1) and itself: what a command
# left running in the background (D2). Three passes catch children forked during a pass.
_REAP_SCRIPT = (
    'n=0; for _ in 1 2 3; do for d in /proc/[0-9]*; do p="${d#/proc/}"; '
    'case "$p" in 1|"$1"|"$$") continue;; esac; kill -KILL "$p" 2>/dev/null && n=$((n+1)); '
    'done; done; echo "$n"'
)


def sandbox_run_argv(
    *,
    docker: str,
    name: str,
    image: str,
    work: Path,
    handle: WorkspaceHandle,
    writable: bool,
    limits: SandboxLimits,
    uid: int,
    gid: int,
    root_label: str | None = None,
    toolchain: ContainerToolchain = PYTHON_CONTAINER,
) -> list[str]:
    """The only way a sandbox container is started. Fixed hardening; nothing comes from a
    repository, a Story or a model. The toolchain supplies only the environment."""
    if not _NAME.fullmatch(name) or not _IMAGE.fullmatch(image):
        raise e.WorkspaceRuntimeError("sandbox_identity_invalid")
    if uid == 0:
        raise e.WorkspaceRuntimeError("refusing_to_run_as_root")
    mount = f"type=bind,src={work},dst={MOUNT_POINT}" + ("" if writable else ",readonly")
    argv = [
        docker,
        "run",
        "--detach",
        "--pull",
        "never",
        "--name",
        name,
        "--label",
        "aica.managed=true",
        "--label",
        f"aica.attempt={handle.attempt_id}",
        "--label",
        f"aica.workspace={handle.id}",
        "--label",
        "aica.role=agent-sandbox",
        *(["--label", f"aica.root={root_label}"] if root_label else []),
        "--network",
        "none",
        "--read-only",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--pids-limit",
        str(limits.pids),
        "--memory",
        f"{limits.memory_mb}m",
        "--memory-swap",
        f"{limits.memory_mb}m",
        "--cpus",
        str(limits.cpus),
        "--ulimit",
        f"nofile={limits.nofile}:{limits.nofile}",
        # One file is bounded by the kernel (fsize); the workspace total is monitored by the host
        # while the sandbox lives (workspace_monitor.py), not a kernel quota.
        "--ulimit",
        f"fsize={limits.fsize}:{limits.fsize}",
        "--user",
        f"{uid}:{gid}",
        "--tmpfs",
        f"/tmp:rw,nosuid,nodev,size={limits.tmpfs_mb}m",  # noqa: S108
        "--mount",
        mount,
        *dependency_args(handle.dependency_dir),
        "--workdir",
        MOUNT_POINT,
    ]
    env = toolchain.sandbox_env(work, handle.dependency_dir)
    for key, value in env.items():
        argv += ["--env", f"{key}={value}"]
    # --init: PID 1 reaps orphaned `docker exec` grandchildren so they cannot fill --pids-limit.
    return [*argv, "--init", image, "sleep", str(limits.lifetime_seconds)]


def _run_capped(argv: list[str], timeout: float, cap: int) -> tuple[int | None, bytes, bool]:
    """Run the docker client, keeping at most `cap` bytes of combined output."""
    env = {k: os.environ[k] for k in ENV_PASSTHROUGH if k in os.environ}
    proc = subprocess.Popen(  # noqa: S603 - fixed docker argv
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=env,
        start_new_session=True,
    )
    assert proc.stdout is not None  # noqa: S101 - PIPE requested
    kept = bytearray()
    truncated = False

    def drain() -> None:
        nonlocal truncated
        assert proc.stdout is not None  # noqa: S101
        while chunk := proc.stdout.read(65_536):
            room = cap - len(kept)
            if room > 0:
                kept.extend(chunk[:room])
            if len(chunk) > room:
                truncated = True

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    try:
        code: int | None = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        code = None
    reader.join(timeout=5)
    return code, bytes(kept), truncated


class DockerSandbox(BaseSandbox):
    """Deep Agents sandbox backend over one running sandbox container."""

    def __init__(
        self,
        *,
        name: str,
        work: Path,
        writable: bool,
        limits: SandboxLimits,
        uid: int,
        gid: int,
        docker: str = "docker",
        keeper_pid: int | None = None,
    ) -> None:
        if not _NAME.fullmatch(name):
            raise e.WorkspaceRuntimeError("sandbox_identity_invalid")
        self._name = name
        self._work = work
        self._writable = writable
        self._limits = limits
        self._uid, self._gid = uid, gid
        self._docker = docker
        self._keeper = keeper_pid
        self._lock = threading.Lock()
        self._in_flight = 0
        self._notify: Callable[[LimitBreach], None] | None = None
        self.breach: LimitBreach | None = None

    @property
    def disk_limit_exceeded(self) -> bool:
        """True once any workspace limit was breached (kept for callers of the old flag)."""
        return self.breach is not None

    def mark_breach(self, breach: LimitBreach) -> None:
        """Record a limit breach (sticky): every later command is refused."""
        if self.breach is None:
            self.breach = breach

    def bind_monitor(self, notify: Callable[[LimitBreach], None]) -> None:
        """Where a breach found by the post-command check is reported (the workspace monitor)."""
        self._notify = notify

    @property
    def id(self) -> str:
        return self._name

    @property
    def writable(self) -> bool:
        return self._writable

    def execute(self, command: str, *, timeout: int | None = None) -> ExecuteResponse:
        if self.breach is not None:
            return self._refused(self.breach)
        with self._lock:
            self._in_flight += 1
        try:
            response = self._execute(command, timeout)
        finally:
            with self._lock:
                self._in_flight -= 1
                if self._in_flight == 0:
                    self._reap_background()
        if self._writable:
            # the second, post-command check: bytes and entries only; low free space is judged by
            # the monitor's arbiter, which stops only the workspace that grew most
            breach, _ = measure(self._work, replace(self._limits.quota, min_free_bytes=0))
            if breach is not None:
                self._breached(breach)
        if self.breach is not None:
            return self._refused(self.breach, response.output)
        return response

    @staticmethod
    def _refused(breach: LimitBreach, output: str = "") -> ExecuteResponse:
        return ExecuteResponse(
            output + f"\n[sandbox] workspace limit exceeded ({breach.code}); the run is stopped",
            1,
            False,
        )

    def _breached(self, breach: LimitBreach) -> None:
        if self.breach is not None:
            return
        self.mark_breach(breach)
        _log.warning("workspace_limit_exceeded", container=self._name, **breach.fields())
        if self._notify is not None:
            self._notify(breach)  # the monitor kills the containers and stops the phase
        else:
            self._docker_quiet(["rm", "-f", self._name])

    def _docker_quiet(self, args: list[str], timeout: float = 30) -> tuple[int | None, bytes]:
        code, out, _ = _run_capped([self._docker, *args], timeout, 65_536)
        return code, out

    def _reap_background(self) -> None:
        """Kill what the last command left running in the background (it would keep writing,
        unmeasured, for the sandbox's whole life). Only when no other command is in flight;
        init and the keeper process are spared, so the container stays up."""
        if self._keeper is None:
            return
        code, out = self._docker_quiet(
            [
                "exec", "--user", f"{self._uid}:{self._gid}", self._name,
                "/bin/sh", "-c", _REAP_SCRIPT, "sh", str(self._keeper),
            ]
        )  # fmt: skip
        killed = out.decode(errors="replace").strip()
        if code == 0 and killed.isdigit() and int(killed) > 0:
            _log.info("sandbox_background_processes_killed", container=self._name, count=killed)

    def _execute(self, command: str, timeout: int | None) -> ExecuteResponse:
        limit = self._limits.command_timeout_seconds
        seconds = limit if not timeout or timeout <= 0 else min(timeout, limit)
        argv = [
            self._docker,
            "exec",
            "--workdir",
            MOUNT_POINT,
            "--user",
            f"{self._uid}:{self._gid}",
            self._name,
            "timeout",
            "-s",
            "KILL",
            str(seconds),
            "/bin/sh",
            "-c",
            command,
        ]
        code, out, truncated = _run_capped(argv, seconds + 15, self._limits.max_output_bytes)
        text = out.decode("utf-8", errors="replace")
        if code == 137 or code is None:
            text += f"\n[sandbox] command stopped after {seconds}s or killed"
        return ExecuteResponse(text, code, truncated)

    @staticmethod
    def _relative(path: str) -> str:
        """Only paths inside /workspace (absolute) or relative to it are accepted."""
        if path.startswith(MOUNT_POINT + "/"):
            return validate_relative_path(path[len(MOUNT_POINT) + 1 :])
        if path.startswith("/"):
            raise e.UnsafePathError  # anything outside the workspace mount
        return validate_relative_path(path)

    def _write_container_tmp(self, path: str, data: bytes) -> bool:
        """Write into the container's own /tmp tmpfs (the SDK stages large edits there)."""
        argv = [
            self._docker,
            "exec",
            "-i",
            "--user",
            f"{self._uid}:{self._gid}",
            self._name,
            "/bin/sh",
            "-c",
            'cat > "$1"',
            "sh",
            path,
        ]
        env = {k: os.environ[k] for k in ENV_PASSTHROUGH if k in os.environ}
        with self._lock:  # counted in flight: the background-process kill never cuts it off
            self._in_flight += 1
        try:
            done = subprocess.run(  # noqa: S603 - fixed docker argv; data on stdin
                argv, input=data, capture_output=True, timeout=60, env=env, check=False
            )
        finally:
            with self._lock:
                self._in_flight -= 1
        return done.returncode == 0

    def upload_files(self, files: list[tuple[str, bytes]]) -> list[FileUploadResponse]:
        results: list[FileUploadResponse] = []
        for path, data in files:
            if not self._writable:
                results.append(FileUploadResponse(path=path, error="permission_denied"))
                continue
            try:
                if len(data) > self._limits.max_file_bytes:
                    raise e.WorkspaceLimitError
                if _TMP.fullmatch(path):
                    ok = self._write_container_tmp(path, data)
                    results.append(
                        FileUploadResponse(path=path, error=None if ok else "permission_denied")
                    )
                    continue
                rel = self._relative(path)
                exists = fs.exists_regular(self._work, rel)
                fs.write_file(self._work, rel, data, create=not exists, executable=False)
                results.append(FileUploadResponse(path=path, error=None))
            except e.UnsafePathError:
                results.append(FileUploadResponse(path=path, error="invalid_path"))
            except (e.WorkspaceError, OSError):
                results.append(FileUploadResponse(path=path, error="permission_denied"))
        return results

    def download_files(self, paths: list[str]) -> list[FileDownloadResponse]:
        results: list[FileDownloadResponse] = []
        for path in paths:
            try:
                rel = self._relative(path)
                if not fs.exists_regular(self._work, rel):
                    results.append(
                        FileDownloadResponse(path=path, content=None, error="file_not_found")
                    )
                    continue
                data = fs.read_file(self._work, rel, self._limits.max_file_bytes)
                results.append(FileDownloadResponse(path=path, content=data, error=None))
            except e.UnsafePathError:
                results.append(FileDownloadResponse(path=path, content=None, error="invalid_path"))
            except FileNotFoundError:
                results.append(
                    FileDownloadResponse(path=path, content=None, error="file_not_found")
                )
            except IsADirectoryError:
                results.append(FileDownloadResponse(path=path, content=None, error="is_directory"))
            except (e.WorkspaceError, OSError):
                results.append(
                    FileDownloadResponse(path=path, content=None, error="permission_denied")
                )
        return results


class SandboxManager:
    """Starts and stops sandbox containers for workspaces created by DockerWorkspaceRuntime.
    The application owns the lifecycle; the agent can never start, stop or reconfigure one."""

    def __init__(
        self,
        *,
        image: str,
        limits: SandboxLimits,
        runner: ProcessRunner,
        docker: str = "docker",
        uid: int | None = None,
        gid: int | None = None,
        images: Mapping[str, str] | None = None,  # toolchain family -> execution image
        root_label: str | None = None,  # aica.root label of the workspace root (orphan reaping)
        containers: Mapping[str, ContainerToolchain] | None = None,  # family -> environment
    ) -> None:
        self._root_label = root_label
        # `image` is the Python image when no map is given; a family missing from the map never
        # starts (no fallback to another toolchain's image or environment)
        self._images = dict(images) if images is not None else {"python": image}
        self._containers = dict(
            containers if containers is not None else {"python": PYTHON_CONTAINER}
        )
        self._limits = limits
        self._runner = runner
        self._docker = docker
        self._uid = os.getuid() if uid is None else uid
        self._gid = os.getgid() if gid is None else gid

    async def start(
        self, handle: WorkspaceHandle, work: Path, *, writable: bool, toolchain: str = "python"
    ) -> DockerSandbox:
        image = self._images.get(toolchain)
        container = self._containers.get(toolchain)
        if image is None or container is None:
            raise e.WorkspaceRuntimeError("no_image_for_toolchain")
        name = f"aica-sbx-{str(handle.attempt_id)[:8]}-{uuid.uuid4().hex[:12]}"
        argv = sandbox_run_argv(
            docker=self._docker,
            name=name,
            image=image,
            work=work,
            handle=handle,
            writable=writable,
            limits=self._limits,
            uid=self._uid,
            gid=self._gid,
            root_label=self._root_label,
            toolchain=container,
        )
        try:
            result = await self._runner.run(argv, deadline=60, max_output=65_536)
        except OSError as exc:
            raise e.WorkspaceRuntimeError("docker_unavailable") from exc
        if result.exit_code != 0:
            await self.stop_named(name)
            raise e.WorkspaceRuntimeError("sandbox_start_failed")
        keeper = await self._keeper(name)
        if keeper is None:  # without it, background processes could not be cleaned up safely
            await self.stop_named(name)
            raise e.WorkspaceRuntimeError("sandbox_start_failed")
        return DockerSandbox(
            name=name,
            work=work,
            writable=writable,
            limits=self._limits,
            uid=self._uid,
            gid=self._gid,
            docker=self._docker,
            keeper_pid=keeper,
        )

    async def _keeper(self, name: str) -> int | None:
        """The pid of the sandbox's keeper process, read once right after start (before any agent
        command could start another process)."""
        argv = [
            self._docker, "exec", "--user", f"{self._uid}:{self._gid}", name,
            "/bin/sh", "-c", _KEEPER_SCRIPT,
        ]  # fmt: skip
        try:
            result = await self._runner.run(argv, deadline=30, max_output=4096)
        except OSError:
            return None
        pids = result.stdout.decode(errors="replace").split()
        if result.exit_code != 0 or len(pids) != 1 or not pids[0].isdigit():
            return None
        return int(pids[0])

    async def stop(self, sandbox: DockerSandbox) -> None:
        await self.stop_named(sandbox.id)

    async def stop_named(self, name: str) -> None:
        if _NAME.fullmatch(name):
            with contextlib.suppress(OSError):
                await self._runner.run(
                    [self._docker, "rm", "-f", name], deadline=30, max_output=65_536
                )
