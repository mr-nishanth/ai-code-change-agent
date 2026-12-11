"""Shared artifact metadata codec and the private storage-root check.

Production artifacts are `S3ArtifactStore` (`execution/s3_artifacts.py`). The local filesystem
store used by tests is `tests/support/local_artifact_store.py`. `encode_meta` and `decode_meta`
are the metadata document both stores use. `ensure_private_root` is also the workspace runtime's
storage-root check.

The metadata file is not a root of trust (someone able to rewrite the blob can rewrite it too):
callers compare `meta.sha256` with the hash recorded in the database (see load_verified).
"""

import json
import os
import stat
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from ai_code_change_agent.application.artifacts.errors import (
    ArtifactIntegrityError,
    ArtifactNotFoundError,
    ArtifactStorageError,
)
from ai_code_change_agent.application.artifacts.models import (
    ArtifactKind,
    ArtifactMeta,
    ArtifactScope,
)

_DIR_MODE = 0o700


_REMEDIES = {
    "storage_root_not_absolute": (
        "the path must be absolute and free of '..' (the settings resolve ./var/... against the"
        " repository checkout)"
    ),
    "storage_root_has_symlink": (
        "a component of the path is a symbolic link, which is refused; use the real directory path"
    ),
    "storage_root_parent_missing": (
        "its parent directory {parent} does not exist and is not created recursively. Create"
        " it (mkdir -m 700), or, if this is a machine-specific path copied from another laptop,"
        " use a repository-relative value such as ./var/workspaces or ./var/artifacts"
    ),
    "storage_root_not_owned_directory": (
        "it must be a directory owned by the user running the worker"
    ),
    "storage_root_permissions_too_open": ("only its owner may access it: chmod 700 the directory"),
}


def storage_root_diagnostic(code: str, root: Path, setting: str | None = None) -> str:
    """Operator guidance for a storage-root refusal: the setting, the resolved path and the fix.
    Paths only (never file content or secrets); it is a note on the exception, while the message
    itself stays the fixed code that callers record."""
    remedy = _REMEDIES.get(code, "see docs/CONFIGURATION.md").format(parent=root.parent)
    return f"{code}: {setting or 'the storage root'} resolves to {root}; {remedy}"


def _refuse(code: str, root: Path, setting: str | None) -> ArtifactStorageError:
    error = ArtifactStorageError(code)
    error.add_note(storage_root_diagnostic(code, root, setting))
    return error


def ensure_private_root(root: Path, *, setting: str | None = None) -> Path:
    """Create (if absent) and validate a private storage root. Shared with the workspace runtime.
    `setting` (for example "WORKSPACE_ROOT") only names the variable in the diagnostic note."""
    if not root.is_absolute() or ".." in root.parts:
        raise _refuse("storage_root_not_absolute", root, setting)
    if Path(os.path.realpath(root)) != Path(os.path.abspath(root)):
        raise _refuse("storage_root_has_symlink", root, setting)
    if not root.exists():
        if not root.parent.is_dir():
            raise _refuse("storage_root_parent_missing", root, setting)
        root.mkdir(mode=_DIR_MODE)
    st = os.lstat(root)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid():
        raise _refuse("storage_root_not_owned_directory", root, setting)
    if st.st_mode & 0o077:
        raise _refuse("storage_root_permissions_too_open", root, setting)
    return root


META_MAX_BYTES = 65_536


def encode_meta(meta: ArtifactMeta) -> bytes:
    return json.dumps(
        {
            "id": meta.id,
            "kind": meta.kind.value,
            "request_id": str(meta.scope.request_id),
            "attempt_id": str(meta.scope.attempt_id),
            "sha256": meta.sha256,
            "size": meta.size,
            "created_at": meta.created_at.isoformat(),
            "redaction_version": meta.redaction_version,
            "redactions": meta.redactions,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("ascii")


def decode_meta(raw: bytes, scope: ArtifactScope, artifact_id: str) -> ArtifactMeta:
    """Parse a metadata document; it must name exactly this id and scope (else: not found)."""
    try:
        doc: dict[str, Any] = json.loads(raw)
        meta = ArtifactMeta(
            id=str(doc["id"]),
            kind=ArtifactKind(doc["kind"]),
            scope=ArtifactScope(uuid.UUID(doc["request_id"]), uuid.UUID(doc["attempt_id"])),
            sha256=str(doc["sha256"]),
            size=int(doc["size"]),
            created_at=datetime.fromisoformat(doc["created_at"]),
            redaction_version=str(doc["redaction_version"]),
            redactions=int(doc["redactions"]),
        )
    except (ValueError, KeyError, TypeError) as exc:
        raise ArtifactIntegrityError("artifact_metadata_invalid") from exc
    if meta.id != artifact_id or meta.scope != scope:  # a copied or edited document
        raise ArtifactNotFoundError
    return meta
