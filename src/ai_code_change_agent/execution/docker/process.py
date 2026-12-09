"""Running the docker CLI: argv lists only, no shell, bounded output, process-group kill."""

import asyncio
import contextlib
import os
import signal
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

ENV_PASSTHROUGH = ("PATH", "HOME", "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG")


def docker_client_env() -> dict[str, str]:
    """What a docker client process gets: enough to find its engine, never the worker's secrets."""
    return {k: os.environ[k] for k in ENV_PASSTHROUGH if k in os.environ}


@dataclass(frozen=True)
class ProcessResult:
    exit_code: int | None
    stdout: bytes
    stderr: bytes
    truncated: bool
    timed_out: bool
    stdout_tail: bytes = b""  # the last `tail` bytes of stdout (when a tail was requested)
    # whether STDOUT itself was cut and how many bytes it had (`truncated` covers both streams);
    # None from a runner that does not report them: read as "stdout cut, size unknown"
    stdout_truncated: bool | None = None
    stdout_bytes: int | None = None


class ProcessRunner(Protocol):
    async def run(
        self, argv: Sequence[str], *, deadline: float, max_output: int
    ) -> ProcessResult: ...


class StdinProcessRunner(Protocol):
    """A runner that can also write a request to the child's stdin and keep the end of stdout
    (platform test result capture). SubprocessRunner is one."""

    async def run(
        self,
        argv: Sequence[str],
        *,
        deadline: float,
        max_output: int,
        stdin: bytes | None = None,
        tail: int = 0,
    ) -> ProcessResult: ...


async def _drain(
    stream: asyncio.StreamReader, cap: int, tail: int = 0
) -> tuple[bytes, bool, bytes, int]:
    """The first `cap` bytes, whether more came, the last `tail` bytes (a bounded ring) and how
    many bytes the stream had."""
    kept = bytearray()
    ring = bytearray()
    truncated = False
    total = 0
    while chunk := await stream.read(65_536):
        total += len(chunk)
        room = cap - len(kept)
        if room > 0:
            kept += chunk[:room]
        if len(chunk) > room:
            truncated = True  # keep reading so the child never blocks on a full pipe
        if tail:
            ring += chunk
            if len(ring) > tail:
                del ring[: len(ring) - tail]
    return bytes(kept), truncated, bytes(ring), total


async def _feed(writer: asyncio.StreamWriter | None, data: bytes) -> None:
    """Write the request once and close stdin; a child that exits or never reads is fine."""
    if writer is None:
        return
    with contextlib.suppress(BrokenPipeError, ConnectionResetError, OSError):
        writer.write(data)
        await writer.drain()
    with contextlib.suppress(BrokenPipeError, ConnectionResetError, OSError):
        writer.close()
        await writer.wait_closed()


class SubprocessRunner:
    """Starts the docker client with a minimal environment: application secrets are not passed."""

    async def run(
        self,
        argv: Sequence[str],
        *,
        deadline: float,
        max_output: int,
        stdin: bytes | None = None,
        tail: int = 0,
    ) -> ProcessResult:
        env = {k: os.environ[k] for k in ENV_PASSTHROUGH if k in os.environ}
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdin=asyncio.subprocess.DEVNULL if stdin is None else asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
            start_new_session=True,
        )
        assert proc.stdout is not None and proc.stderr is not None  # noqa: S101 - PIPE requested
        out_task = asyncio.create_task(_drain(proc.stdout, max_output, tail))
        err_task = asyncio.create_task(_drain(proc.stderr, max_output))
        in_task = asyncio.create_task(_feed(proc.stdin, stdin or b""))
        try:
            try:
                await asyncio.wait_for(proc.wait(), deadline)
            except TimeoutError:
                self._kill(proc)
                await proc.wait()
                out, t1, ring, size = await out_task
                err, t2, _, _ = await err_task
                in_task.cancel()
                return ProcessResult(None, out, err, t1 or t2, True, ring, t1, size)
            out, t1, ring, size = await out_task
            err, t2, _, _ = await err_task
            await in_task
            return ProcessResult(proc.returncode, out, err, t1 or t2, False, ring, t1, size)
        except BaseException:  # includes cancellation: never leave the client running
            self._kill(proc)
            for task in (out_task, err_task, in_task):
                task.cancel()
            # Reap the killed client so no zombie is left; SIGKILL makes this return at once.
            with contextlib.suppress(BaseException):
                await asyncio.shield(proc.wait())
            raise

    @staticmethod
    def _kill(proc: asyncio.subprocess.Process) -> None:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
