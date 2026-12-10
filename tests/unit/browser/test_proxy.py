"""Browser policy proxy over real local sockets: any destination except ACCA infrastructure."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path

import pytest

from ai_code_change_agent.domain.browser.destinations import DestinationPolicy, endpoint_denials
from ai_code_change_agent.execution.docker import browser_proxy
from ai_code_change_agent.execution.docker.browser_proxy import BrowserProxy, decide

REAL_OPEN = asyncio.open_connection  # monkeypatched in some tests; the client side must not be
# Test seam: the test servers listen on this host's loopback, which production policy refuses.
LOOPBACK_OK = DestinationPolicy(allow_loopback=True)
MakeProxy = Callable[..., Awaitable[tuple[BrowserProxy, int]]]
Handler = Callable[[bytes], bytes]


def fake_dns(table: dict[str, list[str]]) -> tuple[browser_proxy.Resolver, list[str]]:
    calls: list[str] = []

    async def resolve(host: str, port: int) -> list[str]:
        calls.append(host)
        if host not in table:
            raise OSError("no such host")
        return table[host]

    return resolve, calls


@pytest.fixture
async def make_proxy() -> AsyncIterator[MakeProxy]:
    started: list[BrowserProxy] = []

    async def make(
        dns: dict[str, list[str]] | None = None,
        policy: DestinationPolicy = LOOPBACK_OK,
        **kwargs: float,
    ) -> tuple[BrowserProxy, int]:
        resolver, _ = fake_dns(dns or {})
        proxy = BrowserProxy(policy, resolver=resolver, **kwargs)  # type: ignore[arg-type]
        port = await proxy.start("127.0.0.1", 0)
        started.append(proxy)
        return proxy, port

    yield make
    for proxy in started:
        await proxy.stop()


async def start_server(
    handler: Handler, host: str = "127.0.0.1"
) -> tuple[asyncio.Server, int, list[bytes]]:
    seen: list[bytes] = []

    async def serve(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        head = await r.readuntil(b"\r\n\r\n")
        seen.append(head)
        w.write(handler(head))
        await w.drain()
        w.close()

    server = await asyncio.start_server(serve, host, 0)
    return server, int(server.sockets[0].getsockname()[1]), seen


def ok(body: bytes = b"hello") -> Handler:
    return lambda _h: (
        b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s"
        % (
            len(body),
            body,
        )
    )


async def fetch(proxy_port: int, request: str) -> tuple[int, dict[str, str], bytes]:
    async with asyncio.timeout(10):
        r, w = await REAL_OPEN("127.0.0.1", proxy_port)
        w.write(request.encode("latin-1"))
        await w.drain()
        raw = await r.read()
        w.close()
    head, _, body = raw.partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    headers = {k.lower(): v.strip() for k, _, v in (ln.partition(":") for ln in lines[1:])}
    return int(lines[0].split()[1]), headers, body


def get(url: str, extra: str = "") -> str:
    return f"GET {url} HTTP/1.1\r\nHost: ignored\r\n{extra}\r\n"


# ---- allowed destinations ------------------------------------------------------------------


async def test_internal_hostname_over_plain_http_on_a_nonstandard_port(
    make_proxy: MakeProxy,
) -> None:
    server, port, seen = await start_server(ok(b"internal dashboard"))
    _, proxy_port = await make_proxy({"intranet": ["127.0.0.1"]})
    async with server:
        status, _, body = await fetch(proxy_port, get(f"http://intranet:{port}/menu?x=1"))
    assert (status, body) == (200, b"internal dashboard")
    assert seen[0].startswith(b"GET /menu?x=1 HTTP/1.1\r\n")  # origin-form to the server


async def test_private_ipv6_destination(make_proxy: MakeProxy) -> None:
    server, port, _ = await start_server(ok(b"v6"), host="::1")
    _, proxy_port = await make_proxy()
    async with server:
        status, _, body = await fetch(proxy_port, get(f"http://[::1]:{port}/"))
    assert (status, body) == (200, b"v6")


async def test_https_connect_is_an_opaque_tunnel_to_the_checked_address(
    make_proxy: MakeProxy,
) -> None:
    async def echo(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        w.write(b"echo:" + await r.read(5))
        await w.drain()
        w.close()

    server = await asyncio.start_server(echo, "127.0.0.1", 0)
    port = int(server.sockets[0].getsockname()[1])
    _, proxy_port = await make_proxy({"secure.corp": ["127.0.0.1"]})
    async with server, asyncio.timeout(10):
        r, w = await REAL_OPEN("127.0.0.1", proxy_port)
        w.write(f"CONNECT secure.corp:{port} HTTP/1.1\r\nHost: secure.corp\r\n\r\n".encode())
        assert (await r.readuntil(b"\r\n\r\n")).startswith(b"HTTP/1.1 200")
        w.write(b"hello")
        assert await r.read() == b"echo:hello"
        w.close()


async def test_plain_http_hop_headers_are_removed_and_the_connection_is_not_reused(
    make_proxy: MakeProxy,
) -> None:
    server, port, seen = await start_server(ok())
    _, proxy_port = await make_proxy({"app.corp": ["127.0.0.1"]})
    async with server:
        await fetch(
            proxy_port,
            get(
                f"http://app.corp:{port}/",
                "Proxy-Authorization: Basic abc\r\nProxy-Connection: keep-alive\r\n"
                "Connection: keep-alive\r\nAccept: */*\r\n",
            ),
        )
    head = seen[0].decode().lower()
    assert "proxy-" not in head and "keep-alive" not in head
    assert "connection: close" in head and "accept: */*" in head


async def test_a_websocket_upgrade_keeps_its_headers(make_proxy: MakeProxy) -> None:
    server, port, seen = await start_server(ok())
    _, proxy_port = await make_proxy({"app.corp": ["127.0.0.1"]})
    async with server:
        await fetch(
            proxy_port,
            get(f"http://app.corp:{port}/ws", "Connection: Upgrade\r\nUpgrade: websocket\r\n"),
        )
    head = seen[0].decode().lower()
    assert "connection: upgrade" in head and "upgrade: websocket" in head
    assert "connection: close" not in head


# ---- decisions: addresses, DNS ---------------------------------------------------------------


@pytest.mark.parametrize(
    "addresses",
    [
        ["10.0.0.25"],
        ["192.168.1.50"],
        ["172.20.1.1"],
        ["fd00::25"],
        ["93.184.216.34"],
        ["10.0.0.5", "192.168.1.5"],
    ],
)
async def test_public_and_private_addresses_are_allowed(addresses: list[str]) -> None:
    resolver, _ = fake_dns({"app.corp": addresses})
    policy = DestinationPolicy().with_targets({("app.corp", 8080)})
    verdict = await decide("app.corp", 8080, policy, resolver)
    assert verdict.code is None and list(verdict.addresses) == addresses


@pytest.mark.parametrize(
    ("addresses", "code"),
    [
        (["169.254.169.254"], "metadata_address"),
        (["10.0.0.5", "169.254.169.254"], "metadata_address"),  # one bad answer refuses all
        (["::ffff:169.254.169.254"], "metadata_address"),
        (["fd00:ec2::254"], "metadata_address"),
        (["127.0.0.1"], "loopback_address"),
        (["::1"], "loopback_address"),
        (["0.0.0.0"], "unspecified_address"),  # noqa: S104
    ],
)
async def test_a_name_that_resolves_to_infrastructure_is_refused(
    addresses: list[str], code: str
) -> None:
    resolver, _ = fake_dns({"evil.corp": addresses})
    assert (await decide("evil.corp", 80, DestinationPolicy(), resolver)).code == code


async def test_dns_failure_and_empty_answers_are_refused() -> None:
    resolver, _ = fake_dns({"empty.corp": []})
    assert (await decide("nope.corp", 80, DestinationPolicy(), resolver)).code == "dns_failed"
    assert (await decide("empty.corp", 80, DestinationPolicy(), resolver)).code == "dns_failed"
    assert (await decide("bad host", 80, DestinationPolicy(), resolver)).code == "host_invalid"


async def test_dns_rebinding_cannot_swap_the_address_after_the_check(
    make_proxy: MakeProxy, monkeypatch: pytest.MonkeyPatch
) -> None:
    answers = iter([["127.0.0.1"], ["169.254.169.254"]])
    connected: list[str] = []
    server, port, _ = await start_server(ok())

    async def spy(
        host: str, p: int, **kw: object
    ) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        connected.append(host)
        return await REAL_OPEN(host, p, **kw)  # type: ignore[arg-type]

    monkeypatch.setattr(asyncio, "open_connection", spy)
    resolves: list[str] = []

    async def rebinding(host: str, _port: int) -> list[str]:
        resolves.append(host)
        return next(answers)

    proxy = BrowserProxy(LOOPBACK_OK, resolver=rebinding)
    proxy_port = await proxy.start("127.0.0.1", 0)
    async with server:
        first = await fetch(proxy_port, get(f"http://rebind.corp:{port}/"))
        second = await fetch(proxy_port, get(f"http://rebind.corp:{port}/"))
    await proxy.stop()
    assert first[0] == 200 and second[0] == 403 and second[1]["x-acca-deny"] == "metadata_address"
    assert resolves == ["rebind.corp", "rebind.corp"]  # one lookup per request, never a second
    assert "169.254.169.254" not in connected  # the browser never reached the second answer


async def test_the_connection_goes_to_the_checked_private_address(
    make_proxy: MakeProxy, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[tuple[str, int]] = []

    async def fake_open(
        host: str, port: int, **kw: object
    ) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        seen.append((host, port))
        raise OSError("unreachable in the test")

    monkeypatch.setattr(asyncio, "open_connection", fake_open)
    _, proxy_port = await make_proxy(
        {"erp.corp": ["10.0.0.25", "10.0.0.26"]},
        DestinationPolicy().with_targets({("erp.corp", 8080)}),
    )
    status, headers, _ = await fetch(proxy_port, get("http://erp.corp:8080/"))
    assert seen == [
        ("10.0.0.25", 8080),
        ("10.0.0.26", 8080),
    ]  # tried in order, both private, both allowed
    assert status == 502 and headers["x-acca-error"] == "connect_failed"


# ---- denied destinations ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("request_line", "code"),
    [
        ("CONNECT 169.254.169.254:80", "metadata_address"),
        ("CONNECT [::ffff:169.254.169.254]:80", "metadata_address"),
        ("CONNECT [fd00:ec2::254]:80", "metadata_address"),
        ("CONNECT 2852039166:80", "metadata_address"),  # decimal 169.254.169.254
        ("CONNECT 0xa9.0xfe.0xa9.0xfe:80", "metadata_address"),
        ("CONNECT metadata.google.internal:80", "denied_host_name"),
        ("CONNECT 127.0.0.1:8080", "loopback_address"),
        ("CONNECT 2130706433:8080", "loopback_address"),
        ("CONNECT localhost:8080", "denied_host_name"),
        ("CONNECT host.docker.internal:8080", "denied_host_name"),
        ("CONNECT 10.0.0.5:4566", "denied_port"),
        ("CONNECT acca-floci:4566", "denied_port"),
        ("CONNECT app.corp:7003", "denied_port"),
        ("CONNECT app.corp:2375", "denied_port"),
        ("CONNECT app.corp:2376", "denied_port"),
        ("GET http://169.254.169.254/latest/meta-data HTTP/1.1", "metadata_address"),
        ("GET http://[::ffff:a9fe:a9fe]/ HTTP/1.1", "metadata_address"),
    ],
)
async def test_infrastructure_destinations_get_a_403_with_the_reason(
    make_proxy: MakeProxy, request_line: str, code: str
) -> None:
    _, proxy_port = await make_proxy({"app.corp": ["10.0.0.5"]}, DestinationPolicy())
    line = request_line if "HTTP/" in request_line else request_line + " HTTP/1.1"
    status, headers, _ = await fetch(proxy_port, f"{line}\r\nHost: x\r\n\r\n")
    assert status == 403 and headers["x-acca-deny"] == code


@pytest.mark.parametrize(
    ("request_line", "code"),
    [
        ("GET / HTTP/1.1", "scheme_not_allowed"),  # origin-form: not a proxy request
        ("GET ftp://example.com/x HTTP/1.1", "scheme_not_allowed"),
        ("GET https://example.com/ HTTP/1.1", "scheme_not_allowed"),
        ("GET file:///etc/passwd HTTP/1.1", "scheme_not_allowed"),
        ("GET http://user:pw@app.corp/ HTTP/1.1", "bad_request"),
        ("CONNECT app.corp HTTP/1.1", "bad_request"),  # no port
        ("CONNECT app.corp:0 HTTP/1.1", "bad_request"),
        ("CONNECT app.corp:99999 HTTP/1.1", "bad_request"),
        ("CONNECT ::1:80 HTTP/1.1", "bad_request"),  # unbracketed IPv6
        ("GET http://app.corp:notaport/ HTTP/1.1", "bad_request"),
        ("NONSENSE", "bad_request"),
    ],
)
async def test_malformed_and_unsupported_requests_are_refused(
    make_proxy: MakeProxy, request_line: str, code: str
) -> None:
    _, proxy_port = await make_proxy({"app.corp": ["10.0.0.5"]}, DestinationPolicy())
    status, headers, _ = await fetch(proxy_port, f"{request_line}\r\nHost: x\r\n\r\n")
    assert status == 403 and headers["x-acca-deny"] == code


async def test_acca_configured_endpoints_are_protected_on_custom_ports_and_names(
    make_proxy: MakeProxy,
) -> None:
    hosts, ports, ips = endpoint_denials(["http://acca-floci:4570", "http://10.9.8.7:9000"])
    policy = DestinationPolicy().with_additions(hosts=hosts, ports=ports, ips=ips)
    _, proxy_port = await make_proxy({"acca-floci": ["10.9.8.7"], "app.corp": ["10.0.0.5"]}, policy)
    for target, code in (
        ("acca-floci:8080", "denied_host"),
        ("10.9.8.7:8080", "denied_host_gateway"),
        ("app.corp:4570", "denied_port"),
    ):
        status, headers, _ = await fetch(proxy_port, f"CONNECT {target} HTTP/1.1\r\n\r\n")
        assert status == 403, target
        assert headers["x-acca-deny"] in {code, "host_gateway_address"}


async def test_the_docker_host_gateway_is_unreachable(make_proxy: MakeProxy) -> None:
    policy = (
        DestinationPolicy()
        .with_additions(ips=["172.17.0.1"])
        .with_targets({("gw.corp", 80), ("app.corp", 80)})
    )
    _, proxy_port = await make_proxy(
        {"gw.corp": ["172.17.0.1"], "app.corp": ["172.17.0.9"]}, policy
    )
    status, headers, _ = await fetch(proxy_port, "CONNECT gw.corp:80 HTTP/1.1\r\n\r\n")
    assert status == 403 and headers["x-acca-deny"] == "host_gateway_address"
    assert (await decide("172.17.0.1", 80, policy, fake_dns({})[0])).code == "host_gateway_address"
    assert (
        await decide("app.corp", 80, policy, fake_dns({"app.corp": ["172.17.0.9"]})[0])
    ).code is None


# ---- redirects ---------------------------------------------------------------------------------


async def test_a_redirect_is_a_new_request_and_is_judged_on_its_own(make_proxy: MakeProxy) -> None:
    final, final_port, _ = await start_server(ok(b"landing"))
    internal, internal_port, _ = await start_server(
        lambda _h: (
            f"HTTP/1.1 302 Found\r\nLocation: http://other.corp:{final_port}/ok\r\nContent-Length: 0\r\n\r\n".encode()
        )
    )
    evil, evil_port, _ = await start_server(
        lambda _h: (
            b"HTTP/1.1 302 Found\r\nLocation: http://169.254.169.254/latest/meta-data\r\nContent-Length: 0\r\n\r\n"
        )
    )
    _, proxy_port = await make_proxy(
        {"a.corp": ["127.0.0.1"], "other.corp": ["127.0.0.1"], "evil.corp": ["127.0.0.1"]}
    )
    async with final, internal, evil:
        status, headers, _ = await fetch(proxy_port, get(f"http://a.corp:{internal_port}/"))
        assert status == 302
        status, _, body = await fetch(proxy_port, get(headers["location"]))  # a browser follows it
        assert (status, body) == (200, b"landing")
        status, headers, _ = await fetch(proxy_port, get(f"http://evil.corp:{evil_port}/"))
        assert status == 302
        status, headers, _ = await fetch(proxy_port, get(headers["location"]))
    assert status == 403 and headers["x-acca-deny"] == "metadata_address"


# ---- limits, timeouts, cleanup -----------------------------------------------------------------


async def test_a_connect_timeout_is_a_502_not_a_hang(
    make_proxy: MakeProxy, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def never(*_a: object, **_k: object) -> None:
        await asyncio.sleep(30)

    monkeypatch.setattr(asyncio, "open_connection", never)
    policy = DestinationPolicy().with_targets({("slow.corp", 8080)})
    _, proxy_port = await make_proxy({"slow.corp": ["10.0.0.9"]}, policy, connect_timeout=0.1)
    status, headers, _ = await fetch(proxy_port, get("http://slow.corp:8080/"))
    assert status == 502 and headers["x-acca-error"] == "connect_failed"


async def test_a_server_that_never_answers_is_cut_off_at_the_idle_timeout(
    make_proxy: MakeProxy,
) -> None:
    async def silent(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        await r.read()
        w.close()

    server = await asyncio.start_server(silent, "127.0.0.1", 0)
    port = int(server.sockets[0].getsockname()[1])
    _, proxy_port = await make_proxy({"mute.corp": ["127.0.0.1"]}, idle=0.3)
    async with server, asyncio.timeout(10):
        r, w = await REAL_OPEN("127.0.0.1", proxy_port)
        w.write(get(f"http://mute.corp:{port}/").encode())
        reply = await r.read()  # no response head within the idle time: a clear 502, then closed
        w.close()
    assert reply.startswith(b"HTTP/1.1 502") and b"X-ACCA-Error: bad_response" in reply


async def test_the_byte_budget_ends_an_oversized_response(make_proxy: MakeProxy) -> None:
    big = b"x" * 400_000
    server, port, _ = await start_server(ok(big))
    _, proxy_port = await make_proxy({"big.corp": ["127.0.0.1"]}, max_bytes=100_000)
    async with server:
        _, _, body = await fetch(proxy_port, get(f"http://big.corp:{port}/"))
    assert len(body) < len(big)


async def test_the_connection_cap_answers_503(make_proxy: MakeProxy) -> None:
    async def hold(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        await r.read()
        w.close()

    server = await asyncio.start_server(hold, "127.0.0.1", 0)
    port = int(server.sockets[0].getsockname()[1])
    _, proxy_port = await make_proxy({"hold.corp": ["127.0.0.1"]}, max_connections=1, idle=5)
    async with server, asyncio.timeout(10):
        r, w = await REAL_OPEN("127.0.0.1", proxy_port)
        w.write(f"CONNECT hold.corp:{port} HTTP/1.1\r\n\r\n".encode())
        await r.readuntil(b"\r\n\r\n")
        r2, w2 = await REAL_OPEN("127.0.0.1", proxy_port)  # the proxy answers without reading
        reply = await r2.read()
        w.close()
        w2.close()
    assert reply.startswith(b"HTTP/1.1 503") and b"X-ACCA-Error: busy" in reply


async def test_stopping_the_proxy_closes_open_tunnels_and_the_listener() -> None:
    async def hold(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        await r.read()
        w.close()

    server = await asyncio.start_server(hold, "127.0.0.1", 0)
    port = int(server.sockets[0].getsockname()[1])
    resolver, _ = fake_dns({"hold.corp": ["127.0.0.1"]})
    proxy = BrowserProxy(LOOPBACK_OK, resolver=resolver, idle=30)
    proxy_port = await proxy.start("127.0.0.1", 0)
    async with server, asyncio.timeout(10):
        r, w = await REAL_OPEN("127.0.0.1", proxy_port)
        w.write(f"CONNECT hold.corp:{port} HTTP/1.1\r\n\r\n".encode())
        await r.readuntil(b"\r\n\r\n")
        await proxy.stop()
        assert await r.read() == b""  # the tunnel was closed by the shutdown
        with pytest.raises(OSError):
            await REAL_OPEN("127.0.0.1", proxy_port)
        w.close()
    await asyncio.sleep(0.05)
    assert not proxy._writers


def test_default_gateways_come_from_the_route_table(tmp_path: Path) -> None:
    table = tmp_path / "route"
    table.write_text(
        "Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\n"
        "eth0\t00000000\t010011AC\t0003\t0\t0\t0\t00000000\n"
        "eth0\t000011AC\t00000000\t0001\t0\t0\t0\t0000FFFF\n"
    )
    assert browser_proxy.default_gateways(str(table)) == ["172.17.0.1"]
    assert browser_proxy.default_gateways(str(tmp_path / "missing")) == []
    assert browser_proxy._ports(["4566", "7001-7003"]) == [4566, 7001, 7002, 7003]


async def test_a_gateway_that_appears_after_startup_is_refused(make_proxy: MakeProxy) -> None:
    attached: list[str] = []  # the bridge is attached after the container starts
    resolver, _ = fake_dns({"gw.corp": ["172.17.0.1"]})
    proxy = BrowserProxy(DestinationPolicy(), resolver=resolver, gateways=lambda: list(attached))
    port = await proxy.start("127.0.0.1", 0)
    try:
        attached.append("172.17.0.1")
        status, headers, _ = await fetch(port, "CONNECT gw.corp:80 HTTP/1.1\r\n\r\n")
        assert status == 403 and headers["x-acca-deny"] == "host_gateway_address"
    finally:
        await proxy.stop()


async def test_a_long_one_way_download_is_not_cut_by_the_quiet_client_side(
    make_proxy: MakeProxy,
) -> None:
    async def slow_stream(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        await r.readuntil(b"\r\n\r\n")
        for _ in range(4):  # 0.8 s in total, longer than the 0.3 s idle time, each gap shorter
            w.write(b"chunk")
            await w.drain()
            await asyncio.sleep(0.2)
        w.close()

    server = await asyncio.start_server(slow_stream, "127.0.0.1", 0)
    port = int(server.sockets[0].getsockname()[1])
    _, proxy_port = await make_proxy({"stream.corp": ["127.0.0.1"]}, idle=0.3)
    async with server, asyncio.timeout(10):
        r, w = await REAL_OPEN("127.0.0.1", proxy_port)
        w.write(f"CONNECT stream.corp:{port} HTTP/1.1\r\n\r\n".encode())
        await r.readuntil(b"\r\n\r\n")
        w.write(b"GET / HTTP/1.1\r\n\r\n")
        assert await r.read() == b"chunk" * 4
        w.close()


async def test_a_tunnel_still_answers_after_the_client_half_closes(make_proxy: MakeProxy) -> None:
    async def reply_at_eof(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        got = await r.read()  # waits for the client's EOF
        w.write(b"got:" + got)
        await w.drain()
        w.close()

    server = await asyncio.start_server(reply_at_eof, "127.0.0.1", 0)
    port = int(server.sockets[0].getsockname()[1])
    _, proxy_port = await make_proxy({"half.corp": ["127.0.0.1"]})
    async with server, asyncio.timeout(10):
        r, w = await REAL_OPEN("127.0.0.1", proxy_port)
        w.write(f"CONNECT half.corp:{port} HTTP/1.1\r\n\r\n".encode())
        await r.readuntil(b"\r\n\r\n")
        w.write(b"request")
        w.write_eof()
        assert await r.read() == b"got:request"
        w.close()


async def test_plain_http_responses_always_say_connection_close(make_proxy: MakeProxy) -> None:
    keep_alive = (
        b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: keep-alive\r\n"
        b"Keep-Alive: timeout=5\r\n\r\nhi"
    )
    server, port, _ = await start_server(lambda _h: keep_alive)
    _, proxy_port = await make_proxy({"ka.corp": ["127.0.0.1"]})
    async with server:
        _, headers, body = await fetch(proxy_port, get(f"http://ka.corp:{port}/"))
    assert headers["connection"] == "close" and "keep-alive" not in headers and body == b"hi"


@pytest.mark.parametrize(
    "request_line",
    [
        "CONNECT app.corp:\u00b2 HTTP/1.1",
        "GET http://app.corp:0/ HTTP/1.1",
        "CONNECT app.corp:\u00b3 HTTP/1.1",
    ],
)
async def test_odd_port_spellings_are_refused_without_a_crash(
    make_proxy: MakeProxy, request_line: str
) -> None:
    _, proxy_port = await make_proxy({"app.corp": ["10.0.0.5"]}, DestinationPolicy())
    status, headers, _ = await fetch(proxy_port, f"{request_line}\r\nHost: x\r\n\r\n")
    assert status == 403 and headers["x-acca-deny"] == "bad_request"


async def test_host_is_replaced_and_fields_named_by_connection_are_removed(
    make_proxy: MakeProxy,
) -> None:
    server, port, seen = await start_server(ok())
    _, proxy_port = await make_proxy({"app.corp": ["127.0.0.1"]})
    async with server:
        await fetch(
            proxy_port,
            f"GET http://app.corp:{port}/x HTTP/1.1\r\nHost: evil.example\r\n"
            "Connection: X-Secret, close\r\nX-Secret: 1\r\nX-Keep: 2\r\nContent-Length: 0\r\n\r\n",
        )
    head = seen[0].decode()
    assert f"Host: app.corp:{port}\r\n" in head and "evil.example" not in head
    assert "x-secret" not in head.lower() and "X-Keep: 2" in head and "Content-Length: 0" in head
