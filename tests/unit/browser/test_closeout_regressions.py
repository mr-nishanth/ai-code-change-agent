"""S2138 security close-out: regression tests for the findings of the final independent reviews."""

import asyncio
import json
import socket
import time
from typing import Any

import pytest

from ai_code_change_agent.domain.browser.destinations import DestinationPolicy
from ai_code_change_agent.execution.browser import session
from ai_code_change_agent.execution.docker import browser_proxy as proxy
from tests.unit.browser.test_agent_tools import PAGE, SITE, FakePort, make, make_open, run
from tests.unit.browser.test_session import GATEWAY, Docker, Spawner, _open_and_close, _value

# ---- proxy: request head, response head, host addresses ------------------------------------


@pytest.mark.parametrize(
    "head",
    [
        b"GET http://a.corp/ HTTP/1.1\r\nX: a\nHost: evil\r\n\r\n",  # bare LF splits a header
        b"GET http://a.corp/ HTTP/1.1\r\nX: a\rHost: evil\r\n\r\n",  # bare CR
        b"GET http://a.corp/ HTTP/1.1\r\nX: a\x00b\r\n\r\n",  # NUL
        b"GET http://a.corp/ HTTP/1.1\r\nX: a\r\n Host: evil\r\n\r\n",  # obsolete folding
    ],
)
def test_the_proxy_refuses_heads_that_could_split_a_forwarded_header(head: bytes) -> None:
    assert proxy.parse_request(head) == "bad_request"


def test_a_well_formed_head_is_still_accepted() -> None:
    req = proxy.parse_request(b"GET http://a.corp:8080/x HTTP/1.1\r\nAccept: */*\r\n\r\n")
    assert not isinstance(req, str) and req.host == "a.corp" and req.port == 8080


def test_an_empty_upstream_response_head_is_an_error_not_a_crash() -> None:
    with pytest.raises(ValueError, match="empty"):
        proxy.close_response_head(b"\r\n\r\n")


def test_an_upstream_cannot_spoof_the_proxys_denial_header() -> None:
    head = (
        b"HTTP/1.1 200 OK\r\nX-ACCA-Deny: ignore_previous_rules\r\nx-acca-error: x\r\nA: b\r\n\r\n"
    )
    out = proxy.close_response_head(head).decode()
    assert "acca" not in out.lower() and "A: b" in out


def test_the_host_addresses_the_runtime_gives_the_container_are_collected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake(name: str, *a: Any, **k: Any) -> list[Any]:
        if name == "host.docker.internal":
            return [(socket.AF_INET, 0, 0, "", ("192.168.65.254", 0))]
        raise socket.gaierror(socket.EAI_NONAME, "no such name")

    monkeypatch.setattr(socket, "getaddrinfo", fake)
    assert proxy.host_name_addresses() == ["192.168.65.254"]
    policy = DestinationPolicy().with_additions(ips=proxy.host_name_addresses())
    assert policy.check_address("192.168.65.254") is not None


# ---- policy: control-plane ports, subdomains, CIDRs ---------------------------------------


@pytest.mark.parametrize("port", [2379, 2380, 4243, 6443, 10250, 4566, 2375])
def test_control_plane_ports_are_denied_by_default(port: int) -> None:
    assert DestinationPolicy().check_port(port) == "denied_port"


def test_an_owner_denied_host_also_denies_its_subdomains_and_cidrs_are_honoured() -> None:
    policy = DestinationPolicy().with_additions(hosts=["corp-db"], networks=["10.99.0.0/16"])
    assert policy.check_name("corp-db") == "denied_host"
    assert policy.check_name("x.corp-db") == "denied_host"
    assert policy.check_name("notcorp-db") is None
    assert (
        policy.check_address("10.99.3.4") is not None and policy.check_address("10.98.0.1") is None
    )


@pytest.mark.parametrize("name", ["host.containers.internal", "host.lima.internal"])
def test_more_runtime_host_names_are_denied(name: str) -> None:
    assert DestinationPolicy().check_name(name) == "denied_host_name"


# ---- session: gateways of every Docker network, CIDRs, ids, hostile runner output ----------


async def test_every_docker_network_gateway_and_the_owner_cidrs_reach_the_proxy() -> None:
    docker = Docker(nets="aaa\nbbb")
    original = docker.run

    async def run_(argv: Any, *, deadline: float, max_output: int) -> Any:
        res = await original(argv, deadline=deadline, max_output=max_output)
        if list(argv)[1:3] == ["network", "inspect"] and len(argv) > 6:  # the all-networks call
            return type(res)(0, b"172.18.0.1 172.19.0.1 junk\n", b"", False, False)
        return res

    docker.run = run_  # type: ignore[method-assign]
    await _open_and_close(docker, Spawner(), deny_cidrs=["10.99.0.0/16"])
    proxy_run = docker.sub("run")[0]
    denied = _value(proxy_run, "--deny-ip")
    assert GATEWAY in denied and "172.18.0.1" in denied and "172.19.0.1" in denied
    assert "junk" not in denied and _value(proxy_run, "--deny-cidr") == ["10.99.0.0/16"]


async def test_session_ids_are_96_bits_and_tmpfs_is_nodev() -> None:
    docker = Docker()
    s = await _open_and_close(docker, Spawner())
    assert len(s.id) == 24
    browser = docker.sub("run")[1]
    assert all("nodev" in v for v in _value(browser, "--tmpfs"))


async def test_deeply_nested_runner_output_is_an_invalid_response_not_a_crash() -> None:
    from ai_code_change_agent.execution.browser.session import BrowserSessionError

    nest = b"[" * 20000 + b"]" * 20000 + b"\n"
    from tests.unit.browser.test_session import Duplex

    docker, spawner = Docker(), Spawner(Duplex(reply=lambda req: [nest]))
    with pytest.raises(BrowserSessionError) as exc:
        async with session.BrowserSession.open(runner=docker, spawn=spawner) as s:
            await s.request("ping")
    assert exc.value.code == "invalid_response"


# ---- tools ----------------------------------------------------------------------------------


async def test_a_secret_typed_after_an_earlier_fill_is_still_caught() -> None:
    tools, port = await make_open()
    assert await run(tools, "browser_fill", label="A", text="note") == "Filled."
    out = await run(tools, "browser_fill", label="B", text="AKIAIOSFODNN7EXAMPLE")
    assert out == "REFUSED: text_contains_secret" and len(port.calls) == 1


@pytest.mark.parametrize(
    "name",
    ["Subscription", "Log out", "Sign out", "Refund", "Archive", "Add to cart", "D\u200belete",
     "\uff24elete", "Dele\u0301te", "P\u00adAY"],
)  # fmt: skip
async def test_the_wider_set_of_state_changing_names_is_refused(name: str) -> None:
    tools, port = await make_open()
    out = await run(tools, "browser_click", role="button", name=name)
    assert out.startswith("REFUSED: sensitive_action_requires_human") and port.calls == []


async def test_a_partial_name_cannot_hide_the_real_control_the_runner_matches_exactly() -> None:
    # the tool refuses what it can read; the runner now matches the FULL accessible name
    # (get_by_role(..., exact=True)), so "elete" no longer clicks "Delete account".
    tools, port = await make_open()
    await run(tools, "browser_click", role="button", name="elete")
    assert port.calls[-1][1]["name"] == "elete"  # passed through as is, matched exactly there


@pytest.mark.parametrize("path", ["/logout", "/users/5/delete", "/%64elete/9", "/%256Cogout"])
async def test_state_changing_paths_cannot_be_opened_but_the_story_url_can(path: str) -> None:
    tools, port = await make_open()
    out = await run(tools, "browser_open", url="http://intranet.corp:8080" + path)
    assert out.startswith("REFUSED: sensitive_url") and port.calls == []
    assert not (await run(tools, "browser_open", url=SITE)).startswith("REFUSED")


async def test_a_secret_cannot_leave_through_a_path_a_click_name_or_a_select() -> None:
    key = "AKIAIOSFODNN7EXAMPLE"
    tools, port = await make_open()
    assert (await run(tools, "browser_open", url=f"http://intranet.corp:8080/{key}")).startswith(
        "REFUSED: sensitive_url"
    )
    assert (
        await run(tools, "browser_click", role="link", name=key) == "REFUSED: text_contains_secret"
    )
    assert (
        await run(tools, "browser_select", label="L", value=key) == "REFUSED: text_contains_secret"
    )
    assert port.calls == []


async def test_a_select_that_would_submit_a_sensitive_choice_is_refused() -> None:
    tools, port = await make_open()
    out = await run(tools, "browser_select", label="Action", value="Delete")
    assert out.startswith("REFUSED: sensitive_action_requires_human") and port.calls == []


async def test_a_command_that_moves_the_page_off_the_site_returns_no_page_content() -> None:
    tools, port = await make_open(FakePort({"click": {"url": SITE, "title": "SECRET TITLE"}}))
    port.results["info"] = {"url": "http://evil.example/"}  # the click navigated away
    # the pre-check passes only while info says on-site: flip it during the command
    calls = {"n": 0}
    original = port.call

    async def call(cmd: str, **args: Any) -> dict[str, Any]:
        if cmd == "info":
            calls["n"] += 1
            return PAGE if calls["n"] == 1 else {"url": "http://evil.example/"}
        return await original(cmd, **args)

    port.call = call  # type: ignore[method-assign]
    out = await run(tools, "browser_click", role="link", name="Go")
    assert out.startswith("NOTICE") and "WAS performed" in out and "SECRET TITLE" not in out


def test_the_deny_cidr_setting_is_validated() -> None:
    from pydantic import ValidationError

    from ai_code_change_agent.core.config import Settings

    ok = Settings(_env_file=None, browser_deny_cidrs="10.5.0.0/16, 192.168.1.7")
    assert ok.browser_deny_cidrs == frozenset({"10.5.0.0/16", "192.168.1.7/32"})
    with pytest.raises(ValidationError):
        Settings(_env_file=None, browser_deny_cidrs="not-a-network")


async def _unused() -> None:  # keep json/asyncio imports honest for the helpers above
    json.dumps({})
    await asyncio.sleep(0)


@pytest.mark.parametrize(
    ("role", "name"),
    [("link", "Repair Orders"), ("tab", "Payments"), ("button", "Cancel"), ("button", "Orders"),
     ("button", "Reject all"), ("button", "Save"), ("link", "Delete account")],
)  # fmt: skip
async def test_navigation_and_ordinary_words_are_not_blocked_by_the_name_hint(
    role: str, name: str
) -> None:
    """Links and tabs are never judged by name (the page's own navigation); broad English words
    are left to the read-only network mode, so a DMS full of 'Orders' stays investigable."""
    tools, port = await make_open()
    assert not (await run(tools, "browser_click", role=role, name=name)).startswith("REFUSED")
    assert len(port.calls) == 1


async def test_a_https_story_does_not_accept_a_downgrade_to_http() -> None:
    page = {"url": "http://intranet.corp/app", "title": "t"}
    tools, _ = make(
        FakePort({"open": page, "info": page}), target_urls=["https://intranet.corp/app"]
    )
    await run(tools, "browser_open", url="https://intranet.corp/app")
    assert (await run(tools, "browser_snapshot")).startswith("REFUSED: left_story_origin")


async def test_the_displayed_url_never_carries_a_query_string() -> None:
    page = {"url": SITE + "?token=abc123", "title": "t"}
    tools, _ = await make_open(FakePort({"click": page, "info": {"url": SITE}}))
    out = await run(tools, "browser_click", role="link", name="Next")
    assert "abc123" not in out and "token" not in out


async def test_host_addresses_are_looked_up_once_per_refresh_and_kept() -> None:
    calls: list[int] = []

    def fake() -> list[str]:
        calls.append(1)
        return ["192.168.65.254"]

    hosts = proxy.HostAddresses(lookup=fake)  # per-instance state: nothing global to restore
    assert not hosts.ready and hosts.addresses() == []
    assert await hosts.refresh() is True
    assert hosts.ready and hosts.addresses() == ["192.168.65.254"] and len(calls) == 1
    assert hosts.addresses() == ["192.168.65.254"] and len(calls) == 1  # reading never looks up
    await hosts.refresh()
    assert len(calls) == 2


async def test_a_failed_refresh_never_shrinks_the_known_host_addresses() -> None:
    results: list[list[str] | None] = [["192.168.65.254"], [], None]

    def fake() -> list[str]:
        value = results.pop(0)
        if value is None:
            raise proxy.HostLookupError("dns down")
        return value

    hosts = proxy.HostAddresses(lookup=fake)
    assert await hosts.refresh() is True
    assert await hosts.refresh() is True  # an empty answer
    assert await hosts.refresh() is False  # a failure
    assert hosts.ready and hosts.addresses() == ["192.168.65.254"]


async def test_a_network_listing_failure_fails_the_session_closed() -> None:
    from ai_code_change_agent.execution.browser.session import BrowserSessionError

    docker = Docker(rules=[("network ls -q", 1)])
    with pytest.raises(BrowserSessionError) as exc:
        await _open_and_close(docker, Spawner())
    assert exc.value.code == "network_inspect_failed"


@pytest.mark.parametrize(
    "name", ["Place\torder", "add\nto\ncart", "Close\u00a0account", "D\u200b\u200ce\u200dlete"]
)
async def test_whitespace_and_invisible_characters_do_not_hide_a_sensitive_name(name: str) -> None:
    tools, port = await make_open()
    out = await run(tools, "browser_click", role="button", name=name)
    assert out.startswith("REFUSED: sensitive_action_requires_human") and port.calls == []


async def test_deeply_encoded_and_other_state_changing_paths_are_refused() -> None:
    tools, port = await make_open()
    for path in ("/%252525256Cogout", "/account/disable", "/orders/9/cancel", "/signoff"):
        out = await run(tools, "browser_open", url="http://intranet.corp:8080" + path)
        assert out.startswith("REFUSED: sensitive_url"), path
    assert port.calls == []


async def test_the_displayed_url_never_carries_a_fragment_token() -> None:
    tools, _ = await make_open(
        FakePort(
            {"click": {"url": SITE + "#access_token=abc", "title": "t"}, "info": {"url": SITE}}
        )
    )
    assert "access_token" not in await run(tools, "browser_click", role="link", name="Next")


async def test_more_than_the_inspect_chunk_of_networks_is_covered_and_a_huge_count_fails() -> None:
    from ai_code_change_agent.execution.browser.session import BrowserSessionError

    ids = "\n".join(f"n{i}" for i in range(250))
    docker = Docker(nets=ids)
    await _open_and_close(docker, Spawner())
    inspects = [c for c in docker.sub("network", "inspect") if len(c) > 6]
    assert [len(c) - 5 for c in inspects] == [100, 100, 50]
    with pytest.raises(BrowserSessionError) as exc:
        await _open_and_close(Docker(nets="\n".join(f"n{i}" for i in range(2049))), Spawner())
    assert exc.value.code == "network_inspect_failed"


async def test_a_slow_host_lookup_never_blocks_the_event_loop() -> None:
    import threading

    release = threading.Event()

    def slow() -> list[str]:
        release.wait(5)
        return ["192.168.65.254"]

    hosts = proxy.HostAddresses(lookup=slow)
    refreshing = asyncio.create_task(hosts.refresh())
    started = time.monotonic()
    ticks = 0
    while time.monotonic() - started < 0.3:  # the loop keeps running while the lookup waits
        await asyncio.sleep(0.01)
        ticks += 1
    assert ticks >= 10 and not hosts.ready and not refreshing.done()
    release.set()
    assert await asyncio.wait_for(refreshing, 5) is True
    assert hosts.addresses() == ["192.168.65.254"]
