"""Screenshot validation and evidence storage: untrusted PNG bytes in, scoped artifacts out."""

import base64
import json
import struct
import uuid
import zlib
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ai_code_change_agent.application.artifacts.errors import ArtifactNotFoundError
from ai_code_change_agent.application.artifacts.models import (
    ArtifactKind,
    ArtifactMeta,
    ArtifactScope,
)
from ai_code_change_agent.application.artifacts.service import ArtifactService
from ai_code_change_agent.application.browser.evidence import (
    BrowserEvidenceContext,
    BrowserEvidenceSink,
    EvidenceStoreError,
    ScreenshotInvalidError,
    ValidatedScreenshot,
    safe_page_url,
    safe_title,
    validate_screenshot_b64,
)
from tests.support import attachment_files as files
from tests.support.local_artifact_store import LocalFilesystemArtifactStore

MAX = 1_000_000
NOW = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def png_with(
    width: int = 1, height: int = 1, *, idat: bytes | None = None, end: bool = True
) -> bytes:
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    pixels = idat if idat is not None else zlib.compress(b"\x00" + b"\x01\x02\x03" * width)
    if idat is None:
        pixels = zlib.compress((b"\x00" + b"\x01\x02\x03" * width) * height)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", pixels)
        + (chunk(b"IEND", b"") if end else b"")
    )


def code_of(data: str, **kw: int) -> str:
    with pytest.raises(ScreenshotInvalidError) as info:
        validate_screenshot_b64(data, max_bytes=kw.get("max_bytes", MAX))
    return info.value.code


def test_a_valid_png_is_accepted_with_its_hash_and_size() -> None:
    raw = png_with(40, 30)
    shot = validate_screenshot_b64(b64(raw), max_bytes=MAX)
    assert (shot.png, shot.width, shot.height, shot.mime_type) == (raw, 40, 30, "image/png")
    assert len(shot.sha256) == 64
    assert "PNG" not in repr(shot)  # bytes stay out of logs


def test_the_shared_test_png_and_a_one_pixel_png_are_accepted() -> None:
    assert validate_screenshot_b64(b64(files.png()), max_bytes=MAX).width == 1
    assert validate_screenshot_b64(b64(png_with(1, 1)), max_bytes=MAX).height == 1


def test_empty_input_is_refused() -> None:
    assert code_of("") == "empty"


def test_a_truncated_png_is_refused() -> None:
    raw = png_with(10, 10)
    for cut in (len(raw) - 1, len(raw) - 12, 40, 20, 9):
        assert code_of(b64(raw[:cut])) == "truncated_or_corrupt"


def test_a_bad_crc_is_refused() -> None:
    raw = bytearray(png_with(10, 10))
    raw[20] ^= 0xFF  # inside IHDR
    assert code_of(b64(bytes(raw))) == "truncated_or_corrupt"
    raw = bytearray(png_with(10, 10))
    raw[-20] ^= 0xFF  # inside IDAT
    assert code_of(b64(bytes(raw))) == "truncated_or_corrupt"


def test_a_missing_iend_is_refused() -> None:
    assert code_of(b64(png_with(5, 5, end=False))) == "truncated_or_corrupt"


def test_bytes_after_iend_are_refused() -> None:
    assert code_of(b64(png_with(5, 5) + b"junk")) == "truncated_or_corrupt"


def test_other_image_formats_are_not_png() -> None:
    assert code_of(b64(files.jpeg())) == "not_png"
    assert code_of(b64(files.gif())) == "not_png"
    assert code_of(b64(b"plain text, not an image")) == "not_png"


@pytest.mark.parametrize("text", ["not base64!!", "abc", "####", "\u00e9\u00e9\u00e9\u00e9"])
def test_text_that_is_not_base64_is_refused(text: str) -> None:
    assert code_of(text) == "not_base64"


def test_base64_is_strict_about_whitespace_and_garbage() -> None:
    encoded = b64(png_with(3, 3))
    assert code_of(encoded[:20] + "\n" + encoded[20:]) == "not_base64"
    assert code_of(" " + encoded) == "not_base64"
    assert code_of(encoded + "!!!!") == "not_base64"
    assert code_of("data:image/png;base64," + encoded) == "not_base64"


def test_an_oversized_payload_is_refused_before_and_after_decoding() -> None:
    raw = png_with(50, 50)
    assert code_of(b64(raw), max_bytes=len(raw) - 1) == "too_large"
    huge = "A" * (4 * (MAX // 3 + 2))
    assert code_of(huge) == "too_large"  # by encoded length: never decoded
    assert validate_screenshot_b64(b64(raw), max_bytes=len(raw)).png == raw


def test_dimensions_must_be_between_one_and_the_maximum() -> None:
    assert code_of(b64(png_with(0, 5, idat=zlib.compress(b"")))) == "bad_dimensions"
    assert code_of(b64(png_with(5, 0, idat=zlib.compress(b"")))) == "bad_dimensions"
    assert code_of(b64(png_with(8001, 1, idat=zlib.compress(b"")))) == "bad_dimensions"
    with pytest.raises(ScreenshotInvalidError) as info:
        validate_screenshot_b64(b64(png_with(20, 20)), max_bytes=MAX, max_side=19)
    assert info.value.code == "bad_dimensions"
    ok = validate_screenshot_b64(b64(png_with(20, 20)), max_bytes=MAX, max_side=20)
    assert ok.width == 20


def test_a_decompression_bomb_is_refused_without_inflating_it() -> None:
    bomb = zlib.compress(b"\x00" * 200_000_000, 9)
    assert len(bomb) < 300_000
    assert code_of(b64(png_with(10, 10, idat=bomb)), max_bytes=10_000_000) == "truncated_or_corrupt"


def test_an_ihdr_that_lies_about_the_dimensions_is_refused() -> None:
    too_much = zlib.compress(b"\x00" * 5000)  # far more than a 2x2 image can hold
    assert code_of(b64(png_with(2, 2, idat=too_much))) == "truncated_or_corrupt"


def test_corrupt_or_incomplete_pixel_data_is_refused() -> None:
    good = zlib.compress(b"\x00\x01\x02\x03")
    assert code_of(b64(png_with(1, 1, idat=good[:-4]))) == "truncated_or_corrupt"
    assert code_of(b64(png_with(1, 1, idat=b"not zlib data"))) == "truncated_or_corrupt"
    assert code_of(b64(png_with(1, 1, idat=good + b"extra"))) == "truncated_or_corrupt"


def test_urls_lose_userinfo_query_and_fragment() -> None:
    url, host = safe_page_url("https://user:pw@App.Example.com:8443/a/b?token=abc#access_token=xyz")
    assert (url, host) == ("https://app.example.com:8443/a/b", "app.example.com")
    assert safe_page_url("http://localhost:3000/?sid=1") == ("http://localhost:3000/", "localhost")
    assert safe_page_url("HTTP://EXAMPLE.com") == ("http://example.com", "example.com")


def test_ipv6_hosts_keep_their_brackets_in_the_url() -> None:
    assert safe_page_url("http://[::1]:8080/x?q=1") == ("http://[::1]:8080/x", "::1")


@pytest.mark.parametrize(
    "url",
    ["", "ftp://example.com/x", "file:///etc/passwd", "javascript:alert(1)", "not a url",
     "http://", "//example.com/x", "http://example.com:99999/", "http://exa mple.com/",
     "http://example.com/\nx"],
)  # fmt: skip
def test_unusable_urls_give_nothing(url: str) -> None:
    assert safe_page_url(url) == ("", "")


def test_long_urls_are_cut() -> None:
    url, _ = safe_page_url("https://example.com/" + "a" * 2000)
    assert len(url) == 500


def test_titles_are_one_clean_line() -> None:
    assert safe_title("Hello\n\tWorld\x00\x07 \u202e!") == "Hello World !"
    assert len(safe_title("t" * 1000)) == 200
    assert safe_title("") == ""


# --- the sink ---------------------------------------------------------------------------------


@pytest.fixture
def artifacts(tmp_path: Path) -> ArtifactService:
    return ArtifactService(LocalFilesystemArtifactStore(tmp_path / "a"))


def new_scope() -> ArtifactScope:
    return ArtifactScope(uuid.uuid4(), uuid.uuid4())


def make_sink(
    artifacts: object, scope: ArtifactScope | None = None, limit: int = 3
) -> BrowserEvidenceSink:
    context = BrowserEvidenceContext(scope or new_scope(), "KAN-7", "sess-1")
    return BrowserEvidenceSink(
        artifacts,  # type: ignore[arg-type]
        context,
        max_screenshots=limit,
        clock=lambda: NOW,
    )


def shot(width: int = 4, height: int = 3) -> ValidatedScreenshot:
    return validate_screenshot_b64(b64(png_with(width, height)), max_bytes=MAX)


async def kinds_of(artifacts: ArtifactService, scope: ArtifactScope) -> list[ArtifactKind]:
    return [m.kind for m in await artifacts.list(scope)]


async def test_first_capture_stores_the_png_verbatim_and_an_evidence_record(
    artifacts: ArtifactService,
) -> None:
    scope = new_scope()
    sink = make_sink(artifacts, scope)
    s = shot()
    out = await sink.store(s, label="login page", url="https://a.test/login?x=1", title="Login")
    assert (out.deduplicated, out.index, out.size, out.sha256) == (False, 1, len(s.png), s.sha256)
    assert out.screenshot_artifact_id.startswith("art_")
    assert out.evidence_artifact_id != out.screenshot_artifact_id
    assert await artifacts.get(scope, out.screenshot_artifact_id) == s.png
    shot_meta = await artifacts.meta(scope, out.screenshot_artifact_id)
    evidence_meta = await artifacts.meta(scope, out.evidence_artifact_id)
    assert (shot_meta.kind, evidence_meta.kind) == (
        ArtifactKind.BROWSER_SCREENSHOT,
        ArtifactKind.BROWSER_EVIDENCE,
    )
    assert (shot_meta.size, shot_meta.sha256, shot_meta.redactions) == (len(s.png), s.sha256, 0)


async def test_the_evidence_record_has_exactly_the_agreed_keys(
    artifacts: ArtifactService,
) -> None:
    scope = new_scope()
    s = shot(7, 5)
    out = await make_sink(artifacts, scope).store(
        s, label="home", url="https://User:pw@A.test/p?token=zzz#frag", title="Home\npage"
    )
    record = json.loads(await artifacts.get(scope, out.evidence_artifact_id))
    assert record == {
        "schema_version": 1,
        "issue_key": "KAN-7",
        "attempt_id": str(scope.attempt_id),
        "request_id": str(scope.request_id),
        "session_id": "sess-1",
        "label": "home",
        "url": "https://a.test/p",
        "host": "a.test",
        "title": "Home page",
        "captured_at": "2026-01-02T03:04:05+00:00",
        "screenshot_artifact_id": out.screenshot_artifact_id,
        "sha256": s.sha256,
        "size": len(s.png),
        "width": 7,
        "height": 5,
        "mime_type": "image/png",
    }


async def test_secret_looking_labels_and_titles_never_reach_the_record(
    artifacts: ArtifactService,
) -> None:
    scope = new_scope()
    out = await make_sink(artifacts, scope).store(
        shot(),
        label="after login password=hunter2hunter2\nsecond line " + "x" * 200,
        url="https://a.test/",
        title="token=abcdefgh12345678",
    )
    text = (await artifacts.get(scope, out.evidence_artifact_id)).decode()
    record = json.loads(text)
    assert "hunter2" not in text and "abcdefgh12345678" not in text
    assert "\n" not in record["label"] and len(record["label"]) <= 80
    assert "[REDACTED" in record["label"]


async def test_the_same_screenshot_twice_reuses_the_artifact(
    artifacts: ArtifactService,
) -> None:
    scope = new_scope()
    sink = make_sink(artifacts, scope)
    first = await sink.store(shot(), label="a", url="https://a.test/", title="t")
    second = await sink.store(shot(), label="b", url="https://a.test/", title="t")
    assert second.deduplicated and second.screenshot_artifact_id == first.screenshot_artifact_id
    assert second.index == 1
    kinds = await kinds_of(artifacts, scope)
    assert kinds.count(ArtifactKind.BROWSER_SCREENSHOT) == 1
    assert second.evidence_artifact_id != first.evidence_artifact_id


async def test_the_limit_counts_distinct_screenshots_and_still_allows_a_duplicate(
    artifacts: ArtifactService,
) -> None:
    sink = make_sink(artifacts, limit=2)
    a = await sink.store(shot(2, 2), label="a", url="https://a.test/", title="")
    b = await sink.store(shot(3, 3), label="b", url="https://a.test/", title="")
    assert (a.index, b.index) == (1, 2)
    with pytest.raises(EvidenceStoreError) as info:
        await sink.store(shot(4, 4), label="c", url="https://a.test/", title="")
    assert info.value.code == "screenshot_limit"
    again = await sink.store(shot(2, 2), label="a2", url="https://a.test/", title="")
    assert again.deduplicated and again.index == 1


async def test_a_refused_capture_leaves_nothing_behind(artifacts: ArtifactService) -> None:
    scope = new_scope()
    sink = make_sink(artifacts, scope, limit=1)
    await sink.store(shot(2, 2), label="a", url="https://a.test/", title="")
    before = await kinds_of(artifacts, scope)
    with pytest.raises(EvidenceStoreError):
        await sink.store(shot(3, 3), label="b", url="https://a.test/", title="")
    assert await kinds_of(artifacts, scope) == before


async def test_attempts_are_isolated_even_for_identical_bytes(
    artifacts: ArtifactService,
) -> None:
    scope_a, scope_b = new_scope(), new_scope()
    a = await make_sink(artifacts, scope_a).store(
        shot(), label="x", url="https://a.test/", title=""
    )
    b = await make_sink(artifacts, scope_b).store(
        shot(), label="x", url="https://a.test/", title=""
    )
    assert not b.deduplicated and b.screenshot_artifact_id != a.screenshot_artifact_id
    assert b.index == 1
    with pytest.raises(ArtifactNotFoundError):
        await artifacts.get(scope_a, b.screenshot_artifact_id)
    with pytest.raises(ArtifactNotFoundError):
        await artifacts.get(scope_b, a.evidence_artifact_id)
    # a retry attempt of the same request is a separate scope too
    retry = ArtifactScope(scope_a.request_id, uuid.uuid4())
    c = await make_sink(artifacts, retry).store(shot(), label="x", url="https://a.test/", title="")
    assert not c.deduplicated and c.index == 1


class FailingOn:
    """A real service whose put fails for chosen kinds."""

    def __init__(self, inner: ArtifactService, *kinds: ArtifactKind) -> None:
        self._inner = inner
        self._kinds = kinds
        self.puts: list[ArtifactKind] = []

    async def put(self, scope: ArtifactScope, kind: ArtifactKind, content: bytes) -> ArtifactMeta:
        if kind in self._kinds:
            raise RuntimeError("disk on fire password=hunter2hunter2")
        self.puts.append(kind)
        return await self._inner.put(scope, kind, content)

    async def list(self, scope: ArtifactScope) -> list[ArtifactMeta]:
        return await self._inner.list(scope)


async def test_a_failing_screenshot_put_is_a_store_failure(artifacts: ArtifactService) -> None:
    failing = FailingOn(artifacts, ArtifactKind.BROWSER_SCREENSHOT)
    with pytest.raises(EvidenceStoreError) as info:
        await make_sink(failing).store(shot(), label="a", url="https://a.test/", title="")
    assert info.value.code == "store_failed"
    assert "hunter2" not in str(info.value)
    assert failing.puts == []


async def test_a_failing_evidence_put_after_the_screenshot_is_still_a_failure(
    artifacts: ArtifactService,
) -> None:
    failing = FailingOn(artifacts, ArtifactKind.BROWSER_EVIDENCE)
    with pytest.raises(EvidenceStoreError) as info:
        await make_sink(failing).store(shot(), label="a", url="https://a.test/", title="")
    assert info.value.code == "store_failed"
    assert failing.puts == [ArtifactKind.BROWSER_SCREENSHOT]


async def test_a_failing_listing_is_a_store_failure(artifacts: ArtifactService) -> None:
    class BrokenList(FailingOn):
        async def list(self, scope: ArtifactScope) -> list[ArtifactMeta]:
            raise OSError("boom")

    with pytest.raises(EvidenceStoreError) as info:
        await make_sink(BrokenList(artifacts)).store(
            shot(), label="a", url="https://a.test/", title=""
        )
    assert info.value.code == "store_failed"
