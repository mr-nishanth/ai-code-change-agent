"""Domain rules added for multimodal hardening: image boundaries, PDF structure and encryption,
token estimates, serialized request size and the budget helper (pure functions, no I/O)."""

import base64
import math

import pytest

from ai_code_change_agent.domain import attachments as rules
from ai_code_change_agent.domain.attachments import Budget, Candidate, Limits, Rejection
from tests.support import attachment_files as files


def _cand(mime: str, name: str, size: int, attachment_id: str = "1") -> Candidate:
    return Candidate(attachment_id, name, mime, size)


def _check(mime: str, name: str, content: bytes) -> Rejection | None:
    return rules.check_content(_cand(mime, name, len(content)), content)


# ----- images ------------------------------------------------------------------------------------
VALID_IMAGES = [
    ("image/png", "a.png", files.png()),
    ("image/jpeg", "a.jpg", files.jpeg()),
    ("image/gif", "a.gif", files.gif()),
    ("image/webp", "a.webp", files.webp()),
    ("image/webp", "b.webp", files.webp(640, 480)),
]


@pytest.mark.parametrize(("mime", "name", "content"), VALID_IMAGES)
def test_every_supported_image_format_is_accepted(mime: str, name: str, content: bytes) -> None:
    assert rules.check_metadata(_cand(mime, name, len(content)), _limits()) is None
    assert _check(mime, name, content) is None


@pytest.mark.parametrize(
    ("mime", "name", "build"),
    [
        ("image/png", "a.png", files.png),
        ("image/jpeg", "a.jpg", files.jpeg),
        ("image/gif", "a.gif", files.gif),
        ("image/webp", "a.webp", files.webp),
    ],
)
def test_8000_pixels_per_side_is_the_inclusive_limit(mime: str, name: str, build: object) -> None:
    assert callable(build)
    assert _check(mime, name, build(8000, 7)) is None
    assert _check(mime, name, build(7, 8001)) is Rejection.IMAGE_TOO_LARGE_FOR_MODEL


@pytest.mark.parametrize(
    ("mime", "name", "content"),
    [
        ("image/png", "a.png", files.png(0, 5)),
        ("image/jpeg", "a.jpg", files.jpeg(5, 0)),
        ("image/gif", "a.gif", files.gif(0, 0)),
    ],
)
def test_a_zero_dimension_image_is_corrupt(mime: str, name: str, content: bytes) -> None:
    assert _check(mime, name, content) is Rejection.CORRUPT


def test_one_by_one_and_animated_gifs_are_accepted() -> None:
    assert _check("image/png", "a.png", files.png(1, 1)) is None
    assert _check("image/gif", "a.gif", files.gif(4, 4, frames=5)) is None


@pytest.mark.parametrize(("mime", "name", "content"), VALID_IMAGES[:4])
def test_an_image_cut_before_its_end_marker_is_corrupt(
    mime: str, name: str, content: bytes
) -> None:
    truncated = content[: len(content) // 2 + 4]
    assert _check(mime, name, truncated) is Rejection.CORRUPT


@pytest.mark.parametrize(
    ("mime", "name", "content"),
    [
        ("image/png", "a.png", files.png()),
        ("image/jpeg", "a.jpg", files.jpeg()),
        ("image/gif", "a.gif", files.gif()),
    ],
)
def test_trailing_garbage_after_the_end_marker_is_corrupt(
    mime: str, name: str, content: bytes
) -> None:
    assert _check(mime, name, content + b"<script>alert(1)</script>") is Rejection.CORRUPT


def test_image_byte_limit_is_inclusive_at_3_75_mb() -> None:
    limits = _limits(max_bytes=10_000_000)
    at = _cand("image/png", "a.png", rules.MODEL_MAX_IMAGE_BYTES)
    over = _cand("image/png", "a.png", rules.MODEL_MAX_IMAGE_BYTES + 1)
    assert rules.check_metadata(at, limits) is None
    assert rules.check_metadata(over, limits) is Rejection.TOO_LARGE_FOR_MODEL
    exact = files.png_of_size(rules.MODEL_MAX_IMAGE_BYTES)
    assert len(exact) == rules.MODEL_MAX_IMAGE_BYTES and _check("image/png", "a.png", exact) is None


@pytest.mark.parametrize(
    ("mime", "name", "content", "reason"),
    [
        ("image/png", "a.jpg", files.png(), Rejection.EXTENSION_MISMATCH),  # wrong extension
        ("image/png", "a.png", files.jpeg(), Rejection.SIGNATURE_MISMATCH),  # wrong MIME
        ("image/jpeg", "a.jpg", files.png(), Rejection.SIGNATURE_MISMATCH),
        ("image/png", "a.png", b"MZ\x90\x00" + b"\x00" * 60, Rejection.SIGNATURE_MISMATCH),
        ("application/pdf", "a.png", files.pdf(), Rejection.EXTENSION_MISMATCH),
        ("image/png", "a.png", b"", Rejection.EMPTY),
    ],
)
def test_mime_extension_and_content_must_agree(
    mime: str, name: str, content: bytes, reason: Rejection
) -> None:
    meta = rules.check_metadata(_cand(mime, name, max(len(content), 1)), _limits())
    assert (meta or _check(mime, name, content)) is reason


def test_image_token_estimate_is_flat_per_size_never_per_byte() -> None:
    small = files.png(100, 100)
    padded = files.png_of_size(2_000_000, 100, 100)
    assert rules.estimated_tokens("image/png", small) == rules.estimated_tokens("image/png", padded)
    assert rules.estimated_tokens("image/png", small) == math.ceil(100 / 28) ** 2
    assert rules.estimated_tokens("image/jpeg", files.jpeg(8000, 8000)) == rules.IMAGE_TOKENS_MAX


# ----- PDFs ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("size", [1_000, 330_000, 450_000, 3_000_000])
def test_pdfs_of_every_size_class_are_accepted(size: int) -> None:
    content = files.pdf(3, size)
    assert len(content) == size and _check("application/pdf", "a.pdf", content) is None


def test_an_encrypted_pdf_is_rejected_with_its_own_reason() -> None:
    assert _check("application/pdf", "a.pdf", files.encrypted_pdf()) is Rejection.ENCRYPTED
    inline = files.pdf(1, extra=b" /Encrypt << /Filter /Standard >>")
    assert _check("application/pdf", "a.pdf", inline) is Rejection.ENCRYPTED
    # the word alone in a comment is not an encryption dictionary
    assert _check("application/pdf", "a.pdf", files.pdf(1, extra=b" % /Encrypt")) is None


@pytest.mark.parametrize(
    "content",
    [
        files.pdf(2)[: -len(b"%%EOF\n")],  # truncated: no end marker
        files.pdf(2).replace(b"startxref\n0\n", b""),  # no cross-reference pointer
        b"%PDF-1.4\n%%EOF\n" + b" " * 2000,  # end marker not near the end
        b"%PDF-",  # only the signature
    ],
)
def test_a_truncated_or_pointerless_pdf_is_corrupt(content: bytes) -> None:
    assert _check("application/pdf", "a.pdf", content) is Rejection.CORRUPT


def test_an_empty_or_non_pdf_file_under_a_pdf_name_is_refused() -> None:
    assert _check("application/pdf", "a.pdf", b"") is Rejection.EMPTY
    assert _check("application/pdf", "a.pdf", files.png()) is Rejection.SIGNATURE_MISMATCH


def test_pdf_page_count_and_token_estimate() -> None:
    assert rules.pdf_page_count(files.pdf(7)) == 7
    assert rules.pdf_tokens(files.pdf(7)) == 7 * rules.PDF_TOKENS_PER_PAGE
    # no readable page count: one page per 10 KB (cautiously high), rounded up, at least one
    assert rules.pdf_tokens(files.pdf(0, 250_000)) == 25 * rules.PDF_TOKENS_PER_PAGE
    assert rules.pdf_tokens(files.pdf(0)) == rules.PDF_TOKENS_PER_PAGE
    # the estimate does not depend on the base64 length of the file
    assert rules.pdf_tokens(files.pdf(2, 3_000_000)) == 2 * rules.PDF_TOKENS_PER_PAGE


# ----- request size and budgets --------------------------------------------------------------------
@pytest.mark.parametrize("n", [0, 1, 2, 3, 4, 1_000, 3_750_000, 13_000_000])
def test_serialized_size_is_the_exact_base64_length_plus_the_block_overhead(n: int) -> None:
    assert rules.serialized_size(n) == len(base64.b64encode(b"x" * n)) + (
        rules.BLOCK_JSON_OVERHEAD_BYTES
    )


def test_provider_request_limits_and_unknown_providers() -> None:
    assert rules.request_limit("bedrock") == 20_000_000
    assert rules.request_limit("anthropic") == 32_000_000
    assert rules.request_limit("openai") is None and rules.request_limit(None) is None


def _limits(**over: object) -> Limits:
    base: dict[str, object] = {
        "allowed_types": rules.SUPPORTED_TYPES,
        "max_bytes": 5_000_000,
        "max_total_bytes": 100_000_000,
        "max_count": 20,
    }
    base.update(over)
    return Limits(**base)  # type: ignore[arg-type]


def test_fits_refuses_a_file_that_would_push_the_request_over_the_provider_limit() -> None:
    limits = _limits(request_bytes=rules.PROVIDER_REQUEST_LIMITS["bedrock"])
    room = rules.PROVIDER_REQUEST_LIMITS["bedrock"] - rules.REQUEST_OVERHEAD_BYTES
    four = _cand("image/png", "a.png", 3_500_000)
    used = Budget()
    accepted = 0
    while rules.fits(four, limits, used) is None:
        used = used.add(four)
        accepted += 1
    assert used.request_bytes <= room < used.request_bytes + rules.serialized_size(four.size)
    assert accepted == 4 and rules.fits(four, limits, used) is Rejection.REQUEST_TOO_LARGE
    small = _cand("image/png", "b.png", 10_000)
    assert rules.fits(small, limits, used) is None  # a smaller file still fits: never truncated


def test_fits_without_a_request_limit_is_unchecked_and_select_reports_the_new_reason() -> None:
    assert rules.fits(_cand("image/png", "a.png", 3_000_000), _limits(), Budget()) is None
    limits = _limits(request_bytes=6_000_000)
    cands = [_cand("image/png", f"{i}.png", 1_500_000, str(i)) for i in range(4)]
    chosen, rejected = rules.select(cands, limits)
    assert [c.attachment_id for c in chosen] == ["0", "1"]
    assert rejected == {"2": Rejection.REQUEST_TOO_LARGE, "3": Rejection.REQUEST_TOO_LARGE}


def test_context_budget_is_half_the_window() -> None:
    limits = _limits(context_tokens=128_000)
    assert rules.fits_context(64_000, limits, Budget()) is None
    assert rules.fits_context(64_001, limits, Budget()) is Rejection.CONTEXT_BUDGET_EXCEEDED
    assert rules.fits_context(10**9, _limits(), Budget()) is None  # unchecked without a window


def test_new_reason_codes_are_stable_strings() -> None:
    assert Rejection.ENCRYPTED.value == "encrypted_pdf"
    assert Rejection.CONTEXT_BUDGET_EXCEEDED.value == "exceeds_model_context_budget"
    assert Rejection.REQUEST_TOO_LARGE.value == "request_too_large_for_provider"
