"""MetadataVerifier behind TLS interception: optional corporate CA, verification always on."""

import http.server
import json
import ssl
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from ai_code_change_agent.application.dependencies.ports import LockedPackage
from ai_code_change_agent.domain.dependencies.policy import DependencyPolicyError
from ai_code_change_agent.execution.docker.dependencies import (
    TLS_CERTIFICATE_ERROR,
    TLS_REMEDY,
    TLS_REMEDY_CONFIGURED,
)
from ai_code_change_agent.execution.docker.metadata_verifier import MetadataVerifier

SHA = "c" * 64
WHEEL = "six-1.16.0-py2.py3-none-any.whl"
PKG = LockedPackage("six", "1.16.0", WHEEL, SHA, 10)
PAGE = json.dumps({"files": [{"filename": WHEEL, "hashes": {"sha256": SHA}}]}).encode()


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/vnd.pypi.simple.v1+json")
        self.send_header("Content-Length", str(len(PAGE)))
        self.end_headers()
        self.wfile.write(PAGE)

    def log_message(self, *_: object) -> None:
        return


def _pems(tmp: Path) -> tuple[Path, Path, Path]:
    pytest.importorskip("cryptography")
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    now = datetime.now(UTC)

    def name(cn: str) -> x509.Name:
        return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])

    ca_key = ec.generate_private_key(ec.SECP256R1())
    ca = (
        x509.CertificateBuilder()
        .subject_name(name("throwaway test CA"))
        .issuer_name(name("throwaway test CA"))
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(hours=1))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(ca_key, hashes.SHA256())
    )
    key = ec.generate_private_key(ec.SECP256R1())
    leaf = (
        x509.CertificateBuilder()
        .subject_name(name("localhost"))
        .issuer_name(ca.subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(hours=1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
        .sign(ca_key, hashes.SHA256())
    )
    pem = serialization.Encoding.PEM
    ca_path, cert_path, key_path = tmp / "ca.pem", tmp / "leaf.pem", tmp / "leaf.key"
    ca_path.write_bytes(ca.public_bytes(pem))
    cert_path.write_bytes(leaf.public_bytes(pem))
    key_path.write_bytes(
        key.private_bytes(pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )
    return ca_path, cert_path, key_path


@pytest.fixture
def tls_index(tmp_path: Path) -> Iterator[tuple[str, Path]]:
    ca_path, cert_path, key_path = _pems(tmp_path)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert_path, key_path)
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"https://localhost:{server.server_address[1]}/simple", ca_path
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


def test_an_untrusted_index_certificate_is_a_tls_error_not_metadata_unavailable(
    tls_index: tuple[str, Path],
) -> None:
    url, _ = tls_index
    with pytest.raises(DependencyPolicyError) as raised:
        MetadataVerifier(url).verify([PKG])
    assert raised.value.code == TLS_CERTIFICATE_ERROR
    assert raised.value.detail == TLS_REMEDY


def test_the_corporate_ca_makes_the_same_index_verifiable(tls_index: tuple[str, Path]) -> None:
    url, ca = tls_index
    (res,) = MetadataVerifier(url, corporate_ca_file=ca).verify([PKG])
    assert (res.source, res.published_sha256) == ("pep691_json", SHA)


def test_a_wrong_ca_still_fails_verification(tmp_path: Path, tls_index: tuple[str, Path]) -> None:
    url, _ = tls_index
    other = tmp_path / "other"
    other.mkdir()
    other_ca, _, _ = _pems(other)
    with pytest.raises(DependencyPolicyError) as raised:
        MetadataVerifier(url, corporate_ca_file=other_ca).verify([PKG])
    assert raised.value.code == TLS_CERTIFICATE_ERROR
    assert raised.value.detail == TLS_REMEDY_CONFIGURED


def test_a_non_regular_or_oversized_ca_file_is_refused_like_the_resolver(tmp_path: Path) -> None:
    from ai_code_change_agent.execution.docker import dependencies

    directory = tmp_path / "dir.pem"
    directory.mkdir()
    big = tmp_path / "big.pem"
    big.write_bytes(b"x" * (dependencies._CA_MAX_BYTES + 1))
    keyonly = tmp_path / "key.pem"
    keyonly.write_text("-----BEGIN PRIVATE KEY-----\nAAAA\n-----END PRIVATE KEY-----\n")
    for bad in (directory, big, keyonly):
        with pytest.raises(DependencyPolicyError) as raised:
            MetadataVerifier("https://localhost:1/simple", corporate_ca_file=bad).verify([PKG])
        assert raised.value.code == TLS_CERTIFICATE_ERROR


def test_an_unreadable_ca_file_is_a_tls_configuration_error(tmp_path: Path) -> None:
    bad = tmp_path / "bad.pem"
    bad.write_text("not a certificate")
    with pytest.raises(DependencyPolicyError) as raised:
        MetadataVerifier("https://localhost:1/simple", corporate_ca_file=bad).verify([PKG])
    assert raised.value.code == TLS_CERTIFICATE_ERROR
