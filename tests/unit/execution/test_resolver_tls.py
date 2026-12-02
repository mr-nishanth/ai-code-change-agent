"""Resolver TLS: failure classification order, the optional corporate CA (ACCA_CORPORATE_CA_FILE)
and what reaches the resolver container. Fake Docker; real files, real OpenSSL parsing."""

import datetime
import os
import stat
from collections.abc import Sequence
from pathlib import Path

import pytest
from pydantic import ValidationError

from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.domain.dependencies.policy import (
    DependencyPolicyError,
    DependencyRequest,
    validate_requests,
)
from ai_code_change_agent.execution.docker.dependencies import (
    CA_FILE_INVALID,
    DEPENDENCY_NETWORK_ERROR,
    EGRESS_DENIED_DETAIL,
    TLS_CERTIFICATE_ERROR,
    TLS_REMEDY,
    TLS_REMEDY_CONFIGURED,
    DockerDependencyPreparer,
    classify_resolver_failure,
    corporate_ca_certificates,
)
from ai_code_change_agent.execution.docker.process import ProcessResult
from tests.support.dependency_fakes import PublishedVerifier, StaticEgress

IMAGE = "ai-code-change-agent/execution-python:0.2.0"
WHEEL = "flask-3.1.0-py3-none-any.whl"

# What pip 25 really prints behind a TLS-inspecting proxy: the cause in retry warnings, then the
# generic lines that the old classifier matched first.
PIP_TLS = (
    b"WARNING: Retrying (Retry(total=4, connect=None, read=None, redirect=None, status=None)) after"
    b" connection broken by 'SSLError(SSLCertVerificationError(1, '[SSL: CERTIFICATE_VERIFY_FAILED]"
    b" certificate verify failed: unable to get local issuer certificate (_ssl.c:1010)'))':"
    b" /simple/flask/\n"
    b"ERROR: Could not find a version that satisfies the requirement flask (from versions: none)\n"
    b"ERROR: No matching distribution found for flask\n"
)
PIP_SELF_SIGNED = (
    b"Could not fetch URL https://user:hunter2@pypi.example/simple/x/: There was a problem"
    b" confirming the ssl certificate: self-signed certificate in certificate chain\n"
    b"ERROR: No matching distribution found for x\n"
)
PIP_PROXY_403 = (
    b"WARNING: Retrying ... after connection broken by 'ProxyError('Unable to connect to proxy',"
    b" OSError('Tunnel connection failed: 403 Forbidden'))'\n"
    b"ERROR: Could not find a version that satisfies the requirement x\n"
    b"ERROR: No matching distribution found for x\n"
)


@pytest.mark.parametrize(
    ("output", "code", "reason"),
    [
        (PIP_TLS, TLS_CERTIFICATE_ERROR, "certificate_verify_failed"),
        (PIP_SELF_SIGNED, TLS_CERTIFICATE_ERROR, "self_signed_in_chain"),
        (b"ssl.SSLError: [SSL: TLSV1_ALERT_UNKNOWN_CA] tlsv1 alert unknown ca", TLS_CERTIFICATE_ERROR,
         "unknown_ca"),
        (b"unable to get local issuer certificate\nNo matching distribution found for x",
         TLS_CERTIFICATE_ERROR, "unknown_issuer"),
        (PIP_PROXY_403, DEPENDENCY_NETWORK_ERROR, "proxy_denied"),
        (b"NewConnectionError: Failed: [Errno -3] Temporary failure in name resolution\n"
         b"No matching distribution found for x", DEPENDENCY_NETWORK_ERROR, "name_resolution"),
        (b"[Errno 111] Connection refused\nNo matching distribution", DEPENDENCY_NETWORK_ERROR,
         "connection_refused"),
        (b"Connection reset by peer\nCould not find a version", DEPENDENCY_NETWORK_ERROR,
         "connection_reset"),
        (b"ConnectTimeoutError(..., 'Connection to pypi.org timed out.')\nNo matching distribution",
         DEPENDENCY_NETWORK_ERROR, "timeout"),
        (b"ReadTimeoutError: Read timed out.", DEPENDENCY_NETWORK_ERROR, "timeout"),
        (b"ERROR: Could not find a version that satisfies the requirement nativepkg\n"
         b"ERROR: No matching distribution found for nativepkg", "dependency_wheel_unavailable",
         "no_matching_distribution"),
        (b"ERROR: Invalid requirement: 'x['", "dependency_request_invalid", "invalid_requirement"),
        (b"ERROR: ResolutionImpossible", "dependency_conflict", "resolution_impossible"),
        (b"requires a different Requires-Python", "dependency_python_unsupported",
         "requires_python"),
    ],
)  # fmt: skip
def test_the_specific_cause_is_classified_before_the_generic_pip_lines(
    output: bytes, code: str, reason: str
) -> None:
    assert classify_resolver_failure(output) == (code, reason)


def test_unrecognised_output_is_left_to_the_caller() -> None:
    assert classify_resolver_failure(b"something else entirely") is None
    assert classify_resolver_failure(b"network unreachable") is None  # not pip's wording


# ---- a throwaway CA generated per test (never a real one) -----------------------------------
def _pem_certificate(common_name: str = "acca throwaway test root") -> tuple[bytes, bytes]:
    pytest.importorskip("cryptography")
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)])
    now = datetime.datetime.now(datetime.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=1))
        .not_valid_after(now + datetime.timedelta(hours=1))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    key_pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    return cert.public_bytes(serialization.Encoding.PEM), key_pem


@pytest.fixture
def ca_file(tmp_path: Path) -> Path:
    cert, _ = _pem_certificate()
    path = tmp_path / "developer" / "corporate-root.pem"
    path.parent.mkdir(mode=0o700)
    path.write_bytes(cert)
    return path


def test_only_certificate_blocks_are_taken_from_the_developer_file(tmp_path: Path) -> None:
    cert, key = _pem_certificate()
    path = tmp_path / "mixed.pem"
    path.write_bytes(b"comment line\r\n" + key + cert.replace(b"\n", b"\r\n") + b"trailing")
    pem = corporate_ca_certificates(path)
    assert pem == cert
    assert b"PRIVATE KEY" not in pem


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"not a certificate",
        b"-----BEGIN CERTIFICATE-----\nbm90IGEgY2VydA==\n-----END CERTIFICATE-----\n",
    ],
)
def test_an_unusable_ca_file_is_a_tls_error_with_a_safe_hint(
    tmp_path: Path, content: bytes
) -> None:
    path = tmp_path / "bad.pem"
    path.write_bytes(content)
    with pytest.raises(DependencyPolicyError) as err:
        corporate_ca_certificates(path)
    assert err.value.code == TLS_CERTIFICATE_ERROR
    assert err.value.detail == CA_FILE_INVALID
    assert str(tmp_path) not in (err.value.detail or "")


def test_a_missing_directory_or_oversized_ca_file_is_refused(tmp_path: Path) -> None:
    big = tmp_path / "big.pem"
    big.write_bytes(b"x" * (1024 * 1024 + 1))
    for path in (tmp_path / "missing.pem", tmp_path, big):
        with pytest.raises(DependencyPolicyError, match=TLS_CERTIFICATE_ERROR):
            corporate_ca_certificates(path)


# ---- the resolver container ------------------------------------------------------------------
def _mounts(argv: Sequence[str]) -> dict[str, str]:
    out = {}
    for i, a in enumerate(argv):
        if a == "--mount":
            parts = dict(p.split("=", 1) for p in argv[i + 1].split(",") if "=" in p)
            out[parts["dst"]] = parts["src"] + (",readonly" if "readonly" in argv[i + 1] else "")
    return out


def _env(argv: Sequence[str]) -> dict[str, str]:
    return dict(argv[i + 1].split("=", 1) for i, a in enumerate(argv) if a == "--env")


class FakeDocker:
    """Records every docker call; the resolver writes a wheel or fails with `fail`."""

    def __init__(self, *, default_bundle: bytes, fail: bytes | None = None) -> None:
        self.default_bundle = default_bundle
        self.fail = fail
        self.calls: list[list[str]] = []
        self.bundle_seen: tuple[int, bytes] | None = None

    async def run(self, argv: Sequence[str], *, deadline: float, max_output: int) -> ProcessResult:
        argv = list(argv)
        ok = ProcessResult(exit_code=0, stdout=b"", stderr=b"", truncated=False, timed_out=False)
        if argv[1:3] == ["image", "inspect"]:
            return ProcessResult(
                exit_code=0, stdout=b"sha256:" + b"1" * 64, stderr=b"", truncated=False,
                timed_out=False,
            )  # fmt: skip
        if argv[1] in {"ps", "rm"}:
            return ok
        self.calls.append(argv)
        if "-c" in argv:  # the default trust store probe
            return ProcessResult(
                exit_code=0, stdout=self.default_bundle, stderr=b"", truncated=False,
                timed_out=False,
            )  # fmt: skip
        m = _mounts(argv)
        if "download" in argv:
            if "/acca-ca" in m:
                bundle = Path(m["/acca-ca"].removesuffix(",readonly")) / "bundle.pem"
                self.bundle_seen = (stat.S_IMODE(bundle.stat().st_mode), bundle.read_bytes())
            if self.fail is not None:
                return ProcessResult(
                    exit_code=1, stdout=b"", stderr=self.fail, truncated=False, timed_out=False
                )
            (Path(m["/wheels"]) / WHEEL).write_bytes(b"FLASK")
        else:
            (Path(m["/site"]) / "flask").mkdir()
            (Path(m["/site"]) / "flask" / "__init__.py").write_text("")
        return ok

    def role(self, word: str) -> list[str]:
        return next(c for c in self.calls if word in c)


def _preparer(tmp_path: Path, docker: FakeDocker, ca: Path | None) -> DockerDependencyPreparer:
    return DockerDependencyPreparer(
        root=tmp_path / "deps",
        image=IMAGE,
        index_url="https://pypi.org/simple",
        runner=docker,
        egress=StaticEgress(),
        verifier=PublishedVerifier(),
        uid=1000,
        gid=1000,
        corporate_ca_file=ca,
    )


def _req() -> tuple[DependencyRequest, ...]:
    return tuple(validate_requests(["flask"], max_packages=10))


async def test_without_a_ca_the_resolver_is_unchanged(tmp_path: Path) -> None:
    docker = FakeDocker(default_bundle=b"")
    assert await _preparer(tmp_path, docker, None).prepare(_req()) is not None
    assert len(docker.calls) == 2  # resolver + installer only: no trust store probe
    resolver = docker.role("download")
    assert "/acca-ca" not in _mounts(resolver)
    assert not {"PIP_CERT", "SSL_CERT_FILE"} & set(_env(resolver))


async def test_with_a_ca_only_the_resolver_trusts_default_plus_developer_ca(
    tmp_path: Path, ca_file: Path
) -> None:
    default_root, _ = _pem_certificate("image default root")
    developer_root = ca_file.read_bytes()  # noqa: ASYNC240 - test setup
    docker = FakeDocker(default_bundle=b"# image bundle\n" + default_root)
    bundle = await _preparer(tmp_path, docker, ca_file).prepare(_req())
    assert bundle is not None
    probe, resolver, installer = docker.calls
    # the default trust store is read from the execution image without network
    assert probe[probe.index("--network") + 1] == "none"
    for argv in (probe, resolver, installer):
        assert {"--read-only", "--cap-drop", "--security-opt"} <= set(argv)
        assert argv[argv.index("--user") + 1] == "1000:1000"
    # resolver: bundle mounted read-only, pip and OpenSSL pointed at it, verification on
    m, env = _mounts(resolver), _env(resolver)
    assert m["/acca-ca"].endswith(",readonly")
    assert env["PIP_CERT"] == env["SSL_CERT_FILE"] == "/acca-ca/bundle.pem"
    assert not any("trusted-host" in a or "PYTHONHTTPSVERIFY" in a for a in resolver)
    assert resolver[resolver.index("--network") + 1] == "aica-test-resolver"
    assert docker.bundle_seen is not None
    mode, content = docker.bundle_seen
    assert mode == 0o600
    assert content == default_root + developer_root
    # installer: offline, hash-locked, no CA at all
    assert installer[installer.index("--network") + 1] == "none"
    assert {"--require-hashes", "--no-deps", "--no-index"} <= set(installer)
    assert "/acca-ca" not in _mounts(installer)
    assert not {"PIP_CERT", "SSL_CERT_FILE"} & set(_env(installer))
    # the temporary bundle is gone and never published
    assert not list((tmp_path / "deps").rglob("bundle.pem"))


async def test_the_temporary_bundle_is_removed_when_the_resolver_fails(
    tmp_path: Path, ca_file: Path
) -> None:
    docker = FakeDocker(default_bundle=_pem_certificate()[0], fail=PIP_TLS)
    with pytest.raises(DependencyPolicyError) as err:
        await _preparer(tmp_path, docker, ca_file).prepare(_req())
    assert err.value.code == TLS_CERTIFICATE_ERROR
    assert err.value.detail == TLS_REMEDY_CONFIGURED
    assert docker.bundle_seen is not None
    assert not any((tmp_path / "deps").iterdir())


async def test_a_tls_failure_names_the_remedy_and_nothing_from_the_output(tmp_path: Path) -> None:
    docker = FakeDocker(default_bundle=b"", fail=PIP_SELF_SIGNED)
    with pytest.raises(DependencyPolicyError) as err:
        await _preparer(tmp_path, docker, None).prepare(_req())
    assert err.value.code == TLS_CERTIFICATE_ERROR
    assert err.value.detail == TLS_REMEDY
    assert "ACCA_CORPORATE_CA_FILE" in TLS_REMEDY
    text = f"{err.value} {err.value.detail}"
    assert "hunter2" not in text and "pypi.example" not in text


async def test_a_proxy_denial_is_a_network_error_not_a_missing_wheel(tmp_path: Path) -> None:
    docker = FakeDocker(default_bundle=b"", fail=PIP_PROXY_403)
    with pytest.raises(DependencyPolicyError) as err:
        await _preparer(tmp_path, docker, None).prepare(_req())
    assert (err.value.code, err.value.detail) == (DEPENDENCY_NETWORK_ERROR, EGRESS_DENIED_DETAIL)
    assert "widen" in EGRESS_DENIED_DETAIL and "do not" in EGRESS_DENIED_DETAIL


def test_the_deny_header_of_the_egress_proxy_is_a_denial() -> None:
    assert classify_resolver_failure(
        b"HTTP/1.1 403 X-ACCA-Deny: host\nNo matching distribution"
    ) == (
        DEPENDENCY_NETWORK_ERROR,
        "proxy_denied",
    )


async def test_an_invalid_ca_file_stops_before_any_container_runs(tmp_path: Path) -> None:
    bad = tmp_path / "bad.pem"
    bad.write_text("nope")
    docker = FakeDocker(default_bundle=b"")
    with pytest.raises(DependencyPolicyError) as err:
        await _preparer(tmp_path, docker, bad).prepare(_req())
    assert (err.value.code, err.value.detail) == (TLS_CERTIFICATE_ERROR, CA_FILE_INVALID)
    assert docker.calls == []


async def test_an_unreadable_default_trust_store_fails_closed(
    tmp_path: Path, ca_file: Path
) -> None:
    class Broken(FakeDocker):
        async def run(
            self, argv: Sequence[str], *, deadline: float, max_output: int
        ) -> ProcessResult:
            if "-c" in argv:
                return ProcessResult(
                    exit_code=1, stdout=b"", stderr=b"boom", truncated=False, timed_out=False
                )
            return await super().run(argv, deadline=deadline, max_output=max_output)

    docker = Broken(default_bundle=b"")
    with pytest.raises(DependencyPolicyError, match="dependency_preparation_failed"):
        await _preparer(tmp_path, docker, ca_file).prepare(_req())
    assert not any("download" in c for c in docker.calls)


# ---- the setting ---------------------------------------------------------------------------
LOCAL = {"ACCA_AWS_ENDPOINT_URL": "http://127.0.0.1:4566"}


def _settings(monkeypatch: pytest.MonkeyPatch, value: str | None) -> Settings:
    monkeypatch.delenv("ACCA_CORPORATE_CA_FILE", raising=False)
    if value is not None:
        monkeypatch.setenv("ACCA_CORPORATE_CA_FILE", value)
    return Settings(_env_file=None, **LOCAL)  # type: ignore[arg-type]


def test_the_corporate_ca_setting_is_optional(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _settings(monkeypatch, None).corporate_ca_file is None
    assert _settings(monkeypatch, "  ").corporate_ca_file is None
    assert _settings(monkeypatch, "/etc/corp/root.pem").corporate_ca_file == Path(
        "/etc/corp/root.pem"
    )
    home = _settings(monkeypatch, "~/certs/root.pem").corporate_ca_file
    assert home == Path(os.path.expanduser("~/certs/root.pem"))


@pytest.mark.parametrize("value", ["root.pem", "./certs/root.pem", "/etc/../root.pem", "~other/x"])
def test_the_corporate_ca_must_live_outside_the_checkout(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    with pytest.raises((ValidationError, ValueError)) as err:
        _settings(monkeypatch, value)
    assert "ACCA_CORPORATE_CA_FILE" in str(err.value)
