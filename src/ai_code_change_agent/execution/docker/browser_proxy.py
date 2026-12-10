"""Policy proxy for the disposable browser container (S2138).

Design: docs/S2138-DYNAMIC-BROWSER-ARCHITECTURE.md.

Sibling of egress_proxy.py (the pip resolver's proxy, ADR-010), which is left untouched: that
proxy permits a fixed list of public hosts on port 443; this one permits ANY destination except
ACCA infrastructure (destinations.py). Same deployment pattern: a short-lived container with the
standard library only, attached to the browser's `--internal` network and to the default bridge.
The browser container is attached ONLY to the internal network, so this proxy is its single path
out; a process that ignores it has no route at all.

For every request the proxy:
- accepts `CONNECT host:port` (TLS and WebSockets stay end to end) and plain HTTP with an
  absolute URI (`GET http://host:port/path`); anything else is refused;
- refuses infrastructure names, ports and addresses (metadata, loopback, link-local, the Docker
  host gateway, Floci, the Docker daemon, owner additions) in every spelling (see destinations.py);
- resolves the name ITSELF, checks EVERY returned address and connects to a checked address, so
  DNS rebinding and mixed answers cannot reach a denied address;
- forces `Connection: close` on plain HTTP so each request is judged on its own: a redirect, an
  iframe, a popup, fetch or a subresource is a new request and is judged afresh;
- applies connect and idle timeouts, a per-connection byte budget and a connection cap;
- exits on its own after --lifetime seconds.

Denials answer `403` with `X-ACCA-Deny: <code>`; connection problems answer `502` with
`X-ACCA-Error: <code>`. Nothing about a request except host:port is logged.

Usage: python browser_proxy.py [--port 3128] [--deny-port N|A-B] [--deny-host H] [--deny-cidr C]
       [--deny-ip IP] [--lifetime S] [--idle S] [--connect-timeout S] [--max-bytes N]
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import re
import socket
import struct
import sys
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from urllib.parse import urlsplit

try:
    from ai_code_change_agent.domain.browser import destinations
except (
    ImportError
):  # standalone in the proxy container: destinations.py is mounted beside this file
    import destinations  # type: ignore[import-not-found,no-redef]

Resolver = Callable[[str, int], Awaitable[list[str]]]
_MAX_HEAD = 16384
_READ_CHUNK = 65536
_TOKEN = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_BAD_HEAD = re.compile(rb"(?<!\r)\n|\r(?!\n)|\x00")
_HOP_ALWAYS = frozenset({"proxy-connection", "proxy-authorization", "proxy-authenticate"})
_HOP_UNLESS_UPGRADE = frozenset({"connection", "keep-alive"})
_FRAMING = frozenset({"content-length", "transfer-encoding"})  # never dropped: they frame the body
_HOP_RESPONSE = frozenset({"connection", "keep-alive", "proxy-connection"})


def log(*parts: object) -> None:
    print("browser-proxy", *parts, file=sys.stderr, flush=True)


@dataclass(frozen=True)
class Verdict:
    addresses: tuple[str, ...] = ()
    code: str | None = None


async def system_resolver(host: str, port: int) -> list[str]:
    loop = asyncio.get_running_loop()
    infos = await asyncio.wait_for(loop.getaddrinfo(host, port, type=socket.SOCK_STREAM), 8)
    return list(dict.fromkeys(str(i[4][0]).split("%")[0] for i in infos))


async def decide(
    host: str,
    port: int,
    policy: destinations.DestinationPolicy,
    resolver: Resolver,
    pins: dict[str, frozenset[str]] | None = None,
) -> Verdict:
    """Allowed (with the checked addresses to connect to) or a refusal code. `pins` holds the
    private addresses each target host gave first: it may not move to others later (DNS
    rebinding), and a host that first answered publicly may not turn private."""
    code = policy.check_name(host) or policy.check_port(port)
    if code is not None:
        return Verdict(code=code)
    ip = destinations.parse_ip(host)
    if ip is not None:
        addresses = [str(ip)]
    else:
        name = destinations.canonical_host(host)
        if not destinations.valid_host_name(name):
            return Verdict(code="host_invalid")
        try:
            addresses = await resolver(name, port)
        except (OSError, TimeoutError):
            return Verdict(code="dns_failed")
        if not addresses:
            return Verdict(code="dns_failed")
    for address in addresses:
        code = policy.check_address(address)
        if code is not None:
            return Verdict(code=code)
    code = policy.check_private(host, port, addresses)
    if code is not None:
        return Verdict(code=code)
    name = destinations.canonical_host(host)
    if pins is not None and (name, port) in policy.targets:
        private = frozenset(a for a in addresses if destinations.is_private(a))
        if not private <= pins.setdefault(name, private):
            return Verdict(code="private_address")
    return Verdict(addresses=tuple(addresses))


def split_authority(value: str) -> tuple[str, int] | None:
    """host and port of an authority (`host:port`, `[v6]:port`); the port is required."""
    if value.startswith("["):
        end = value.find("]")
        host, rest = value[1:end], value[end + 1 :]
        port_text = rest[1:] if rest.startswith(":") else ""
    else:
        host, sep, port_text = value.rpartition(":")
        if not sep or ":" in host:
            return None
    if (
        not host
        or not (port_text.isascii() and port_text.isdigit())
        or not 0 < int(port_text) < 65536
    ):
        return None
    return host, int(port_text)


@dataclass(frozen=True)
class Request:
    method: str
    host: str
    port: int
    path: str  # origin-form, plain HTTP only
    version: str
    headers: tuple[str, ...]


def _body_length(headers: Sequence[str]) -> int | None:
    """Content-Length of a plain request (0 when there is no body); None for a body this proxy
    will not forward: Transfer-Encoding, several or invalid Content-Length fields."""
    lengths: list[str] = []
    for header in headers:
        name, colon, value = header.partition(":")
        key = name.strip().lower()
        if (
            not colon or name != name.strip() or not _TOKEN.fullmatch(name)
        ):  # `Content-Length : 5` and the like
            return None
        if key in ("transfer-encoding", "expect"):
            return None
        if key == "content-length":
            lengths.append(value.strip())
    if not lengths:
        return 0
    if len(lengths) > 1 or not lengths[0].isascii() or not lengths[0].isdigit():
        return None
    if len(lengths[0]) > 10:
        return None
    return int(lengths[0])


def parse_request(head: bytes) -> Request | str:
    """The destination and (for plain HTTP) the origin-form request, or a refusal code."""
    if _BAD_HEAD.search(head):  # bare CR/LF or NUL: could split a forwarded header
        return "bad_request"
    lines = head.decode("latin-1").split("\r\n")
    if any(line[:1] in (" ", "\t") for line in lines[1:]):  # obsolete line folding
        return "bad_request"
    parts = lines[0].split()
    if len(parts) != 3 or not parts[2].startswith("HTTP/1."):
        return "bad_request"
    method, target, version = parts
    headers = tuple(line for line in lines[1:] if line)
    if method != "CONNECT" and _body_length(headers) is None:
        return "bad_request"  # chunked or ambiguous request bodies are not forwarded
    if method == "CONNECT":
        authority = split_authority(target)
        if authority is None:
            return "bad_request"
        return Request(method, authority[0], authority[1], "", version, headers)
    try:
        url = urlsplit(target)
        port = url.port
    except ValueError:
        return "bad_request"
    if url.scheme not in ("http", "ws"):  # https and wss arrive as CONNECT
        return "scheme_not_allowed"
    if not url.hostname or "@" in url.netloc:
        return "bad_request"
    port = 80 if port is None else port
    if port == 0:
        return "bad_request"
    path = (url.path or "/") + (f"?{url.query}" if url.query else "")
    return Request(method, url.hostname, port, path, version, headers)


def forward_head(request: Request) -> bytes:
    """The request line in origin-form and the headers a proxy may forward (RFC 9110 7.6.1,
    RFC 9112 3.2.2): Host is REPLACED by the request-target's host, hop-by-hop fields and every
    field named in `Connection` are removed, and the request is one-shot (`Connection: close`)
    unless the client is upgrading (WebSocket), which becomes a tunnel to the SAME destination."""
    upgrade = is_upgrade(request)
    named: set[str] = set()
    if not upgrade:
        for header in request.headers:
            name, _, value = header.partition(":")
            if name.strip().lower() == "connection":
                named |= {token.strip().lower() for token in value.split(",")}
    host = f"[{request.host}]" if ":" in request.host else request.host
    out = [f"{request.method} {request.path} {request.version}", f"Host: {host}"]
    if request.port != 80:
        out[-1] += f":{request.port}"
    for header in request.headers:
        name = header.split(":", 1)[0].strip().lower()
        if name == "host" or name in _HOP_ALWAYS:
            continue
        if not upgrade and (name in _HOP_UNLESS_UPGRADE or name in named - _FRAMING):
            continue
        out.append(header)
    if not upgrade:
        out.append("Connection: close")
    return ("\r\n".join(out) + "\r\n\r\n").encode("latin-1")


async def _close(writer: asyncio.StreamWriter) -> None:
    """close() then wait_closed() as the asyncio docs require (bounded: a dead peer cannot hang)."""
    with contextlib.suppress(OSError, TimeoutError):
        writer.close()
        await asyncio.wait_for(writer.wait_closed(), 5)


class _Flow:
    """Byte budget and last activity of one connection, shared by both of its directions: a
    connection is idle only when NEITHER direction moved data (a long download or an event stream
    with a quiet browser is not idle)."""

    def __init__(self, limit: int, idle: float) -> None:
        self.left, self.idle, self._last = limit, idle, time.monotonic()

    def seen(self, n: int) -> bool:
        self.left -= n
        self._last = time.monotonic()
        return self.left >= 0

    def quiet(self) -> bool:
        return time.monotonic() - self._last >= self.idle


async def _pipe(
    reader: asyncio.StreamReader, writer: asyncio.StreamWriter, flow: _Flow, *, close_on_eof: bool
) -> bool:
    """Copy until EOF, the byte budget or shared idleness; True only for a clean EOF. At EOF the
    other side is half-closed (a tunnel may still be answering) or, for plain HTTP, closed (the
    client is done)."""
    try:
        while True:
            try:
                data = await asyncio.wait_for(reader.read(65536), flow.idle)
            except TimeoutError:
                if flow.quiet():
                    return False
                continue
            if not data:
                if close_on_eof:
                    writer.close()
                elif writer.can_write_eof():
                    writer.write_eof()
                return True
            if not flow.seen(len(data)):
                return False
            writer.write(data)
            await writer.drain()
    except OSError:
        return False
    return False


def is_upgrade(request: Request) -> bool:
    return any(h.split(":", 1)[0].strip().lower() == "upgrade" for h in request.headers)


def close_response_head(head: bytes) -> bytes:
    """The response head with `Connection: close`, so a browser never reuses this connection for
    another host (a server that ignored our `Connection: close` would otherwise receive it)."""
    lines = [line for line in head.decode("latin-1").split("\r\n") if line]
    if not lines:
        raise ValueError("empty response head")
    status, *headers = lines
    kept = [
        h
        for h in headers
        if (name := h.split(":", 1)[0].strip().lower()) not in _HOP_RESPONSE
        and not name.startswith("x-acca-")  # only this proxy may say why it refused
    ]
    return ("\r\n".join([status, *kept, "Connection: close"]) + "\r\n\r\n").encode("latin-1")


class BrowserProxy:
    def __init__(
        self,
        policy: destinations.DestinationPolicy,
        *,
        resolver: Resolver = system_resolver,
        idle: float = 120.0,
        connect_timeout: float = 10.0,
        max_bytes: int = 200 * 1024 * 1024,
        max_connections: int = 64,
        connection_lifetime: float = 900.0,
        gateways: Callable[[], list[str]] | None = None,
        host_addresses: HostAddresses | None = None,
    ) -> None:
        self.policy = policy
        self.pins: dict[str, frozenset[str]] = {}  # bounded: only the job's own target hosts
        # When given, every request is refused (503 not_ready) until its first lookup completed,
        # and its addresses are refused like the gateways afterwards.
        self._hosts = host_addresses
        # Read on every request: the bridge (and its gateway, the Docker host) is attached to this
        # container AFTER it starts, so a list taken at startup would be empty.
        self._gateways = gateways
        self._resolver = resolver
        self._idle = idle
        self._connect_timeout = connect_timeout
        self._max_bytes = max_bytes
        self._slots = asyncio.Semaphore(max_connections)
        self._lifetime = connection_lifetime
        self._server: asyncio.Server | None = None
        self._writers: set[asyncio.StreamWriter] = set()

    async def start(self, host: str, port: int) -> int:
        self._server = await asyncio.start_server(self._handle, host, port, limit=_MAX_HEAD)
        return int(self._server.sockets[0].getsockname()[1])

    async def stop(self) -> None:
        """Stop listening and close every open tunnel."""
        if self._server is not None:
            self._server.close()
        for writer in list(self._writers):
            with contextlib.suppress(OSError):
                writer.close()
        if self._server is not None:
            await self._server.wait_closed()

    @staticmethod
    async def _reply(writer: asyncio.StreamWriter, status: str, header: str, code: str) -> None:
        with contextlib.suppress(OSError):
            writer.write(
                f"HTTP/1.1 {status}\r\n{header}: {code}\r\nContent-Length: 0\r\n"
                "Connection: close\r\n\r\n".encode("latin-1")
            )
            await writer.drain()
            writer.close()

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._writers.add(writer)
        try:
            if self._slots.locked():
                await self._reply(writer, "503 Service Unavailable", "X-ACCA-Error", "busy")
                return
            async with self._slots, asyncio.timeout(self._lifetime):
                await self._serve(reader, writer)
        except (TimeoutError, OSError):
            pass
        finally:
            await _close(writer)
            self._writers.discard(writer)

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 15)
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, OSError, TimeoutError):
            await self._reply(writer, "400 Bad Request", "X-ACCA-Error", "bad_request")
            return
        request = parse_request(head)
        if isinstance(request, str):
            log("deny", request)
            await self._reply(writer, "403 Forbidden", "X-ACCA-Deny", request)
            return
        if self._hosts is not None and not self._hosts.ready:
            log("refuse", "not_ready")
            await self._reply(writer, "503 Service Unavailable", "X-ACCA-Error", "not_ready")
            return
        policy = self.policy
        found = self._gateways() if self._gateways is not None else []
        if self._hosts is not None:
            found = found + self._hosts.addresses()
        if found:
            policy = policy.with_additions(ips=found)
        verdict = await decide(request.host, request.port, policy, self._resolver, self.pins)
        if verdict.code is not None:
            log("deny", verdict.code, f"{request.host}:{request.port}")
            await self._reply(writer, "403 Forbidden", "X-ACCA-Deny", verdict.code)
            return
        upstream = await self._connect(verdict.addresses, request.port)
        if upstream is None:
            log("fail", f"{request.host}:{request.port}")
            await self._reply(writer, "502 Bad Gateway", "X-ACCA-Error", "connect_failed")
            return
        up_reader, up_writer = upstream
        self._writers.add(up_writer)
        try:
            log("allow", f"{request.host}:{request.port}")
            if request.method == "CONNECT":
                writer.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
                await writer.drain()
            else:
                up_writer.write(forward_head(request))
                await up_writer.drain()
            flow = _Flow(self._max_bytes, self._idle)
            plain_http = request.method != "CONNECT" and not is_upgrade(request)
            if plain_http:
                # a request body (a login form POST) goes first: the server answers after it
                remaining = _body_length(request.headers) or 0
                while remaining > 0:
                    try:
                        chunk = await asyncio.wait_for(
                            reader.read(min(_READ_CHUNK, remaining)), self._idle
                        )
                    except (OSError, TimeoutError):
                        return
                    if not chunk or not flow.seen(len(chunk)):
                        return
                    up_writer.write(chunk)
                    await up_writer.drain()
                    remaining -= len(chunk)
                try:
                    response = await asyncio.wait_for(up_reader.readuntil(b"\r\n\r\n"), self._idle)
                except (
                    asyncio.IncompleteReadError,
                    asyncio.LimitOverrunError,
                    OSError,
                    TimeoutError,
                ):
                    await self._reply(writer, "502 Bad Gateway", "X-ACCA-Error", "bad_response")
                    return
                flow.seen(len(response))
                try:
                    head = close_response_head(response)
                except ValueError:
                    await self._reply(writer, "502 Bad Gateway", "X-ACCA-Error", "bad_response")
                    return
                writer.write(head)
                await writer.drain()
            pending = {asyncio.create_task(_pipe(up_reader, writer, flow, close_on_eof=False))}
            if (
                not plain_http
            ):  # a plain request is complete after its body: nothing more is relayed
                pending.add(asyncio.create_task(_pipe(reader, up_writer, flow, close_on_eof=False)))
            tasks = list(pending)
            while pending:
                done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
                if not all(t.result() for t in done):  # idle, budget or error: stop both directions
                    for t in pending:
                        t.cancel()
                    break
            await asyncio.gather(*tasks, return_exceptions=True)
        finally:
            await _close(up_writer)
            self._writers.discard(up_writer)

    async def _connect(
        self, addresses: Sequence[str], port: int
    ) -> tuple[asyncio.StreamReader, asyncio.StreamWriter] | None:
        for address in addresses:  # only addresses that passed the policy
            try:
                return await asyncio.wait_for(
                    asyncio.open_connection(address, port), self._connect_timeout
                )
            except (OSError, TimeoutError):
                continue
        return None


_HOST_NAMES = (
    "host.docker.internal",
    "gateway.docker.internal",
    "host.containers.internal",
    "host.lima.internal",
)


class HostLookupError(OSError):
    """A host name lookup did not complete (DNS unavailable, a timeout): the answer is unknown."""


_NAME_ABSENT = frozenset(
    code
    for code in (getattr(socket, "EAI_NONAME", None), getattr(socket, "EAI_NODATA", None))
    if code is not None
)


def host_name_addresses(names: Sequence[str] = _HOST_NAMES) -> list[str]:
    """The addresses the runtime gives the HOST (Docker Desktop's host.docker.internal forwards to
    the machine's own localhost services). Never reachable.

    A name the resolver says does not exist is skipped (a plain Linux engine has none of them).
    Any other failure raises HostLookupError, because an unanswered lookup is not the same as
    "nothing to block"."""
    found: list[str] = []
    for name in names:
        try:
            infos = socket.getaddrinfo(name, None, proto=socket.IPPROTO_TCP)
        except socket.gaierror as exc:
            if exc.errno in _NAME_ABSENT:
                continue
            raise HostLookupError(f"lookup of {name} failed") from exc
        except OSError as exc:
            raise HostLookupError(f"lookup of {name} failed") from exc
        found += [str(i[4][0]) for i in infos]
    return sorted(set(found))


class HostAddresses:
    """The host's addresses (host_name_addresses), known only after a lookup has COMPLETED.

    Until then `ready` is False and the proxy refuses every request, so it never fails open on
    the host's own addresses. Lookups run in a worker thread (asyncio.to_thread), one at a time,
    so a slow or dead DNS never blocks the event loop. The set only grows: a later failed or
    empty refresh never forgets an address already known."""

    def __init__(self, lookup: Callable[[], list[str]] | None = None) -> None:
        self._lookup = lookup or (lambda: host_name_addresses())
        self._known: frozenset[str] = frozenset()
        self._ready = False
        self._lock = asyncio.Lock()

    @property
    def ready(self) -> bool:
        return self._ready

    def addresses(self) -> list[str]:
        return sorted(self._known)

    async def refresh(self) -> bool:
        """One lookup (never two at once); True when it completed. A failure leaves the state
        as it was: not ready stays not ready."""
        async with self._lock:
            try:
                found = await asyncio.to_thread(self._lookup)
            except OSError:
                return False
            self._known |= frozenset(found)
            self._ready = True
            return True

    async def wait_ready(
        self, attached: Callable[[], list[str]], *, poll: float = 0.2, retry: float = 1.0
    ) -> None:
        """Return once a lookup has completed. The proxy joins the default bridge AFTER it
        starts, and only then can the runtime's DNS answer for the host names, so this first
        waits for that network (`attached` returns its default gateways). It never gives up: if
        DNS stays broken the proxy simply never reports ready and the session fails closed."""
        while True:
            if not attached():
                await asyncio.sleep(poll)
            elif await self.refresh():
                return
            else:
                await asyncio.sleep(retry)

    async def keep_fresh(self, ttl: float = 30.0) -> None:
        """Refresh every `ttl` seconds for the proxy's lifetime (the set only grows)."""
        while True:
            await asyncio.sleep(ttl)
            await self.refresh()


def default_gateways(route_table: str = "/proc/net/route") -> list[str]:
    """IPv4 default gateways of this container: the Docker host on the bridge. Never reachable."""
    gateways: list[str] = []
    try:
        with open(route_table, encoding="ascii") as handle:
            rows = handle.read().splitlines()[1:]
    except OSError:
        return gateways
    for row in rows:
        cols = row.split()
        if len(cols) >= 4 and cols[1] == "00000000" and int(cols[3], 16) & 2:
            gateways.append(socket.inet_ntoa(struct.pack("<L", int(cols[2], 16))))
    return gateways


def _ports(values: Sequence[str]) -> list[int]:
    ports: list[int] = []
    for value in values:
        low, _, high = value.partition("-")
        ports.extend(range(int(low), int(high or low) + 1))
    return ports


def _policy_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser()
    p.add_argument("--deny-port", action="append", default=[])
    p.add_argument("--deny-host", action="append", default=[])
    p.add_argument("--deny-cidr", action="append", default=[])
    p.add_argument("--deny-ip", action="append", default=[])
    p.add_argument("--target", action="append", default=[])  # host:port of the job's issue
    return p


def parse_policy_args(argv: list[str]) -> destinations.DestinationPolicy:
    """The destination policy the command line describes (exits on a malformed network)."""
    a = _policy_parser().parse_args(argv)
    return _policy(a)


def _policy(a: argparse.Namespace) -> destinations.DestinationPolicy:
    sites: list[tuple[str, int]] = []
    for value in a.target:
        site = split_authority(value)
        if site is None:
            raise SystemExit("a --target argument is not host:port")
        sites.append(site)
    try:
        policy = destinations.DestinationPolicy().with_additions(
            ports=_ports(a.deny_port), hosts=a.deny_host, networks=a.deny_cidr, ips=a.deny_ip
        )
    except ValueError:
        raise SystemExit("a network argument is not a valid CIDR") from None
    return policy.with_targets(sites)


async def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=3128)
    p.add_argument("--lifetime", type=float, default=3600.0)
    p.add_argument("--idle", type=float, default=120.0)
    p.add_argument("--connect-timeout", type=float, default=10.0)
    p.add_argument("--max-bytes", type=int, default=200 * 1024 * 1024)
    p.add_argument("--max-connections", type=int, default=64)
    p.add_argument("--target", action="append", default=[])
    p.add_argument("--deny-port", action="append", default=[])
    p.add_argument("--deny-host", action="append", default=[])
    p.add_argument("--deny-cidr", action="append", default=[])
    p.add_argument("--deny-ip", action="append", default=[])
    p.add_argument("--no-detect-gateway", action="store_true")
    a = p.parse_args(argv)
    policy = _policy(a)
    hosts = None if a.no_detect_gateway else HostAddresses()
    proxy = BrowserProxy(
        policy,
        idle=a.idle,
        connect_timeout=a.connect_timeout,
        max_bytes=a.max_bytes,
        max_connections=a.max_connections,
        gateways=None if a.no_detect_gateway else default_gateways,
        host_addresses=hosts,
    )
    await proxy.start("0.0.0.0", a.port)  # noqa: S104 - container-internal listener
    refresher: asyncio.Task[None] | None = None
    try:
        async with asyncio.timeout(a.lifetime):
            if hosts is not None:
                # the host's addresses are known BEFORE the proxy reports ready (fail closed)
                await hosts.wait_ready(default_gateways)
                refresher = asyncio.create_task(hosts.keep_fresh())
            log("ready")
            await asyncio.sleep(a.lifetime)
    except TimeoutError:
        log("lifetime_reached")
    finally:
        if refresher is not None:
            refresher.cancel()
        await proxy.stop()


if __name__ == "__main__":
    asyncio.run(main())
