"""Browser screenshot evidence: validation of what the browser returned and its artifact storage.

A screenshot comes from a page the agent does not control, so it is untrusted bytes: it is
accepted only as a well-formed PNG within size and dimension limits, stored verbatim, and described
by a small metadata record that never holds page text, form values or credentials.
"""

import asyncio
import base64
import binascii
import json
import re
import struct
import unicodedata
import zlib
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from urllib.parse import urlsplit

from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
from ai_code_change_agent.application.artifacts.ports import ScopedArtifacts
from ai_code_change_agent.application.artifacts.redaction import redact_text
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.domain.attachments import MODEL_MAX_IMAGE_SIDE, sha256

logger = get_logger(__name__)

SCHEMA_VERSION = 1
_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_MAX_CHUNK = 2**31 - 1
# A screenshot is a plain picture: the critical chunks and the harmless colour ones. Text, EXIF and
# private chunks (tEXt, iTXt, eXIf...) are refused.
_PNG_CHUNKS = frozenset(
    {b"PLTE", b"IDAT", b"IEND", b"sRGB", b"gAMA", b"cHRM", b"pHYs", b"tRNS", b"sBIT", b"bKGD"}
)
# colour type -> allowed bit depths (PNG specification, table 11.1)
_COLOR_DEPTHS = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
_INFLATE_STEP = 64 * 1024
_MAX_URL = 500
_MAX_TITLE = 200
_MAX_LABEL = 80
_ONE_LINE = re.compile(r"\s+")


class ScreenshotInvalidError(Exception):
    """The screenshot was refused; `code` is one of a fixed set and never echoes content."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class ValidatedScreenshot:
    png: bytes = field(repr=False)
    sha256: str
    width: int
    height: int
    mime_type: str = "image/png"


def validate_screenshot_b64(
    data_b64: str, *, max_bytes: int, max_side: int = MODEL_MAX_IMAGE_SIDE
) -> ValidatedScreenshot:
    if not data_b64:
        raise ScreenshotInvalidError("empty")
    # Check the encoded length first so an oversized payload is never decoded.
    if len(data_b64) > (max_bytes + 2) // 3 * 4:
        raise ScreenshotInvalidError("too_large")
    try:
        png = base64.b64decode(data_b64.encode("ascii"), validate=True)
    except (binascii.Error, ValueError) as exc:  # includes non-ASCII text
        raise ScreenshotInvalidError("not_base64") from exc
    if not png:
        raise ScreenshotInvalidError("empty")
    if len(png) > max_bytes:
        raise ScreenshotInvalidError("too_large")
    width, height = _check_png(png, max_side)
    return ValidatedScreenshot(png=png, sha256=sha256(png), width=width, height=height)


_CHUNK_LENGTHS = {b"sRGB": (1, 1), b"gAMA": (4, 4), b"cHRM": (32, 32), b"pHYs": (9, 9)}


def _chunk_length_ok(kind: bytes, length: int) -> bool:
    """Fixed sizes for the small colour chunks: no room to hide data in them."""
    if kind in _CHUNK_LENGTHS:
        low, high = _CHUNK_LENGTHS[kind]
        return low <= length <= high
    if kind == b"PLTE":
        return length % 3 == 0 and 3 <= length <= 768
    if kind in (b"tRNS", b"sBIT", b"bKGD"):
        return length <= 256 if kind == b"tRNS" else length <= 6
    return True


def _check_png(png: bytes, max_side: int) -> tuple[int, int]:
    if not png.startswith(_SIGNATURE):
        raise ScreenshotInvalidError("not_png")
    pos = len(_SIGNATURE)
    width = height = 0
    idat: list[bytes] = []
    first = True
    ended = False
    last = b""
    while pos < len(png):
        if ended:  # nothing may follow IEND
            raise ScreenshotInvalidError("truncated_or_corrupt")
        if pos + 12 > len(png):
            raise ScreenshotInvalidError("truncated_or_corrupt")
        (length,) = struct.unpack(">I", png[pos : pos + 4])
        kind = png[pos + 4 : pos + 8]
        end = pos + 8 + length
        if length > _MAX_CHUNK or end + 4 > len(png):
            raise ScreenshotInvalidError("truncated_or_corrupt")
        body = png[pos + 8 : end]
        (crc,) = struct.unpack(">I", png[end : end + 4])
        if zlib.crc32(kind + body) != crc:
            raise ScreenshotInvalidError("truncated_or_corrupt")
        if first:
            if kind != b"IHDR" or length != 13:
                raise ScreenshotInvalidError("truncated_or_corrupt")
            width, height = struct.unpack(">II", body[:8])
            if not (1 <= width <= max_side and 1 <= height <= max_side):
                raise ScreenshotInvalidError("bad_dimensions")
            if body[9] not in _COLOR_DEPTHS or body[8] not in _COLOR_DEPTHS[body[9]]:
                raise ScreenshotInvalidError("truncated_or_corrupt")
            if body[10] != 0 or body[11] != 0 or body[12] not in (0, 1):  # deflate, adaptive
                raise ScreenshotInvalidError("truncated_or_corrupt")
            first = False
        elif kind not in _PNG_CHUNKS or not _chunk_length_ok(kind, length):
            raise ScreenshotInvalidError("truncated_or_corrupt")  # a plain picture only
        elif kind == b"IDAT":
            if idat and last != b"IDAT":  # the pixel data is one contiguous run
                raise ScreenshotInvalidError("truncated_or_corrupt")
            idat.append(body)
        elif kind == b"IEND":
            ended = True
        last = kind
        pos = end + 4
    if not ended or not idat:
        raise ScreenshotInvalidError("truncated_or_corrupt")
    _check_pixel_stream(b"".join(idat), width, height)
    return width, height


def _check_pixel_stream(data: bytes, width: int, height: int) -> None:
    """Inflate with a hard output cap, discarding the output: detects corruption and bombs."""
    # Worst case is 16-bit RGBA (8 bytes a pixel) plus one filter byte a row; interlacing adds
    # rows, so allow two filter bytes a row and a little slack.
    cap = width * height * 8 + 2 * height + 64
    inflater = zlib.decompressobj()
    produced = 0
    pending = data
    try:
        while pending and not inflater.eof:
            produced += len(inflater.decompress(pending, _INFLATE_STEP))
            pending = inflater.unconsumed_tail
            if produced > cap:
                raise ScreenshotInvalidError("truncated_or_corrupt")
        produced += len(inflater.flush())
    except zlib.error as exc:
        raise ScreenshotInvalidError("truncated_or_corrupt") from exc
    if produced > cap or not inflater.eof or inflater.unused_data:
        raise ScreenshotInvalidError("truncated_or_corrupt")


def safe_page_url(url: str) -> tuple[str, str]:
    """(scheme://host[:port]/path, host), no userinfo, query or fragment; ("", "") if unusable."""
    if any(ord(c) < 33 or ord(c) == 127 for c in url):
        return "", ""
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        port = parts.port
    except ValueError:
        return "", ""
    if parts.scheme.lower() not in ("http", "https") or not host:
        return "", ""
    shown = f"[{host}]" if ":" in host else host
    if port is not None:
        shown = f"{shown}:{port}"
    return f"{parts.scheme.lower()}://{shown}{parts.path}"[:_MAX_URL], host


def _one_line(text: str, limit: int) -> str:
    cleaned = "".join(" " if c.isspace() else c for c in text)
    cleaned = "".join(c for c in cleaned if unicodedata.category(c) not in ("Cc", "Cf", "Zl", "Zp"))
    return _ONE_LINE.sub(" ", cleaned).strip()[:limit]


def safe_title(title: str) -> str:
    return _one_line(title, _MAX_TITLE)


@dataclass(frozen=True)
class BrowserEvidenceContext:
    scope: ArtifactScope
    issue_key: str
    session_id: str


@dataclass(frozen=True)
class StoredEvidence:
    screenshot_artifact_id: str
    evidence_artifact_id: str
    sha256: str
    size: int
    deduplicated: bool
    index: int  # 1-based number of this attempt's distinct screenshots


class EvidenceStoreError(Exception):
    """`code` is screenshot_limit or store_failed."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _utc_now() -> datetime:
    return datetime.now(UTC)


class BrowserEvidenceSink:
    def __init__(
        self,
        artifacts: ScopedArtifacts,
        context: BrowserEvidenceContext,
        *,
        max_screenshots: int,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._artifacts = artifacts
        self._context = context
        self._max = max_screenshots
        self._clock = clock
        self._lock = asyncio.Lock()  # the limit check and the put must not interleave

    async def store(
        self, shot: ValidatedScreenshot, *, label: str, url: str, title: str
    ) -> StoredEvidence:
        async with self._lock:
            return await self._store(shot, label, url, title)

    async def _store(
        self, shot: ValidatedScreenshot, label: str, url: str, title: str
    ) -> StoredEvidence:
        scope = self._context.scope
        kind = ArtifactKind.BROWSER_SCREENSHOT
        try:
            listed = await self._artifacts.list(scope)
            existing = [m for m in listed if m.kind is kind]
            same = next((m for m in existing if m.sha256 == shot.sha256), None)
            if same is not None:
                records = sum(1 for m in listed if m.kind is ArtifactKind.BROWSER_EVIDENCE)
                if records >= 3 * self._max:  # repeated captures of one page are not unbounded
                    raise EvidenceStoreError("screenshot_limit")
                screenshot_id, index, dedup = same.id, existing.index(same) + 1, True
            elif len(existing) >= self._max:
                raise EvidenceStoreError("screenshot_limit")
            else:
                screenshot_id = (await self._artifacts.put(scope, kind, shot.png)).id
                index, dedup = len(existing) + 1, False
            kind = ArtifactKind.BROWSER_EVIDENCE
            record = self._record(shot, screenshot_id, label, url, title)
            evidence = await self._artifacts.put(scope, kind, record)
        except EvidenceStoreError:
            raise
        except Exception as exc:
            logger.warning("browser_evidence_store_failed", code="store_failed", kind=str(kind))
            raise EvidenceStoreError("store_failed") from exc
        return StoredEvidence(screenshot_id, evidence.id, shot.sha256, len(shot.png), dedup, index)

    def _record(
        self, shot: ValidatedScreenshot, screenshot_id: str, label: str, url: str, title: str
    ) -> bytes:
        page_url, host = safe_page_url(url)
        scope = self._context.scope
        payload = {
            "schema_version": SCHEMA_VERSION,
            "issue_key": self._context.issue_key,
            "attempt_id": str(scope.attempt_id),
            "request_id": str(scope.request_id),
            "session_id": self._context.session_id,
            "label": _one_line(redact_text(_one_line(label, 1000))[0], _MAX_LABEL),
            "url": page_url,
            "host": host,
            "title": redact_text(safe_title(title))[0],
            "captured_at": self._clock().astimezone(UTC).isoformat(),
            "screenshot_artifact_id": screenshot_id,
            "sha256": shot.sha256,
            "size": len(shot.png),
            "width": shot.width,
            "height": shot.height,
            "mime_type": shot.mime_type,
        }
        return json.dumps(payload, sort_keys=True).encode()
