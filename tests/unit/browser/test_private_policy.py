"""Private destinations: a staging/production browser refuses them unless an explicit CIDR is
allowed. Hard denies (metadata, loopback, the Docker host and gateways, daemon ports) always win,
and a name that resolves to a private address is refused as well (rebinding to an internal host)."""

from __future__ import annotations

from typing import Any

import pytest

from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.domain.browser.destinations import DestinationPolicy
from ai_code_change_agent.execution.docker import browser_proxy as proxy
from tests.unit.browser.test_session import Docker, Spawner, _open_and_close, _value

PRIVATE = [
    "10.0.0.1", "10.255.255.254", "172.16.0.9", "172.31.255.1", "192.168.1.5", "100.64.0.1",
    "fd12:3456::1", "fc00::1",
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


def test_by_default_private_addresses_stay_allowed_as_before() -> None:
    policy = DestinationPolicy()
    assert all(policy.check_address(a) is None for a in PRIVATE)


@pytest.mark.parametrize("address", PRIVATE)
def test_denying_private_refuses_every_private_form(address: str) -> None:
    policy = DestinationPolicy().with_private_denied()
    assert policy.check_address(address) == "private_address"
    assert policy.check("example.test", 443, [address]) == "private_address"  # a name rebinding


@pytest.mark.parametrize("address", PUBLIC)
def test_denying_private_leaves_public_addresses_alone(address: str) -> None:
    assert DestinationPolicy().with_private_denied().check_address(address) is None


def test_an_allowed_cidr_opens_exactly_that_range() -> None:
    policy = DestinationPolicy().with_private_denied(["10.5.0.0/16", "fd12:3456::/32"])
    assert policy.check_address("10.5.9.9") is None
    assert policy.check_address("::ffff:10.5.9.9") is None  # the same host in mapped form
    assert policy.check_address("fd12:3456::7") is None
    assert policy.check_address("10.6.0.1") == "private_address"
    assert policy.check_address("192.168.0.1") == "private_address"


@pytest.mark.parametrize(
    "address", ["169.254.169.254", "127.0.0.1", "::1", "fd00:ec2::254", "0.0.0.0", "64:ff9b::a9fe:a9fe"]  # noqa: S104
)  # fmt: skip
def test_an_allowed_cidr_never_unblocks_a_hard_deny(address: str) -> None:
    broad = ["0.0.0.0/0", "::/0", "169.254.0.0/16", "127.0.0.0/8", "fd00::/8"]
    policy = DestinationPolicy().with_private_denied(broad)
    assert policy.check_address(address) is not None


def test_an_allowed_cidr_never_unblocks_a_denied_gateway_or_owner_deny() -> None:
    policy = (
        DestinationPolicy()
        .with_additions(ips=["10.5.0.1"], networks=["10.5.7.0/24"])
        .with_private_denied(["10.5.0.0/16"])
    )
    assert policy.check_address("10.5.0.1") == "host_gateway_address"
    assert policy.check_address("10.5.7.9") == "denied_network"
    assert policy.check_address("10.5.8.9") is None


def test_the_proxy_builds_the_same_policy_from_its_arguments() -> None:
    a = proxy.parse_policy_args(["--deny-private", "--allow-cidr", "10.5.0.0/16"])
    assert a.check_address("10.5.1.1") is None and a.check_address("10.6.1.1") == "private_address"
    plain = proxy.parse_policy_args([])
    assert plain.check_address("10.6.1.1") is None  # unchanged without the flag
    with pytest.raises(SystemExit):
        proxy.parse_policy_args(["--allow-cidr", "not-a-network"])


async def test_the_session_passes_the_mode_and_exceptions_to_the_proxy_container() -> None:
    docker = Docker()
    await _open_and_close(docker, Spawner(), deny_private=True, allow_cidrs=["10.5.0.0/16"])
    run = docker.sub("run")[0]
    assert "--deny-private" in run and _value(run, "--allow-cidr") == ["10.5.0.0/16"]
    other = Docker()
    await _open_and_close(other, Spawner())
    assert "--deny-private" not in other.sub("run")[0]


@pytest.mark.parametrize(
    ("env", "mode", "expected"),
    [
        ("development", None, False), ("test", None, False),
        ("staging", None, True), ("production", None, True),
        ("production", "allow", False), ("development", "deny", True),
    ],
)  # fmt: skip
def test_private_destinations_are_denied_by_default_in_staging_and_production(
    env: str, mode: str | None, expected: bool
) -> None:
    kw: dict[str, Any] = {} if mode is None else {"browser_private_networks": mode}
    s = Settings(_env_file=None, **kw).model_copy(update={"app_env": env})
    assert s.browser_denies_private_networks is expected


def test_allowed_cidrs_are_parsed_and_validated() -> None:
    ok = Settings(_env_file=None, browser_allow_cidrs="10.5.0.0/16, 192.168.1.7")
    assert ok.browser_allow_cidrs == frozenset({"10.5.0.0/16", "192.168.1.7/32"})
    with pytest.raises(ValueError):
        Settings(_env_file=None, browser_allow_cidrs="not-a-network")
    with pytest.raises(ValueError):
        Settings(_env_file=None, browser_private_networks="maybe")


@pytest.mark.parametrize("address", ["198.18.0.1", "198.19.255.1", "192.0.0.5", "fec0::1"])
def test_the_remaining_non_public_ranges_are_refused_too(address: str) -> None:
    assert DestinationPolicy().with_private_denied().check_address(address) == "private_address"


@pytest.mark.parametrize(
    "value",
    ["0.0.0.0/0", "::/0", "10.0.0.0/8", "10.0.0.0/15", "8.8.8.0/24", "93.184.216.0/24", "fd00::/8", "169.254.0.0/16"],
)  # fmt: skip
def test_an_allowed_cidr_must_be_a_narrow_private_range(value: str) -> None:
    with pytest.raises(ValueError, match="BROWSER_ALLOW_CIDRS"):
        Settings(_env_file=None, browser_allow_cidrs=value)


@pytest.mark.parametrize(
    "value", ["10.5.0.0/16", "172.16.4.0/24", "192.168.1.7", "fd12:3456:789a::/48"]
)
def test_a_narrow_private_range_is_accepted(value: str) -> None:
    assert Settings(_env_file=None, browser_allow_cidrs=value).browser_allow_cidrs
