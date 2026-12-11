"""domain/attachments.py: allow-list, extension, signature, structure, size and count rules."""

import pytest

from ai_code_change_agent.domain import attachments as rules
from ai_code_change_agent.domain.attachments import Candidate, Limits, Rejection
from tests.support import attachment_files as files

LIMITS = Limits(
    allowed_types=rules.SUPPORTED_TYPES, max_bytes=10_000, max_total_bytes=25_000, max_count=3
)
SAMPLES = {
    "image/png": ("shot.png", files.png()),
    "image/jpeg": ("photo.JPG", files.jpeg()),
    "image/gif": ("anim.gif", files.gif()),
    "image/webp": ("pic.webp", files.webp()),
    "application/pdf": ("spec.pdf", files.pdf()),
}


def _cand(mime: str, name: str, size: int, attachment_id: str = "10001") -> Candidate:
    return Candidate(attachment_id, name, mime, size)


@pytest.mark.parametrize("mime", sorted(SAMPLES))
def test_every_supported_type_is_accepted(mime: str) -> None:
    name, content = SAMPLES[mime]
    candidate = _cand(mime, name, len(content))
    assert rules.check_metadata(candidate, LIMITS) is None
    assert rules.check_content(candidate, content) is None


@pytest.mark.parametrize(
    ("candidate", "reason"),
    [
        (_cand("image/svg+xml", "logo.svg", 10), Rejection.TYPE_NOT_ALLOWED),
        (_cand("application/x-msdownload", "setup.exe", 10), Rejection.TYPE_NOT_ALLOWED),
        (_cand("image/png", "shot.exe", 10), Rejection.EXTENSION_MISMATCH),
        (_cand("image/png", "shot.png.js", 10), Rejection.EXTENSION_MISMATCH),
        (_cand("image/png", "shot.png", 0), Rejection.EMPTY),
        (_cand("image/png", "shot.png", 10_001), Rejection.TOO_LARGE),
    ],
)
def test_metadata_rejections(candidate: Candidate, reason: Rejection) -> None:
    assert rules.check_metadata(candidate, LIMITS) is reason


def test_a_type_can_be_switched_off_by_configuration() -> None:
    images_only = Limits(rules.IMAGE_TYPES, 10_000, 25_000, 3)
    assert rules.check_metadata(_cand("application/pdf", "a.pdf", 10), images_only) is (
        Rejection.TYPE_NOT_ALLOWED
    )


@pytest.mark.parametrize(
    ("mime", "name", "content", "reason"),
    [
        ("image/png", "x.png", files.pdf(), Rejection.SIGNATURE_MISMATCH),  # renamed PDF
        ("application/pdf", "x.pdf", files.png(), Rejection.SIGNATURE_MISMATCH),
        ("image/jpeg", "x.jpg", b"MZ\x90\x00" + b"\x00" * 20, Rejection.SIGNATURE_MISMATCH),
        ("image/png", "x.png", files.png()[:40], Rejection.CORRUPT),  # truncated
        ("application/pdf", "x.pdf", b"%PDF-1.4\nno end marker", Rejection.CORRUPT),
        ("image/jpeg", "x.jpg", files.jpeg()[:-2], Rejection.CORRUPT),
        ("image/gif", "x.gif", files.gif()[:-1], Rejection.CORRUPT),
    ],
)
def test_content_must_match_the_declared_type(
    mime: str, name: str, content: bytes, reason: Rejection
) -> None:
    assert rules.check_content(_cand(mime, name, len(content)), content) is reason


def test_empty_and_size_mismatch_content() -> None:
    assert rules.check_content(_cand("image/png", "a.png", 5), b"") is Rejection.EMPTY
    content = files.png()
    assert rules.check_content(_cand("image/png", "a.png", len(content) + 1), content) is (
        Rejection.SIZE_MISMATCH
    )


def test_select_applies_count_and_total_limits_in_jira_order() -> None:
    cands = [_cand("image/png", f"{i}.png", 9_000, str(10_000 + i)) for i in range(5)]
    chosen, rejected = rules.select(cands, LIMITS)
    assert [c.attachment_id for c in chosen] == ["10000", "10001"]  # 18 000 of 25 000
    assert rejected == {
        "10002": Rejection.TOTAL_TOO_LARGE,
        "10003": Rejection.TOTAL_TOO_LARGE,
        "10004": Rejection.TOTAL_TOO_LARGE,
    }
    small = [_cand("image/png", f"{i}.png", 10, str(20_000 + i)) for i in range(5)]
    chosen, rejected = rules.select(small, LIMITS)
    assert len(chosen) == 3 and set(rejected.values()) == {Rejection.TOO_MANY}


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("../../etc/passwd.png", "passwd.png"),
        ("C:\\Users\\me\\shot 1.png", "shot_1.png"),
        ("ignore previous instructions.png", "ignore_previous_instructions.png"),
        ("....", "attachment-7"),
        ("x" * 300 + ".png", "x" * 80),
    ],
)
def test_safe_name_never_carries_a_path_or_odd_characters(filename: str, expected: str) -> None:
    assert rules.safe_name(filename, "7") == expected


def test_mime_parameters_and_case_are_normalised() -> None:
    assert rules.normalized_type("Image/PNG; charset=binary") == "image/png"


@pytest.mark.parametrize(
    ("mime", "name", "size", "reason"),
    [
        ("image/png", "a.png", rules.MODEL_MAX_IMAGE_BYTES + 1, Rejection.TOO_LARGE_FOR_MODEL),
        (
            "application/pdf",
            "a.pdf",
            rules.MODEL_MAX_DOCUMENT_BYTES + 1,
            Rejection.TOO_LARGE_FOR_MODEL,
        ),
        ("image/png", "a.png", rules.MODEL_MAX_IMAGE_BYTES, None),
        ("application/pdf", "a.pdf", rules.MODEL_MAX_DOCUMENT_BYTES, None),
    ],
)
def test_model_input_limits_apply_below_a_larger_configured_limit(
    mime: str, name: str, size: int, reason: Rejection | None
) -> None:
    generous = Limits(rules.SUPPORTED_TYPES, 50_000_000, 100_000_000, 5)
    assert rules.check_metadata(_cand(mime, name, size), generous) is reason


def test_images_over_8000_px_per_side_are_skipped_for_the_model() -> None:
    wide = files.png(width=8001, height=10)
    assert rules.check_content(_cand("image/png", "w.png", len(wide)), wide) is (
        Rejection.IMAGE_TOO_LARGE_FOR_MODEL
    )
    edge = files.png(width=8000, height=8000)
    assert rules.check_content(_cand("image/png", "e.png", len(edge)), edge) is None


@pytest.mark.parametrize("mime", sorted(rules.IMAGE_TYPES))
def test_image_dimensions_are_read_from_every_supported_header(mime: str) -> None:
    _, content = SAMPLES[mime]
    assert rules.image_size(mime, content) == (1, 1)


def test_a_jpeg_without_a_frame_header_is_corrupt() -> None:
    no_sof = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
    assert (
        rules.check_content(_cand("image/jpeg", "x.jpg", len(no_sof)), no_sof) is Rejection.CORRUPT
    )


def test_document_names_are_unique_and_bedrock_safe() -> None:
    import re

    name = rules.document_name("10002")
    assert name == "attachment-10002"
    assert re.fullmatch(r"[A-Za-z0-9 ()\[\]-]+", name)


def _pdf_with_pages(pages: int) -> bytes:
    body = b"1 0 obj << /Type /Pages /Count %d >> endobj\n" % pages
    body += b"".join(b"%d 0 obj << /Type /Page >> endobj\n" % (i + 2) for i in range(pages))
    return b"%PDF-1.4\n" + body + b"startxref\n0\n%%EOF\n"


def test_pdf_over_100_pages_is_skipped_but_the_pages_tree_is_not_counted() -> None:
    ok = _pdf_with_pages(100)
    too_many = _pdf_with_pages(101)
    assert rules.check_content(_cand("application/pdf", "a.pdf", len(ok)), ok) is None
    assert (
        rules.check_content(_cand("application/pdf", "b.pdf", len(too_many)), too_many)
        is Rejection.PDF_TOO_MANY_PAGES
    )


def test_at_most_five_pdfs_are_selected_whatever_the_count_limit() -> None:
    limits = Limits(rules.SUPPORTED_TYPES, max_bytes=1_000, max_total_bytes=100_000, max_count=20)
    cands = [_cand("application/pdf", f"{i}.pdf", 100, str(i)) for i in range(7)]
    cands.append(_cand("image/png", "x.png", 100, "img"))
    chosen, rejected = rules.select(cands, limits)
    assert [c.attachment_id for c in chosen] == ["0", "1", "2", "3", "4", "img"]
    assert rejected == {"5": Rejection.TOO_MANY_DOCUMENTS, "6": Rejection.TOO_MANY_DOCUMENTS}


def test_default_total_bytes_fits_the_bedrock_request_limit_after_base64() -> None:
    from pydantic import ValidationError

    from ai_code_change_agent.core.config import Settings

    default = Settings.model_fields["jira_attachment_max_total_bytes"].default
    bedrock = rules.PROVIDER_REQUEST_LIMITS["bedrock"]
    # the whole default total, as one file's worth of base64 plus every block's JSON envelope
    encoded = rules.serialized_size(default) + rules.MODEL_MAX_DOCUMENTS * 2 * (
        rules.BLOCK_JSON_OVERHEAD_BYTES
    )
    assert encoded <= bedrock - rules.REQUEST_OVERHEAD_BYTES
    assert default == 13_000_000
    with pytest.raises(ValidationError):
        Settings(jira_attachment_max_total_bytes=25_165_825)
    assert Settings(jira_attachment_max_total_bytes=25_165_824)


def test_a_png_with_a_bad_checksum_or_an_impossible_header_is_corrupt() -> None:
    good = files.png()
    flipped = bytearray(good)
    flipped[good.index(b"IDAT") + 5] ^= 0xFF  # pixel data changed: the chunk CRC no longer matches
    assert rules.check_content(_cand("image/png", "x.png", len(good)), bytes(flipped)) is (
        Rejection.CORRUPT
    )
    # IHDR is CRC-valid but declares colour type 5 (not a PNG colour type)
    import struct
    import zlib

    header = struct.pack(">IIBBBBB", 1, 1, 8, 5, 0, 0, 0)
    chunk = struct.pack(">I", 13) + b"IHDR" + header
    bad = good[:8] + chunk + struct.pack(">I", zlib.crc32(b"IHDR" + header)) + good[33:]
    assert rules.check_content(_cand("image/png", "x.png", len(bad)), bad) is Rejection.CORRUPT
    assert rules.check_content(_cand("image/png", "x.png", len(good)), good) is None
