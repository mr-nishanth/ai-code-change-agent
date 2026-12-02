"""Protocol behaviour of the browser runner, driven with a fake driver (no Docker, no Playwright)."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from ai_code_change_agent.execution.browser import protocol, runner
from ai_code_change_agent.execution.browser.runner import RunnerError

SECRET = "hunter2-typed-text"


class FakeDriver:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []
        self.closed = 0
        self.raises: Exception | None = None
        self.big = False

    def _do(self, name: str, *args: Any, result: dict[str, Any] | None = None) -> dict[str, Any]:
        self.calls.append((name, args))
        if self.raises:
            raise self.raises
        if self.big:
            return {"blob": "x" * (protocol.MAX_RESPONSE_BYTES + 1)}
        return result or {}

    async def open(self, url: str, timeout_ms: int) -> dict[str, Any]:
        return self._do("open", url, timeout_ms, result={"url": url, "title": "T", "status": 200})

    async def info(self) -> dict[str, Any]:
        return self._do("info", result={"url": "about:blank", "title": ""})

    async def snapshot(self) -> dict[str, Any]:
        return self._do("snapshot", result={"text": "- heading", "truncated": False})

    async def click(self, role: str, name: str, timeout_ms: int) -> dict[str, Any]:
        return self._do("click", role, name, timeout_ms, result={"url": "u", "title": "t"})

    async def fill(self, label: str, text: str, timeout_ms: int) -> dict[str, Any]:
        return self._do("fill", label, text, timeout_ms)

    async def select(self, label: str, value: str, timeout_ms: int) -> dict[str, Any]:
        return self._do("select", label, value, timeout_ms)

    async def scroll(self, direction: str) -> dict[str, Any]:
        return self._do("scroll", direction)

    async def login(
        self, host: str, port: int, username: str, password: str, allow_http: bool, timeout_ms: int
    ) -> dict[str, Any]:
        return self._do("login", host, port, allow_http, timeout_ms, result={"logged_in": True})

    async def screenshot(self, full_page: bool) -> dict[str, Any]:
        return self._do(
            "screenshot", full_page, result={"mime_type": "image/png", "base64": "", "bytes": 0}
        )

    async def console(self) -> dict[str, Any]:
        return self._do("console", result={"messages": [], "page_errors": [], "truncated": False})

    async def close(self) -> None:
        self.closed += 1


def req(id_: Any, cmd: str, **args: Any) -> bytes:
    return json.dumps({"id": id_, "cmd": cmd, "args": args}).encode() + b"\n"


def run(driver: FakeDriver, *chunks: bytes) -> tuple[list[dict[str, Any]], bytes]:
    async def go() -> bytes:
        reader = asyncio.StreamReader()
        for chunk in chunks:
            reader.feed_data(chunk)
        reader.feed_eof()
        out = bytearray()
        await runner.serve(reader, out.extend, driver)
        return bytes(out)

    raw = asyncio.run(go())
    return [json.loads(line) for line in raw.splitlines()], raw


def one(driver: FakeDriver, data: bytes) -> dict[str, Any]:
    return run(driver, data)[0][0]


@pytest.mark.parametrize(
    ("cmd", "args", "call"),
    [
        ("open", {"url": "https://a.test/x"}, ("open", ("https://a.test/x", 20_000))),
        ("info", {}, ("info", ())),
        ("snapshot", {}, ("snapshot", ())),
        ("click", {"role": "button", "name": "Go"}, ("click", ("button", "Go", 8_000))),
        ("fill", {"label": "Q", "text": "t", "timeout_ms": 1000}, ("fill", ("Q", "t", 1000))),
        ("select", {"label": "L", "value": "v"}, ("select", ("L", "v", 8_000))),
        ("scroll", {"direction": "down"}, ("scroll", ("down",))),
        ("screenshot", {"full_page": True}, ("screenshot", (True,))),
        ("screenshot", {}, ("screenshot", (False,))),
        ("console", {}, ("console", ())),
    ],
)
def test_every_command_round_trips(cmd: str, args: dict[str, Any], call: Any) -> None:
    driver = FakeDriver()
    reply = one(driver, req(7, cmd, **args))
    assert reply["id"] == 7
    assert reply["ok"] is True
    assert driver.calls == [call]


def test_ping_needs_no_driver_and_ids_are_echoed() -> None:
    driver = FakeDriver()
    replies, _ = run(driver, req(1, "ping"), req("abc", "ping"), req(-5, "ping"))
    assert [r["id"] for r in replies] == [1, "abc", -5]
    assert all(r == {"id": r["id"], "ok": True, "result": {}} for r in replies)
    assert driver.calls == []


@pytest.mark.parametrize("bad_id", [None, True, 1.5, [], {}, "", "x" * 65])
def test_bad_ids_are_invalid_request_with_null_id(bad_id: Any) -> None:
    reply = one(FakeDriver(), req(bad_id, "ping"))
    assert reply["id"] is None
    assert reply["error"]["code"] == "invalid_request"


def test_id_of_max_length_is_accepted() -> None:
    assert one(FakeDriver(), req("x" * 64, "ping"))["ok"] is True


def test_invalid_json_then_recovery() -> None:
    replies, _ = run(FakeDriver(), b"{not json\n", b"\xff\xfe\n", req(2, "ping"))
    assert [r.get("error", {}).get("code") for r in replies] == [
        "invalid_json",
        "invalid_json",
        None,
    ]
    assert replies[0]["id"] is None
    assert replies[2]["ok"] is True


@pytest.mark.parametrize(
    "line",
    [
        b"[]\n",
        b"42\n",
        b'{"cmd":"ping"}\n',
        b'{"id":1}\n',
        b'{"id":1,"cmd":5}\n',
        b'{"id":1,"cmd":"ping","args":[]}\n',
        b'{"id":1,"cmd":"ping","extra":1}\n',
    ],
)
def test_malformed_requests(line: bytes) -> None:
    reply = one(FakeDriver(), line)
    assert reply["ok"] is False
    assert reply["error"]["code"] == "invalid_request"


def test_malformed_request_with_good_id_echoes_it() -> None:
    assert one(FakeDriver(), b'{"id":9,"cmd":5}\n')["id"] == 9


def test_unknown_command() -> None:
    reply = one(FakeDriver(), req(3, "eval", js="1"))
    assert reply["id"] == 3
    assert reply["error"]["code"] == "unknown_command"


@pytest.mark.parametrize(
    ("cmd", "args"),
    [
        ("open", {}),
        ("open", {"url": 5}),
        ("open", {"url": ""}),
        ("open", {"url": "http://a.test", "timeout_ms": 0}),
        ("open", {"url": "http://a.test", "timeout_ms": "5"}),
        ("open", {"url": "http://a.test", "timeout_ms": True}),
        ("open", {"url": "http://a.test", "extra": 1}),
        ("click", {"role": "button"}),
        ("fill", {"label": "L"}),
        ("scroll", {"direction": "sideways"}),
        ("screenshot", {"full_page": "yes"}),
        ("info", {"x": 1}),
    ],
)
def test_bad_arguments(cmd: str, args: dict[str, Any]) -> None:
    driver = FakeDriver()
    reply = one(driver, req(4, cmd, **args))
    assert reply["id"] == 4
    assert reply["error"]["code"] == "invalid_arguments"
    assert driver.calls == []


@pytest.mark.parametrize(
    "url", ["file:///etc/passwd", "data:text/html,x", "ftp://a.test", "javascript:1", "a.test"]
)
def test_open_refuses_other_schemes(url: str) -> None:
    driver = FakeDriver()
    assert one(driver, req(1, "open", url=url))["error"]["code"] == "scheme_not_allowed"
    assert driver.calls == []


def test_timeouts_are_clamped() -> None:
    driver = FakeDriver()
    run(driver, req(1, "open", url="http://a.test", timeout_ms=10**9))
    assert driver.calls == [("open", ("http://a.test", protocol.MAX_TIMEOUT_MS))]


def test_oversized_request_is_discarded_and_stream_resyncs() -> None:
    huge = b"x" * (protocol.MAX_REQUEST_BYTES * 3)
    # The oversized line arrives split over several chunks, then a good request follows.
    replies, _ = run(FakeDriver(), huge[:70_000], huge[70_000:] + b"\n", req(5, "ping"))
    assert [r["id"] for r in replies] == [None, 5]
    assert replies[0]["error"]["code"] == "request_too_large"
    assert replies[1]["ok"] is True


def test_oversized_request_in_one_chunk_with_newline() -> None:
    line = b"y" * (protocol.MAX_REQUEST_BYTES + 1) + b"\n" + req(6, "ping")
    replies, _ = run(FakeDriver(), line)
    assert [r["id"] for r in replies] == [None, 6]
    assert replies[0]["error"]["code"] == "request_too_large"


def test_request_exactly_at_the_bound_is_accepted() -> None:
    prefix = b'{"id":1,"cmd":"ping","args":{},"pad":"'
    body = prefix + b"a" * (protocol.MAX_REQUEST_BYTES - len(prefix) - 2) + b'"}'
    assert len(body) == protocol.MAX_REQUEST_BYTES
    # Accepted by the framing, then refused by the shape check (unknown key "pad").
    assert one(FakeDriver(), body + b"\n")["error"]["code"] == "invalid_request"


def test_oversized_response_is_replaced() -> None:
    driver = FakeDriver()
    driver.big = True
    reply = one(driver, req(8, "snapshot"))
    assert reply["id"] == 8
    assert reply["error"]["code"] == "response_too_large"


@pytest.mark.parametrize(
    "code",
    ["navigation_failed", "timeout", "element_not_found", "response_too_large", "browser_crashed"],
)
def test_driver_errors_keep_their_code(code: str) -> None:
    driver = FakeDriver()
    driver.raises = RunnerError(code, "why")
    reply = one(driver, req(1, "click", role="button", name="x"))
    assert reply["error"] == {"code": code, "message": "why"}


def test_unexpected_driver_exception_is_internal_error_without_its_text(
    capfd: pytest.CaptureFixture[str],
) -> None:
    driver = FakeDriver()
    driver.raises = RuntimeError(f"page said {SECRET}")
    reply = one(driver, req(1, "info"))
    assert reply["error"] == {"code": "internal_error", "message": "internal error"}
    assert SECRET not in json.dumps(reply)
    assert SECRET not in capfd.readouterr().err


def test_close_ends_the_loop_and_later_requests_are_not_answered() -> None:
    driver = FakeDriver()
    replies, _ = run(driver, req(1, "close"), req(2, "ping"))
    assert replies == [{"id": 1, "ok": True, "result": {}}]
    assert driver.closed == 1


def test_repeated_close_is_answered_once() -> None:
    driver = FakeDriver()
    replies, _ = run(driver, req(1, "close") + req(2, "close"))
    assert len(replies) == 1
    assert driver.closed == 1


def test_eof_without_close_shuts_the_driver_down() -> None:
    driver = FakeDriver()
    replies, _ = run(driver, req(1, "ping"), req(2, "ping")[:-1])  # last line has no newline
    assert [r["id"] for r in replies] == [1]
    assert driver.closed == 1


def test_output_is_only_json_lines_and_diagnostics_hide_typed_text(
    capfd: pytest.CaptureFixture[str],
) -> None:
    driver = FakeDriver()
    driver.raises = RunnerError("timeout", "the operation timed out")
    replies, raw = run(
        driver,
        req(1, "fill", label="Password", text=SECRET),
        req(2, "select", label="L", value=SECRET),
        b"not json " + SECRET.encode() + b"\n",
        req(3, "ping"),
    )
    assert raw.endswith(b"\n")
    assert all(line.startswith(b"{") for line in raw.splitlines())
    assert len(replies) == 4
    assert SECRET not in capfd.readouterr().err
    assert SECRET not in raw.decode()


def test_non_ascii_page_text_stays_on_one_line() -> None:
    driver = FakeDriver()

    async def snapshot() -> dict[str, Any]:
        return {"text": "a\u2028b\nc\u00e9", "truncated": False}

    driver.snapshot = snapshot  # type: ignore[method-assign]
    replies, raw = run(driver, req(1, "snapshot"))
    assert len(raw.splitlines()) == 1
    assert replies[0]["result"]["text"] == "a\u2028b\nc\u00e9"
