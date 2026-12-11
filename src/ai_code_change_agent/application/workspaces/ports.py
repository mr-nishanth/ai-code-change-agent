"""Workspace ports. The Docker adapter is the only code that starts containers."""

from collections.abc import AsyncIterator, Sequence
from typing import Literal, Protocol

from ai_code_change_agent.application.workspaces.models import (
    ApprovedCommand,
    BaselineFile,
    ChangeLimits,
    CleanupResult,
    CommandResult,
    FileChange,
    ResultCapture,
    TreeManifest,
    WorkspaceHandle,
    WorkspaceSpec,
)

Tree = Literal["baseline", "work"]


class BaselineSource(Protocol):
    """Streams the files of one exact commit. Implementations enforce their own bounds."""

    def files(self) -> AsyncIterator[BaselineFile]: ...


class WorkspaceRuntime(Protocol):
    async def create(self, spec: WorkspaceSpec, baseline: BaselineSource) -> WorkspaceHandle: ...

    async def manifest(self, handle: WorkspaceHandle, tree: Tree = "work") -> TreeManifest: ...

    async def read_file(
        self, handle: WorkspaceHandle, path: str, *, tree: Tree = "work", max_bytes: int = 262_144
    ) -> bytes: ...

    async def apply_changes(
        self, handle: WorkspaceHandle, changes: Sequence[FileChange], limits: ChangeLimits
    ) -> None:
        """Validate every change first, then apply them. Nothing is applied if one is invalid."""
        ...

    async def reset_work(self, handle: WorkspaceHandle) -> None:
        """Rebuild the writable tree from the untouched baseline."""
        ...

    async def run_command(
        self,
        handle: WorkspaceHandle,
        command: ApprovedCommand,
        *,
        capture: ResultCapture | None = None,
    ) -> CommandResult:
        """Run an approved command; with `capture` a pytest test command runs through the
        image's result launcher (platform test result capture)."""
        ...

    async def destroy(self, handle: WorkspaceHandle) -> CleanupResult:
        """Always safe to call again; removes containers and files."""
        ...
