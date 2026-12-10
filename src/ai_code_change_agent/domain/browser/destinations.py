"""Infrastructure hard-deny policy for browser destinations.

There is no list of permitted websites: a Story may point the browser at any public or internal
site, including private IPv4/IPv6 addresses and plain http. What is refused is the ACCA
infrastructure itself and the places where a browser must never go:

- cloud instance metadata (169.254.0.0/16, fd00:ec2::/32, Azure and Alibaba metadata addresses and
  the well-known metadata host names);
- loopback and unspecified addresses (inside the browser's network namespace they are the browser
  or its proxy, never an application);
- the Docker host gateway of the proxy's bridge (the host and everything bound to it);
- the ports of Floci (the AWS emulator and the webhook API behind it) and of the Docker daemon;
- anything the owner adds (BROWSER_DENY_*).

Private ranges (RFC 1918, CGNAT, unique-local) are reachable only for the host and port pairs the
job's own Jira issue names (`targets`). Naming a destination never lifts one of the denies above.

The same module is imported by the worker (URL checks before navigation) and mounted next to the
policy proxy container, so both sides decide identically. Standard library only. Pure functions,
no I/O. A verdict is a short machine code (or None when the destination is allowed); it never
contains the URL.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from urllib.parse import urlsplit

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address
IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network

# Floci: AWS APIs, the ECR data plane and the web console on 4566; RDS proxy ports 7001-7005
# (infra/docker-compose.yml). The webhook Lambda and HTTP API of the local POC live behind 4566.
FLOCI_PORTS = frozenset({4566, *range(7001, 7006)})
# Docker Engine API (plain and TLS) and Swarm management.
DOCKER_PORTS = frozenset({2375, 2376, 2377})
# Other control planes of the host or cluster (legacy Docker TCP, etcd, Kubernetes API and kubelet).
CONTROL_PLANE_PORTS = frozenset({2379, 2380, 4243, 6443, 10250})
DEFAULT_DENY_PORTS = FLOCI_PORTS | DOCKER_PORTS | CONTROL_PLANE_PORTS

_METADATA_NETWORKS: tuple[IPNetwork, ...] = tuple(
    ipaddress.ip_network(n)
    for n in (
        "169.254.0.0/16",  # link-local: AWS/GCP/Azure/OCI/DigitalOcean metadata, ECS task role
        "fe80::/10",  # IPv6 link-local
        "fd00:ec2::/32",  # AWS IMDS over IPv6 (fd00:ec2::254)
        "168.63.129.16/32",  # Azure wire server
        "100.100.100.200/32",  # Alibaba Cloud metadata
        "192.0.0.192/32",  # legacy Oracle Cloud metadata
    )
)
# Reachable only as a target of the job. An explicit list: `is_private` differs between
# Python versions and includes ranges (documentation) that are not "internal sites". Beyond
# RFC 1918, CGNAT and unique-local it holds benchmarking (198.18/15), IETF protocol (192.0.0.0/24)
# and site-local (fec0::/10).
_PRIVATE_RANGES = (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "fc00::/7",
    "198.18.0.0/15", "192.0.0.0/24", "fec0::/10",
    "240.0.0.0/4",  # reserved, but internal clusters use it
)  # fmt: skip
_PRIVATE: tuple[IPNetwork, ...] = tuple(ipaddress.ip_network(n) for n in _PRIVATE_RANGES)
_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_SIIT = ipaddress.ip_network("::ffff:0:0:0/96")  # IPv4-translated: ::ffff:0:a.b.c.d
# Not web hosts at all (and a route to some of them reaches the metadata address): refused whatever
# they resolve from. Private ranges are NOT here: a job may target an internal site.
_NON_ROUTABLE: tuple[IPNetwork, ...] = tuple(
    ipaddress.ip_network(n)
    for n in (
        "0.0.0.0/8",  # "this network"
        "224.0.0.0/4",  # multicast
        "255.255.255.255/32",  # limited broadcast (the rest of 240/4 counts as private)
        "ff00::/8",  # IPv6 multicast
        "64:ff9b:1::/48",  # local-use NAT64 (RFC 8215): embeds any IPv4 address
        "2001::/32",  # Teredo: embeds an obfuscated IPv4 address
    )
)
_DENY_HOST_NAMES = frozenset(
    {
        "metadata",
        "metadata.google.internal",
        "instance-data",
        "instance-data.ec2.internal",
        "host.docker.internal",
        "gateway.docker.internal",
        "kubernetes.docker.internal",
        "host.containers.internal",
        "host.lima.internal",
        "docker.for.mac.host.internal",
        "docker.for.mac.localhost",
        "docker.for.win.localhost",
        "localhost",
        "localhost.localdomain",
        "ip6-localhost",
        "ip6-loopback",
    }
)
_LEGACY_IPV4 = re.compile(r"(?i)[0-9a-fx]+(\.[0-9a-fx]+){0,3}")
_HOST_LABEL = re.compile(r"(?i)[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?")


# Every refusal code the policy can return: the only reason text the model ever sees.
REFUSAL_CODES = frozenset(
    {
        "address_invalid", "denied_host_name", "denied_host", "denied_network", "denied_port",
        "host_gateway_address", "loopback_address", "metadata_address", "non_routable_address",
        "private_address", "unspecified_address",
    }
)  # fmt: skip


@dataclass(frozen=True)
class DestinationPolicy:
    """The hard-deny rules. Defaults are the platform's; the owner may only add to them."""

    deny_ports: frozenset[int] = DEFAULT_DENY_PORTS
    deny_hosts: frozenset[str] = frozenset()
    deny_networks: tuple[IPNetwork, ...] = ()
    deny_ips: frozenset[str] = frozenset()  # canonical addresses, e.g. the Docker host gateway
    # (canonical host, port) pairs of the job's Jira issue: the only way to a private address.
    targets: frozenset[tuple[str, int]] = frozenset()
    # Test seam only: a test server on the test host's loopback. Never set in production code.
    allow_loopback: bool = False

    def with_additions(
        self,
        *,
        ports: Iterable[int] = (),
        hosts: Iterable[str] = (),
        networks: Iterable[str] = (),
        ips: Iterable[str] = (),
    ) -> DestinationPolicy:
        return replace(
            self,
            deny_ports=self.deny_ports | frozenset(ports),
            deny_hosts=self.deny_hosts | frozenset(canonical_host(h) for h in hosts),
            deny_networks=self.deny_networks
            + tuple(ipaddress.ip_network(n, strict=False) for n in networks),
            deny_ips=self.deny_ips | frozenset(canonical_host(i) for i in ips),
        )

    def with_targets(self, sites: Iterable[tuple[str, int]]) -> DestinationPolicy:
        """The same policy for a job whose Jira issue names these (host, port) pairs."""
        return replace(self, targets=frozenset((canonical_host(h), p) for h, p in sites))

    def check_private(self, host: str, port: int, addresses: Sequence[str]) -> str | None:
        """Refusal code when an address is private and the job may not reach it. A target that
        also resolves to a public address is a public site: its private answers are refused."""
        private = [a for a in addresses if is_private(a)]
        if not private:
            return None
        if (canonical_host(host), port) in self.targets and len(private) == len(addresses):
            return None
        return "private_address"

    def check_name(self, host: str) -> str | None:
        """Refusal code for a host name or address literal, before any DNS lookup."""
        name = canonical_host(host)
        if name in _DENY_HOST_NAMES or name.endswith(".localhost"):
            return "denied_host_name"
        if any(name == h or name.endswith("." + h) for h in self.deny_hosts):  # and its subdomains
            return "denied_host"
        ip = parse_ip(name)
        return self.check_address(ip) if ip is not None else None

    def check_port(self, port: int) -> str | None:
        if port in self.deny_ports:
            return "denied_port"
        return None

    def check_address(self, address: str | IPAddress) -> str | None:
        """Refusal code for one resolved or literal address (IPv4-mapped, 6to4 and NAT64 forms
        are judged by the IPv4 address they carry)."""
        ip = parse_ip(address) if isinstance(address, str) else address
        if ip is None:
            return "address_invalid"
        for candidate in (*_embedded_ipv4(ip), ip):
            code = self._address_code(candidate)
            if code is not None:
                return code
        return None

    def _address_code(self, ip: IPAddress) -> str | None:
        if str(ip) in self.deny_ips:
            return "host_gateway_address"
        if ip.is_loopback and not self.allow_loopback:
            return "loopback_address"
        if ip.is_unspecified:
            return "unspecified_address"
        if any(ip in net for net in _NON_ROUTABLE):
            return "non_routable_address"
        if any(ip in net for net in _METADATA_NETWORKS):
            return "metadata_address"
        if ip.is_link_local:
            return "metadata_address"
        if any(ip in net for net in self.deny_networks):
            return "denied_network"
        return None

    def check(self, host: str, port: int, addresses: Sequence[str]) -> str | None:
        """First refusal code for a destination: name, port, then EVERY resolved address."""
        code = self.check_name(host) or self.check_port(port)
        if code is not None:
            return code
        for address in addresses:
            code = self.check_address(address)
            if code is not None:
                return code
        return self.check_private(host, port, addresses)


def is_private(address: str) -> bool:
    """Whether an address, or the IPv4 address it carries, is in a private range."""
    ip = parse_ip(address)
    if ip is None:
        return False
    return any(c in net for c in (*_embedded_ipv4(ip), ip) for net in _PRIVATE)


def target_sites(urls: Iterable[str]) -> frozenset[tuple[str, int]]:
    """(canonical host, port) of the job's target URLs. An http site on port 80 may upgrade to
    https on 443."""
    sites: set[tuple[str, int]] = set()
    for url in urls:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            continue
        host = canonical_host(parts.hostname)
        port = parts.port or (80 if parts.scheme == "http" else 443)
        sites.add((host, port))
        if (parts.scheme, port) == ("http", 80):
            sites.add((host, 443))
    return frozenset(sites)


def _embedded_ipv4(ip: IPAddress) -> list[ipaddress.IPv4Address]:
    if isinstance(ip, ipaddress.IPv4Address):
        return []
    found: list[ipaddress.IPv4Address] = []
    if ip.ipv4_mapped is not None:
        found.append(ip.ipv4_mapped)
    if ip.sixtofour is not None:
        found.append(ip.sixtofour)
    if ip in _NAT64 or ip in _SIIT:
        found.append(ipaddress.IPv4Address(ip.packed[-4:]))
    if ip.packed[:12] == bytes(12) and int(ip) > 1:  # deprecated IPv4-compatible ::a.b.c.d
        found.append(ipaddress.IPv4Address(ip.packed[-4:]))
    return found


def parse_legacy_ipv4(host: str) -> ipaddress.IPv4Address | None:
    """The address a browser resolves for the old numeric forms (2130706433, 0x7f.1, 017700000001,
    127.1). None for anything that is not purely numeric."""
    if not _LEGACY_IPV4.fullmatch(host):
        return None
    parts = host.split(".")
    numbers: list[int] = []
    for part in parts:
        try:
            if part.lower().startswith("0x"):
                numbers.append(int(part[2:] or "0", 16))
            elif len(part) > 1 and part.startswith("0"):
                numbers.append(int(part, 8))
            elif part.isdigit():
                numbers.append(int(part))
            else:
                return None
        except ValueError:
            return None
    *head, last = numbers
    if any(n > 255 for n in head) or last >= 256 ** (4 - len(head)):
        return None
    value = last
    for i, n in enumerate(head):
        value |= n << (8 * (3 - i))
    return ipaddress.IPv4Address(value)


def parse_ip(host: str) -> IPAddress | None:
    """An IP literal (any numeric spelling a browser accepts), else None."""
    text = host.strip("[]").split("%", 1)[0]
    try:
        return ipaddress.ip_address(text)
    except ValueError:
        pass
    return parse_legacy_ipv4(text)


def canonical_host(host: str) -> str:
    """Lower-case, no brackets, no trailing dot; numeric spellings become the canonical address."""
    name = host.strip().strip("[]").lower().rstrip(".")
    ip = parse_ip(name)
    return str(ip) if ip is not None else name


def valid_host_name(name: str) -> bool:
    """A DNS name made of 1-63 character labels (underscore allowed, internal names use it)."""
    return (
        0 < len(name) <= 253
        and all(_HOST_LABEL.fullmatch(label) for label in name.split("."))
        and name.isascii()
    )


def endpoint_denials(urls: Iterable[str]) -> tuple[frozenset[str], frozenset[int], frozenset[str]]:
    """(host names, ports, IP literals) of ACCA's own configured endpoints (the Floci endpoint,
    the Bedrock emulator...), so a custom port or name is protected as well as the defaults."""
    hosts: set[str] = set()
    ports: set[int] = set()
    ips: set[str] = set()
    for url in urls:
        try:
            parts = urlsplit(url)
            port = parts.port
        except ValueError:
            continue
        if parts.hostname:
            name = canonical_host(parts.hostname)
            (ips if parse_ip(name) is not None else hosts).add(name)
        if port is not None:
            ports.add(port)
    return frozenset(hosts), frozenset(ports), frozenset(ips)
