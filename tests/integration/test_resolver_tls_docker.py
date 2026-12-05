# ruff: noqa: S603, S607 - test drives the docker CLI
"""Real Docker: the dependency resolver behind TLS inspection (a corporate CA).

A local HTTPS package index signed by a throwaway CA (generated here, never a real one) is reached
by the REAL resolver container through the REAL allow-list egress proxy (CONNECT host:443, exact
host name, public address only). The index lives on a private test network whose subnet is not a
private range, so the proxy's public-address check stays in force unchanged.

- without ACCA_CORPORATE_CA_FILE the run fails as dependency_tls_certificate_error (not as a
  missing wheel) with the remedy hint, and nothing is published;
- with the CA the same run succeeds; hashes are still verified (a wrong published hash fails),
  the install is offline with --require-hashes, and the temporary CA bundle is gone afterwards;
- the coding sandbox has no network at all: it cannot reach the index or the proxy.
"""

import datetime
import hashlib
import io
import os
import shutil
import subprocess
import textwrap
import uuid
import zipfile
from collections.abc import AsyncIterator, Iterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest

from ai_code_change_agent.application.workspaces.models import WorkspaceHandle
from ai_code_change_agent.domain.dependencies.policy import DependencyPolicyError, DependencyRequest
from ai_code_change_agent.execution.docker.dependencies import (
    TLS_CERTIFICATE_ERROR,
    TLS_REMEDY,
    DockerDependencyPreparer,
)
from ai_code_change_agent.execution.docker.process import ProcessResult, SubprocessRunner
from ai_code_change_agent.execution.docker.resolver_network import (
    ResolverEgress,
    ResolverRoute,
    egress_hosts,
)
from ai_code_change_agent.execution.docker.sandbox import SandboxLimits, sandbox_run_argv
from tests.support.dependency_fakes import PublishedVerifier

pytestmark = pytest.mark.docker
IMAGE = os.environ.get("WORKSPACE_IMAGE", "ai-code-change-agent/execution-python:0.2.0")
RESOLVER_NETWORK = "aica-test-dep-resolver"
INDEX_HOST = "index.acca-tls.test"
INDEX_URL = f"https://{INDEX_HOST}/simple"
# Not a private/reserved range (ipaddress.is_global is True), so the proxy's public-address check
# passes without any change; the network is --internal, so nothing on it routes anywhere.
SUBNET = "11.254.77.0/24"
SERVER_IP = "11.254.77.10"
WHEEL = "acca_tls_probe-0.1.0-py3-none-any.whl"

SERVER = textwrap.dedent(
    """
    import functools, http.server, ssl
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory="/srv/www")
    server = http.server.ThreadingHTTPServer(("0.0.0.0", 443), handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain("/srv/tls/server.pem", "/srv/tls/server.key")
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    print("tls ready", flush=True)
    server.serve_forever()
    """
)


def _run(*argv: str, timeout: float = 60) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, capture_output=True, text=True, check=False, timeout=timeout)


@pytest.fixture(scope="module", autouse=True)
def _requirements() -> None:
    if shutil.which("docker") is None or _run("docker", "info").returncode != 0:
        pytest.skip("docker daemon not reachable")
    if _run("docker", "image", "inspect", IMAGE).returncode != 0:
        pytest.skip(f"execution image '{IMAGE}' is not built (see docs/GETTING-STARTED.md)")


@dataclass(frozen=True)
class Pki:
    ca_pem: bytes
    server_pem: bytes
    server_key: bytes


def _throwaway_pki() -> Pki:
    """A self-signed test root and a server certificate for INDEX_HOST, generated per run."""
    crypto = pytest.importorskip("cryptography")
    del crypto
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    now = datetime.datetime.now(datetime.UTC)
    ca_key = ec.generate_private_key(ec.SECP256R1())
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "acca throwaway test root")])
    ca = (
        x509.CertificateBuilder()
        .subject_name(ca_name)
        .issuer_name(ca_name)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(hours=2))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False
        )
        .sign(ca_key, hashes.SHA256())
    )
    key = ec.generate_private_key(ec.SECP256R1())
    leaf = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, INDEX_HOST)]))
        .issuer_name(ca_name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(hours=2))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(INDEX_HOST)]), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )
    return Pki(
        ca_pem=ca.public_bytes(serialization.Encoding.PEM),
        server_pem=leaf.public_bytes(serialization.Encoding.PEM),
        server_key=key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ),
    )


def _wheel() -> bytes:
    files = {
        "acca_tls_probe/__init__.py": b"VALUE = 'installed-offline'\n",
        "acca_tls_probe-0.1.0.dist-info/METADATA": (
            b"Metadata-Version: 2.1\nName: acca-tls-probe\nVersion: 0.1.0\n"
        ),
        "acca_tls_probe-0.1.0.dist-info/WHEEL": (
            b"Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
        ),
    }
    record = "".join(
        f"{name},sha256={hashlib.sha256(data).hexdigest()},{len(data)}\n"
        for name, data in files.items()
    )
    record += "acca_tls_probe-0.1.0.dist-info/RECORD,,\n"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0)), data)
        zf.writestr(
            zipfile.ZipInfo(
                "acca_tls_probe-0.1.0.dist-info/RECORD", date_time=(2020, 1, 1, 0, 0, 0)
            ),
            record,
        )
    return buf.getvalue()


@dataclass(frozen=True)
class Index:
    network: str
    ca_file: Path
    wheel_sha256: str


@pytest.fixture(scope="module")
def tls_index(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Index]:
    """An HTTPS simple index on an --internal test network, certificate from a throwaway CA."""
    pki = _throwaway_pki()
    base = tmp_path_factory.mktemp("tls-index")
    www, tls = base / "www", base / "tls"
    (www / "simple" / "acca-tls-probe").mkdir(parents=True)
    (www / "files").mkdir()
    tls.mkdir()
    wheel = _wheel()
    sha = hashlib.sha256(wheel).hexdigest()
    (www / "files" / WHEEL).write_bytes(wheel)
    (www / "simple" / "acca-tls-probe" / "index.html").write_text(
        f'<!DOCTYPE html><html><body><a href="/files/{WHEEL}#sha256={sha}">{WHEEL}</a>'
        "</body></html>\n"
    )
    (tls / "server.pem").write_bytes(pki.server_pem)
    key = tls / "server.key"
    key.write_bytes(pki.server_key)
    key.chmod(0o600)
    (base / "server.py").write_text(SERVER)
    ca_dir = base / "developer"
    ca_dir.mkdir(mode=0o700)
    ca_file = ca_dir / "corporate-root.pem"
    ca_file.write_bytes(pki.ca_pem)  # public certificate only; the CA key is discarded

    suffix = uuid.uuid4().hex[:8]
    network, server = f"aica-test-tls-{suffix}", f"aica-test-tlsidx-{suffix}"
    created = _run(
        "docker", "network", "create", "--internal", "--subnet", SUBNET,
        "--label", "aica.test=resolver-tls", network,
    )  # fmt: skip
    if created.returncode != 0:
        pytest.skip(f"cannot create the test network {SUBNET}: {created.stderr.strip()[:200]}")
    try:
        started = _run(
            "docker", "run", "-d", "--rm", "--pull", "never", "--name", server,
            "--network", network, "--ip", SERVER_IP, "--network-alias", INDEX_HOST,
            "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--user", f"{os.getuid()}:{os.getgid()}",
            "--sysctl", "net.ipv4.ip_unprivileged_port_start=0",
            "--mount", f"type=bind,src={base},dst=/srv,readonly",
            IMAGE, "python", "-I", "/srv/server.py",
        )  # fmt: skip
        assert started.returncode == 0, started.stderr
        for _ in range(50):
            if "tls ready" in _run("docker", "logs", server).stdout:
                break
            subprocess.run(["sleep", "0.2"], check=False)
        else:
            pytest.fail("test TLS index did not start")
        yield Index(network, ca_file, sha)
    finally:
        _run("docker", "rm", "-f", server)
        _run("docker", "network", "rm", network)


class EgressViaTestNetwork:
    """The real ResolverEgress; its proxy container is additionally attached to the test network
    (as the real proxy is attached to the bridge) so the index host resolves to the test server."""

    def __init__(self, index: Index) -> None:
        self._index = index
        self.inner = ResolverEgress(
            runner=SubprocessRunner(), image=IMAGE, allow_hosts=egress_hosts(INDEX_URL),
            network=RESOLVER_NETWORK, lifetime_seconds=600,
        )  # fmt: skip

    @asynccontextmanager
    async def route(self) -> AsyncIterator[ResolverRoute]:
        async with self.inner.route() as route:
            proxy = route.proxy_url.split("//", 1)[1].split(":", 1)[0]
            joined = _run("docker", "network", "connect", self._index.network, proxy)
            assert joined.returncode == 0, joined.stderr
            yield route


class RecordingRunner(SubprocessRunner):
    """The real runner; keeps the resolver's (pip download) output for assertions."""

    def __init__(self) -> None:
        super().__init__()
        self.resolver_output = b""

    async def run(
        self,
        argv: Sequence[str],
        *,
        deadline: float,
        max_output: int,
        stdin: bytes | None = None,
        tail: int = 0,
    ) -> ProcessResult:
        result = await super().run(
            argv, deadline=deadline, max_output=max_output, stdin=stdin, tail=tail
        )
        if "download" in argv:
            self.resolver_output = (result.stdout or b"") + (result.stderr or b"")
        return result


def _preparer(
    root: Path,
    index: Index,
    *,
    ca: Path | None,
    published: str | None = None,
    runner: SubprocessRunner | None = None,
) -> DockerDependencyPreparer:
    return DockerDependencyPreparer(
        root=root,
        image=IMAGE,
        index_url=INDEX_URL,
        runner=runner or SubprocessRunner(),
        egress=EgressViaTestNetwork(index),
        verifier=PublishedVerifier({WHEEL: published or index.wheel_sha256}),
        timeout_seconds=180,
        corporate_ca_file=ca,
    )


def _request(index: Index) -> tuple[DependencyRequest, ...]:
    return (DependencyRequest(name="acca-tls-probe", hashes=(index.wheel_sha256,)),)


async def test_without_the_corporate_ca_the_failure_is_a_tls_error(
    tmp_path: Path, tls_index: Index
) -> None:
    root = tmp_path / "deps"
    runner = RecordingRunner()
    with pytest.raises(DependencyPolicyError) as err:
        await _preparer(root, tls_index, ca=None, runner=runner).prepare(_request(tls_index))
    # pip's real output ends with the generic lines the old classifier matched first ...
    assert b"No matching distribution" in runner.resolver_output
    assert b"CERTIFICATE_VERIFY_FAILED" in runner.resolver_output
    # ... yet the specific cause wins
    assert err.value.code == TLS_CERTIFICATE_ERROR  # not dependency_wheel_unavailable
    assert err.value.detail == TLS_REMEDY
    assert "ACCA_CORPORATE_CA_FILE" in (err.value.detail or "")
    assert not [p for p in root.iterdir() if not p.name.startswith(".corrupt")]


async def test_with_the_corporate_ca_the_wheel_is_resolved_hash_locked_and_installed(
    tmp_path: Path, tls_index: Index
) -> None:
    root = tmp_path / "deps"
    bundle = await _preparer(root, tls_index, ca=tls_index.ca_file).prepare(_request(tls_index))
    assert bundle is not None
    assert [p.sha256 for p in bundle.packages] == [tls_index.wheel_sha256]
    final = Path(bundle.site_dir).parent
    lock = (final / "wheels" / "requirements.lock").read_text()
    assert f"--hash=sha256:{tls_index.wheel_sha256}" in lock
    assert (Path(bundle.site_dir) / "acca_tls_probe" / "__init__.py").is_file()
    # the temporary CA bundle never outlives the resolver run and is never published
    assert not (final / "ca").exists()
    assert not list(root.rglob("bundle.pem"))
    assert tls_index.ca_file.read_bytes() not in b"".join(
        p.read_bytes() for p in final.rglob("*") if p.is_file()
    )


async def test_with_the_corporate_ca_hash_verification_still_fails_closed(
    tmp_path: Path, tls_index: Index
) -> None:
    prep = _preparer(tmp_path / "deps", tls_index, ca=tls_index.ca_file, published="0" * 64)
    with pytest.raises(DependencyPolicyError, match="dependency_hash_mismatch"):
        await prep.prepare(_request(tls_index))
    assert not [p for p in (tmp_path / "deps").iterdir() if not p.name.startswith(".")]


async def test_the_coding_sandbox_has_no_network(tmp_path: Path, tls_index: Index) -> None:
    """The real sandbox argv: only loopback is up, no route, the index and DNS unreachable."""
    work = tmp_path / "work"
    work.mkdir()
    handle = WorkspaceHandle(
        id="w", request_id=uuid.uuid4(), attempt_id=uuid.uuid4(), repository_id=uuid.uuid4(),
        profile_version_id=uuid.uuid4(), base_commit_sha="0" * 40, baseline_tree_hash="0" * 40,
        created_at=datetime.datetime.now(datetime.UTC),
    )  # fmt: skip
    name = f"aica-sbx-{uuid.uuid4().hex[:8]}-{uuid.uuid4().hex[:12]}"
    argv = sandbox_run_argv(
        docker="docker", name=name, image=IMAGE, work=work, handle=handle, writable=False,
        limits=SandboxLimits(lifetime_seconds=120), uid=os.getuid(), gid=os.getgid(),
    )  # fmt: skip
    assert argv[argv.index("--network") + 1] == "none"
    probe = textwrap.dedent(
        f"""
        import os, socket
        def state(n):
            try:
                return open(f"/sys/class/net/{{n}}/operstate").read().strip()
            except OSError:
                return "down"  # not an interface (bonding_masters)
        up = [n for n in os.listdir("/sys/class/net") if state(n) != "down"]
        print("ifaces", ",".join(sorted(up)))
        print("routes", len(open("/proc/net/route").read().splitlines()) - 1)
        for label, addr in (("index", ("{SERVER_IP}", 443)), ("public", ("1.1.1.1", 443))):
            try:
                socket.create_connection(addr, timeout=3); print(label, "OPEN")
            except OSError:
                print(label, "BLOCKED")
        try:
            socket.getaddrinfo("{INDEX_HOST}", 443); print("dns OPEN")
        except OSError:
            print("dns BLOCKED")
        """
    )
    assert _run(*argv).returncode == 0
    try:
        done = _run("docker", "exec", name, "python", "-I", "-c", probe)
        out = done.stdout
    finally:
        _run("docker", "rm", "-f", name)
    result = dict(line.split(" ", 1) for line in out.splitlines() if line.strip())
    assert done.returncode == 0, done.stderr[-500:]
    assert result == {
        "ifaces": "lo",
        "routes": "0",
        "index": "BLOCKED",
        "public": "BLOCKED",
        "dns": "BLOCKED",
    }
