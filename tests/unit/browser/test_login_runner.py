"""S2138 slice 4: the runner's login command, its single-use POST grant and credential scrubbing,
and the proxy's handling of a request body (what a login form POST needs)."""

import asyncio
import time
from types import SimpleNamespace
from typing import Any

import pytest

from ai_code_change_agent.domain.browser.destinations import DestinationPolicy
from ai_code_change_agent.execution.browser import protocol, runner
from ai_code_change_agent.execution.docker import browser_proxy as proxy
from tests.unit.browser.test_runner import FakeDriver
from tests.unit.browser.test_runner_driver import Route, driver

ACTION = "http://app.corp:8080/session"


def post(url: str = ACTION, **over: Any) -> tuple[Any, Any]:
    page_frame = object()
    base: dict[str, Any] = {
        "url": url,
        "method": "POST",
        "resource_type": "document",
        "frame": page_frame,
        "is_navigation_request": lambda: True,
    }
    return SimpleNamespace(**{**base, **over}), page_frame


def granted(expires_in: float = 5.0) -> tuple[Any, Any]:
    d = driver()
    request, frame = post()
    d._page = SimpleNamespace(main_frame=frame)
    d._login_grant = runner._LoginGrant(action=ACTION, expires=time.monotonic() + expires_in)
    return d, request


class PostRoute(Route):
    def __init__(self, request: Any) -> None:
        self.request = request
        self.outcome = ""


async def test_the_login_post_is_let_through_exactly_once() -> None:
    d, request = granted()
    first, second = PostRoute(request), PostRoute(request)
    await d._route(first)
    await d._route(second)  # a 307/308 redirect repeating the POST, or a script's second form
    assert (first.outcome, second.outcome) == ("continue", "abort")


@pytest.mark.parametrize(
    "over",
    [
        {"resource_type": "fetch"},
        {"resource_type": "xhr"},
        {"resource_type": "ping"},
        {"is_navigation_request": lambda: False},
        {"frame": object()},  # a sub-frame / another frame
        {"method": "PUT"},
        {"method": "DELETE"},
        {"url": "http://app.corp:8080/other"},  # not the login form's action
        {"url": "http://evil.example/session"},
        {"url": "http://app.corp:9090/session"},  # another port
        {"url": "https://app.corp:8080/session"},  # another scheme
        {"url": ACTION + "/x"},
    ],
)
async def test_nothing_but_the_forms_own_navigation_post_gets_the_exception(
    over: dict[str, Any],
) -> None:
    d, _ = granted()
    request, _frame = post(**over)
    if "frame" not in over:
        request.frame = d._page.main_frame
    route = PostRoute(request)
    await d._route(route)
    assert route.outcome == "abort"


async def test_no_grant_expired_grant_and_used_grant_mean_read_only() -> None:
    d, request = granted()
    d._login_grant = None
    r1 = PostRoute(request)
    await d._route(r1)
    d2, request2 = granted(expires_in=-1)
    r2 = PostRoute(request2)
    await d2._route(r2)
    d3, request3 = granted()
    d3._login_grant.used = True
    r3 = PostRoute(request3)
    await d3._route(r3)
    assert (r1.outcome, r2.outcome, r3.outcome) == ("abort", "abort", "abort")


async def test_a_route_decision_that_raises_is_a_refusal_never_a_hang() -> None:
    d, request = granted()

    def boom() -> bool:
        raise RuntimeError("frame not available")

    request.is_navigation_request = boom
    route = PostRoute(request)
    await d._route(route)
    assert route.outcome == "abort"


async def test_get_and_head_still_work_while_a_grant_is_open() -> None:
    d, _ = granted()
    for method in ("GET", "HEAD"):
        route = Route("http://app.corp:8080/home", method)
        await d._route(route)
        assert route.outcome == "continue"


def test_credentials_are_scrubbed_from_every_output_the_page_can_influence() -> None:
    d = driver()
    d._secrets = {"S3cret-Test-Pass!", "alice"}
    assert d._scrub("title: S3cret-Test-Pass! for alice") == "title: [redacted] for [redacted]"
    d._messages = [{"type": "log", "text": "typed=S3cret-Test-Pass!"}]
    d._page_errors = ["boom S3cret-Test-Pass!"]
    out = asyncio.run(d.console())
    assert "S3cret" not in str(out) and out["messages"][0]["text"] == "typed=[redacted]"


@pytest.mark.parametrize(
    ("url", "host", "port", "origin_path"),
    [
        (
            "http://App.Corp./x?a=1#f",
            "app.corp",
            80,
            "http://app.corp:80/x"[:0] + "http://app.corp/x",
        ),
        ("https://[::1]:8443/a/b", "::1", 8443, "https://[::1]:8443/a/b"),
        ("http://10.0.0.5:8080", "10.0.0.5", 8080, "http://10.0.0.5:8080/"),
    ],
)
def test_url_helpers_normalise_for_the_host_binding(
    url: str, host: str, port: int, origin_path: str
) -> None:
    assert runner._host_of(url) == host
    assert runner._port_of(url) == port
    assert runner._origin_path(url) == origin_path


# ---- command validation ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "args",
    [
        {"host": "app.corp", "port": 80, "username": "a"},  # missing password
        {"host": "app.corp", "port": 80, "username": "a", "password": ""},
        {"host": "app.corp", "port": 80, "username": "a", "password": 5},
        {"host": "app.corp", "port": 80, "username": "a", "password": "p", "extra": "x"},
        {"host": "app.corp", "port": 80, "username": "a", "password": "p", "allow_http": "yes"},
        {"host": "App Corp/x", "port": 80, "username": "a", "password": "p"},
        {"host": "app.corp", "port": 80, "username": "u" * 300, "password": "p"},
        {"host": "app.corp", "port": 80, "username": "a", "password": "p" * 300},
        {"host": "app.corp", "port": 80, "username": "a", "password": "p", "timeout_ms": 0},
    ],
)
async def test_login_arguments_are_validated_and_errors_never_echo_values(
    args: dict[str, Any],
) -> None:
    fake = FakeDriver()
    with pytest.raises(runner.RunnerError) as exc:
        await runner._dispatch(fake, "login", args)
    for value in args.values():
        if isinstance(value, str) and len(value) > 3:
            assert value not in str(exc.value)
    assert fake.calls == []


async def test_a_valid_login_reaches_the_driver_with_the_default_timeout() -> None:
    fake = FakeDriver()
    out = await runner._dispatch(
        fake, "login", {"host": "app.corp", "port": 80, "username": "alice", "password": "pw-1"}
    )
    assert out == {"logged_in": True}
    assert fake.calls == [("login", ("app.corp", 80, False, protocol.DEFAULT_LOGIN_TIMEOUT_MS))]


# ---- the proxy forwards a request body (the login POST) ---------------------------------------


def test_body_length_accepts_plain_requests_and_refuses_ambiguous_framing() -> None:
    assert proxy._body_length(("Accept: */*",)) == 0
    assert proxy._body_length(("Content-Length: 12",)) == 12
    for bad in (
        ("Transfer-Encoding: chunked",),
        ("Content-Length: 1", "Content-Length: 1"),
        ("Content-Length: -1",),
        ("Content-Length: 1e3",),
        ("Content-Length: ",),
    ):
        assert proxy._body_length(bad) is None


def test_a_chunked_or_ambiguous_plain_request_is_refused_before_any_connection() -> None:
    head = b"POST http://a.corp/s HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\n"
    assert proxy.parse_request(head) == "bad_request"
    ok = proxy.parse_request(b"POST http://a.corp/s HTTP/1.1\r\nContent-Length: 3\r\n\r\n")
    assert not isinstance(ok, str) and ok.method == "POST"


async def test_the_proxy_relays_a_post_body_before_waiting_for_the_response() -> None:
    seen: list[bytes] = []

    async def upstream(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        head = await reader.readuntil(b"\r\n\r\n")
        length = int(head.split(b"Content-Length: ")[1].split(b"\r\n")[0])
        seen.append(await reader.readexactly(length))  # blocks until the body arrives
        writer.write(b"HTTP/1.1 302 Found\r\nLocation: /home\r\nContent-Length: 0\r\n\r\n")
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(upstream, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    p = proxy.BrowserProxy(DestinationPolicy(allow_loopback=True), idle=5, connect_timeout=5)
    await p.start("127.0.0.1", 0)
    pport = p._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
    try:
        reader, writer = await asyncio.open_connection("127.0.0.1", pport)
        body = b"user=alice&pass=x"
        writer.write(
            f"POST http://127.0.0.1:{port}/session HTTP/1.1\r\nHost: x\r\n"
            f"Content-Length: {len(body)}\r\n\r\n".encode()
            + body
        )
        await writer.drain()
        answer = await asyncio.wait_for(reader.read(400), 5)
        assert answer.startswith(b"HTTP/1.1 302") and seen == [body]
        writer.close()
    finally:
        await p.stop()
        server.close()
