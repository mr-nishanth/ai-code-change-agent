"""Address ranges that are never a web destination, and translated forms of the metadata address.
Private ranges stay allowed on purpose (internal sites); these are not private, they are not hosts."""

from __future__ import annotations

import pytest

from ai_code_change_agent.domain.browser.destinations import DestinationPolicy

POLICY = DestinationPolicy()


@pytest.mark.parametrize(
    "address",
    [
        "0.0.0.1", "0.255.255.255",  # "this network"
        "224.0.0.1", "239.255.255.250",  # multicast
        "240.0.0.1", "255.255.255.255",  # reserved and broadcast
        "ff02::1", "ff05::2",  # IPv6 multicast
        "64:ff9b:1::a9fe:a9fe",  # local-use NAT64 carrying 169.254.169.254
        "64:ff9b:1::1",
        "2001:0:4136:e378:8000:63bf:3fff:fdd2",  # Teredo
        "::ffff:0:a9fe:a9fe",  # IPv4-translated (SIIT) 169.254.169.254
        "::ffff:0:7f00:1",  # IPv4-translated loopback
    ],
)  # fmt: skip
def test_non_routable_and_translated_addresses_are_refused(address: str) -> None:
    assert POLICY.check_address(address) is not None
    assert POLICY.check("example.test", 443, [address]) is not None


@pytest.mark.parametrize(
    "address", ["10.1.2.3", "172.16.0.9", "192.168.1.5", "100.64.0.1", "93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946", "fd12:3456::1"]
)  # fmt: skip
def test_private_and_public_addresses_stay_allowed(address: str) -> None:
    assert POLICY.check_address(address) is None
