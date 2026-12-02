"""Host-bound website credentials for the browser (S2138 slice 4).

A local JSON file maps a credential REFERENCE to a username, a password and the host names the
credential may be used on. The file is read once at worker start-up by the trusted control plane;
the agent only ever sees reference names (and only those bound to the Story's own hosts), never a
value. Resolution always names the host of the page that is actually open: a reference bound to
another host resolves to nothing, whatever the Story or the page says.

Errors carry a fixed code and never a value, a path or a line of the file.
"""

import json
import os
import re
import stat
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ai_code_change_agent.domain.browser.destinations import (
    canonical_host,
    parse_ip,
    valid_host_name,
)

MAX_FILE_BYTES = 65_536
MAX_CREDENTIALS = 50
MAX_VALUE_CHARS = 256
# A shorter username or password is refused: the browser runner scrubs every typed value from page
# text, and a value this short could not be scrubbed without mangling it (runner: the same minimum,
# execution/browser/protocol.py MIN_CREDENTIAL_CHARS).
MIN_VALUE_CHARS = 3
REFERENCE = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
_ENTRY_KEYS = frozenset({"username", "password", "hosts", "ports", "allow_http"})
DEFAULT_PORTS = frozenset(
    {80, 443}
)  # a credential is for the standard ports unless it lists others
_REQUIRED = frozenset({"username", "password", "hosts"})
# The shipped example file holds these: a copy that was never edited must not log anything in.
_PLACEHOLDERS = frozenset({"placeholder", "changeme", "change_me", "change-me", "todo", "xxx"})


class CredentialError(Exception):
    """A fixed code (credentials_file_permissions, credentials_invalid_schema ...), nothing else."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class Credential:
    ref: str
    hosts: frozenset[str]
    allow_http: bool  # also allows login over a link whose TLS certificates are not verified
    username: str = field(repr=False)
    password: str = field(repr=False)
    ports: frozenset[int] = DEFAULT_PORTS  # the standard ports unless the file lists others


class CredentialStore:
    def __init__(self, items: Iterable[Credential] = ()) -> None:
        self._by_ref = {c.ref: c for c in items}

    def __len__(self) -> int:
        return len(self._by_ref)

    def __repr__(self) -> str:
        return f"CredentialStore({len(self._by_ref)} references)"

    def refs_for_hosts(self, hosts: Iterable[str]) -> tuple[str, ...]:
        """Reference names (no values) usable on at least one of these hosts."""
        wanted = {canonical_host(h) for h in hosts}
        return tuple(sorted(r for r, c in self._by_ref.items() if c.hosts & wanted))

    def resolve(self, ref: str, host: str, port: int = 443) -> Credential:
        """The credential for `ref` on `host` and `port` (those of the page that is open now).
        Unknown reference, wrong host and wrong port are the same answer."""
        credential = self._by_ref.get(ref)
        if (
            credential is None
            or canonical_host(host) not in credential.hosts
            or port not in credential.ports
        ):
            raise CredentialError("credential_unavailable")
        return credential


def load_credentials(path: Path) -> CredentialStore:
    """Strictly parse the credentials file: a regular file (no symlink, no FIFO or device, no second
    hard link) owned by this user with mode 0600 in a directory only this user can use, at most
    64 KiB, exactly the known fields."""
    try:
        # the directory is opened first and the file opened RELATIVE to that descriptor, so the
        # directory whose permissions are checked below is the one the file was really read from
        # (a rename or symlink swap of the path after the check changes nothing)
        dir_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    except OSError:
        raise CredentialError("credentials_file_unreadable") from None
    try:
        parent = os.fstat(dir_fd)
        # O_NONBLOCK: opening a FIFO with no writer returns at once (then refused below) instead of
        # hanging the worker's start-up; it changes nothing for a regular file
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dir_fd)
    except OSError:
        raise CredentialError("credentials_file_unreadable") from None
    finally:
        os.close(dir_fd)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
            raise CredentialError("credentials_file_unreadable")
        if info.st_nlink != 1:  # another name for the same secret, maybe in a readable directory
            raise CredentialError("credentials_file_links")
        os.set_blocking(fd, True)
    except BaseException:
        os.close(fd)
        raise
    with os.fdopen(fd, "rb") as handle:
        if stat.S_IMODE(info.st_mode) != 0o600:
            raise CredentialError("credentials_file_permissions")
        if info.st_size > MAX_FILE_BYTES:
            raise CredentialError("credentials_file_too_large")
        if stat.S_IMODE(parent.st_mode) & 0o077 or parent.st_uid != os.getuid():
            raise CredentialError("credentials_dir_permissions")
        raw = handle.read(MAX_FILE_BYTES + 1)
        if len(raw) > MAX_FILE_BYTES:  # grew after fstat: the size checked is not the size read
            raise CredentialError("credentials_file_too_large")
    try:
        document = json.loads(raw)
    except (ValueError, RecursionError):
        raise CredentialError("credentials_invalid_json") from None
    return CredentialStore(_parse(document))


def _text(value: Any) -> str:
    ok = isinstance(value, str) and 0 < len(value) <= MAX_VALUE_CHARS
    if not ok or any(ord(c) < 0x20 or ord(c) == 0x7F for c in value):
        raise CredentialError("credentials_invalid_schema")
    if len(value) < MIN_VALUE_CHARS:
        raise CredentialError("credentials_value_too_short")
    if value.strip().lower() in _PLACEHOLDERS:
        raise CredentialError("credentials_placeholder")
    return str(value)


def _host(value: Any) -> str:
    if not isinstance(value, str) or any(c in value for c in "/@*?# \\"):
        raise CredentialError("credentials_invalid_host")
    host = canonical_host(value.strip())
    if parse_ip(host) is None and not valid_host_name(host):
        raise CredentialError("credentials_invalid_host")
    return host


def _ports(value: Any) -> frozenset[int]:
    if value is None:
        return DEFAULT_PORTS
    ok = isinstance(value, list) and 0 < len(value) <= 10
    if not ok or any(
        isinstance(p, bool) or not isinstance(p, int) or not 0 < p < 65536 for p in value
    ):
        raise CredentialError("credentials_invalid_schema")
    if len(set(value)) != len(value):
        raise CredentialError("credentials_invalid_schema")
    return frozenset(value)


def _parse(document: Any) -> list[Credential]:
    if not isinstance(document, dict) or set(document) != {"credentials"}:
        raise CredentialError("credentials_invalid_schema")
    entries = document["credentials"]
    if not isinstance(entries, dict) or not 0 < len(entries) <= MAX_CREDENTIALS:
        raise CredentialError("credentials_invalid_schema")
    out: list[Credential] = []
    seen_hosts: set[str] = set()
    for ref, entry in entries.items():
        if not isinstance(ref, str) or not REFERENCE.fullmatch(ref):
            raise CredentialError("credentials_invalid_reference")
        if not isinstance(entry, dict) or not _REQUIRED <= set(entry) <= _ENTRY_KEYS:
            raise CredentialError("credentials_invalid_schema")
        raw_hosts = entry["hosts"]
        if not isinstance(raw_hosts, list) or not 0 < len(raw_hosts) <= 20:
            raise CredentialError("credentials_invalid_schema")
        hosts = [_host(h) for h in raw_hosts]
        if len(set(hosts)) != len(hosts) or seen_hosts & set(hosts):
            raise CredentialError("credentials_duplicate_host")  # one credential per host
        seen_hosts |= set(hosts)
        allow_http = entry.get("allow_http", False)
        if not isinstance(allow_http, bool):
            raise CredentialError("credentials_invalid_schema")
        ports = _ports(entry.get("ports"))
        out.append(
            Credential(
                ref=ref,
                hosts=frozenset(hosts),
                ports=ports,
                allow_http=allow_http,
                username=_text(entry["username"]),
                password=_text(entry["password"]),
            )
        )
    return out
