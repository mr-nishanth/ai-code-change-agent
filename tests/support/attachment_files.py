"""Tiny but structurally valid sample files for attachment tests (no external fixtures)."""

import struct
import zlib


def png(width: int = 1, height: int = 1) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    pixels = zlib.compress(b"\x00\xff\x00\x00")
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")
    )


def png_of_size(size: int, width: int = 1, height: int = 1) -> bytes:
    """A valid PNG of exactly `size` bytes (an ancillary tEXt chunk pads it)."""
    base = png(width, height)
    pad = size - len(base) - 12
    assert pad >= 0, "size too small for a padded PNG"
    data = b"x" * pad
    text = struct.pack(">I", pad) + b"tEXt" + data + struct.pack(">I", zlib.crc32(b"tEXt" + data))
    return base[:33] + text + base[33:]  # after the signature and IHDR (8 + 25 bytes)


def jpeg(width: int = 1, height: int = 1) -> bytes:
    app0 = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof0 = (
        b"\xff\xc0\x00\x11\x08"
        + struct.pack(">HH", height, width)
        + b"\x03\x01\x11\x00\x02\x11\x01\x03\x11\x01"
    )
    return b"\xff\xd8" + app0 + sof0 + b"\xff\xd9"


def gif(width: int = 1, height: int = 1, frames: int = 1) -> bytes:
    """A GIF89a; `frames` > 1 repeats the image descriptor (an animated GIF)."""
    frame = b",\x00\x00\x00\x00" + struct.pack("<HH", width, height) + b"\x00\x02\x00"
    return b"GIF89a" + struct.pack("<HH", width, height) + b"\x00\x00\x00" + frame * frames + b";"


def webp(width: int | None = None, height: int | None = None) -> bytes:
    """A lossless (VP8L) 1x1 WebP, or an extended (VP8X) header with the given canvas size."""
    if width is None or height is None:
        body = b"WEBPVP8L" + struct.pack("<I", 5) + b"\x2f\x00\x00\x00\x00" + b"\x00"
    else:
        canvas = (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
        body = b"WEBPVP8X" + struct.pack("<I", 10) + b"\x00\x00\x00\x00" + canvas
    return b"RIFF" + struct.pack("<I", len(body)) + body


def pdf(pages: int = 0, size: int | None = None, *, extra: bytes = b"") -> bytes:
    """A minimal PDF with a trailer, `startxref` and `%%EOF`; `pages` page objects (counted by
    the page-marker scan); padded with a comment to exactly `size` bytes when given."""
    head = b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\n" + b"".join(
        b"%d 0 obj << /Type /Page >> endobj\n" % (i + 2) for i in range(pages)
    )
    tail = b"trailer << /Root 1 0 R" + extra + b" >>\nstartxref\n0\n%%EOF\n"
    if size is None:
        return head + tail
    pad = size - len(head) - len(tail) - 3
    assert pad >= 0, "size too small for a padded PDF"
    return head + b"% " + b"x" * pad + b"\n" + tail


def objstm_pdf(pages: int, *, count: bool = False, size: int | None = None) -> bytes:
    """A PDF 1.5-style file whose page dictionaries sit inside a compressed object stream
    (/Type /ObjStm, FlateDecode), as pdfTeX, qpdf and Acrobat write them: no page marker is
    visible in the raw bytes. `count` also puts the page tree (with /Count) in the stream."""
    objects = b"".join(b"<< /Type /Page /Parent 2 0 R >>\n" for _ in range(pages))
    if count:
        objects += b"<< /Type /Pages /Kids [] /Count %d >>\n" % pages
    data = zlib.compress(objects)
    stream = (
        b"3 0 obj << /Type /ObjStm /N %d /First 0 /Filter /FlateDecode /Length %d >>\nstream\n"
        % (pages, len(data))
        + data
        + b"\nendstream endobj\n"
    )
    head = b"%PDF-1.5\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n" + stream
    tail = b"trailer << /Root 1 0 R >>\nstartxref\n0\n%%EOF\n"
    if size is None:
        return head + tail
    pad = size - len(head) - len(tail) - 3
    assert pad >= 0, "size too small for a padded PDF"
    return head + b"% " + b"x" * pad + b"\n" + tail


def zip_bomb_pdf(inflated: int = 200 * 1024 * 1024) -> bytes:
    """An object stream that inflates to `inflated` bytes of zeros (a decompression bomb)."""
    data = zlib.compress(b"\0" * inflated, 9)
    return (
        b"%PDF-1.5\n3 0 obj << /Type /ObjStm /Filter /FlateDecode >>\nstream\n"
        + data
        + b"\nendstream endobj\ntrailer << /Root 1 0 R >>\nstartxref\n0\n%%EOF\n"
    )


def encrypted_pdf() -> bytes:
    return pdf(1, extra=b" /Encrypt 9 0 R")
