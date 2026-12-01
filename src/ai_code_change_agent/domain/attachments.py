"""Validation of Jira Story attachments: pure functions, no I/O.

Every attachment is untrusted. A file is usable only when its declared MIME type is allow-listed,
its extension matches that type, its content starts with that type's file signature and passes a
light structural check, and it fits the size limits. Nothing here parses, renders or executes the
content beyond reading a few header bytes.
"""

import hashlib
import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath

# MIME type -> accepted lower-case extensions.
EXTENSIONS: dict[str, frozenset[str]] = {
    "image/png": frozenset({".png"}),
    "image/jpeg": frozenset({".jpg", ".jpeg"}),
    "image/gif": frozenset({".gif"}),
    "image/webp": frozenset({".webp"}),
    "application/pdf": frozenset({".pdf"}),
}
SUPPORTED_TYPES = frozenset(EXTENSIONS)
IMAGE_TYPES = frozenset(t for t in SUPPORTED_TYPES if t.startswith("image/"))
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


class Rejection(StrEnum):
    TYPE_NOT_ALLOWED = "type_not_allowed"
    EXTENSION_MISMATCH = "extension_mismatch"
    TOO_LARGE = "too_large"
    TOTAL_TOO_LARGE = "total_too_large"
    TOO_MANY = "too_many"
    EMPTY = "empty"
    SIZE_MISMATCH = "size_mismatch"
    SIGNATURE_MISMATCH = "signature_mismatch"
    CORRUPT = "corrupt"


@dataclass(frozen=True)
class Limits:
    allowed_types: frozenset[str]
    max_bytes: int
    max_total_bytes: int
    max_count: int


@dataclass(frozen=True)
class Candidate:
    """Jira metadata of one attachment, before download."""

    attachment_id: str
    filename: str
    mime_type: str
    size: int


def normalized_type(mime_type: str) -> str:
    return mime_type.split(";", 1)[0].strip().lower()


def safe_name(filename: str, attachment_id: str) -> str:
    """A filename safe to show the model and to use as a document name: no path, only
    [A-Za-z0-9._-], at most 80 characters, never empty."""
    base = PurePosixPath(filename.replace("\\", "/")).name
    cleaned = _SAFE_NAME.sub("_", base).strip("._")[:80]
    return cleaned or f"attachment-{attachment_id}"


def check_metadata(candidate: Candidate, limits: Limits) -> Rejection | None:
    """What can be decided before downloading: type, extension and declared size."""
    mime = normalized_type(candidate.mime_type)
    if mime not in limits.allowed_types or mime not in SUPPORTED_TYPES:
        return Rejection.TYPE_NOT_ALLOWED
    if PurePosixPath(candidate.filename.lower()).suffix not in EXTENSIONS[mime]:
        return Rejection.EXTENSION_MISMATCH
    if candidate.size <= 0:
        return Rejection.EMPTY
    if candidate.size > limits.max_bytes:
        return Rejection.TOO_LARGE
    return None


def select(
    candidates: list[Candidate], limits: Limits
) -> tuple[list[Candidate], dict[str, Rejection]]:
    """Candidates to download, in Jira order, within the count and total limits; the others with
    their reason, keyed by attachment id."""
    chosen: list[Candidate] = []
    rejected: dict[str, Rejection] = {}
    total = 0
    for candidate in candidates:
        reason = check_metadata(candidate, limits)
        if reason is None and len(chosen) >= limits.max_count:
            reason = Rejection.TOO_MANY
        if reason is None and total + candidate.size > limits.max_total_bytes:
            reason = Rejection.TOTAL_TOO_LARGE
        if reason is not None:
            rejected[candidate.attachment_id] = reason
            continue
        chosen.append(candidate)
        total += candidate.size
    return chosen, rejected


def _signature_ok(mime: str, content: bytes) -> bool:
    if mime == "image/png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if mime == "image/jpeg":
        return content.startswith(b"\xff\xd8\xff")
    if mime == "image/gif":
        return content[:6] in (b"GIF87a", b"GIF89a")
    if mime == "image/webp":
        return content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    if mime == "application/pdf":
        return content.startswith(b"%PDF-")
    return False


def _structure_ok(mime: str, content: bytes) -> bool:
    """A light integrity check: complete headers and, for formats with one, the end marker."""
    if mime == "image/png":
        return (
            len(content) >= 33
            and content[12:16] == b"IHDR"
            and content.rstrip().endswith(b"IEND\xaeB`\x82")
        )
    if mime == "image/jpeg":
        return len(content) >= 4 and content.rstrip(b"\x00").endswith(b"\xff\xd9")
    if mime == "image/gif":
        return len(content) >= 14 and content.rstrip(b"\x00").endswith(b"\x3b")
    if mime == "image/webp":
        declared = int.from_bytes(content[4:8], "little") + 8
        return len(content) >= 16 and declared <= len(content) + 1
    if mime == "application/pdf":
        return b"%%EOF" in content[-1024:]
    return False


def check_content(candidate: Candidate, content: bytes) -> Rejection | None:
    """The downloaded bytes: present, the size Jira declared, the declared type's signature and
    structure. Never trusts the MIME type or the filename alone."""
    if not content:
        return Rejection.EMPTY
    if len(content) != candidate.size:
        return Rejection.SIZE_MISMATCH
    mime = normalized_type(candidate.mime_type)
    if not _signature_ok(mime, content):
        return Rejection.SIGNATURE_MISMATCH
    if not _structure_ok(mime, content):
        return Rejection.CORRUPT
    return None


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
