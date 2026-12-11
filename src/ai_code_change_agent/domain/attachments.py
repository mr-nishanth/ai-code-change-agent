"""Validation of Jira Story attachments: pure functions, no I/O.

Every attachment is untrusted. A file is usable only when its declared MIME type is allow-listed,
its extension matches that type, its content starts with that type's file signature and passes a
light structural check, and it fits the size limits. Nothing here parses, renders or executes the
content beyond reading a few header bytes.
"""

import hashlib
import math
import re
import zlib
from collections.abc import Iterator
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
_PDF_OBJSTM = re.compile(rb"/Type\s*/ObjStm(?![A-Za-z])")
_PDF_PAGE_TREE = re.compile(rb"/Type\s*/Pages(?![A-Za-z])")
_PDF_COUNT = re.compile(rb"/Count\s{0,8}(\d{1,7})")
_PDF_DICT_DELIMITER = re.compile(rb"<<|>>")
_PDF_DICT_WINDOW = 1024
_PDF_TREE_WINDOW = 4096
# An encryption dictionary in a trailer or cross-reference stream ("/Encrypt 5 0 R", "/Encrypt <<").
_PDF_ENCRYPT = re.compile(rb"/Encrypt\s*(?:\d+\s+\d+\s+R|<<)")

# Token estimates (docs/S2137-MULTIMODAL-ATTACHMENTS.md, "Token estimate"). Claude bills a PDF page
# as its extracted text (typically 1,500-3,000 tokens) plus a page image (at most 1,568 tokens on
# every model, per Anthropic's PDF documentation), so 4,600 per page is a conservative upper bound.
# Pages are counted from page objects in the file, including those inside compressed object
# streams, and from the page tree's /Count. When neither is readable the count is estimated
# cautiously high from the size: one page per 10 KB (compressed text pages are 5-10 KB), rounded
# up, at least one; such a PDF is then usually refused by the context budget, visibly.
PDF_TOKENS_PER_PAGE = 4_600
PDF_BYTES_PER_PAGE_ESTIMATE = 10_000
# Object streams are inflated only to find page objects, with hard caps so a decompression bomb
# costs at most this much memory and time; nothing in them is interpreted or executed.
PDF_MAX_INFLATED_BYTES = 16 * 1024 * 1024
PDF_MAX_OBJECT_STREAMS = 256
# An image costs ceil(w/28) * ceil(h/28) tokens, capped by the model tier (1,568 before Claude 4.7,
# 4,784 from 4.7 on); the budget uses the higher cap so it never under-counts.
IMAGE_TOKENS_MAX = 4_784
IMAGE_TOKEN_TILE = 28
# Attachments may use at most this share of the model's context window, so the task text, tools,
# tool results and the answer have the other half. This does not pin them in the conversation: a
# very long run can still summarise the first message (attachments included) away; the coding agent
# detects that and records it (agents/coding/agent.py AttachmentGuard).
CONTEXT_BUDGET_FRACTION = 0.5

# Serialized request size. Raw bytes travel base64-encoded (4 characters per 3 bytes, padded), plus
# a small JSON envelope per content block (type, media type, name). The request also carries the
# system prompt, task text, tool schemas and history, for which REQUEST_OVERHEAD_BYTES is reserved.
BLOCK_JSON_OVERHEAD_BYTES = 256
REQUEST_OVERHEAD_BYTES = 1_048_576
# Whole-request limits per provider, conservative: Bedrock limits a request to 20 MB (whether the
# raw or the base64 body is measured is not documented, so the base64 size is used); the Anthropic
# API accepts 128 MB first-party but 32 MB on partner endpoints, so 32 MB is kept.
PROVIDER_REQUEST_LIMITS: dict[str, int] = {"bedrock": 20_000_000, "anthropic": 32_000_000}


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
    PROVIDER_REJECTED = "rejected_by_model_provider"  # the provider refused it on its own
    ENCRYPTED = "encrypted_pdf"  # password-protected PDFs cannot be read by the model
    CONTEXT_BUDGET_EXCEEDED = "exceeds_model_context_budget"
    REQUEST_TOO_LARGE = "request_too_large_for_provider"


@dataclass(frozen=True)
class Limits:
    allowed_types: frozenset[str]
    max_bytes: int
    max_total_bytes: int
    max_count: int
    # The model's context window in tokens; None leaves the attachment token budget unchecked.
    context_tokens: int | None = None
    # The provider's whole-request byte limit; None leaves the serialized size unchecked.
    request_bytes: int | None = None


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


@dataclass(frozen=True)
class Budget:
    """What the attachments accepted so far have used (unique files only)."""

    count: int = 0
    total_bytes: int = 0
    documents: int = 0
    tokens: int = 0
    request_bytes: int = 0

    def add(self, candidate: Candidate, tokens: int = 0) -> "Budget":
        return Budget(
            self.count + 1,
            self.total_bytes + candidate.size,
            self.documents + is_document(candidate),
            self.tokens + tokens,
            self.request_bytes + serialized_size(candidate.size),
        )


def is_document(candidate: Candidate) -> bool:
    return normalized_type(candidate.mime_type) == "application/pdf"


def fits(candidate: Candidate, limits: Limits, used: Budget) -> Rejection | None:
    """Whether one more candidate fits the Story's budgets given what is already accepted: the
    document count, the attachment count, the raw total and the provider's request size (base64 plus
    the reserved overhead). Pure; the token budget needs the content (see `fits_context`)."""
    if is_document(candidate) and used.documents >= MODEL_MAX_DOCUMENTS:
        return Rejection.TOO_MANY_DOCUMENTS
    if used.count >= limits.max_count:
        return Rejection.TOO_MANY
    if used.total_bytes + candidate.size > limits.max_total_bytes:
        return Rejection.TOTAL_TOO_LARGE
    if limits.request_bytes is not None and (
        used.request_bytes + serialized_size(candidate.size)
        > limits.request_bytes - REQUEST_OVERHEAD_BYTES
    ):
        return Rejection.REQUEST_TOO_LARGE
    return None


def fits_context(tokens: int, limits: Limits, used: Budget) -> Rejection | None:
    """The attachments' estimated tokens must stay within CONTEXT_BUDGET_FRACTION of the window."""
    if limits.context_tokens is None:
        return None
    if used.tokens + tokens > int(limits.context_tokens * CONTEXT_BUDGET_FRACTION):
        return Rejection.CONTEXT_BUDGET_EXCEEDED
    return None


def context_budget_reason(
    candidate: Candidate, content: bytes, tokens: int, limits: Limits, used: Budget
) -> str:
    """The visible reason for CONTEXT_BUDGET_EXCEEDED, with what would fit: the operator can act on
    it (fewer pages, or a model with a larger window) without reading the code."""
    window = limits.context_tokens or 0
    budget = int(window * CONTEXT_BUDGET_FRACTION)
    left = max(0, budget - used.tokens)
    text = (
        f"{Rejection.CONTEXT_BUDGET_EXCEEDED.value}: estimated {tokens} tokens, {left} of "
        f"{budget} left for attachments (about {budget // PDF_TOKENS_PER_PAGE} PDF pages fit a "
        f"{window}-token window)"
    )
    if is_document(candidate) and pdf_page_count(content) == 0:
        text += "; page count unreadable, estimated from file size"
    return text


def select(
    candidates: list[Candidate], limits: Limits
) -> tuple[list[Candidate], dict[str, Rejection]]:
    """Candidates to download, in Jira order, within the count, total and request-size limits; the
    others with their reason, keyed by attachment id. Assumes every candidate is distinct: the
    collector, which sees the bytes, applies the same `fits` check to unique files only."""
    chosen: list[Candidate] = []
    rejected: dict[str, Rejection] = {}
    used = Budget()
    for candidate in candidates:
        reason = check_metadata(candidate, limits) or fits(candidate, limits, used)
        if reason is not None:
            rejected[candidate.attachment_id] = reason
            continue
        chosen.append(candidate)
        used = used.add(candidate)
    return chosen, rejected


def serialized_size(content_len: int) -> int:
    """Bytes one attachment adds to the provider request: its base64 text plus the block's JSON."""
    return 4 * math.ceil(content_len / 3) + BLOCK_JSON_OVERHEAD_BYTES


def request_limit(provider: str | None) -> int | None:
    return PROVIDER_REQUEST_LIMITS.get(provider or "")


def pdf_page_count(content: bytes) -> int:
    """Pages of a PDF: the larger of the page objects found (in the file and inside FlateDecode
    object streams) and the page tree's /Count. 0 means unknown, never "empty"."""
    pages = len(_PDF_PAGE.findall(content))
    tree = _tree_count(content)
    for data in _object_streams(content):
        pages += len(_PDF_PAGE.findall(data))
        tree = max(tree, _tree_count(data))
    return max(pages, tree)


def _tree_count(data: bytes) -> int:
    """The largest /Count of a /Type /Pages dictionary (the root's is the whole document). Only
    the dictionary's own top level is read: objects in a stream sit back to back, and a neighbour's
    /Count (an outline's open bookmarks, say) must not count as pages. Bounded windows and
    quantifiers only: linear in the input."""
    best = 0
    for match in _PDF_PAGE_TREE.finditer(data):
        body = _dictionary_top_level(data, match.start(), match.end())
        for count in _PDF_COUNT.finditer(body):
            best = max(best, int(count.group(1)))
    return best


def _dictionary_top_level(data: bytes, start: int, end: int) -> bytes:
    """The top-level text of the dictionary that encloses data[start:end] (nested dictionaries
    left out), or b"" when its delimiters are not found within _PDF_TREE_WINDOW bytes."""
    depth = 0
    opening = -1
    before = list(_PDF_DICT_DELIMITER.finditer(data, max(0, start - _PDF_TREE_WINDOW), start))
    for token in reversed(before):  # the nearest unmatched "<<" before the match
        if token.group() == b">>":
            depth += 1
        elif depth:
            depth -= 1
        else:
            opening = token.end()
            break
    if opening == -1:
        return b""
    parts: list[bytes] = []
    depth, segment = 0, opening
    for token in _PDF_DICT_DELIMITER.finditer(data, opening, end + _PDF_TREE_WINDOW):
        if depth == 0:
            parts.append(data[segment : token.start()])
        if token.group() == b"<<":
            depth += 1
        elif depth:
            depth -= 1
            segment = token.end()
        else:
            return b" ".join(parts)  # the dictionary's own closing ">>"
    return b""


def _object_streams(content: bytes) -> Iterator[bytes]:
    """The inflated data of FlateDecode object streams, at most PDF_MAX_OBJECT_STREAMS streams and
    PDF_MAX_INFLATED_BYTES in total (zlib's max_length stops a bomb mid-stream)."""
    budget = PDF_MAX_INFLATED_BYTES
    for index, match in enumerate(_PDF_OBJSTM.finditer(content)):
        if index >= PDF_MAX_OBJECT_STREAMS or budget <= 0:
            return
        keyword = content.find(b"stream", match.end(), match.end() + _PDF_DICT_WINDOW)
        if keyword == -1:
            continue
        if b"/FlateDecode" not in content[max(0, match.start() - _PDF_DICT_WINDOW) : keyword]:
            continue
        start = keyword + len(b"stream")
        start += 2 if content[start : start + 2] == b"\r\n" else 1
        end = content.find(b"endstream", start)
        if end == -1:
            continue
        try:
            data = zlib.decompressobj().decompress(content[start:end], budget)
        except zlib.error:
            continue  # damaged stream: its pages stay unknown
        budget -= len(data)
        yield data


def sniff_image_type(content: bytes) -> str | None:
    """The image MIME type the bytes' signature shows, or None."""
    return next((mime for mime in sorted(IMAGE_TYPES) if _signature_ok(mime, content)), None)


def pdf_tokens(content: bytes) -> int:
    """Upper-bound token estimate for a PDF: pages x PDF_TOKENS_PER_PAGE, the page count estimated
    from the size when no page marker is visible."""
    pages = pdf_page_count(content) or max(1, math.ceil(len(content) / PDF_BYTES_PER_PAGE_ESTIMATE))
    return pages * PDF_TOKENS_PER_PAGE


def image_tokens(mime: str, content: bytes) -> int:
    """Upper-bound token estimate for an image from its header dimensions (the cap when unknown)."""
    size = image_size(mime, content)
    if size is None:
        return IMAGE_TOKENS_MAX
    width, height = size
    tiles = math.ceil(width / IMAGE_TOKEN_TILE) * math.ceil(height / IMAGE_TOKEN_TILE)
    return min(IMAGE_TOKENS_MAX, max(1, tiles))


def estimated_tokens(mime: str, content: bytes) -> int:
    mime = normalized_type(mime)
    return pdf_tokens(content) if mime == "application/pdf" else image_tokens(mime, content)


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
        return _pdf_ok(content)
    return False


def _pdf_ok(content: bytes) -> bool:
    """The final `%%EOF` within the last 1 KiB and a `startxref` before it: a file cut short (or
    with only a stray end marker) has no cross-reference pointer the reader can use."""
    eof = content.rfind(b"%%EOF")
    if eof == -1 or eof < len(content) - 1024:
        return False
    return content.rfind(b"startxref", 0, eof) != -1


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
    if mime == "application/pdf" and _PDF_ENCRYPT.search(content):
        return Rejection.ENCRYPTED
    if mime == "application/pdf" and pdf_page_count(content) > MODEL_MAX_PDF_PAGES:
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
