"""What the validation engine needs from a toolchain (execution adapters, docs/architecture/LLD.md).

The engine owns everything that decides: the fresh workspace and its destruction, the static and
security rules, the tamper scan, the task options (whether tests run at all), applying the
changeset and the rebuild proof, the required-tests and commands checks and the decision. A
`ValidationToolchain` only runs its toolchain's checks in the workspace the engine gives it and
returns records; it never decides eligibility.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from ai_code_change_agent.application.workspaces.models import (
    FileChange,
    TreeManifest,
    WorkspaceHandle,
)
from ai_code_change_agent.application.workspaces.ports import WorkspaceRuntime
from ai_code_change_agent.domain.repositories.command_policy import CommandPolicy
from ai_code_change_agent.validation.schemas import CheckRecord, CommandRecord

if TYPE_CHECKING:
    from ai_code_change_agent.validation.engine import ValidationInput


class ChecksBlocked(Exception):  # noqa: N818 - an outcome, not a programming error
    """The checks cannot run to a verdict before the change is applied (BLOCKED, retryable)."""

    def __init__(self, reason_code: str, detail: str) -> None:
        super().__init__(detail)
        self.reason_code = reason_code
        self.detail = detail


@dataclass(frozen=True)
class ChecksContext:
    """The fresh workspace (baseline only, until the engine applies the change) and its inputs."""

    runtime: WorkspaceRuntime
    handle: WorkspaceHandle
    data: "ValidationInput"
    baseline: TreeManifest
    baseline_text: Mapping[str, bytes]
    policy: CommandPolicy


@dataclass(frozen=True)
class ChecksRun:
    """The command records of one run and the toolchain's evidence for `coverage`."""

    commands: list[CommandRecord]
    evidence: object | None = None


class ValidationToolchain(Protocol):
    async def before_change(self, ctx: ChecksContext) -> object:
        """Run on the baseline tree before the change is applied; what it returns is passed to
        `run_checks`. Raises ChecksBlocked when it cannot complete."""
        ...

    async def run_checks(
        self, ctx: ChecksContext, rebuilt: TreeManifest, before: object
    ) -> ChecksRun:
        """Run the profile's validation commands on the rebuilt tree (baseline + changes)."""
        ...

    async def syntax_check(self, ctx: ChecksContext) -> CheckRecord:
        """Whether the changed source files compile, on the rebuilt tree: the check of a change
        whose Story did not ask for tests. Runs no test and no repository code."""
        ...

    async def coverage(
        self, changes: tuple[FileChange, ...], evidence: object | None
    ) -> CheckRecord:
        """The source-coverage check; `evidence` is None when no test passed (or nothing ran)."""
        ...
