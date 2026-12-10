"""Worker-side, disposable, job-scoped browser session (S2138).

Design: docs/S2138-DYNAMIC-BROWSER-ARCHITECTURE.md. One session is one network, one policy proxy
container, one browser container and one long-lived "docker exec -i" runner process speaking the
JSON Lines protocol of protocol.py. Everything is created for the job and removed when it ends.

The browser container is attached ONLY to a Docker "--internal" network, so the proxy is its single
way out; the proxy (browser_proxy.py) refuses ACCA infrastructure. Nothing is published, no Docker
socket or privileged mode is involved and the only host files mounted are four read-only scripts.
Every resource is labelled with the owning worker host and pid so a crashed worker's leftovers
can be removed by the next worker on the same host (reap_orphans) without touching a live worker's.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import ipaddress
import json
import os
import re
import time
import uuid
from collections import deque
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.domain.browser.destinations import target_sites
from ai_code_change_agent.execution.browser import protocol
from ai_code_change_agent.execution.docker.process import ENV_PASSTHROUGH, ProcessRunner
from ai_code_change_agent.execution.docker.resolver_network import OWNER_HOST, pid_alive

_log = get_logger("browser_session")

_PROXY_SCRIPT = Path(__file__).parents[1].joinpath("docker", "browser_proxy.py").resolve()
_DESTINATIONS = Path(__file__).parents[2].joinpath("domain", "browser", "destinations.py").resolve()
_RUNNER_SCRIPT = Path(__file__).with_name("runner.py").resolve()
_PROTOCOL_SCRIPT = Path(protocol.__file__).resolve()
_SECCOMP_PROFILE = Path(__file__).with_name("seccomp_profile.json").resolve()

_PROXY_READY = "browser-proxy ready"
_NAME_PREFIX = "aica-browser-"
_ROLES = ("browser-net", "browser-proxy", "browser", "browser-netfix")
_NETFIX_PIDS = 16  # the gateway helper runs one "ip route" command
_NETFIX_MEMORY_MB = 32
_POLL_SECONDS = 0.2  # proxy readiness polling
_DETACH_WAIT = 1.0  # endpoints may still be detaching when the network is removed
_CLOSE_TIMEOUT = 5.0
_PS_FORMAT = (
    '{{.Names}} {{.Label "aica.role"}} {{.Label "aica.owner.pid"}} {{.Label "aica.created"}}'
)
_NET_FORMAT = '{{.Name}} {{.Label "aica.owner.pid"}} {{.Label "aica.created"}}'
_MAX_AGE_SECONDS = 4 * 3600  # far beyond BrowserLimits.lifetime_seconds (at most 1 h by settings)
_TIMEOUT_MARGIN = 10.0  # added to a command's own timeout_ms so the runner answers first
_STDERR_TAIL = 2000
# The same shape the Docker workspace runtime accepts: never something docker would read as a flag.
_IMAGE = re.compile(r"[a-z0-9][a-z0-9._/-]{0,200}(:[A-Za-z0-9._-]{1,128})?(@sha256:[0-9a-f]{64})?")

_MESSAGES = {
    "invalid_image": "the browser image name is not a plain image reference",
    "seccomp_profile_mismatch": "the shipped seccomp profile does not match the pinned hash",
    "network_create_failed": "could not create the browser network",
    "network_inspect_failed": "could not read the browser network gateway",
    "proxy_start_failed": "could not start the browser policy proxy",
    "proxy_not_ready": "the browser policy proxy did not become ready",
    "browser_start_failed": "could not start the browser container",
    "gateway_block_failed": "could not block the Docker network gateway for the browser",
    "runner_start_failed": "could not start the browser runner",
    "runner_not_ready": "the browser runner did not report ready",
    "runner_fatal": "the browser runner failed to start",
    "runner_exited": "the browser runner exited",
    "request_timeout": "the browser did not answer in time",
    "response_too_large": "the browser answered with an oversized line",
    "invalid_response": "the browser answered with an invalid line",
    "request_too_large": "the request is larger than the protocol allows",
    "browser_crashed": "the browser crashed",
    "session_broken": "the browser session is no longer usable",
}


class BrowserSessionError(Exception):
    """Transport or lifecycle problem: the session cannot (or can no longer) be used."""

    def __init__(self, code: str, message: str | None = None) -> None:
        self.code = code
        self.message = message or _MESSAGES.get(code, code)
        super().__init__(f"{code}: {self.message}")


class BrowserCommandError(Exception):
    """The runner answered ok:false; the session itself is still usable."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True)
class BrowserLimits:
    memory_mb: int = 1024
    cpus: float = 1.0
    pids: int = 256
    shm_mb: int = 256
    tmpfs_mb: int = 256
    lifetime_seconds: int = 1800
    start_timeout_seconds: float = 90.0
    request_timeout_seconds: float = 60.0


class Duplex(Protocol):
    """The long-lived "docker exec -i" client. readline() returns b"" at EOF and raises
    ValueError when a line exceeds protocol.MAX_RESPONSE_BYTES."""

    async def readline(self) -> bytes: ...
    async def write(self, data: bytes) -> None: ...
    def close_stdin(self) -> None: ...
    def kill(self) -> None: ...
    async def wait(self) -> int: ...
    def stderr_tail(self) -> str: ...


class Spawner(Protocol):
    async def spawn(self, argv: Sequence[str]) -> Duplex: ...


class _ProcessDuplex:
    def __init__(self, proc: asyncio.subprocess.Process) -> None:
        assert proc.stdin and proc.stdout and proc.stderr  # noqa: S101 - PIPE requested
        self._proc, self._stdin, self._stdout = proc, proc.stdin, proc.stdout
        self._tail: deque[str] = deque()
        self._tail_len = 0
        self._stderr_task = asyncio.create_task(self._collect(proc.stderr))

    async def _collect(self, stream: asyncio.StreamReader) -> None:
        # Always drained so the client never blocks on a full pipe; only a bounded tail is kept.
        while chunk := await stream.read(4096):
            self._tail.append(chunk.decode(errors="replace"))
            self._tail_len += len(self._tail[-1])
            while self._tail_len > _STDERR_TAIL and len(self._tail) > 1:
                self._tail_len -= len(self._tail.popleft())

    async def readline(self) -> bytes:
        try:
            return await self._stdout.readline()
        except asyncio.LimitOverrunError as exc:  # pragma: no cover - readline wraps it
            raise ValueError("line too long") from exc

    async def write(self, data: bytes) -> None:
        self._stdin.write(data)
        await self._stdin.drain()

    def close_stdin(self) -> None:
        self._stdin.close()

    def kill(self) -> None:
        with contextlib.suppress(ProcessLookupError):
            self._proc.kill()

    async def wait(self) -> int:
        code = await self._proc.wait()
        await asyncio.gather(self._stderr_task, return_exceptions=True)
        return code

    def stderr_tail(self) -> str:
        return "".join(self._tail)[-_STDERR_TAIL:]


class SubprocessSpawner:
    """Starts the docker client with a minimal environment: application secrets are not passed."""

    async def spawn(self, argv: Sequence[str]) -> Duplex:
        env = {k: os.environ[k] for k in ENV_PASSTHROUGH if k in os.environ}
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
            limit=protocol.MAX_RESPONSE_BYTES,
        )
        return _ProcessDuplex(proc)


def _labels(role: str, session_id: str) -> list[str]:
    values = {
        "aica.managed": "true",
        "aica.role": role,
        "aica.session": session_id,
        "aica.owner.host": OWNER_HOST,
        "aica.owner.pid": str(os.getpid()),
        "aica.created": str(int(time.time())),
    }
    return [arg for k, v in values.items() for arg in ("--label", f"{k}={v}")]


def _ro_mount(src: Path, dst: str) -> list[str]:
    return ["--mount", f"type=bind,src={src},dst={dst},readonly"]


async def _docker(
    runner: ProcessRunner, docker: str, *args: str, deadline: float = 60.0
) -> tuple[int, str]:
    """One-shot docker command: (exit code, merged output). 127 = cannot start, 124 = timeout."""
    try:
        r = await runner.run([docker, *args], deadline=deadline, max_output=65536)
    except OSError:
        return 127, ""
    out = ((r.stdout or b"") + (r.stderr or b"")).decode(errors="replace")
    return (124 if r.timed_out or r.exit_code is None else r.exit_code), out


async def _finish(work: Any) -> None:
    """Run cleanup to completion even when the caller is cancelled, then re-raise the cancel."""
    task = asyncio.ensure_future(work)
    cancelled = False
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            cancelled = True
        except Exception as exc:  # cleanup is best effort, it must not mask the cause
            _log.warning("browser_cleanup_failed", error_type=type(exc).__name__)
            break
    if cancelled:
        raise asyncio.CancelledError


async def _remove(runner: ProcessRunner, docker: str, *args: str) -> list[str]:
    """The removed name (last argument) when docker succeeded, else nothing."""
    return [args[-1]] if (await _docker(runner, docker, *args))[0] == 0 else []


async def reap_orphans(runner: ProcessRunner, docker: str = "docker") -> list[str]:
    """Remove browser and proxy containers, then browser networks, whose owning worker process on
    THIS host is dead. Resources of live workers (and of other hosts) are never touched."""
    host = f"label=aica.owner.host={OWNER_HOST}"
    removed: list[str] = []

    def dead(fields: list[str]) -> bool:
        # the owner process is gone, or the resource outlived any session (a worker in a
        # container restarts with the same pid and hostname, so its leftovers look alive)
        if not fields[-2].isdigit() or not fields[-1].isdigit():
            return False
        pid, created = int(fields[-2]), int(fields[-1])
        if time.time() - created > _MAX_AGE_SECONDS:
            return True
        return pid > 0 and pid != os.getpid() and not pid_alive(pid)

    code, out = await _docker(
        runner, docker, "ps", "-a", "--filter", "label=aica.managed=true", "--filter", host,
        "--format", _PS_FORMAT,
    )  # fmt: skip
    for line in out.splitlines() if code == 0 else []:
        parts = line.split()
        is_ours = len(parts) == 4 and parts[1] in ("browser", "browser-proxy", "browser-netfix")
        if is_ours and parts[0].startswith(_NAME_PREFIX) and dead(parts):
            removed += await _remove(runner, docker, "rm", "-f", parts[0])
    code, out = await _docker(
        runner, docker, "network", "ls", "--filter", "label=aica.role=browser-net",
        "--filter", host, "--format", _NET_FORMAT,
    )  # fmt: skip
    for line in out.splitlines() if code == 0 else []:
        parts = line.split()
        is_ours = len(parts) == 3 and parts[0].startswith(_NAME_PREFIX)
        if is_ours and dead(parts):
            removed += await _remove(runner, docker, "network", "rm", parts[0])
    if removed:
        _log.warning("browser_orphans_removed", names=removed)
    return removed


class BrowserSession:
    """Use through BrowserSession.open(); it creates the resources and always removes them."""

    def __init__(
        self,
        *,
        runner: ProcessRunner,
        image: str,
        limits: BrowserLimits,
        ignore_https_errors: bool,
        spawner: Spawner,
        docker: str,
        deny_hosts: Sequence[str] = (),
        deny_ports: Sequence[int] = (),
        deny_ips: Sequence[str] = (),
        deny_cidrs: Sequence[str] = (),
        targets: Sequence[str] = (),
    ) -> None:
        self.id = uuid.uuid4().hex[:24]  # 96 bits: a name collision would remove another session
        self.network = f"{_NAME_PREFIX}net-{self.id}"
        self.proxy_container = f"{_NAME_PREFIX}proxy-{self.id}"
        self.container = f"{_NAME_PREFIX}{self.id}"
        self.netfix_container = f"{_NAME_PREFIX}netfix-{self.id}"
        self._runner, self._image, self._limits = runner, image, limits
        self._ignore_https_errors, self._spawner, self._docker = (
            ignore_https_errors,
            spawner,
            docker,
        )
        self._deny_args: list[str] = [
            *(a for h in deny_hosts for a in ("--deny-host", h)),
            *(a for p in deny_ports for a in ("--deny-port", str(p))),
            *(a for i in deny_ips for a in ("--deny-ip", i)),
            *(a for c in deny_cidrs for a in ("--deny-cidr", c)),
            *(
                a
                for host, port in sorted(target_sites(targets))
                for a in ("--target", f"[{host}]:{port}" if ":" in host else f"{host}:{port}")
            ),
        ]
        self._duplex: Duplex | None = None
        # Set BEFORE the corresponding docker command: a cancelled "docker run" may still have
        # created the container, and removing a name that does not exist is harmless.
        self._network_made = self._proxy_made = self._browser_made = False
        self._broken = self._cleaned = False
        self._netfix_left = False
        self._lock = asyncio.Lock()
        self._next_id = 0

    @classmethod
    @asynccontextmanager
    async def open(
        cls,
        *,
        runner: ProcessRunner,
        image: str = protocol.DEFAULT_IMAGE,
        limits: BrowserLimits = BrowserLimits(),
        ignore_https_errors: bool = False,
        spawn: Spawner | None = None,
        docker: str = "docker",
        deny_hosts: Sequence[str] = (),
        deny_ports: Sequence[int] = (),
        deny_ips: Sequence[str] = (),
        deny_cidrs: Sequence[str] = (),
        targets: Sequence[str] = (),
    ) -> AsyncIterator[BrowserSession]:
        session = cls(
            runner=runner, image=image, limits=limits, ignore_https_errors=ignore_https_errors,
            spawner=spawn or SubprocessSpawner(), docker=docker,
            deny_hosts=deny_hosts, deny_ports=deny_ports,
            deny_ips=deny_ips, deny_cidrs=deny_cidrs,
            targets=targets,
        )  # fmt: skip
        try:
            await session._start()
            yield session
        finally:
            await _finish(session._cleanup())

    # -- startup ---------------------------------------------------------------------------

    async def _run(self, *args: str, deadline: float = 60.0) -> tuple[int, str]:
        return await _docker(self._runner, self._docker, *args, deadline=deadline)

    async def _start(self) -> None:
        lim = self._limits
        if not _IMAGE.fullmatch(self._image):
            raise BrowserSessionError("invalid_image")
        digest = hashlib.sha256(_SECCOMP_PROFILE.read_bytes()).hexdigest()
        if digest != protocol.SECCOMP_SHA256:
            raise BrowserSessionError("seccomp_profile_mismatch")
        await reap_orphans(self._runner, self._docker)

        self._network_made = True
        code, out = await self._run(
            "network", "create", "--driver", "bridge", "--internal",
            *_labels("browser-net", self.id), self.network,
        )  # fmt: skip
        self._fail_if(code, "network_create_failed", out)

        code, out = await self._run(
            "network", "inspect", "--format", "{{(index .IPAM.Config 0).Gateway}}", self.network
        )
        gateway = out.strip()
        try:
            ipaddress.ip_address(gateway)
        except ValueError:
            code = code or 1
        self._fail_if(code, "network_inspect_failed", out)
        others = await self._bridge_gateways()  # every Docker network's gateway is the host

        self._proxy_made = True
        code, out = await self._run(
            "run", "-d", "--rm", "--pull", "never", "--name", self.proxy_container,
            *_labels("browser-proxy", self.id), "--network", self.network,
            "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--pids-limit", "128", "--memory", "128m", "--user", "65534:65534", "--init",
            "--log-opt", "max-size=10m", "--log-opt", "max-file=2",  # a page can make it log a lot
            *_ro_mount(_PROXY_SCRIPT, "/proxy/browser_proxy.py"),
            *_ro_mount(_DESTINATIONS, "/proxy/destinations.py"),
            self._image, "python3", "-B", "/proxy/browser_proxy.py",
            "--port", str(protocol.PROXY_PORT), "--lifetime", str(lim.lifetime_seconds + 60),
            "--deny-ip", gateway, *(a for g in others for a in ("--deny-ip", g)), *self._deny_args,
        )  # fmt: skip
        self._fail_if(code, "proxy_start_failed", out)
        code, out = await self._run("network", "connect", "bridge", self.proxy_container)
        self._fail_if(code, "proxy_start_failed", out)
        await self._wait_proxy_ready()

        self._browser_made = True
        code, out = await self._run(
            "run", "-d", "--rm", "--pull", "never", "--name", self.container,
            *_labels("browser", self.id), "--network", self.network, "--init",
            "--read-only", "--cap-drop", "ALL", "--cap-add", "SYS_CHROOT",
            "--security-opt", "no-new-privileges",
            "--security-opt", f"seccomp={_SECCOMP_PROFILE}",
            "--user", "pwuser", "--pids-limit", str(lim.pids),
            "--memory", f"{lim.memory_mb}m", "--memory-swap", f"{lim.memory_mb}m",
            "--cpus", str(lim.cpus), "--shm-size", f"{lim.shm_mb}m",
            "--ulimit", "nofile=4096:4096",
            "--tmpfs", f"/tmp:rw,nosuid,nodev,size={lim.tmpfs_mb}m",  # noqa: S108 - the container's own tmpfs
            "--tmpfs", "/home/pwuser:rw,nosuid,nodev,size=64m", "--env", "HOME=/home/pwuser",
            *_ro_mount(_RUNNER_SCRIPT, "/runner/runner.py"),
            *_ro_mount(_PROTOCOL_SCRIPT, "/runner/protocol.py"),
            self._image, "sleep", str(lim.lifetime_seconds),
        )  # fmt: skip
        self._fail_if(code, "browser_start_failed", out)

        # Docker keeps an internal network's gateway (the Docker host) reachable. The browser has no
        # NET_ADMIN, so a short-lived helper in ITS network namespace blackholes that one address:
        # even a socket opened by an exploited browser cannot reach host services through it. The
        # proxy refuses the gateway too; this closes the direct path. Fails closed.
        self._netfix_left = True  # removed by _cleanup unless it ran and removed itself
        code, out = await self._run(
            "run", "--rm", "--pull", "never", "--name", self.netfix_container,
            *_labels("browser-netfix", self.id),
            "--network", f"container:{self.container}", "--cap-drop", "ALL",
            "--cap-add", "NET_ADMIN", "--security-opt", "no-new-privileges", "--read-only",
            "--pids-limit", str(_NETFIX_PIDS), "--memory", f"{_NETFIX_MEMORY_MB}m",
            "--memory-swap", f"{_NETFIX_MEMORY_MB}m",
            "--user", "0", self._image, "ip", "route", "add", "blackhole", f"{gateway}/32",
        )  # fmt: skip
        self._fail_if(code, "gateway_block_failed", out)
        self._netfix_left = False

        argv = [
            self._docker, "exec", "-i", self.container, "python3", "/runner/runner.py",
            "--proxy", f"http://{self.proxy_container}:{protocol.PROXY_PORT}",
        ]  # fmt: skip
        if self._ignore_https_errors:
            argv.append("--ignore-https-errors")
        try:
            self._duplex = await self._spawner.spawn(argv)
        except OSError:
            raise BrowserSessionError("runner_start_failed") from None
        await self._wait_runner_ready()

    async def _bridge_gateways(self) -> list[str]:
        """Gateways of all Docker networks: each is an address of the Docker host. Best effort."""
        code, out = await self._run("network", "ls", "-q")
        self._fail_if(code, "network_inspect_failed", out)  # fail closed: cannot list the networks
        ids = out.split()
        if len(ids) > 2048:  # fail closed rather than leave some gateways undenied
            raise BrowserSessionError("network_inspect_failed")
        found: list[str] = []
        for start in range(0, len(ids), 100):
            # a network removed meanwhile makes inspect exit 1 but the others are still printed
            code, out = await self._run(
                "network", "inspect", "--format", "{{range .IPAM.Config}}{{.Gateway}} {{end}}",
                *ids[start : start + 100],
            )  # fmt: skip
            chunk: list[str] = []
            for token in out.split():
                try:
                    chunk.append(str(ipaddress.ip_address(token)))
                except ValueError:
                    continue
            if code != 0 and not chunk:
                self._fail_if(code, "network_inspect_failed", out)
            found += chunk
        return sorted(set(found))

    @staticmethod
    def _fail_if(code: int, error: str, output: str) -> None:
        if code != 0:
            _log.error("browser_session_step_failed", code=error, output=output[-500:])
            raise BrowserSessionError(error)

    async def _wait_proxy_ready(self) -> None:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self._limits.start_timeout_seconds
        while True:
            code, out = await self._run("logs", self.proxy_container, deadline=10.0)
            if code != 0:  # the proxy is gone (it was started with --rm)
                break
            if _PROXY_READY in out:
                return
            if loop.time() >= deadline:
                break
            await asyncio.sleep(_POLL_SECONDS)
        raise BrowserSessionError("proxy_not_ready")

    async def _wait_runner_ready(self) -> None:
        try:
            async with asyncio.timeout(self._limits.start_timeout_seconds):
                msg = await self._read_message()
        except TimeoutError:
            raise BrowserSessionError("runner_not_ready") from None
        except BrowserSessionError as exc:
            raise BrowserSessionError("runner_not_ready") from exc
        if msg.get("event") == "fatal":
            self._log_runner_stderr("runner_fatal")
            raise BrowserSessionError("runner_fatal")
        if msg.get("event") != "ready" or msg.get("version") != protocol.PROTOCOL_VERSION:
            raise BrowserSessionError("runner_not_ready")

    # -- requests --------------------------------------------------------------------------

    def _log_runner_stderr(self, code: str) -> None:
        if self._duplex is not None:
            # the runner's stderr can echo page text or URLs: only its size is logged
            tail = self._duplex.stderr_tail()
            _log.error("browser_runner_failed", code=code, stderr_bytes=len(tail.encode()))

    async def _read_message(self) -> dict[str, Any]:
        assert self._duplex is not None  # noqa: S101 - set before any read
        try:
            line = await self._duplex.readline()
        except ValueError:
            raise BrowserSessionError("response_too_large") from None
        if not line:
            self._log_runner_stderr("runner_exited")
            raise BrowserSessionError("runner_exited")
        if len(line) > protocol.MAX_RESPONSE_BYTES:
            raise BrowserSessionError("response_too_large")
        try:
            msg = json.loads(line)
        except (ValueError, RecursionError):
            raise BrowserSessionError("invalid_response") from None
        if not isinstance(msg, dict):
            raise BrowserSessionError("invalid_response")
        return msg

    async def request(self, cmd: str, **args: Any) -> dict[str, Any]:
        """Send one command and return its result. Requests are serialised; any transport problem
        (including a timeout or cancellation) leaves an unread answer on the pipe, so the session
        is then marked broken instead of risking a later request reading the wrong answer."""
        async with self._lock:
            if self._broken or self._duplex is None:
                raise BrowserSessionError("session_broken")
            try:
                return await self._exchange(cmd, args)
            except BrowserCommandError:
                raise
            except BaseException:
                self._broken = True
                raise

    async def _exchange(self, cmd: str, args: dict[str, Any]) -> dict[str, Any]:
        assert self._duplex is not None  # noqa: S101 - checked by request()
        self._next_id += 1
        rid = self._next_id
        data = json.dumps({"id": rid, "cmd": cmd, "args": args}, separators=(",", ":")) + "\n"
        payload = data.encode()
        if len(payload) > protocol.MAX_REQUEST_BYTES:
            raise BrowserSessionError("request_too_large")
        own = args.get("timeout_ms")
        if isinstance(own, int) and not isinstance(own, bool):  # the runner clamps it the same way
            limit = max(0, min(own, protocol.MAX_TIMEOUT_MS)) / 1000 + _TIMEOUT_MARGIN
        else:
            limit = self._limits.request_timeout_seconds
        try:
            async with asyncio.timeout(limit):
                try:
                    await self._duplex.write(payload)
                except OSError:
                    raise BrowserSessionError("runner_exited") from None
                while True:
                    msg = await self._read_message()
                    event = msg.get("event")
                    if event == "fatal":
                        raise BrowserSessionError("runner_fatal")
                    if event == "browser_crashed":
                        raise BrowserSessionError("browser_crashed")
                    if event is not None:
                        continue
                    ok = msg.get("ok")
                    # An error without an id (unparsable request) is ours: one request at a time.
                    if msg.get("id") != rid and not (ok is False and msg.get("id") is None):
                        continue  # a stale answer: ignored, never returned for this request
                    if ok is True and isinstance(msg.get("result"), dict):
                        result: dict[str, Any] = msg["result"]
                        return result
                    err = msg.get("error")
                    if ok is False and isinstance(err, dict):
                        raise BrowserCommandError(str(err.get("code")), str(err.get("message")))
                    raise BrowserSessionError("invalid_response")
        except TimeoutError:
            raise BrowserSessionError("request_timeout") from None

    # -- cleanup ---------------------------------------------------------------------------

    async def _cleanup(self) -> None:
        """Idempotent and tolerant: every step may fail or find nothing to remove."""
        if self._cleaned:
            return
        self._cleaned = True
        duplex = self._duplex
        if duplex is not None:
            if not self._broken:
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(self.request("close"), _CLOSE_TIMEOUT)
            self._broken = True
            with contextlib.suppress(Exception):
                duplex.close_stdin()
            with contextlib.suppress(Exception):
                duplex.kill()
            with contextlib.suppress(Exception):
                await asyncio.wait_for(duplex.wait(), _CLOSE_TIMEOUT)
        self._broken = True
        names = [
            name
            for name, made in (
                (self.container, self._browser_made),
                (self.proxy_container, self._proxy_made),
                (self.netfix_container, self._netfix_left),
            )
            if made
        ]
        # each step is tried even when the one before failed; a failure is logged (exception type
        # and exit code only), never raised: it must not mask the cause of the cleanup
        if names:
            try:
                code, _ = await self._run("rm", "-f", *names, deadline=30.0)
                if code != 0:
                    _log.warning("browser_container_remove_failed", exit_code=code)
            except Exception as exc:
                _log.warning("browser_container_remove_failed", error_type=type(exc).__name__)
        if self._network_made:
            try:
                for _attempt in range(3):  # endpoints may still be detaching
                    code, _ = await self._run("network", "rm", self.network, deadline=30.0)
                    if code == 0:
                        break
                    await asyncio.sleep(_DETACH_WAIT)
                else:
                    _log.warning("browser_network_remove_failed", exit_code=code)
            except Exception as exc:
                _log.warning("browser_network_remove_failed", error_type=type(exc).__name__)
