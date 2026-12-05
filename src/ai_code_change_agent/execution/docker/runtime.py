"""Docker implementation of `WorkspaceRuntime`.

The host platform edits files (see `fs.py`); the container only runs approved commands against a
bind-mounted copy. Every container is started with the same fixed hardening; none of it is
configurable per request, per repository, or by a model.
"""

import asyncio
import contextlib
import errno
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import time
import uuid
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any, cast

from ai_code_change_agent.application.artifacts.errors import ArtifactStorageError
from ai_code_change_agent.application.jobs.queue import current_claim
from ai_code_change_agent.application.workspaces import errors as e
from ai_code_change_agent.application.workspaces.models import (
    CAPTURE_TAIL_BYTES,
    LAUNCHER_PATH,
    LAUNCHER_PYTHON,
    TEST_RESULT_PROTOCOL,
    TEST_RESULT_PROTOCOL_LABEL,
    ApprovedCommand,
    BaselineFile,
    ChangeLimits,
    ChangeOp,
    CleanupResult,
    CommandResult,
    CommandStatus,
    FileChange,
    ResultCapture,
    TreeManifest,
    WorkspaceHandle,
    WorkspaceSpec,
    WorkspaceStatus,
)
from ai_code_change_agent.application.workspaces.paths import (
    is_protected,
    validate_relative_path,
)
from ai_code_change_agent.application.workspaces.ports import BaselineSource, Tree
from ai_code_change_agent.application.workspaces.reaper import (
    Evidence,
    OwnershipReader,
    OwnerState,
    ReapDecision,
    ReapPolicy,
    decide,
    quarantine_removable,
)
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.domain.dependencies.policy import DependencyFailureCode
from ai_code_change_agent.domain.repositories.command_policy import CommandPolicy
from ai_code_change_agent.execution import fs
from ai_code_change_agent.execution.artifacts import ensure_private_root
from ai_code_change_agent.execution.docker.dependency_mount import dependency_args
from ai_code_change_agent.execution.docker.process import (
    ProcessRunner,
    StdinProcessRunner,
    SubprocessRunner,
)
from ai_code_change_agent.execution.docker.pytest_env import BASE_ADDOPTS, pytest_env
from ai_code_change_agent.execution.docker.resolver_network import OWNER_HOST as _OWNER_HOST
from ai_code_change_agent.execution.docker.workspace_monitor import (
    ARBITER,
    LimitBreach,
    WorkspaceMonitor,
    WorkspaceQuota,
)

_log = get_logger("workspace")
_WORKSPACE_ID = re.compile(r"ws_[0-9a-f]{32}")
_QUARANTINED = re.compile(r"ws_[0-9a-f]{32}(\.\d{1,12})?")  # <root>/.quarantine/<ws id>[.<at>]
# <root>/.reaping/<ws id>.<claimed at>.<attempt id>
_CLAIM = re.compile(r"(ws_[0-9a-f]{32})\.(\d{1,12})(?:\.([0-9a-f-]{36}))?")
_SAFE_MOUNT_PATH = re.compile(r"/[A-Za-z0-9_./-]+")
_IMAGE = re.compile(
    r"[a-z0-9][a-z0-9._/-]{0,100}(:[A-Za-z0-9._-]{1,100})?(@sha256:[0-9a-f]{64})?|sha256:[0-9a-f]{64}"
)
_DOCKER_FAILURE_CODES = frozenset({125, 126})  # docker itself, or "cannot execute"
_COMMAND_NOT_FOUND = 127  # executable missing from the image: an environment gap, not a code defect
# Fixed by the platform, never by a repository or a model. Tool caches go to the container's
# tmpfs so they neither count against the workspace quota nor appear as changed files.
_CONTAINER_TMP = "/tmp"  # noqa: S108 - a path inside the container
_FIXED_ENV = {
    "HOME": _CONTAINER_TMP,
    "PYTHONDONTWRITEBYTECODE": "1",
    "MYPY_CACHE_DIR": f"{_CONTAINER_TMP}/.mypy_cache",
    "RUFF_CACHE_DIR": f"{_CONTAINER_TMP}/.ruff_cache",
    "PYTEST_ADDOPTS": BASE_ADDOPTS,
}


def _runs_pytest(argv: Sequence[str]) -> bool:
    """True for `pytest` / `py.test` and `python -m pytest`. Other commands are left alone."""
    if not argv:
        return False
    head = PurePosixPath(argv[0]).name
    if head in {"pytest", "py.test"}:
        return True
    return len(argv) >= 3 and head.startswith("python") and argv[1] == "-m" and argv[2] == "pytest"


def _launcher_argv(argv: Sequence[str]) -> list[str] | None:
    """A pytest command run through the image's result launcher with the same pytest arguments
    ("-P -s": the workspace is not on sys.path while pytest and the plugin load); None when the
    command is not pytest."""
    if not _runs_pytest(argv):
        return None
    start = 1 if PurePosixPath(argv[0]).name in {"pytest", "py.test"} else 3
    return [LAUNCHER_PYTHON, "-P", "-s", LAUNCHER_PATH, *argv[start:]]


def _stale_image(result_stderr: bytes, exit_code: int | None) -> bool:
    """The interpreter could not open the launcher: an execution image older than the capture."""
    return exit_code == 2 and f"can't open file '{LAUNCHER_PATH}'".encode() in result_stderr


def _container_env(
    argv: Sequence[str], env: Mapping[str, str], work: Path, dependency_dir: str | None
) -> dict[str, str]:
    merged = {**_FIXED_ENV, **env}
    if _runs_pytest(argv):
        # After the profile env, so a command cannot turn plugin autoload back on or choose
        # which plugins load.
        merged.update(pytest_env(work, dependency_dir))
    return merged


Clock = Callable[[], datetime]
META_SCHEMA_VERSION = 2
META_CREATING = "CREATING"  # meta.json written, baseline not copied yet
QUARANTINE_DIR = ".quarantine"  # <root>/.quarantine/<ws id> (+ <ws id>.json reason file)
REAPING_DIR = ".reaping"  # <root>/.reaping/<ws id>: claimed for deletion by one reaper
ROOT_LABEL = "aica.root"  # containers of this workspace root (orphan reaping)
DEFAULT_REAP_POLICY = ReapPolicy(
    grace_seconds=900, ambiguous_after_seconds=7200 + 900, quarantine_retention_seconds=604_800
)


def workspace_root_label(root: Path) -> str:
    """A stable label value for one workspace root (no path in the label itself)."""
    return hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:16]


def _lexists(path: Path) -> bool:
    return os.path.lexists(path)


def _workspace_dirs(attempt_dir: Path) -> list[Path]:
    """The ws_<hex> directories directly inside a real (not symlinked) attempt directory; anything
    else is never ours and is ignored, never followed."""
    if attempt_dir.is_symlink() or not attempt_dir.is_dir():
        return []
    return [
        entry
        for entry in sorted(attempt_dir.iterdir())
        if not entry.is_symlink() and entry.is_dir() and _WORKSPACE_ID.fullmatch(entry.name)
    ]


def _uuid_or_none(value: object) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value)) if value else None
    except ValueError:
        return None


def _ids(handle: WorkspaceHandle) -> dict[str, str]:
    claim = current_claim()
    ids = {"workspace_id": handle.id, "attempt_id": str(handle.attempt_id)}
    if claim is not None:
        ids["job_id"] = str(claim.job_id)
    return ids


@dataclass(frozen=True)
class ContainerLimits:
    memory_mb: int = 512
    cpus: float = 1.0
    pids: int = 128
    tmpfs_mb: int = 64
    max_output_bytes: int = 262_144
    max_workspace_bytes: int = 50 * 1024 * 1024  # total bytes on disk of the writable tree
    max_files: int = 5_000  # regular files in a manifest (the baseline and the final tree)
    max_file_bytes: int = 1_048_576
    nofile: int = 1024
    max_entries: int = 100_000  # files + directories in the writable tree while commands run
    min_free_bytes: int = 64 * 1024 * 1024  # free space floor of the workspace filesystem
    monitor_interval_seconds: float = 1.0
    monitor_stall_seconds: float = 30.0  # no completed scan within this long: fail closed
    file_size_bytes: int | None = None  # --ulimit fsize (one file); None: max_workspace_bytes

    @property
    def quota(self) -> WorkspaceQuota:
        return WorkspaceQuota(
            max_bytes=self.max_workspace_bytes,
            max_entries=self.max_entries,
            min_free_bytes=self.min_free_bytes,
            interval_seconds=self.monitor_interval_seconds,
            stall_seconds=self.monitor_stall_seconds,
        )


def _mkdir_or_disk(path: Path, *, exist_ok: bool = True) -> None:
    """Create a workspace directory. A full disk is a runtime error, not a successful workspace."""
    try:
        path.mkdir(mode=0o700, exist_ok=exist_ok)
    except OSError as exc:
        if exc.errno == errno.ENOSPC:
            raise e.WorkspaceRuntimeError("disk_exhausted") from None
        raise


class DockerWorkspaceRuntime:
    def __init__(
        self,
        *,
        root: Path,
        images: Mapping[str, str],
        policy: CommandPolicy,
        limits: ContainerLimits | None = None,
        runner: ProcessRunner | None = None,
        docker_binary: str = "docker",
        uid: int | None = None,
        gid: int | None = None,
        clock: Clock = lambda: datetime.now(UTC),
        dependency_root: Path | None = None,
    ) -> None:
        self._dependency_root = dependency_root.resolve() if dependency_root else None
        self._uid = os.getuid() if uid is None else uid
        self._gid = os.getgid() if gid is None else gid
        if self._uid == 0:
            raise e.WorkspaceRuntimeError("refusing_to_run_as_root")
        for image in images.values():
            if not _IMAGE.fullmatch(image):
                raise e.WorkspaceRuntimeError("image_name_invalid")
        try:
            self._root = ensure_private_root(root, setting="WORKSPACE_ROOT")
        except ArtifactStorageError as exc:
            raise e.WorkspaceRuntimeError(str(exc)) from exc
        if not _SAFE_MOUNT_PATH.fullmatch(str(self._root)):
            raise e.WorkspaceRuntimeError("workspace_root_characters_unsupported")
        self._images = dict(images)
        self._policy = policy
        self._limits = limits or ContainerLimits()
        self._runner = runner or SubprocessRunner()
        self._docker = docker_binary
        self._clock = clock
        self._root_label: str | None = workspace_root_label(self._root)

    # ----- locations (derived from UUIDs only) --------------------------------------------
    def _attempt_dir(self, attempt_id: uuid.UUID) -> Path:
        return self._root / str(uuid.UUID(str(attempt_id)))

    def _dir(self, handle: WorkspaceHandle) -> Path:
        """<root>/<attempt-uuid>/<workspace-id>. The attempt directory is a stable parent that is
        never deleted and recreated, and every workspace gets a new name beneath it: Docker
        Desktop's file sharing can keep a stale entry for a path that was deleted and recreated,
        after which the daemon refuses to bind-mount it ("bind source path does not exist")."""
        if not _WORKSPACE_ID.fullmatch(handle.id):
            raise e.WorkspaceNotFoundError
        return self._attempt_dir(handle.attempt_id) / handle.id

    def tree_path(self, handle: WorkspaceHandle, tree: Tree = "work") -> Path:
        """Host path of a workspace tree (validated handle); used to mount it into a sandbox."""
        return self._tree(handle, tree)

    def _tree(self, handle: WorkspaceHandle, tree: Tree) -> Path:
        base = self._dir(handle)
        if handle.status is not WorkspaceStatus.ACTIVE or not base.is_dir() or base.is_symlink():
            raise e.WorkspaceNotFoundError
        meta = self._read_meta(base)
        if meta.get("id") != handle.id:
            raise e.WorkspaceNotFoundError  # a stale or forged handle
        return base / tree

    @staticmethod
    def _read_meta(base: Path) -> dict[str, Any]:
        try:
            return dict(json.loads(fs.read_file(base, "meta.json", 65_536)))
        except (OSError, ValueError, e.WorkspaceError) as exc:
            raise e.WorkspaceNotFoundError from exc

    # ----- lifecycle ----------------------------------------------------------------------
    def _dependency_dir(self, value: str | None) -> str | None:
        """Only a bundle directory under the configured dependency root may be mounted."""
        if value is None:
            return None
        path = Path(value).resolve()
        root = self._dependency_root
        if (
            root is None
            or not path.is_relative_to(root)
            or not path.is_dir()
            or not _SAFE_MOUNT_PATH.fullmatch(str(path))
        ):
            raise e.WorkspaceRuntimeError(DependencyFailureCode.DIR_NOT_ALLOWED)
        return str(path)

    async def _require_free_space(self) -> None:
        """Refuse a new workspace when the workspace filesystem is below its free-space floor."""
        free = await asyncio.to_thread(fs.free_bytes, self._root)
        if free < self._limits.min_free_bytes:
            _log.warning(
                "workspace_limit_exceeded", code=e.WorkspaceDiskSpaceLowError.code,
                reason="free_space", limit=self._limits.min_free_bytes, measured=free,
            )  # fmt: skip
            raise e.WorkspaceDiskSpaceLowError

    async def create(self, spec: WorkspaceSpec, baseline: BaselineSource) -> WorkspaceHandle:
        """Create a workspace. meta.json is written FIRST and atomically (so a crash leaves either
        nothing, or a directory whose meta.json names its attempt, job and lease owner), then the
        baseline is copied, then meta.json is replaced with the ACTIVE record."""
        dependency_dir = self._dependency_dir(spec.dependency_dir)
        attempt_dir = self._attempt_dir(spec.attempt_id)
        if attempt_dir.is_symlink():
            raise e.WorkspaceExistsError
        _mkdir_or_disk(attempt_dir)
        if any(attempt_dir.iterdir()):  # one workspace per attempt at a time
            raise e.WorkspaceExistsError
        await self._require_free_space()
        workspace_id = f"ws_{uuid.uuid4().hex}"
        base = attempt_dir / workspace_id
        _mkdir_or_disk(base, exist_ok=False)
        claim = current_claim()
        created_at = self._clock()
        meta: dict[str, Any] = {
            "schema_version": META_SCHEMA_VERSION,
            "id": workspace_id,
            "request_id": str(spec.request_id),
            "attempt_id": str(spec.attempt_id),
            "repository_id": str(spec.repository_id),
            "profile_version_id": str(spec.profile_version_id),
            "base_commit_sha": spec.base_commit_sha,
            "baseline_tree_hash": None,
            "created_at": created_at.isoformat(),
            "status": META_CREATING,
            "dependency_dir": dependency_dir,
            "job_id": str(claim.job_id) if claim else None,
            "lease_owner": claim.owner if claim else None,
            "owner_host": _OWNER_HOST,
            "owner_pid": os.getpid(),
        }
        try:
            await asyncio.to_thread(self._write_meta, base, meta)
            (base / "baseline").mkdir(mode=0o700)
            (base / "work").mkdir(mode=0o700)
            count = total = 0
            async for item in baseline.files():
                await self._copy_in(base, item)
                count += 1
                total += len(item.content)
                if count > self._limits.max_files or total > self._limits.max_workspace_bytes:
                    raise e.WorkspaceLimitError
            manifest = await asyncio.to_thread(
                fs.manifest,
                base / "baseline",
                max_entries=self._limits.max_files,
                max_bytes=self._limits.max_workspace_bytes,
            )
            handle = WorkspaceHandle(
                id=workspace_id,
                request_id=spec.request_id,
                attempt_id=spec.attempt_id,
                repository_id=spec.repository_id,
                profile_version_id=spec.profile_version_id,
                base_commit_sha=spec.base_commit_sha,
                baseline_tree_hash=manifest.tree_hash,
                created_at=created_at,
                dependency_dir=dependency_dir,
            )
            meta.update(baseline_tree_hash=handle.baseline_tree_hash, status=handle.status.value)
            await asyncio.to_thread(self._write_meta, base, meta)
        except OSError as exc:
            await asyncio.to_thread(fs.remove_tree, base)
            if exc.errno == errno.ENOSPC:
                raise e.WorkspaceRuntimeError("disk_exhausted") from None
            raise
        except BaseException:
            await asyncio.to_thread(fs.remove_tree, base)
            raise
        _log.info(
            "workspace_created",
            workspace_id=handle.id,
            attempt_id=str(spec.attempt_id),
            job_id=meta["job_id"],
            files=count,
            bytes=total,
            baseline_tree_hash=handle.baseline_tree_hash,
        )
        return handle

    @staticmethod
    def _write_meta(base: Path, meta: Mapping[str, Any]) -> None:
        fs.write_atomic(base, "meta.json", json.dumps(meta, sort_keys=True).encode())

    async def _copy_in(self, base: Path, item: BaselineFile) -> None:
        for tree in ("baseline", "work"):
            await asyncio.to_thread(
                fs.write_file,
                base / tree,
                item.path,
                item.content,
                create=True,
                executable=item.executable,
            )

    async def destroy(self, handle: WorkspaceHandle) -> CleanupResult:
        """Kill the workspace's containers and confirm none is left, then delete its directory and
        verify it is gone. When Docker cannot confirm the containers are gone nothing is deleted
        (not clean, retried later). A directory that cannot be deleted is moved to the quarantine
        and reported as NOT removed. Idempotent: a second call finds nothing and changes nothing."""
        base = self._dir(handle)
        removed, available = await self._remove_containers(handle.id)
        if available and await self._containers(handle.id) != []:
            available = False  # `rm -f` did not take (or Docker stopped answering)
        if not available:
            # Never delete (or unlock) a tree a container may still write into: leave it for the
            # next destroy, the same attempt's next run or the reaper, which confirm first.
            result = CleanupResult(False, removed, False, False)
            _log.warning(
                "workspace_destroyed", workspace_id=handle.id, attempt_id=str(handle.attempt_id),
                directory_removed=False, quarantined=False, containers_removed=removed,
                runtime_available=False, reason="containers_not_confirmed_gone",
            )  # fmt: skip
            return result
        gone, quarantined = await self._delete_dir(
            base, handle.id, unlock=True, attempt_id=str(handle.attempt_id)
        )
        if gone:
            ARBITER.release(base / "work")  # a floor stop of this workspace is over
        result = CleanupResult(gone, removed, available, quarantined)
        log = _log.info if result.clean else _log.warning
        log(
            "workspace_destroyed",
            workspace_id=handle.id,
            attempt_id=str(handle.attempt_id),
            directory_removed=gone,
            quarantined=quarantined,
            containers_removed=removed,
            runtime_available=available,
        )
        return result

    async def _delete_dir(
        self,
        base: Path,
        workspace_id: str,
        *,
        unlock: bool,
        attempt_id: str | None = None,
        reason: str = "delete_failed",
    ) -> tuple[bool, bool]:
        """(removed, quarantined) for one workspace directory."""
        if not _lexists(base):
            return not self._quarantined(workspace_id), self._quarantined(workspace_id)
        gone = await asyncio.to_thread(fs.remove_tree, base, unlock=unlock)
        if gone:
            return True, False
        quarantined = await asyncio.to_thread(
            self._quarantine, base, workspace_id, attempt_id, None, reason
        )
        return False, quarantined

    async def destroy_attempt_workspaces(self, attempt_id: uuid.UUID) -> int:
        """Crash recovery: remove the workspaces (and containers) a previous run of the SAME
        attempt left behind, with or without a readable meta.json. The caller holds the job's lease
        now, so the previous holder's lease has expired; its containers are killed and confirmed
        gone before anything is deleted (if the container runtime cannot confirm that, nothing is
        deleted and the step fails). Returns the number destroyed."""
        attempt_dir = self._attempt_dir(attempt_id)
        if not attempt_dir.is_dir() or attempt_dir.is_symlink():
            return 0
        destroyed = 0
        for entry in sorted(attempt_dir.iterdir()):
            if entry.is_symlink() or not entry.is_dir() or not _WORKSPACE_ID.fullmatch(entry.name):
                continue
            _, available = await self._remove_containers(entry.name)
            if not available or await self._containers(entry.name) != []:
                raise e.WorkspaceRuntimeError("docker_unavailable")
            gone, quarantined = await self._delete_dir(
                entry, entry.name, unlock=True, attempt_id=str(attempt_id)
            )
            destroyed += 1
            _log.info(
                "stale_workspace_destroyed", workspace_id=entry.name, attempt_id=str(attempt_id),
                directory_removed=gone, quarantined=quarantined,
            )  # fmt: skip
        return destroyed

    def _valid_meta(self, entry: Path, attempt_id: uuid.UUID) -> dict[str, Any] | None:
        """The workspace's meta.json when it is readable and names exactly this directory."""
        try:
            meta = self._read_meta(entry)
        except e.WorkspaceError:
            return None
        if str(meta.get("id")) != entry.name or str(meta.get("attempt_id")) != str(attempt_id):
            return None  # a copied or forged meta.json: never act on another workspace's behalf
        return meta

    def _handle_from_dir(self, entry: Path) -> WorkspaceHandle | None:
        if entry.is_symlink() or not entry.is_dir() or not _WORKSPACE_ID.fullmatch(entry.name):
            return None
        try:
            meta = self._read_meta(entry)
            attempt_id = uuid.UUID(meta["attempt_id"])
            if str(meta["id"]) != entry.name or str(attempt_id) != entry.parent.name:
                return None  # a copied or forged meta.json: never act on another workspace
            if meta.get("status", WorkspaceStatus.ACTIVE.value) != WorkspaceStatus.ACTIVE.value:
                return None
            return WorkspaceHandle(
                id=str(meta["id"]),
                request_id=uuid.UUID(meta["request_id"]),
                attempt_id=attempt_id,
                repository_id=uuid.UUID(meta["repository_id"]),
                profile_version_id=uuid.UUID(meta["profile_version_id"]),
                base_commit_sha=str(meta["base_commit_sha"]),
                baseline_tree_hash=str(meta["baseline_tree_hash"]),
                created_at=datetime.fromisoformat(str(meta["created_at"])),
            )
        except (e.WorkspaceError, KeyError, ValueError, TypeError):
            return None

    # ----- reaper ---------------------------------------------------------------------------
    @property
    def _quarantine_root(self) -> Path:
        return self._root / QUARANTINE_DIR

    @property
    def _reaping_root(self) -> Path:
        return self._root / REAPING_DIR

    def _quarantined(self, workspace_id: str) -> bool:
        root = self._quarantine_root
        return (root / workspace_id).is_dir() or any(root.glob(f"{workspace_id}.[0-9]*[0-9]"))

    def _private_dir(self, path: Path) -> Path:
        path.mkdir(mode=0o700, exist_ok=True)
        if path.is_symlink() or not path.is_dir():
            raise e.WorkspaceRuntimeError("workspace_root_entry_unsafe")
        return path

    def _quarantine(
        self,
        path: Path,
        workspace_id: str,
        attempt_id: str | None,
        job_id: str | None,
        reason: str,
    ) -> bool:
        """Move a workspace directory aside, atomically (same filesystem rename), with a small
        reason file next to it. False when it could not be moved (it stays where it is)."""
        try:
            root = self._private_dir(self._quarantine_root)
            target = root / workspace_id
            if os.path.lexists(target):  # quarantined before: keep both, never fail forever
                target = root / f"{workspace_id}.{int(self._clock().timestamp())}"
                if os.path.lexists(target):
                    return False
            record = {
                "workspace_id": workspace_id,
                "attempt_id": attempt_id,
                "job_id": job_id,
                "reason": reason,
                "quarantined_at": self._clock().isoformat(),
            }
            fs.write_atomic(root, f"{target.name}.json", json.dumps(record).encode())
            try:
                os.rename(path, target)
            except OSError:
                with contextlib.suppress(OSError):
                    (root / f"{target.name}.json").unlink()
                raise
        except (OSError, e.WorkspaceError) as exc:
            _log.error(
                "workspace_quarantine_failed", workspace_id=workspace_id, attempt_id=attempt_id,
                reason=reason, error=type(exc).__name__,
            )  # fmt: skip
            return False
        _log.warning(
            "workspace_quarantined", workspace_id=workspace_id, attempt_id=attempt_id,
            job_id=job_id, reason=reason,
        )  # fmt: skip
        return True

    def _age_seconds(self, entry: Path) -> float:
        """Seconds since the newest mtime of the workspace directory, its work tree root and its
        meta.json (supporting evidence only)."""
        newest = 0.0
        for path in (entry, entry / "work", entry / "meta.json"):
            with contextlib.suppress(OSError):
                newest = max(newest, os.lstat(path).st_mtime)
        return self._clock().timestamp() - newest

    async def _owner_state(
        self, ownership: OwnershipReader | None, attempt_id: uuid.UUID, job_id: uuid.UUID | None
    ) -> OwnerState | None:
        if ownership is None:
            return None
        try:
            return await ownership.owner_state(attempt_id, job_id)
        except Exception as exc:  # fail closed: an unreadable state never deletes anything
            _log.warning(
                "workspace_reaper_state_unavailable", attempt_id=str(attempt_id),
                job_id=str(job_id) if job_id else None, error=type(exc).__name__,
            )  # fmt: skip
            return None

    async def reap_stale_workspaces(
        self, ownership: OwnershipReader | None = None, policy: ReapPolicy | None = None
    ) -> int:
        """One reaper pass (worker start-up and every maintenance round). Decides every workspace
        under the root from authoritative state (`application/workspaces/reaper.py`), retries
        interrupted deletions, ages out the quarantine and removes stopped sandbox containers
        whose workspace is gone. Without `ownership` every workspace is SKIP. One failing entry
        never stops the pass. Returns the number of workspaces removed."""
        policy = policy or DEFAULT_REAP_POLICY
        removed = 0
        # The cheap sweeps first, then the attempt directories in a random order: a pass cut off
        # by its time budget does not always end on the same entries (no starvation).
        for step in (self._sweep_reaping, self._sweep_quarantine):
            try:
                removed += await step(ownership, policy)
            except Exception as exc:
                _log.warning("workspace_reaper_entry_failed", error=type(exc).__name__)
        try:
            await self._reap_orphan_containers()
        except Exception as exc:
            _log.warning("workspace_reaper_entry_failed", error=type(exc).__name__)
        try:
            attempt_dirs = list(self._root.iterdir())
        except OSError as exc:
            _log.warning("workspace_reaper_failed", error=type(exc).__name__)
            return removed
        random.shuffle(attempt_dirs)
        for attempt_dir in attempt_dirs:
            try:
                removed += await self._reap_attempt_dir(attempt_dir, ownership, policy)
            except Exception as exc:  # e.g. the directory vanished mid-scan
                _log.warning("workspace_reaper_entry_failed", error=type(exc).__name__)
        if removed:
            _log.info("orphan_workspaces_reaped", count=removed)
        return removed

    async def _reap_attempt_dir(
        self, attempt_dir: Path, ownership: OwnershipReader | None, policy: ReapPolicy
    ) -> int:
        try:
            attempt_id = uuid.UUID(attempt_dir.name)
        except ValueError:
            return 0
        if str(attempt_id) != attempt_dir.name:
            return 0
        removed = 0
        for entry in _workspace_dirs(attempt_dir):
            try:
                removed += await self._reap_one(attempt_id, entry, ownership, policy)
            except Exception as exc:
                _log.warning(
                    "workspace_reaper_entry_failed", workspace_id=entry.name,
                    attempt_id=str(attempt_id), error=type(exc).__name__,
                )  # fmt: skip
        return removed

    async def _decide(
        self,
        attempt_id: uuid.UUID,
        entry: Path,
        ownership: OwnershipReader | None,
        policy: ReapPolicy,
    ) -> tuple[ReapDecision, str, uuid.UUID | None, Evidence]:
        meta = self._valid_meta(entry, attempt_id)
        job_id = _uuid_or_none(meta.get("job_id")) if meta else None
        running = await self._containers(entry.name, running=True)
        evidence = Evidence(
            meta_valid=meta is not None,
            containers_running=None if running is None else bool(running),
            age_seconds=self._age_seconds(entry),
        )
        state = await self._owner_state(ownership, attempt_id, job_id)
        decision, reason = decide(evidence, state, self._clock(), policy)
        return decision, reason, job_id, evidence

    async def _reap_one(
        self,
        attempt_id: uuid.UUID,
        entry: Path,
        ownership: OwnershipReader | None,
        policy: ReapPolicy,
    ) -> int:
        decision, reason, job_id, evidence = await self._decide(
            attempt_id, entry, ownership, policy
        )
        ids = {
            "workspace_id": entry.name,
            "attempt_id": str(attempt_id),
            "job_id": str(job_id) if job_id else None,
        }
        _log.info(
            "workspace_reaper_decision", **ids, decision=decision.value, reason=reason,
            meta_valid=evidence.meta_valid, containers_running=evidence.containers_running,
            age_seconds=int(evidence.age_seconds),
        )  # fmt: skip
        if decision is ReapDecision.QUARANTINE:
            await asyncio.to_thread(
                self._quarantine, entry, entry.name, str(attempt_id), ids["job_id"], reason
            )
            return 0
        if decision is not ReapDecision.REMOVE:
            return 0
        # Kill its containers and confirm none is left, then decide again with fresh state just
        # before the claim: a worker may have taken the job meanwhile.
        _, available = await self._remove_containers(entry.name)
        if not available or await self._containers(entry.name) != []:
            _log.warning("workspace_reaper_decision", **ids, decision="skip",
                         reason="containers_not_confirmed_gone")  # fmt: skip
            return 0
        again, why, _, _ = await self._decide(attempt_id, entry, ownership, policy)
        if again is not ReapDecision.REMOVE:
            _log.info("workspace_reaper_decision", **ids, decision=again.value, reason=why,
                      recheck=True)  # fmt: skip
            return 0
        stamp = int(self._clock().timestamp())
        claim = self._private_dir(self._reaping_root) / f"{entry.name}.{stamp}.{attempt_id}"
        try:
            os.rename(entry, claim)  # the atomic claim: one reaper (or none) gets it
        except OSError:
            _log.info("workspace_reaper_decision", **ids, decision="skip", reason="claim_lost")
            return 0
        gone, quarantined = await self._delete_dir(
            claim, entry.name, unlock=True, attempt_id=str(attempt_id)
        )
        _log.info(
            "workspace_cleanup", **ids, reason=reason, directory_removed=gone,
            quarantined=quarantined,
        )  # fmt: skip
        return 1 if gone else 0

    async def _sweep_reaping(self, _ownership: OwnershipReader | None, policy: ReapPolicy) -> int:
        """Finish deletions an earlier pass claimed but did not complete (a crash, a failure)."""
        root = self._reaping_root
        if not root.is_dir() or root.is_symlink():
            return 0
        removed = 0
        now = self._clock().timestamp()
        for entry in sorted(root.iterdir()):
            match = _CLAIM.fullmatch(entry.name)
            if entry.is_symlink() or match is None:
                continue
            if now - int(match.group(2)) < policy.grace_seconds:
                continue  # claimed recently: another pass may be deleting it right now
            workspace_id, attempt = match.group(1), match.group(3)
            gone, quarantined = await self._delete_dir(
                entry, workspace_id, unlock=True, attempt_id=attempt
            )
            removed += int(gone)
            _log.info("workspace_cleanup", workspace_id=workspace_id, reason="claimed_earlier",
                      directory_removed=gone, quarantined=quarantined)  # fmt: skip
        return removed

    async def _sweep_quarantine(self, ownership: OwnershipReader | None, policy: ReapPolicy) -> int:
        """Delete quarantined workspaces past the retention period whose owner is now provably
        gone (attempt terminal or job lease released). Everything else stays for an operator."""
        root = self._quarantine_root
        if not root.is_dir() or root.is_symlink():
            return 0
        removed = 0
        for entry in sorted(root.iterdir()):
            if entry.is_symlink() or not entry.is_dir() or not _QUARANTINED.fullmatch(entry.name):
                continue
            try:
                record = json.loads(fs.read_file(root, f"{entry.name}.json", 4096))
                attempt_id = uuid.UUID(str(record["attempt_id"]))
                job_id = _uuid_or_none(record.get("job_id"))
                since = datetime.fromisoformat(str(record["quarantined_at"]))
            except (OSError, ValueError, KeyError, TypeError, e.WorkspaceError):
                _log.warning("workspace_quarantine_kept", workspace_id=entry.name,
                             reason="reason_file_unreadable")  # fmt: skip
                continue
            if (self._clock() - since).total_seconds() < policy.quarantine_retention_seconds:
                continue
            workspace_id = entry.name.split(".", 1)[0]  # a suffixed entry is still that workspace
            running = await self._containers(workspace_id, running=True)
            state = await self._owner_state(ownership, attempt_id, job_id)
            if running != [] or not quarantine_removable(state):
                _log.info("workspace_quarantine_kept", workspace_id=entry.name,
                          attempt_id=str(attempt_id), reason="owner_not_provably_gone")  # fmt: skip
                continue
            await self._remove_containers(workspace_id)
            if await asyncio.to_thread(fs.remove_tree, entry):
                with contextlib.suppress(OSError):
                    (root / f"{entry.name}.json").unlink()
                removed += 1
                _log.info("workspace_quarantine_released", workspace_id=entry.name,
                          attempt_id=str(attempt_id))  # fmt: skip
        return removed

    async def _reap_orphan_containers(self) -> int:
        """Remove STOPPED containers of this workspace root whose workspace directory is gone
        (a sandbox runs without --rm; a hard-killed worker leaves it behind). Only containers
        labelled with this root's label are considered; running ones are left to the decision
        above (they end with the sandbox lifetime)."""
        if self._root_label is None:
            return 0
        code, out = await self._docker_call(
            "ps", "-a",
            "--filter", f"label={ROOT_LABEL}={self._root_label}",
            "--filter", "status=exited", "--filter", "status=created", "--filter", "status=dead",
            "--format", '{{.ID}}\t{{.Label "aica.attempt"}}\t{{.Label "aica.workspace"}}',
        )  # fmt: skip
        if code != 0:
            return 0
        orphans: list[str] = []
        for line in out.decode(errors="replace").splitlines():
            parts = line.split("\t")
            if len(parts) != 3 or not re.fullmatch(r"[0-9a-f]{6,64}", parts[0]):
                continue
            cid, attempt, workspace = parts
            if not _WORKSPACE_ID.fullmatch(workspace):
                continue
            claimed = self._reaping_root.glob(f"{workspace}.*")
            if (
                _lexists(self._root / attempt / workspace)
                or any(True for _ in claimed)
                or self._quarantined(workspace)
            ):
                continue
            orphans.append(cid)
        if orphans:
            await self._docker_call("rm", "-f", *orphans)
            _log.info("orphan_sandbox_containers_removed", count=len(orphans))
        return len(orphans)

    # ----- limits ---------------------------------------------------------------------------
    @asynccontextmanager
    async def watch(
        self, handle: WorkspaceHandle, sandbox: Any = None
    ) -> AsyncIterator[WorkspaceMonitor]:
        """Monitor the workspace's writable tree for as long as the block runs (the sandbox's whole
        life). A breach kills every container of the workspace (by its label), marks the sandbox
        and sets `monitor.breached` (see `WorkspaceMonitor.guard`)."""
        work = self._tree(handle, "work")

        async def kill(breach: LimitBreach) -> None:
            mark = getattr(sandbox, "mark_breach", None)
            if callable(mark):
                mark(breach)
            await self._remove_containers(handle.id)

        monitor = WorkspaceMonitor(work, self._limits.quota, on_breach=kill, ids=_ids(handle))
        bind = getattr(sandbox, "bind_monitor", None)
        if callable(bind):
            bind(monitor.report_threadsafe)
        async with monitor:
            yield monitor

    # ----- files ---------------------------------------------------------------------------
    async def manifest(self, handle: WorkspaceHandle, tree: Tree = "work") -> TreeManifest:
        return await asyncio.to_thread(
            fs.manifest,
            self._tree(handle, tree),
            max_entries=self._limits.max_files,
            max_bytes=self._limits.max_workspace_bytes,
        )

    async def read_file(
        self, handle: WorkspaceHandle, path: str, *, tree: Tree = "work", max_bytes: int = 262_144
    ) -> bytes:
        return await asyncio.to_thread(fs.read_file, self._tree(handle, tree), path, max_bytes)

    async def apply_changes(
        self, handle: WorkspaceHandle, changes: Sequence[FileChange], limits: ChangeLimits
    ) -> None:
        work = self._tree(handle, "work")
        await asyncio.to_thread(self._validate_changes, work, changes, limits)
        for change in changes:
            if change.op is ChangeOp.DELETE:
                await asyncio.to_thread(fs.delete_file, work, change.path)
            else:
                assert change.content is not None  # noqa: S101 - validated above
                await asyncio.to_thread(
                    fs.write_file,
                    work,
                    change.path,
                    change.content,
                    create=change.op is ChangeOp.CREATE,
                )

    @staticmethod
    def _validate_changes(work: Path, changes: Sequence[FileChange], limits: ChangeLimits) -> None:
        if not changes or len(changes) > limits.max_files:
            raise e.InvalidChangeError("change_count_out_of_range")
        seen: set[str] = set()
        total = 0
        for change in changes:
            path = validate_relative_path(change.path)
            if path in seen:
                raise e.InvalidChangeError("duplicate_path")
            seen.add(path)
            if is_protected(path):
                raise e.ProtectedPathError
            present = fs.exists_regular(work, path)
            if change.op is ChangeOp.CREATE and present:
                raise e.InvalidChangeError("path_already_exists")
            if change.op in {ChangeOp.MODIFY, ChangeOp.DELETE} and not present:
                raise e.InvalidChangeError("path_missing")
            if change.op is ChangeOp.DELETE:
                if change.content is not None:
                    raise e.InvalidChangeError("delete_has_content")
                continue
            if change.content is None:
                raise e.InvalidChangeError("content_required")
            if len(change.content) > limits.max_file_bytes:
                raise e.WorkspaceLimitError
            if b"\x00" in change.content:
                raise e.InvalidChangeError("binary_content_not_allowed")
            total += len(change.content)
            if total > limits.max_total_bytes:
                raise e.WorkspaceLimitError

    async def reset_work(self, handle: WorkspaceHandle) -> None:
        base = self._dir(handle)
        work = self._tree(handle, "work")
        await asyncio.to_thread(
            _empty_directory, work
        )  # keep the directory itself (same mount path)
        baseline = base / "baseline"
        manifest = await self.manifest(handle, "baseline")
        for entry in manifest.entries:
            data = await asyncio.to_thread(fs.read_file, baseline, entry.path, entry.size + 1)
            await asyncio.to_thread(
                fs.write_file,
                base / "work",
                entry.path,
                data,
                create=True,
                executable=entry.executable,
            )

    # ----- commands ------------------------------------------------------------------------
    async def run_command(
        self,
        handle: WorkspaceHandle,
        command: ApprovedCommand,
        *,
        capture: ResultCapture | None = None,
    ) -> CommandResult:
        """Re-check the policy now; refuse anything that needs the network; then run. With
        `capture` a pytest command runs through the image's result launcher (the approved argv's
        pytest arguments unchanged, the request on stdin); anything else cannot be captured."""
        findings = self._policy.check(
            field_path=f"commands.{command.command_id}",
            family=command.family,
            kind=command.kind,
            argv=command.argv,
            cwd=command.cwd,
            timeout_seconds=command.timeout_seconds,
            env=command.env,
            network_requested=command.network_requested,
        )
        if findings or command.network_requested:
            return self._blocked(command.command_id, "command_rejected_by_policy")
        image = self._images.get(command.family)
        if image is None:
            return self._blocked(command.command_id, "no_image_for_toolchain")
        if capture is not None and _launcher_argv(command.argv) is None:
            return self._blocked(command.command_id, "test_result_unsupported_runner")
        return await self._execute(
            handle,
            command_id=command.command_id,
            image=image,
            argv=command.argv,
            cwd=command.cwd,
            deadline_seconds=command.timeout_seconds,
            env=command.env,
            capture=capture,
        )

    @staticmethod
    def _blocked(command_id: str, reason: str) -> CommandResult:
        return CommandResult(command_id, CommandStatus.BLOCKED, None, b"", b"", False, 0, reason)

    async def _execute(
        self,
        handle: WorkspaceHandle,
        *,
        command_id: str,
        image: str,
        argv: Sequence[str],
        cwd: str,
        deadline_seconds: float,
        env: Mapping[str, str],
        capture: ResultCapture | None = None,
    ) -> CommandResult:
        """Run one container. Internal: callers outside this class go through `run_command`
        (only the Docker security tests call this directly, to probe the sandbox itself)."""
        work = self._tree(handle, "work")
        if not _IMAGE.fullmatch(image):
            raise e.WorkspaceRuntimeError("image_name_invalid")
        name = f"aica-{str(handle.attempt_id)[:8]}-{uuid.uuid4().hex[:10]}"
        run_argv = _launcher_argv(argv) if capture is not None else None
        cli = self._docker_run_argv(handle, name, image, work, argv, cwd, env, run_argv=run_argv)
        stdin = None
        if capture is not None:
            request = {
                "nonce": capture.nonce,
                "focus": list(capture.focus),
                "collect_only": capture.collect_only,
                "workspace": "/workspace",
                # "python -m pytest" puts the working directory first on sys.path; the console
                # script "pytest" does not
                "module": PurePosixPath(argv[0]).name not in {"pytest", "py.test"},
            }
            stdin = json.dumps(request, separators=(",", ":")).encode() + b"\n"
        started = time.perf_counter()

        async def kill(_breach: LimitBreach) -> None:
            await self._remove_named(name)

        # The workspace is measured while the command runs and once more after it (same
        # measurement); a breach kills this command's container at once.
        monitor = WorkspaceMonitor(
            work, self._limits.quota, on_breach=kill, ids={**_ids(handle), "container": name}
        )
        async with monitor:
            try:
                if stdin is None:
                    result = await self._runner.run(
                        cli, deadline=deadline_seconds, max_output=self._limits.max_output_bytes
                    )  # on expiry the container is removed by name below
                else:
                    capturing = cast("StdinProcessRunner", self._runner)
                    result = await capturing.run(
                        cli,
                        deadline=deadline_seconds,
                        max_output=self._limits.max_output_bytes,
                        stdin=stdin,
                        tail=CAPTURE_TAIL_BYTES,
                    )
            except asyncio.CancelledError:
                await asyncio.shield(self._remove_named(name))
                raise
            except OSError as exc:
                raise e.WorkspaceRuntimeError("docker_unavailable") from exc
        ms = int((time.perf_counter() - started) * 1000)
        await self._remove_named(name)  # --rm normally did it; this covers every other path
        breach = monitor.breach or await monitor.check()

        def finish(status: CommandStatus, reason: str | None = None) -> CommandResult:
            return CommandResult(
                command_id,
                status,
                result.exit_code,
                result.stdout,
                result.stderr,
                result.truncated,
                ms,
                reason,
                result.stdout_tail,
                name,
                result.stdout_truncated,
                result.stdout_bytes,
            )

        if breach is not None:
            return finish(CommandStatus.ERROR, breach.code)
        if result.timed_out:
            return finish(CommandStatus.TIMED_OUT, "command_timeout")
        if result.exit_code in _DOCKER_FAILURE_CODES:
            if _image_missing(result.stderr):  # --pull never: the image was never built here
                _log.error("execution_image_missing", image=image, remedy=IMAGE_BUILD_HINT)
                return finish(CommandStatus.ERROR, "execution_image_missing")
            return finish(CommandStatus.ERROR, "container_start_failed")
        if result.exit_code == _COMMAND_NOT_FOUND:
            return finish(CommandStatus.ERROR, "command_not_found")
        if capture is not None and _stale_image(result.stderr, result.exit_code):
            _log.error("execution_image_outdated", image=image, remedy=IMAGE_BUILD_HINT)
            return finish(CommandStatus.ERROR, "execution_image_outdated")
        status = CommandStatus.PASSED if result.exit_code == 0 else CommandStatus.FAILED
        _log.info(
            "workspace_command",
            workspace_id=handle.id,
            command_id=command_id,
            status=status.value,
            exit_code=result.exit_code,
            duration_ms=ms,
        )
        return finish(status)

    def _docker_run_argv(
        self,
        handle: WorkspaceHandle,
        name: str,
        image: str,
        work: Path,
        argv: Sequence[str],
        cwd: str,
        env: Mapping[str, str],
        *,
        run_argv: Sequence[str] | None = None,
    ) -> list[str]:
        """The hardened `docker run` command line. `run_argv` (result capture) replaces the
        command; the environment is still derived from the approved `argv`, and the only other
        difference is `--interactive` (stdin carries the capture request)."""
        lim = self._limits
        fsize = lim.file_size_bytes or lim.max_workspace_bytes
        workdir = "/workspace" if cwd == "." else f"/workspace/{validate_relative_path(cwd)}"
        if not _SAFE_MOUNT_PATH.fullmatch(str(work)):
            raise e.WorkspaceRuntimeError("workspace_path_characters_unsupported")
        cli = [
            self._docker,
            "run",
            "--rm",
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
            *(["--label", f"{ROOT_LABEL}={self._root_label}"] if self._root_label else []),
            "--network",
            "none",
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--pids-limit",
            str(lim.pids),
            "--memory",
            f"{lim.memory_mb}m",
            "--memory-swap",
            f"{lim.memory_mb}m",
            "--cpus",
            str(lim.cpus),
            "--ulimit",
            f"nofile={lim.nofile}:{lim.nofile}",
            "--ulimit",
            f"fsize={fsize}:{fsize}",  # one file: a hard kernel bound (the total is monitored)
            "--user",
            f"{self._uid}:{self._gid}",
            "--tmpfs",
            f"/tmp:rw,noexec,nosuid,size={lim.tmpfs_mb}m",  # noqa: S108
            "--mount",
            f"type=bind,src={work},dst=/workspace",
            *dependency_args(handle.dependency_dir),
            "--workdir",
            workdir,
        ]
        for key, value in _container_env(argv, env, work, handle.dependency_dir).items():
            cli += ["--env", f"{key}={value}"]
        if run_argv is not None:
            cli.append("--interactive")
        return [*cli, image, *(run_argv if run_argv is not None else argv)]

    # ----- container housekeeping ---------------------------------------------------------
    async def _docker_call(self, *args: str, deadline: float = 30) -> tuple[int | None, bytes]:
        try:
            res = await self._runner.run(
                [self._docker, *args], deadline=deadline, max_output=65_536
            )
        except OSError:
            return None, b""
        return res.exit_code, res.stdout

    async def _remove_named(self, name: str) -> None:
        await self._docker_call("rm", "-f", name)

    async def _containers(self, workspace_id: str, *, running: bool = False) -> list[str] | None:
        """Ids of the workspace's containers (all, or running only); None when Docker cannot be
        asked."""
        args = ["ps", "-aq", "--filter", f"label=aica.workspace={workspace_id}"]
        if running:
            args += ["--filter", "status=running"]
        code, out = await self._docker_call(*args)
        if code != 0:
            return None
        return [
            line
            for line in out.decode(errors="replace").split()
            if re.fullmatch(r"[0-9a-f]{6,64}", line)
        ]

    async def _remove_containers(self, workspace_id: str) -> tuple[int, bool]:
        ids = await self._containers(workspace_id)
        if ids is None:
            return 0, False
        if ids:
            await self._docker_call("rm", "-f", *ids)
        return len(ids), True

    async def check_ready(self) -> dict[str, bool]:
        """Docker reachable, and each configured image present locally (nothing is pulled)."""
        status = {
            "docker": (await self._docker_call("version", "--format", "{{.Server.Version}}"))[0]
            == 0
        }
        for family, image in sorted(self._images.items()):
            status[f"image:{family}"] = (await self._docker_call("image", "inspect", image))[0] == 0
        return status


IMAGE_BUILD_HINT = "Run: make image-build"  # the one remedy; the sandbox never pulls an image


def _image_missing(stderr: bytes | str) -> bool:
    """docker run --pull never on an absent image: 'No such image' (or 'Unable to find image')."""
    text = stderr.decode(errors="replace") if isinstance(stderr, bytes) else stderr
    low = text.lower()
    return "no such image" in low or "unable to find image" in low


def check_image_present(image: str, docker: str = "docker") -> str:
    """'present', 'outdated' (built before the current test result protocol: its label is not
    TEST_RESULT_PROTOCOL), 'missing' or 'docker_unavailable' for one local image. Never pulls."""
    try:
        done = subprocess.run(  # noqa: S603 - fixed argv; image validated by the caller
            [docker, "image", "inspect", "--format", "{{json .Config.Labels}}", image],
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "docker_unavailable"
    if done.returncode == 0:
        try:
            labels = json.loads(done.stdout or b"null")
        except ValueError:
            labels = None
        found = labels.get(TEST_RESULT_PROTOCOL_LABEL) if isinstance(labels, dict) else None
        return "present" if found == TEST_RESULT_PROTOCOL else "outdated"
    err = done.stderr.lower()
    return "missing" if _image_missing(err) or b"no such object" in err else "docker_unavailable"


def _empty_directory(path: Path) -> None:
    for child in path.iterdir():
        if child.is_symlink() or child.is_file():
            child.unlink()
        else:
            shutil.rmtree(child, ignore_errors=True)


__all__ = [
    "IMAGE_BUILD_HINT",
    "ContainerLimits",
    "DockerWorkspaceRuntime",
    "check_image_present",
]
