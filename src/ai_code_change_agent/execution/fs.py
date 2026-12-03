"""Safe file operations inside one directory tree.

Every operation walks the path one component at a time with `openat`-style calls
(`dir_fd`, `O_NOFOLLOW`, `O_DIRECTORY`), so a symlink planted anywhere on the path is refused
instead of followed, and the final component is opened without following links. Regular files only.
"""

import contextlib
import errno
import hashlib
import os
import shutil
import stat
import uuid
from dataclasses import dataclass
from pathlib import Path

from ai_code_change_agent.application.workspaces.errors import (
    InvalidChangeError,
    UnsafePathError,
    UnsupportedEntryError,
    WorkspaceLimitError,
)
from ai_code_change_agent.application.workspaces.models import TreeEntry, TreeManifest
from ai_code_change_agent.application.workspaces.paths import validate_relative_path

_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_DIRECTORY = getattr(os, "O_DIRECTORY", 0)
# Never block on a FIFO or device planted in a tree: the open fails or returns at once, and the
# file-type check right after the open rejects anything that is not a regular file.
_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
_DIR_FLAGS = os.O_RDONLY | _NOFOLLOW | _DIRECTORY


def _open_parent(base: Path, rel: str, *, create: bool) -> tuple[int, str]:
    """Open the parent directory of `rel` under `base`; return (dir fd, final name)."""
    parts = validate_relative_path(rel).split("/")
    fd = os.open(base, _DIR_FLAGS)
    try:
        for part in parts[:-1]:
            try:
                nxt = os.open(part, _DIR_FLAGS, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    raise
                os.mkdir(part, 0o700, dir_fd=fd)
                nxt = os.open(part, _DIR_FLAGS, dir_fd=fd)
            except OSError as exc:  # ELOOP / ENOTDIR: a symlink or a file in the way
                raise UnsafePathError from exc
            os.close(fd)
            fd = nxt
    except BaseException:
        os.close(fd)
        raise
    return fd, parts[-1]


def read_file(base: Path, rel: str, max_bytes: int) -> bytes:
    dir_fd, name = _open_parent(base, rel, create=False)
    try:
        try:
            fd = os.open(name, os.O_RDONLY | _NOFOLLOW | _NONBLOCK, dir_fd=dir_fd)
        except OSError as exc:
            raise UnsafePathError from exc
        with os.fdopen(fd, "rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                raise UnsupportedEntryError
            data = handle.read(max_bytes + 1)
    finally:
        os.close(dir_fd)
    if len(data) > max_bytes:
        raise WorkspaceLimitError
    return data


def write_file(
    base: Path, rel: str, data: bytes, *, create: bool, executable: bool = False
) -> None:
    """`create=True` requires the file to be absent; otherwise it must be a regular file."""
    dir_fd, name = _open_parent(base, rel, create=create)
    try:
        flags = (
            os.O_WRONLY | _NOFOLLOW | _NONBLOCK | (os.O_CREAT | os.O_EXCL if create else os.O_TRUNC)
        )
        try:
            fd = os.open(name, flags, 0o700 if executable else 0o600, dir_fd=dir_fd)
        except FileExistsError as exc:
            raise InvalidChangeError("path_already_exists") from exc
        except OSError as exc:
            raise InvalidChangeError("path_not_writable") from exc
        with os.fdopen(fd, "wb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                raise UnsupportedEntryError
            handle.write(data)
    finally:
        os.close(dir_fd)


def delete_file(base: Path, rel: str) -> None:
    dir_fd, name = _open_parent(base, rel, create=False)
    try:
        info = os.stat(name, dir_fd=dir_fd, follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode):
            raise UnsupportedEntryError
        os.unlink(name, dir_fd=dir_fd)
    except FileNotFoundError as exc:
        raise InvalidChangeError("path_missing") from exc
    finally:
        os.close(dir_fd)


def exists_regular(base: Path, rel: str) -> bool:
    try:
        dir_fd, name = _open_parent(base, rel, create=False)
    except (FileNotFoundError, UnsafePathError):
        return False
    try:
        return stat.S_ISREG(os.stat(name, dir_fd=dir_fd, follow_symlinks=False).st_mode)
    except FileNotFoundError:
        return False
    finally:
        os.close(dir_fd)


def manifest(base: Path, *, max_entries: int, max_bytes: int) -> TreeManifest:
    """Hash every regular file. Any symlink, device or other entry fails closed."""
    entries: list[TreeEntry] = []
    total = 0
    for current, dirs, files in os.walk(base, followlinks=False):
        for name in [*dirs, *files]:
            info = os.lstat(os.path.join(current, name))
            if stat.S_ISLNK(info.st_mode) or not (
                stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)
            ):
                raise UnsupportedEntryError
        for name in files:
            full = Path(current) / name
            rel = full.relative_to(base).as_posix()
            data = read_file(base, rel, max_bytes)
            total += len(data)
            if len(entries) + 1 > max_entries or total > max_bytes:
                raise WorkspaceLimitError
            executable = bool(os.lstat(full).st_mode & stat.S_IXUSR)
            entries.append(TreeEntry(rel, len(data), hashlib.sha256(data).hexdigest(), executable))
    return TreeManifest(tuple(sorted(entries, key=lambda e: e.path)))


@dataclass(frozen=True)
class TreeUsage:
    """Disk use of one directory tree.

    `bytes`: space allocated on disk (`st_blocks * 512` where the platform reports blocks, else the
    apparent size), each inode counted once (hard links are not double-counted), directories
    included. `entries`: every name below the root (files, directories, links, special files; a
    hard link is a second name and counts again), the root itself excluded. `complete` is False
    when the scan stopped early at `stop_after_entries` (the counts are then lower bounds)."""

    bytes: int
    entries: int
    complete: bool = True


def _disk_bytes(info: os.stat_result) -> int:
    blocks = getattr(info, "st_blocks", None)
    return blocks * 512 if isinstance(blocks, int) else info.st_size


class _StopScanError(Exception):
    """Internal: the scan reached its entry cap."""


MAX_SCAN_DEPTH = 128  # directory nesting the scan follows (one open fd per level)
_CHANGED = (errno.ENOENT, errno.ENOTDIR, errno.ELOOP)  # an entry swapped or removed mid-scan


def _open_subdir(name: str, parent_fd: int, expected: os.stat_result) -> int | None:
    """Open a directory found in `parent_fd` without following a symlink, and only when it is still
    the inode the listing saw. None when it changed meanwhile (removed, replaced by a file or by a
    symlink): the next scan sees the new state."""
    try:
        fd = os.open(name, _DIR_FLAGS, dir_fd=parent_fd)
    except OSError as exc:
        if exc.errno in _CHANGED:
            return None
        raise
    opened = os.fstat(fd)
    if (opened.st_dev, opened.st_ino) != (expected.st_dev, expected.st_ino):
        os.close(fd)
        return None
    return fd


def measure_tree(base: Path, *, stop_after_entries: int | None = None) -> TreeUsage:
    """The one measurement of a workspace tree (the live monitor and every post-command check).

    Walks by directory file descriptors (`O_NOFOLLOW | O_DIRECTORY`, `dir_fd` stats), so a
    directory swapped for a symlink while the scan runs is never followed: the walk cannot leave
    the root. It never descends into another filesystem mounted below the root. An entry removed or
    replaced while the scan runs is skipped (the tree may change under a running command). Any
    other error (an unreadable directory, the root itself missing, nesting deeper than
    MAX_SCAN_DEPTH) raises `OSError`: callers treat an unmeasurable tree as over the limit."""
    root_fd = os.open(base, _DIR_FLAGS)
    root = os.fstat(root_fd)
    seen: set[tuple[int, int]] = set()
    total = _disk_bytes(root)
    entries = 0

    def scan(fd: int) -> list[tuple[str, os.stat_result]]:
        nonlocal total, entries
        subdirs: list[tuple[str, os.stat_result]] = []
        with os.scandir(fd) as listing:
            for entry in listing:
                entries += 1
                if stop_after_entries is not None and entries > stop_after_entries:
                    raise _StopScanError
                try:
                    info = entry.stat(follow_symlinks=False)
                except FileNotFoundError:
                    continue
                key = (info.st_dev, info.st_ino)
                if key in seen:
                    continue  # another name of an inode already counted
                if info.st_nlink > 1 or stat.S_ISDIR(info.st_mode):
                    seen.add(key)
                total += _disk_bytes(info)
                if stat.S_ISDIR(info.st_mode) and info.st_dev == root.st_dev:
                    subdirs.append((entry.name, info))
        return subdirs

    pending: list[tuple[int, list[tuple[str, os.stat_result]]]] = [(root_fd, [])]
    try:  # the root fd is in `pending` before its scan: closed below whatever happens
        pending[0] = (root_fd, scan(root_fd))
        while pending:
            fd, subdirs = pending[-1]
            if not subdirs:
                pending.pop()
                os.close(fd)
                continue
            name, info = subdirs.pop()
            child = _open_subdir(name, fd, info)
            if child is None:
                continue
            if len(pending) >= MAX_SCAN_DEPTH:
                os.close(child)
                raise OSError(errno.ELOOP, "workspace tree nested too deep to measure")
            try:
                pending.append((child, scan(child)))
            except BaseException:
                os.close(child)
                raise
    except _StopScanError:
        return TreeUsage(total, entries, complete=False)
    finally:
        for fd, _ in pending:
            with contextlib.suppress(OSError):
                os.close(fd)
    return TreeUsage(total, entries)


def tree_size(base: Path) -> int:
    """Bytes on disk of a tree (`measure_tree`)."""
    return measure_tree(base).bytes


def free_bytes(path: Path) -> int:
    """Space available to an unprivileged writer on the filesystem holding `path`."""
    info = os.statvfs(path)
    return info.f_bavail * info.f_frsize


def write_atomic(base: Path, name: str, data: bytes) -> None:
    """Replace `base/name` atomically: a temporary file in the same directory, written and fsynced,
    then renamed over the target, then the directory fsynced (best effort). A crash at any point
    leaves either the previous file or the new one, never a partial file under `name`; a failed
    write removes its temporary file."""
    if "/" in name or name in {"", ".", ".."}:
        raise UnsafePathError
    tmp = f".{name}.tmp-{uuid.uuid4().hex[:12]}"
    dir_fd = os.open(base, _DIR_FLAGS)
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | _NOFOLLOW, 0o600, dir_fd=dir_fd)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp, dir_fd=dir_fd)
            raise
        with contextlib.suppress(OSError):
            os.fsync(dir_fd)
    finally:
        os.close(dir_fd)


def _chmod_dir_nofollow(name: str, parent_fd: int, mode: int) -> None:
    """chmod one directory entry of `parent_fd` without ever following a symlink: fchmodat with
    AT_SYMLINK_NOFOLLOW where the platform has it (macOS), else (Linux) an O_PATH descriptor
    opened with O_NOFOLLOW | O_DIRECTORY (a symlink fails with ELOOP) and changed through
    /proc/self/fd. Silently does nothing when neither is available."""
    try:
        os.chmod(name, mode, dir_fd=parent_fd, follow_symlinks=False)
        return
    except NotImplementedError:
        pass
    o_path = getattr(os, "O_PATH", 0)
    if not o_path:
        return
    fd = os.open(name, o_path | _NOFOLLOW | _DIRECTORY, dir_fd=parent_fd)
    try:
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            os.chmod(f"/proc/self/fd/{fd}", mode)
    finally:
        os.close(fd)


def _unlock_directories(root: str) -> None:
    """Give the owner rwx on every directory of the tree so it can be emptied (a command may have
    left a 0500 or 0000 directory). Walks depth-first by directory file descriptors, one open
    descriptor per level (at most MAX_SCAN_DEPTH), and changes modes relative to the parent's
    descriptor without following a symlink, so a directory swapped for a symlink is never followed
    and nothing outside `root` is touched. Only called once the workspace's containers are
    confirmed gone."""
    try:
        root_fd = os.open(root, _DIR_FLAGS)
    except OSError:
        return

    def subdirs_of(fd: int) -> list[tuple[str, os.stat_result]]:
        try:
            with os.scandir(fd) as listing:
                return [
                    (e.name, e.stat(follow_symlinks=False))
                    for e in listing
                    if e.is_dir(follow_symlinks=False)
                ]
        except OSError:
            return []

    pending: list[tuple[int, list[tuple[str, os.stat_result]]]] = [(root_fd, [])]
    try:
        pending[0] = (root_fd, subdirs_of(root_fd))
        while pending:
            fd, subdirs = pending[-1]
            if not subdirs:
                pending.pop()
                os.close(fd)
                continue
            name, info = subdirs.pop()
            if stat.S_IMODE(info.st_mode) & 0o700 != 0o700:
                with contextlib.suppress(OSError):
                    _chmod_dir_nofollow(name, fd, stat.S_IMODE(info.st_mode) | 0o700)
            if len(pending) >= MAX_SCAN_DEPTH:
                continue  # deeper levels stay as they are; the delete then reports failure
            try:
                child = _open_subdir(name, fd, info)
            except OSError:
                continue
            if child is not None:
                pending.append((child, []))
                pending[-1] = (child, subdirs_of(child))
    finally:
        for fd, _ in pending:
            with contextlib.suppress(OSError):
                os.close(fd)


def remove_tree(path: Path, *, unlock: bool = True) -> bool:
    """Delete a directory tree and verify it is gone. True only when nothing is left at `path`.

    A symlink at `path` is removed itself, never followed. With `unlock` (only once nothing else
    can write in the tree), directories without owner rwx are made writable first."""
    if not os.path.lexists(path):
        return True
    if path.is_symlink() or not path.is_dir():
        with contextlib.suppress(OSError):
            path.unlink()
        return not os.path.lexists(path)
    shutil.rmtree(path, ignore_errors=True)
    if os.path.lexists(path) and unlock:
        _unlock_directories(os.fspath(path))
        shutil.rmtree(path, ignore_errors=True)
    return not os.path.lexists(path)
