"""Workspace value objects."""

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from ai_code_change_agent.application.workspaces.paths import tree_hash
from ai_code_change_agent.domain.repositories.command_policy import CommandKind


class WorkspaceStatus(StrEnum):
    ACTIVE = "ACTIVE"
    DESTROYED = "DESTROYED"


@dataclass(frozen=True)
class WorkspaceSpec:
    request_id: uuid.UUID
    attempt_id: uuid.UUID
    repository_id: uuid.UUID
    profile_version_id: uuid.UUID
    base_commit_sha: str
    dependency_dir: str | None = None  # a verified, read-only dependency bundle (ADR-010)


@dataclass(frozen=True)
class TreeEntry:
    path: str
    size: int
    sha256: str
    executable: bool = False


@dataclass(frozen=True)
class TreeManifest:
    entries: tuple[TreeEntry, ...]

    @property
    def tree_hash(self) -> str:
        return tree_hash((e.path, e.executable, e.sha256) for e in self.entries)

    @property
    def paths(self) -> frozenset[str]:
        return frozenset(e.path for e in self.entries)

    @property
    def total_bytes(self) -> int:
        return sum(e.size for e in self.entries)

    def get(self, path: str) -> TreeEntry | None:
        return next((e for e in self.entries if e.path == path), None)


@dataclass(frozen=True)
class WorkspaceHandle:
    """An opaque reference. It carries no host path; the runtime derives locations itself."""

    id: str
    request_id: uuid.UUID
    attempt_id: uuid.UUID
    repository_id: uuid.UUID
    profile_version_id: uuid.UUID
    base_commit_sha: str
    baseline_tree_hash: str
    created_at: datetime
    status: WorkspaceStatus = WorkspaceStatus.ACTIVE
    dependency_dir: str | None = None


@dataclass(frozen=True)
class BaselineFile:
    path: str
    content: bytes
    executable: bool = False


class ChangeOp(StrEnum):
    CREATE = "create"
    MODIFY = "modify"
    DELETE = "delete"


@dataclass(frozen=True)
class FileChange:
    path: str
    op: ChangeOp
    content: bytes | None = None


@dataclass(frozen=True)
class ChangeLimits:
    max_files: int = 50
    max_file_bytes: int = 256 * 1024
    max_total_bytes: int = 1024 * 1024


@dataclass(frozen=True)
class ApprovedCommand:
    """A command taken from the built-in profile and checked against the platform policy.

    Build it only with `authorise_command`. The runtime checks it again before running it.
    """

    command_id: str
    family: str
    kind: CommandKind
    argv: tuple[str, ...]
    cwd: str
    timeout_seconds: int
    env: Mapping[str, str] = field(default_factory=dict)
    network_requested: bool = False


# Platform test result capture (docs/architecture/LLD.md): the launcher the execution image ships,
# the most a result frame may hold, and how much of the END of stdout the runner keeps besides its
# head so that a long output never pushes the frame out of reach.
LAUNCHER_PATH = "/opt/acca/acca_pytest_launcher.py"
# The result protocol the worker reads: the image's label and the launcher's frame header carry it
# (an image built from an older launcher is refused at worker start; docs/OPERATIONS-RUNBOOK.md).
TEST_RESULT_PROTOCOL = "v4"
TEST_RESULT_PROTOCOL_LABEL = "ai-code-change-agent.test-result-protocol"
LAUNCHER_PYTHON = "/usr/local/bin/python3"
MAX_FRAME_BYTES = 2 * 1024 * 1024
CAPTURE_TAIL_BYTES = MAX_FRAME_BYTES + 64 * 1024


@dataclass(frozen=True)
class ResultCapture:
    """Run a pytest test command through the image's launcher. The nonce is fresh for every
    execution and only travels on the container's stdin; focus names the change's test files
    whose node ids the frame lists; collect_only asks for a collect-only run (baseline tree)."""

    nonce: str
    focus: tuple[str, ...] = ()
    collect_only: bool = False


class CommandStatus(StrEnum):
    PASSED = "PASSED"  # exit code 0
    FAILED = "FAILED"  # the command ran and returned non-zero
    TIMED_OUT = "TIMED_OUT"
    BLOCKED = "BLOCKED"  # refused before running (policy, network)
    ERROR = "ERROR"  # could not run (runtime failure, command not found)


@dataclass(frozen=True)
class CommandResult:
    command_id: str
    status: CommandStatus
    exit_code: int | None
    stdout: bytes
    stderr: bytes
    output_truncated: bool
    duration_ms: int
    reason: str | None = None  # fixed code when the command did not run to completion
    stdout_tail: bytes = b""  # the bounded END of stdout (captured test commands)
    execution_id: str | None = None  # the container name of this execution
    # stdout alone (output_truncated covers stdout or stderr): whether it was cut and its size
    # (None: unknown), so head and tail are joined without repeating bytes
    stdout_truncated: bool | None = None
    stdout_bytes: int | None = None


@dataclass(frozen=True)
class CleanupResult:
    """What a destroy really did. `directory_removed` is True only when the workspace directory was
    verified gone; a directory that could not be deleted is moved aside (`quarantined`) and is never
    reported as removed."""

    directory_removed: bool
    containers_removed: int
    runtime_available: bool
    quarantined: bool = False

    @property
    def clean(self) -> bool:
        return self.directory_removed and self.runtime_available
