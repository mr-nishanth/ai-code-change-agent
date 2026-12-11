"""S2138 slice 4, second review round: small hardening checks."""

import pytest

from ai_code_change_agent.application.browser import evidence
from ai_code_change_agent.execution.browser import runner
from ai_code_change_agent.execution.docker import browser_proxy as proxy


@pytest.mark.parametrize(
    "url",
    [
        "http://a.corp/logout",
        "http://a.corp/log%6Fut",
        "http://a.corp/sign%2Dout",
        "http://a.corp/%252525256Cogout",
        "http://a.corp/users/1/delete",
        "http://a.corp/orders/9/CANCEL",
        "http://a.corp/account/disable",
    ],
)
def test_state_changing_paths_are_recognised_after_percent_decoding(url: str) -> None:
    assert runner._changes_state(url)


@pytest.mark.parametrize("url", ["http://a.corp/", "http://a.corp/orders", "http://a.corp/login"])
def test_ordinary_paths_are_not_state_changing(url: str) -> None:
    assert not runner._changes_state(url)


def test_a_header_line_without_a_colon_is_not_forwarded() -> None:
    assert proxy._body_length(("NoColonHere",)) is None
    assert proxy._body_length(("Accept: */*",)) == 0


@pytest.mark.parametrize(
    ("kind", "length", "ok"),
    [
        (b"sRGB", 1, True), (b"sRGB", 40, False), (b"gAMA", 4, True), (b"gAMA", 5000, False),
        (b"cHRM", 32, True), (b"pHYs", 9, True), (b"pHYs", 100, False),
        (b"PLTE", 768, True), (b"PLTE", 769, False), (b"PLTE", 4, False), (b"PLTE", 0, False),
        (b"tRNS", 256, True), (b"tRNS", 257, False), (b"bKGD", 6, True), (b"bKGD", 7, False),
        (b"sBIT", 4, True), (b"sBIT", 7, False), (b"IDAT", 10**6, True),
    ],
)  # fmt: skip
def test_the_small_png_chunks_have_fixed_sizes_so_nothing_hides_in_them(
    kind: bytes, length: int, ok: bool
) -> None:
    assert evidence._chunk_length_ok(kind, length) is ok
