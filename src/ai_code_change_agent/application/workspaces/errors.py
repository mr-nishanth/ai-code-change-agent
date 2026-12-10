"""Workspace errors. Messages are fixed codes: never paths, content or command output."""

from datetime import datetime


class WorkspaceError(Exception):
    code = "workspace_error"

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.code)


class UnsafePathError(WorkspaceError, ValueError):
    code = "unsafe_path"


class ProtectedPathError(WorkspaceError):
    code = "protected_path"


class UnsupportedEntryError(WorkspaceError):
    """A symlink, device, socket or other non-regular entry: refused, never followed."""

    code = "unsupported_file_entry"


class WorkspaceExistsError(WorkspaceError):
    code = "workspace_exists"


class WorkspaceNotFoundError(WorkspaceError):
    code = "workspace_not_found"


class WorkspaceLimitError(WorkspaceError):
    """A workspace limit was reached: total bytes on disk (this code), or one of the subclasses
    below. Permanent: retrying the same change hits the same limit (orchestration/transient.py)."""

    code = "workspace_limit_exceeded"


class WorkspaceFileCountError(WorkspaceLimitError):
    """More files and directories in the writable tree than WORKSPACE_MAX_ENTRIES."""

    code = "workspace_file_count_exceeded"


class WorkspaceDiskSpaceLowError(WorkspaceLimitError):
    """The filesystem holding WORKSPACE_ROOT has less free space than WORKSPACE_MIN_FREE_MB."""

    code = "workspace_disk_space_low"


# Plain-language operator hints for the workspace limit codes (Jira report and run-issue output).
# They never name a host path.
WORKSPACE_LIMIT_HINTS = {
    WorkspaceLimitError.code: (
        "the change or its commands wrote more data into the repository workspace than "
        "WORKSPACE_DISK_LIMIT_MB allows (or the workspace could not be measured); the run was "
        "stopped. Check for generated or downloaded files, or raise the limit"
    ),
    WorkspaceFileCountError.code: (
        "the change or its commands created more files and directories in the repository "
        "workspace than WORKSPACE_MAX_ENTRIES allows; the run was stopped"
    ),
    WorkspaceDiskSpaceLowError.code: (
        "the worker host is low on disk space (less free than WORKSPACE_MIN_FREE_MB on the "
        "workspace filesystem); an operator must free space on the worker host"
    ),
}


class InvalidChangeError(WorkspaceError):
    code = "invalid_change"


class CommandBlockedError(WorkspaceError):
    """The command is not permitted (policy, network or unknown id): it is not run."""

    code = "command_blocked"


class BaselineError(WorkspaceError):
    """A pinned baseline could not be read and fully verified. Never a partial snapshot: the code
    names the reason (identity, repository access, unsupported entry, limit, integrity...)."""

    code = "baseline_error"

    def __init__(
        self,
        code: str,
        *,
        retry_after_seconds: float | None = None,
        reset_at: datetime | None = None,
    ) -> None:
        self.code = code
        self.retry_after_seconds = retry_after_seconds  # a rate limit's wait, for the job's backoff
        self.reset_at = reset_at  # when that rate limit resets (UTC)
        super().__init__(code)


class WorkspaceRuntimeError(WorkspaceError):
    """The container runtime failed or is unavailable."""

    code = "workspace_runtime_failed"
