"""A scripted docker client for unit tests: records argv, never starts anything."""

import asyncio
import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ai_code_change_agent.application.workspaces.models import (
    LAUNCHER_PATH,
    BaselineFile,
    WorkspaceHandle,
    WorkspaceSpec,
)
from ai_code_change_agent.domain.repositories.command_policy import CommandPolicy
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.execution.docker.runtime import (
    ContainerLimits,
    DockerWorkspaceRuntime,
)
from tests.support.result_frames import honest_response

IMAGE = "ai-code-change-workspace-python:test"


def runs_tests(cli: Sequence[str]) -> bool:
    """A docker run of a captured test command (through the image's result launcher)."""
    return LAUNCHER_PATH in cli


NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


class FakeRunner:
    """By default every container exits 0 printing "ok"; a captured test command (a capture
    request on stdin) answers like an honest launcher (tests/support/result_frames.py)."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []
        self.stdins: list[bytes | None] = []  # what each `docker run` received on stdin
        self.on_run: Callable[[list[str]], Any] = self._default
        self.containers: list[str] = []  # ids returned by `docker ps`

    def honest(self, argv: list[str]) -> ProcessResult:
        """The default answer: an honest launcher for a captured test run, else "ok"."""
        return self._default(argv)

    def _default(self, argv: list[str]) -> ProcessResult:
        stdin = self.stdins[-1] if self.stdins else None
        if stdin:
            return ProcessResult(0, honest_response(stdin), b"", False, False)
        return ProcessResult(0, b"ok", b"", False, False)

    async def run(
        self,
        argv: Sequence[str],
        *,
        deadline: float,
        max_output: int,
        stdin: bytes | None = None,
        tail: int = 0,
    ) -> ProcessResult:
        cli = list(argv)
        self.calls.append(cli)
        if len(cli) > 1 and cli[1] == "run":
            self.stdins.append(stdin)
        verb = cli[1] if len(cli) > 1 else ""
        if verb == "ps":
            return ProcessResult(0, "\n".join(self.containers).encode(), b"", False, False)
        if verb == "rm":  # removed containers are gone from the next `ps`
            self.containers = [c for c in self.containers if c not in cli[3:]]
        if verb in {"rm", "image", "version"}:
            return ProcessResult(0, b"1.2.3", b"", False, False)
        outcome = self.on_run(cli)
        if callable(outcome):  # an answer that depends on the capture request (result_frames)
            outcome = outcome(stdin)
        if isinstance(outcome, BaseException):
            raise outcome
        assert isinstance(outcome, ProcessResult)
        return outcome

    def runs(self) -> list[list[str]]:
        return [c for c in self.calls if len(c) > 1 and c[1] == "run"]

    def removals(self) -> list[list[str]]:
        return [c for c in self.calls if len(c) > 1 and c[1] == "rm"]


class ListBaseline:
    def __init__(self, files: dict[str, bytes]) -> None:
        self._files = files

    async def files(self):  # type: ignore[no-untyped-def]
        for path, data in self._files.items():
            yield BaselineFile(path, data)


def spec(attempt: uuid.UUID | None = None) -> WorkspaceSpec:
    return WorkspaceSpec(
        uuid.uuid4(), attempt or uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), "c" * 40
    )


def make_runtime(
    tmp_path: Path, runner: FakeRunner | None = None, **kw: object
) -> tuple[DockerWorkspaceRuntime, FakeRunner]:
    fake = runner or FakeRunner()
    runtime = DockerWorkspaceRuntime(
        root=tmp_path / "ws",
        images={"python": IMAGE},
        policy=CommandPolicy(),
        runner=fake,
        clock=lambda: NOW,
        uid=1000,
        gid=1000,
        **kw,  # type: ignore[arg-type]
    )
    return runtime, fake


FILES = {"app/greeting.py": b"def greet(n):\n    return n\n", "README.md": b"# hi\n"}


async def created(
    tmp_path: Path, files: dict[str, bytes] | None = None, limits: ContainerLimits | None = None
) -> tuple[DockerWorkspaceRuntime, FakeRunner, WorkspaceHandle]:
    runtime, fake = make_runtime(tmp_path, limits=limits)
    handle = await runtime.create(spec(), ListBaseline(files or FILES))
    return runtime, fake, handle


_ = asyncio
