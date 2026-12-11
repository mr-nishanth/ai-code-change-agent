"""PDF page counting when the page dictionaries hide in compressed object streams (review H1),
bounded against decompression bombs, with a cautious estimate when pages stay unknowable."""

import time

from ai_code_change_agent.domain import attachments as rules
from ai_code_change_agent.domain.attachments import Candidate, Rejection
from tests.support import attachment_files as files


def test_pages_inside_object_streams_are_counted() -> None:
    pdf = files.objstm_pdf(80, size=600_000)
    assert rules.pdf_page_count(pdf) == 80
    assert rules.pdf_tokens(pdf) == 80 * rules.PDF_TOKENS_PER_PAGE


def test_the_page_tree_count_is_read_when_present() -> None:
    assert rules.pdf_page_count(files.objstm_pdf(3, count=True)) == 3
    raw = files.pdf(0, extra=b"").replace(b"/Type /Catalog", b"/Type /Pages /Count 42")
    assert rules.pdf_page_count(raw) == 42


def test_a_hidden_101_page_pdf_is_refused_by_the_page_limit() -> None:
    pdf = files.objstm_pdf(101)
    assert rules.check_content(Candidate("1", "a.pdf", "application/pdf", len(pdf)), pdf) is (
        Rejection.PDF_TOO_MANY_PAGES
    )


def test_a_decompression_bomb_is_capped_quickly() -> None:
    bomb = files.zip_bomb_pdf()
    started = time.monotonic()
    assert rules.pdf_page_count(bomb) == 0
    assert time.monotonic() - started < 5


def test_unknown_pages_are_estimated_cautiously_high() -> None:
    unknown = files.pdf(0, 600_000)  # no marker, no object stream, no /Count
    assert rules.pdf_page_count(unknown) == 0
    pages = rules.pdf_tokens(unknown) // rules.PDF_TOKENS_PER_PAGE
    assert pages >= 600_000 // rules.PDF_BYTES_PER_PAGE_ESTIMATE >= 60


def _stream_pdf(objects: bytes) -> bytes:
    import zlib

    data = zlib.compress(objects)
    return (
        b"%PDF-1.5\n3 0 obj << /Type /ObjStm /Filter /FlateDecode >>\nstream\n"
        + data
        + b"\nendstream endobj\ntrailer << /Root 1 0 R >>\nstartxref\n0\n%%EOF\n"
    )


def test_a_neighbouring_outline_count_is_not_read_as_pages() -> None:
    """Re-review N2: objects in a stream sit back to back; only the page tree's own /Count."""
    pages = b"".join(b"<< /Type /Page /Parent 2 0 R >>\n" for _ in range(20))
    tree = b"<</Type/Pages/Kids[4 0 R]/Count 20>>"
    outlines = b"<</Type/Outlines/First 9 0 R/Last 9 0 R/Count 150>>"
    for objects in (pages + tree + outlines, pages + outlines + tree):
        pdf = _stream_pdf(objects)
        assert rules.pdf_page_count(pdf) == 20
        assert (
            rules.check_content(Candidate("1", "a.pdf", "application/pdf", len(pdf)), pdf) is None
        )


def test_a_page_tree_with_nested_dictionaries_still_counts_and_over_100_is_refused() -> None:
    tree = b"<< /Resources << /Font << /F1 5 0 R >> >> /Type /Pages /Kids [] /Count 140 >>"
    pdf = _stream_pdf(tree + b"<</Type/Outlines/Count 3>>")
    assert rules.pdf_page_count(pdf) == 140
    assert rules.check_content(Candidate("1", "a.pdf", "application/pdf", len(pdf)), pdf) is (
        Rejection.PDF_TOO_MANY_PAGES
    )
