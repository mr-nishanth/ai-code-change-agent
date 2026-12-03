"""Validation of Jira Story attachments: pure functions, no I/O.

Every attachment is untrusted. A file is usable only when its declared MIME type is allow-listed,
its extension matches that type, its content starts with that type's file signature and passes a
light structural check, and it fits the size limits. Nothing here parses, renders or executes the
content beyond reading a few header bytes.
"""

import hashlib
import re
import zlib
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
# Model input limits on RAW bytes, the stricter of the Anthropic API and Bedrock Converse:
# images 3.75 MB (Bedrock; Anthropic's 5 MB applies to the base64 payload, about 3.75 MB raw)
# and at most 8000 px per side; PDF documents 4.5 MB (Bedrock).
MODEL_MAX_IMAGE_BYTES = 3_750_000
MODEL_MAX_DOCUMENT_BYTES = 4_500_000
MODEL_MAX_IMAGE_SIDE = 8000
# Bedrock: at most 5 documents per request; Claude: at most 100 PDF pages per request (a larger
# one is a non-retryable 400 that would fail the whole phase).
MODEL_MAX_DOCUMENTS = 5
MODEL_MAX_PDF_PAGES = 100
IMAGE_TYPES = frozenset(t for t in SUPPORTED_TYPES if t.startswith("image/"))
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")
# A page object is "/Type /Page"; the page tree nodes are "/Type /Pages" and must not count.
_PDF_PAGE = re.compile(rb"/Type\s*/Page(?![A-Za-z])")


class Rejection(StrEnum):
    TYPE_NOT_ALLOWED = "type_not_allowed"
    EXTENSION_MISMATCH = "extension_mismatch"
    TOO_LARGE = "too_large"
    TOO_LARGE_FOR_MODEL = "too_large_for_model"
    IMAGE_TOO_LARGE_FOR_MODEL = "image_too_large_for_model"
    TOTAL_TOO_LARGE = "total_too_large"
    TOO_MANY = "too_many"
    EMPTY = "empty"
    SIZE_MISMATCH = "size_mismatch"
    SIGNATURE_MISMATCH = "signature_mismatch"
    CORRUPT = "corrupt"
    PDF_TOO_MANY_PAGES = "pdf_too_many_pages"
    TOO_MANY_DOCUMENTS = "too_many_documents"
    DUPLICATE = "duplicate"  # the same bytes as an earlier attachment of this Story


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
    if candidate.size > model_max_bytes(mime):
        return Rejection.TOO_LARGE_FOR_MODEL
    return None


def model_max_bytes(mime: str) -> int:
    return MODEL_MAX_DOCUMENT_BYTES if mime == "application/pdf" else MODEL_MAX_IMAGE_BYTES


def document_name(attachment_id: str) -> str:
    """The name a PDF block carries to the provider: unique per Story and within Bedrock's
    allowed characters (letters, digits, spaces, hyphens, parentheses, square brackets)."""
    return f"attachment-{attachment_id}"


def image_size(mime: str, content: bytes) -> tuple[int, int] | None:
    """(width, height) from the image header, or None when it cannot be read."""
    try:
        if mime == "image/png" and content[12:16] == b"IHDR":
            return int.from_bytes(content[16:20], "big"), int.from_bytes(content[20:24], "big")
        if mime == "image/gif":
            return int.from_bytes(content[6:8], "little"), int.from_bytes(content[8:10], "little")
        if mime == "image/webp":
            return _webp_size(content)
        if mime == "image/jpeg":
            return _jpeg_size(content)
    except IndexError:
        return None
    return None


def _webp_size(content: bytes) -> tuple[int, int] | None:
    kind = content[12:16]
    if kind == b"VP8X":
        return (
            int.from_bytes(content[24:27], "little") + 1,
            int.from_bytes(content[27:30], "little") + 1,
        )
    if kind == b"VP8L" and content[20] == 0x2F:
        bits = int.from_bytes(content[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if kind == b"VP8 " and content[23:26] == b"\x9d\x01\x2a":
        return (
            int.from_bytes(content[26:28], "little") & 0x3FFF,
            int.from_bytes(content[28:30], "little") & 0x3FFF,
        )
    return None


_SOF = frozenset({0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF})


def _jpeg_size(content: bytes) -> tuple[int, int] | None:
    index = 2
    while index + 9 < len(content):
        if content[index] != 0xFF:
            return None
        marker = content[index + 1]
        if marker == 0xFF:  # fill byte
            index += 1
            continue
        length = int.from_bytes(content[index + 2 : index + 4], "big")
        if marker in _SOF:
            height = int.from_bytes(content[index + 5 : index + 7], "big")
            width = int.from_bytes(content[index + 7 : index + 9], "big")
            return width, height
        if length < 2:
            return None
        index += 2 + length
    return None


def select(
    candidates: list[Candidate], limits: Limits
) -> tuple[list[Candidate], dict[str, Rejection]]:
    """Candidates to download, in Jira order, within the count and total limits; the others with
    their reason, keyed by attachment id."""
    chosen: list[Candidate] = []
    rejected: dict[str, Rejection] = {}
    total = 0
    documents = 0
    for candidate in candidates:
        reason = check_metadata(candidate, limits)
        is_pdf = normalized_type(candidate.mime_type) == "application/pdf"
        if reason is None and is_pdf and documents >= MODEL_MAX_DOCUMENTS:
            reason = Rejection.TOO_MANY_DOCUMENTS
        if reason is None and len(chosen) >= limits.max_count:
            reason = Rejection.TOO_MANY
        if reason is None and total + candidate.size > limits.max_total_bytes:
            reason = Rejection.TOTAL_TOO_LARGE
        if reason is not None:
            rejected[candidate.attachment_id] = reason
            continue
        chosen.append(candidate)
        total += candidate.size
        documents += is_pdf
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
        return _png_ok(content)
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


# colour type -> allowed bit depths (PNG specification, table 11.1)
_PNG_DEPTHS = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}


def _png_ok(content: bytes) -> bool:
    """IHDR first with a legal colour type and bit depth, every chunk length-bounded with a
    correct CRC, at least one IDAT, and IEND last. Linear in the file size; nothing is inflated."""
    pos, size = 8, len(content)
    seen_idat = False
    first = True
    while pos + 12 <= size:
        length = int.from_bytes(content[pos : pos + 4], "big")
        kind = content[pos + 4 : pos + 8]
        end = pos + 8 + length
        if end + 4 > size:
            return False
        if zlib.crc32(content[pos + 4 : end]) != int.from_bytes(content[end : end + 4], "big"):
            return False
        if first:
            if kind != b"IHDR" or length != 13:
                return False
            depth, colour = content[pos + 16], content[pos + 17]
            if colour not in _PNG_DEPTHS or depth not in _PNG_DEPTHS[colour]:
                return False
            first = False
        elif kind == b"IDAT":
            seen_idat = True
        elif kind == b"IEND":
            return seen_idat and length == 0 and not content[end + 4 :].strip(b"\x00 \r\n")
        pos = end + 4
    return False


def check_content(candidate: Candidate, content: bytes) -> Rejection | None:
    """The downloaded bytes (a PDF's page count is best effort: pages inside compressed object
    streams are not seen): present, the size Jira declared, the declared type's signature and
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
    if mime == "application/pdf" and len(_PDF_PAGE.findall(content)) > MODEL_MAX_PDF_PAGES:
        return Rejection.PDF_TOO_MANY_PAGES
    if mime in IMAGE_TYPES:
        size = image_size(mime, content)
        if size is None or 0 in size:
            return Rejection.CORRUPT
        if max(size) > MODEL_MAX_IMAGE_SIDE:
            return Rejection.IMAGE_TOO_LARGE_FOR_MODEL
    return None


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
