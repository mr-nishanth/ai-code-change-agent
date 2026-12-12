"""Hard-deny policy: infrastructure is refused, private and internal destinations are not."""

import pytest

from ai_code_change_agent.domain.browser.destinations import (
    DestinationPolicy,
    canonical_host,
    endpoint_denials,
    parse_ip,
    parse_legacy_ipv4,
)

POLICY = DestinationPolicy()


@pytest.mark.parametrize(
    "address",
    [
        "10.0.0.25", "10.255.255.255", "172.16.0.1", "172.31.255.254", "192.168.1.50",
        "fd00::1", "fc00::5", "8.8.8.8", "2606:4700:4700::1111", "100.64.0.1",
        "::ffff:10.0.0.25", "::ffff:192.168.1.50",
    ],
)  # fmt: skip
def test_private_and_public_addresses_are_allowed(address: str) -> None:
    assert POLICY.check_address(address) is None


@pytest.mark.parametrize(
    ("address", "code"),
    [
        ("169.254.169.254", "metadata_address"),
        ("169.254.170.2", "metadata_address"),
        ("fd00:ec2::254", "metadata_address"),
        ("fe80::1", "metadata_address"),
        ("fe80::1%eth0", "metadata_address"),  # a zone id does not change the address
        ("168.63.129.16", "metadata_address"),
        ("100.100.100.200", "metadata_address"),
        ("127.0.0.1", "loopback_address"),
        ("127.8.9.10", "loopback_address"),
        ("::1", "loopback_address"),
        ("0.0.0.0", "unspecified_address"),  # noqa: S104
        ("::", "unspecified_address"),
        # alternate spellings of the same addresses
        ("::ffff:169.254.169.254", "metadata_address"),
        ("::ffff:127.0.0.1", "loopback_address"),
        ("2002:a9fe:a9fe::1", "metadata_address"),  # 6to4 of 169.254.169.254
        ("64:ff9b::a9fe:a9fe", "metadata_address"),  # NAT64 of 169.254.169.254
        ("::a9fe:a9fe", "metadata_address"),  # IPv4-compatible
        ("2130706433", "loopback_address"),  # decimal 127.0.0.1
        ("0x7f.1", "loopback_address"),
        ("017700000001", "loopback_address"),
        ("127.1", "loopback_address"),
        ("0xa9fea9fe", "metadata_address"),
    ],
)
def test_infrastructure_addresses_are_refused_in_every_spelling(address: str, code: str) -> None:
    assert POLICY.check_name(address) == code


@pytest.mark.parametrize(
    "name",
    [
        "metadata.google.internal", "METADATA.GOOGLE.INTERNAL.", "instance-data", "localhost",
        "localhost.", "app.localhost", "host.docker.internal", "gateway.docker.internal",
    ],
)  # fmt: skip
def test_infrastructure_names_are_refused(name: str) -> None:
    assert POLICY.check_name(name) is not None


@pytest.mark.parametrize(
    "name",
    [
        "intranet",
        "company-internal-service.local",
        "dashboard.corp.example",
        "qa_1.internal",
        "xn--bcher-kva.example",
    ],
)
def test_internal_and_public_names_are_allowed(name: str) -> None:
    assert POLICY.check_name(name) is None


@pytest.mark.parametrize("port", [4566, 7001, 7005, 2375, 2376, 2377])
def test_floci_and_docker_ports_are_refused(port: int) -> None:
    assert POLICY.check_port(port) == "denied_port"


@pytest.mark.parametrize("port", [80, 443, 3000, 8080, 8443, 7006, 4567, 9000])
def test_application_ports_are_allowed(port: int) -> None:
    assert POLICY.check_port(port) is None


def test_every_resolved_address_is_checked_so_a_mixed_answer_is_refused() -> None:
    named = POLICY.with_targets({("app.corp", 443)})
    assert named.check("app.corp", 443, ["10.0.0.5", "192.168.1.5"]) is None
    assert POLICY.check("app.corp", 443, ["10.0.0.5", "169.254.169.254"]) == "metadata_address"
    assert POLICY.check("app.corp", 4566, ["10.0.0.5"]) == "denied_port"
    assert POLICY.check("metadata", 80, ["10.0.0.5"]) == "denied_host_name"


def test_owner_additions_extend_the_defaults_and_never_remove_them() -> None:
    extended = POLICY.with_additions(
        ports=[9999], hosts=["Admin.Corp."], networks=["10.99.0.0/16"], ips=["172.17.0.1"]
    )
    assert extended.check_port(9999) == "denied_port" and extended.check_port(4566) == "denied_port"
    assert extended.check_name("admin.corp") == "denied_host"
    assert extended.check_address("10.99.3.4") == "denied_network"
    assert extended.check_address("10.98.3.4") is None
    assert extended.check_address("172.17.0.1") == "host_gateway_address"
    assert extended.check_address("::ffff:172.17.0.1") == "host_gateway_address"
    assert extended.check_address("169.254.169.254") == "metadata_address"


def test_loopback_can_only_be_allowed_by_the_explicit_test_seam() -> None:
    assert DestinationPolicy(allow_loopback=True).check_address("127.0.0.1") is None
    assert DestinationPolicy(allow_loopback=True).check_address("169.254.169.254") is not None
    assert DestinationPolicy().check_address("127.0.0.1") == "loopback_address"


def test_acca_endpoints_add_their_names_ports_and_addresses() -> None:
    hosts, ports, ips = endpoint_denials(
        ["http://acca-floci:4566", "http://127.0.0.1:4570", "https://10.1.2.3:9443/x", "junk::"]
    )
    assert (
        hosts == {"acca-floci"} and ports == {4566, 4570, 9443} and ips == {"127.0.0.1", "10.1.2.3"}
    )


def test_legacy_numeric_hosts_and_canonical_names() -> None:
    assert str(parse_legacy_ipv4("2130706433")) == "127.0.0.1"
    assert str(parse_legacy_ipv4("10.1")) == "10.0.0.1"
    assert parse_legacy_ipv4("256.1.1.1") is None and parse_legacy_ipv4("example.com") is None
    assert parse_legacy_ipv4("1.2.3.4.5") is None and parse_legacy_ipv4("0xzz") is None
    assert parse_ip("[::1]") is not None and parse_ip("intranet") is None
    assert canonical_host(" [FE80::1]. ") == "fe80::1" and canonical_host("App.Corp.") == "app.corp"
