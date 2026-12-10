"""Private destinations are authorised per job: the browser reaches a private address only for a
host and port its own Jira issue names. Hard denies (metadata, loopback, the Docker host and
gateways, daemon ports, owner additions) always win. There is no CIDR or hostname setting."""

from __future__ import annotations

from typing import Any

import pytest

from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.domain.browser.destinations import DestinationPolicy, target_sites
from ai_code_change_agent.execution.docker import browser_proxy as proxy
from tests.unit.browser.test_proxy import fake_dns
from tests.unit.browser.test_session import Docker, Spawner, _open_and_close, _value

PRIVATE = [
    "10.0.0.1", "10.255.255.254", "172.16.0.9", "172.31.255.1", "192.168.1.5", "100.64.0.1",
    "fd12:3456::1", "fc00::1", "198.18.0.1", "198.19.255.1", "192.0.0.5", "fec0::1",
    "::ffff:10.1.2.3", "::ffff:192.168.1.1",  # IPv4-mapped
    "64:ff9b::a01:203",  # NAT64 carrying 10.1.2.3
]  # fmt: skip
PUBLIC = [
    "93.184.216.34",
    "8.8.8.8",
    "2606:2800:220:1:248:1893:25c8:1946",
    "172.32.0.1",
    "11.0.0.1",
]


def policy_for(*urls: str) -> DestinationPolicy:
    return DestinationPolicy().with_targets(target_sites(urls))


@pytest.mark.parametrize("address", PRIVATE)
def test_a_private_address_the_issue_does_not_name_is_refused(address: str) -> None:
    other = policy_for("http://app.corp:8080/")
    assert other.check("example.test", 443, [address]) == "private_address"
    assert DestinationPolicy().check("example.test", 443, [address]) == "private_address"


@pytest.mark.parametrize("address", PRIVATE)
def test_a_target_of_the_issue_may_resolve_to_any_private_form(address: str) -> None:
    assert policy_for("https://app.corp/").check("app.corp", 443, [address]) is None


@pytest.mark.parametrize("address", PUBLIC)
def test_public_addresses_need_no_authorisation(address: str) -> None:
    assert DestinationPolicy().check("example.test", 443, [address]) is None


@pytest.mark.parametrize(
    ("url", "host", "port"),
    [
        ("http://10.0.0.25:8080/", "10.0.0.25", 8080),
        ("http://192.168.1.50:3000/x?y=1", "192.168.1.50", 3000),
        ("http://[fd12:3456::7]:8080/", "fd12:3456::7", 8080),
        ("https://Internal-Dashboard.Corp./", "internal-dashboard.corp", 443),
    ],
)
def test_ip_literal_and_dns_targets(url: str, host: str, port: int) -> None:
    address = host if host[0].isdigit() or ":" in host else "10.1.1.1"
    assert policy_for(url).check(host, port, [address]) is None


def test_authorisation_is_for_the_host_and_port_only() -> None:
    policy = policy_for("http://app.corp:8080/")
    assert policy.check("app.corp", 8080, ["10.0.0.5"]) is None
    assert policy.check("app.corp", 8081, ["10.0.0.5"]) == "private_address"
    assert policy.check("api.corp", 8080, ["10.0.0.5"]) == "private_address"
    assert policy.check("10.0.0.5", 8080, ["10.0.0.5"]) == "private_address"  # another name for it


def test_every_target_of_the_issue_is_authorised() -> None:
    policy = policy_for("https://web.corp/", "http://api.corp:9000/v1")
    assert policy.check("web.corp", 443, ["10.0.0.5"]) is None
    assert policy.check("api.corp", 9000, ["10.0.0.6"]) is None


def test_an_http_target_may_upgrade_to_https_but_not_the_reverse() -> None:
    assert policy_for("http://app.corp/").check("app.corp", 443, ["10.0.0.5"]) is None
    assert policy_for("https://app.corp/").check("app.corp", 80, ["10.0.0.5"]) == "private_address"


def test_a_target_that_also_resolves_publicly_may_not_reach_private_addresses() -> None:
    policy = policy_for("https://app.example/")
    assert policy.check("app.example", 443, ["93.184.216.34", "10.0.0.5"]) == "private_address"


@pytest.mark.parametrize(
    ("url", "host", "port", "code"),
    [
        ("http://169.254.169.254/", "169.254.169.254", 80, "metadata_address"),
        ("http://127.0.0.1/", "127.0.0.1", 80, "loopback_address"),
        ("http://[::1]/", "::1", 80, "loopback_address"),
        ("http://[fd00:ec2::254]/", "fd00:ec2::254", 80, "metadata_address"),
        ("http://metadata.google.internal/", "metadata.google.internal", 80, "denied_host_name"),
        ("http://host.docker.internal/", "host.docker.internal", 80, "denied_host_name"),
        ("http://10.0.0.9:4566/", "10.0.0.9", 4566, "denied_port"),
        ("http://10.0.0.9:2375/", "10.0.0.9", 2375, "denied_port"),
    ],
)
def test_naming_a_protected_destination_never_unblocks_it(
    url: str, host: str, port: int, code: str
) -> None:
    address = host if host[0].isdigit() or ":" in host else "10.1.1.1"
    assert policy_for(url).check(host, port, [address]) == code


def test_naming_a_gateway_or_an_owner_denied_network_never_unblocks_it() -> None:
    policy = (
        DestinationPolicy()
        .with_additions(ips=["10.5.0.1"], networks=["10.5.7.0/24"])
        .with_targets(target_sites(["http://app.corp/"]))
    )
    assert policy.check("app.corp", 80, ["10.5.0.1"]) == "host_gateway_address"
    assert policy.check("app.corp", 80, ["10.5.7.9"]) == "denied_network"
    assert policy.check("app.corp", 80, ["10.5.8.9"]) is None


async def judged(server: proxy.BrowserProxy, name: str, *answers: list[str]) -> list[str | None]:
    codes = []
    for answer in answers:
        resolver = fake_dns({name: answer})[0]
        verdict = await proxy.decide(name, 443, server.policy, resolver, server.pins)
        codes.append(verdict.code)
    return codes


async def test_a_named_host_cannot_move_to_other_private_addresses_during_the_session() -> None:
    server = proxy.BrowserProxy(policy_for("https://app.example/"))
    codes = await judged(
        server, "app.example",
        ["10.0.0.1", "10.0.0.2"], ["10.0.0.2"], ["10.0.0.3"], ["10.0.0.1", "192.168.1.1"],
    )  # fmt: skip
    assert codes == [None, None, "private_address", "private_address"]


@pytest.mark.parametrize("address", ["240.0.0.5", "250.1.2.3"])
def test_the_reserved_range_internal_clusters_use_needs_a_target_too(address: str) -> None:
    assert DestinationPolicy().check("x.test", 443, [address]) == "private_address"
    assert policy_for("https://x.test/").check("x.test", 443, [address]) is None


async def test_the_proxy_refuses_a_public_target_that_rebinds_to_a_private_address() -> None:
    server = proxy.BrowserProxy(policy_for("https://app.example/"))
    codes = await judged(server, "app.example", ["93.184.216.34"], ["10.0.0.5"])
    assert codes == [None, "private_address"]


def parse_policy(argv: list[str]) -> Any:
    return proxy._policy(proxy._policy_parser().parse_args(argv))


def test_the_proxy_builds_the_same_policy_from_its_arguments() -> None:
    policy = parse_policy(["--target", "app.corp:8080", "--target", "[fd00::25]:80"])
    assert policy.check("app.corp", 8080, ["10.0.0.5"]) is None
    assert policy.check("fd00::25", 80, ["fd00::25"]) is None
    assert policy.check("other.corp", 8080, ["10.0.0.5"]) == "private_address"
    assert parse_policy([]).check("app.corp", 80, ["10.0.0.5"]) == "private_address"
    with pytest.raises(SystemExit):
        parse_policy(["--target", "no-port"])


async def test_the_session_passes_only_this_jobs_targets_to_the_proxy_container() -> None:
    docker = Docker()
    await _open_and_close(
        docker, Spawner(), targets=["http://app.corp:8080/x", "http://[fd00::25]/"]
    )
    run: Any = docker.sub("run")[0]
    assert sorted(_value(run, "--target")) == [
        "[fd00::25]:443",
        "[fd00::25]:80",
        "app.corp:8080",
    ]
    other = Docker()
    await _open_and_close(other, Spawner())
    assert "--target" not in other.sub("run")[0]


def test_there_is_no_private_network_setting() -> None:
    fields = Settings.model_fields
    assert "browser_allow_cidrs" not in fields and "browser_private_networks" not in fields
    assert not [f for f in fields if f.startswith("browser_") and "allow" in f]
