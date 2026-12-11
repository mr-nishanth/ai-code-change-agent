"""The browser proxy fails closed until it knows the Docker host's own addresses.

Before the first host-name lookup has COMPLETED every request is refused (503 not_ready); a lookup
that fails keeps it that way; the lookup never blocks the event loop; and once ready the host's
raw address (Docker Desktop's 192.168.65.254) is refused while ordinary destinations still work.
"""

import asyncio
import socket
import threading
import time
from typing import Any

import pytest

from ai_code_change_agent.domain.browser.destinations import DestinationPolicy
from ai_code_change_agent.execution.docker import browser_proxy
from ai_code_change_agent.execution.docker.browser_proxy import BrowserProxy, HostAddresses
from tests.unit.browser.test_proxy import LOOPBACK_OK, fake_dns, fetch, get, ok, start_server

HOST_IP = "192.168.65.254"


def failing() -> list[str]:
    raise browser_proxy.HostLookupError("dns unavailable")


async def started(proxy: BrowserProxy) -> int:
    return await proxy.start("127.0.0.1", 0)


async def test_a_request_before_the_first_lookup_completes_is_refused() -> None:
    release = threading.Event()

    def blocked() -> list[str]:
        release.wait(5)
        return [HOST_IP]

    hosts = HostAddresses(lookup=blocked)
    resolver, calls = fake_dns({"intranet.corp": ["10.1.2.3"]})
    proxy = BrowserProxy(DestinationPolicy(), resolver=resolver, host_addresses=hosts)
    port = await started(proxy)
    refreshing = asyncio.create_task(hosts.refresh())
    try:
        for request in ("CONNECT intranet.corp:443 HTTP/1.1\r\n\r\n", get("http://10.1.2.3/")):
            status, headers, _ = await fetch(port, request)
            assert status == 503 and headers["x-acca-error"] == "not_ready"
        assert calls == []  # nothing was even resolved, let alone connected
    finally:
        release.set()
        await refreshing
        await proxy.stop()


async def test_a_failing_lookup_keeps_the_proxy_refusing() -> None:
    hosts = HostAddresses(lookup=failing)
    proxy = BrowserProxy(LOOPBACK_OK, resolver=fake_dns({})[0], host_addresses=hosts)
    port = await started(proxy)
    try:
        for _ in range(3):
            assert await hosts.refresh() is False
            status, headers, _ = await fetch(port, f"CONNECT {HOST_IP}:8080 HTTP/1.1\r\n\r\n")
            assert status == 503 and headers["x-acca-error"] == "not_ready"
        assert not hosts.ready and hosts.addresses() == []
    finally:
        await proxy.stop()


async def test_wait_ready_never_returns_while_the_lookup_fails() -> None:
    hosts = HostAddresses(lookup=failing)
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(hosts.wait_ready(lambda: ["172.17.0.1"], retry=0.01), 0.3)
    assert not hosts.ready


async def test_wait_ready_looks_up_only_once_the_bridge_is_attached() -> None:
    attached: list[str] = []
    looked: list[int] = []

    def lookup() -> list[str]:
        looked.append(1)
        return [HOST_IP]

    hosts = HostAddresses(lookup=lookup)
    waiting = asyncio.create_task(hosts.wait_ready(lambda: list(attached), poll=0.01))
    await asyncio.sleep(0.1)
    assert looked == [] and not waiting.done()  # on the internal network only: not yet
    attached.append("172.17.0.1")
    await asyncio.wait_for(waiting, 5)
    assert hosts.ready and hosts.addresses() == [HOST_IP] and looked == [1]


async def test_the_event_loop_answers_requests_while_a_lookup_is_blocked() -> None:
    release = threading.Event()

    def blocked() -> list[str]:
        release.wait(5)
        return [HOST_IP]

    hosts = HostAddresses(lookup=blocked)
    proxy = BrowserProxy(LOOPBACK_OK, resolver=fake_dns({})[0], host_addresses=hosts)
    port = await started(proxy)
    refreshing = asyncio.create_task(hosts.refresh())
    try:
        await asyncio.sleep(0.05)
        began = time.monotonic()
        status, _, _ = await fetch(port, get("http://example.corp/"))
        assert status == 503 and time.monotonic() - began < 1.0
        assert not refreshing.done()
    finally:
        release.set()
        await asyncio.wait_for(refreshing, 5)
        await proxy.stop()


@pytest.mark.parametrize(
    "request_text",
    [
        f"CONNECT {HOST_IP}:8080 HTTP/1.1\r\n\r\n",
        get(f"http://{HOST_IP}:5000/"),
        "CONNECT rebind.corp:443 HTTP/1.1\r\n\r\n",  # a public name that answers the host's IP
    ],
)
async def test_the_raw_docker_desktop_host_address_is_denied_after_ready(
    request_text: str,
) -> None:
    hosts = HostAddresses(lookup=lambda: [HOST_IP])
    assert await hosts.refresh() is True
    resolver, _ = fake_dns({"rebind.corp": [HOST_IP]})
    proxy = BrowserProxy(DestinationPolicy(), resolver=resolver, host_addresses=hosts)
    port = await started(proxy)
    try:
        status, headers, _ = await fetch(port, request_text)
        assert status == 403 and headers["x-acca-deny"]
    finally:
        await proxy.stop()


async def test_an_ordinary_destination_works_once_ready() -> None:
    server, upstream, _ = await start_server(ok(b"menu"))
    hosts = HostAddresses(lookup=lambda: [HOST_IP])
    assert await hosts.refresh() is True
    resolver, _ = fake_dns({"intranet": ["127.0.0.1"]})
    proxy = BrowserProxy(LOOPBACK_OK, resolver=resolver, host_addresses=hosts)
    port = await started(proxy)
    try:
        async with server:
            status, _, body = await fetch(port, get(f"http://intranet:{upstream}/"))
        assert (status, body) == (200, b"menu")
    finally:
        await proxy.stop()


def test_an_unanswered_host_name_lookup_is_a_failure_not_an_empty_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def again(name: str, *a: Any, **k: Any) -> list[Any]:
        raise socket.gaierror(socket.EAI_AGAIN, "temporary failure in name resolution")

    monkeypatch.setattr(socket, "getaddrinfo", again)
    with pytest.raises(browser_proxy.HostLookupError):
        browser_proxy.host_name_addresses()


def test_a_host_name_that_does_not_exist_is_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    def lookup(name: str, *a: Any, **k: Any) -> list[Any]:
        if name == "host.docker.internal":
            return [(socket.AF_INET, 0, 0, "", (HOST_IP, 0))]
        raise socket.gaierror(socket.EAI_NONAME, "name or service not known")

    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    assert browser_proxy.host_name_addresses() == [HOST_IP]


async def test_main_reports_ready_only_after_the_host_lookup_completed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(browser_proxy, "default_gateways", lambda *a: ["172.17.0.1"])
    monkeypatch.setattr(browser_proxy, "host_name_addresses", failing)
    await browser_proxy.main(["--port", "0", "--lifetime", "0.5"])
    assert "browser-proxy ready" not in capsys.readouterr().err  # DNS broken: never ready

    monkeypatch.setattr(browser_proxy, "host_name_addresses", lambda: [HOST_IP])
    await browser_proxy.main(["--port", "0", "--lifetime", "0.5"])
    assert "browser-proxy ready" in capsys.readouterr().err
