"""Cross-check downloaded wheels against the package index's published hashes (ADR-010).

The resolver computes sha256 from the bytes it received. That alone proves only "what we got",
not "what the index publishes". Before a bundle is published, the worker independently fetches the
index's own listing for each package over HTTPS (TLS verified, redirects refused, size bounded) and
requires the exact wheel filename to be listed with the same sha256:

- PEP 691 JSON (`Accept: application/vnd.pypi.simple.v1+json`): `files[].hashes.sha256`;
- PEP 503 HTML fallback: the `#sha256=<hex>` fragment of the file link.

Every standard simple index (PyPI, devpi, Artifactory, Nexus, CodeArtifact) serves one of these.
If the index publishes no sha256 for the file, the wheel is NOT treated as verified: the bundle
fails with `dependency_metadata_unavailable` unless the operator explicitly set
`DEPENDENCY_ALLOW_UNVERIFIED_INDEX=true`, in which case the result is recorded as `unverified`.
A published hash that differs fails with `dependency_hash_mismatch`.
"""

from __future__ import annotations

import html
import re
import ssl
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import unquote, urljoin, urlsplit

import httpx
from packaging.utils import canonicalize_name

from ai_code_change_agent.application.dependencies.ports import LockedPackage
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.domain.dependencies.policy import (
    DependencyFailureCode,
    DependencyPolicyError,
)
from ai_code_change_agent.execution.docker.dependencies import (
    CA_FILE_INVALID,
    TLS_CERTIFICATE_ERROR,
    TLS_REMEDY,
    TLS_REMEDY_CONFIGURED,
    corporate_ca_certificates,
)

_log = get_logger("metadata_verifier")

Source = Literal["pep691_json", "pep503_html", "unverified"]
_JSON = "application/vnd.pypi.simple.v1+json"
# Simple pages list every file of every release: pydantic-core's PEP 691 page is ~10 MB (2026-11).
_MAX_BYTES = 64 * 1024 * 1024
_HREF = re.compile(r"""<a\s[^>]*href\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
_SHA = re.compile(r"^[0-9a-f]{64}$")

Fetch = Callable[[str], tuple[int, str, bytes]]  # url -> (status, content-type, body)


@dataclass(frozen=True)
class WheelVerification:
    filename: str
    sha256: str
    published_sha256: str | None
    source: Source
    # PEP 740: the index lists a provenance (attestation) URL for this file. Recorded for audit
    # only; the attestation itself is NOT cryptographically verified here (see ADR-010).
    attestation_published: bool = False

    def as_dict(self) -> dict[str, str | bool | None]:
        return {
            "filename": self.filename,
            "sha256": self.sha256,
            "published_sha256": self.published_sha256,
            "source": self.source,
            "attestation_published": self.attestation_published,
        }


def _https_fetch(
    url: str,
    *,
    max_bytes: int = _MAX_BYTES,
    transport: httpx.BaseTransport | None = None,
    ssl_context: ssl.SSLContext | None = None,
) -> tuple[int, str, bytes]:
    """GET one simple-index page: TLS verified, redirects not followed, no proxy settings from
    the environment (verification stays on; ssl_context only ADDS a corporate root CA to the
    default trust store), body streamed and refused once it exceeds max_bytes (memory stays bounded
    by the cap)."""
    headers = {"Accept": f"{_JSON}, text/html;q=0.1"}
    with httpx.Client(  # noqa: SIM117
        follow_redirects=False,
        timeout=20.0,
        verify=ssl_context if ssl_context is not None else True,
        trust_env=False,
        transport=transport,
    ) as client:
        with client.stream("GET", url, headers=headers) as resp:
            body = bytearray()
            for chunk in resp.iter_bytes():
                body += chunk
                if len(body) > max_bytes:
                    _log.error("index_metadata_too_large", url=url, limit=max_bytes)
                    raise DependencyPolicyError(DependencyFailureCode.METADATA_UNAVAILABLE)
            return resp.status_code, resp.headers.get("content-type", ""), bytes(body)


def trust_context(ca_file: Path) -> ssl.SSLContext:
    """The default trust store plus the organisation's root CA (TLS inspection). Verification and
    hostname checking stay on; a missing or unparsable file is a configuration error."""
    try:
        # same checks as the resolver: regular file, readable, size cap, CERTIFICATE blocks only
        pem = corporate_ca_certificates(ca_file)
        ctx = ssl.create_default_context(cadata=pem.decode("ascii"))
    except (OSError, ssl.SSLError, ValueError):
        raise DependencyPolicyError(TLS_CERTIFICATE_ERROR, detail=CA_FILE_INVALID) from None
    return ctx


def _is_tls_failure(exc: BaseException | None) -> bool:
    seen: set[int] = set()
    while exc is not None and id(exc) not in seen:
        if isinstance(exc, ssl.SSLCertVerificationError):
            return True
        seen.add(id(exc))
        exc = exc.__cause__ or exc.__context__
    return False


def attested_files(content_type: str, body: bytes) -> frozenset[str]:
    """Filenames for which a PEP 691 JSON page lists a PEP 740 provenance URL."""
    if content_type.split(";")[0].strip() != _JSON:
        return frozenset()
    import json

    data = json.loads(body)
    files = data.get("files", []) if isinstance(data, dict) else []
    return frozenset(
        f["filename"]
        for f in files
        if isinstance(f, dict) and isinstance(f.get("filename"), str) and f.get("provenance")
    )


def published_hashes(page_url: str, content_type: str, body: bytes) -> dict[str, str]:
    """filename -> sha256 published by one simple-index project page (JSON or HTML)."""
    out: dict[str, str] = {}
    if content_type.split(";")[0].strip() == _JSON:
        import json

        data = json.loads(body)
        for f in data.get("files", []) if isinstance(data, dict) else []:
            if not isinstance(f, dict):
                continue
            name, hashes = f.get("filename"), f.get("hashes")
            sha = hashes.get("sha256") if isinstance(hashes, dict) else None
            if isinstance(name, str) and isinstance(sha, str) and _SHA.match(sha.lower()):
                out[name] = sha.lower()
        return out
    for href in _HREF.findall(body.decode("utf-8", errors="replace")):
        url = urljoin(page_url, html.unescape(href))
        parts = urlsplit(url)
        algo, _, value = parts.fragment.partition("=")
        name = unquote(parts.path.rsplit("/", 1)[-1])
        if algo == "sha256" and _SHA.match(value.lower()) and name:
            out[name] = value.lower()
    return out


class MetadataVerifier:
    def __init__(
        self,
        index_url: str,
        *,
        allow_unverified_index: bool = False,
        fetch: Fetch | None = None,
        corporate_ca_file: Path | None = None,
    ) -> None:
        if urlsplit(index_url).scheme != "https":
            raise ValueError("the package index must use https")
        self._index = index_url.rstrip("/") + "/"
        self._allow_unverified = allow_unverified_index
        self._ca = corporate_ca_file
        self._ctx: ssl.SSLContext | None = None
        self._fetch = fetch or self._default_fetch

    def _default_fetch(self, url: str) -> tuple[int, str, bytes]:
        if self._ca is not None and self._ctx is None:
            self._ctx = trust_context(self._ca)
        return _https_fetch(url, ssl_context=self._ctx)

    def _page(self, name: str) -> tuple[str, dict[str, str], frozenset[str]]:
        url = urljoin(self._index, f"{canonicalize_name(name)}/")
        try:
            status, ctype, body = self._fetch(url)
        except DependencyPolicyError:
            raise
        except (httpx.HTTPError, OSError, ValueError) as exc:
            if _is_tls_failure(exc):
                _log.warning("index_metadata_tls_failed", package=name)
                hint = TLS_REMEDY_CONFIGURED if self._ca is not None else TLS_REMEDY
                raise DependencyPolicyError(TLS_CERTIFICATE_ERROR, detail=hint) from None
            _log.warning("index_metadata_fetch_failed", package=name, error=type(exc).__name__)
            raise DependencyPolicyError(DependencyFailureCode.METADATA_UNAVAILABLE) from None
        if status != 200:  # redirects are refused, not followed
            _log.warning("index_metadata_status", package=name, status=status)
            raise DependencyPolicyError(DependencyFailureCode.METADATA_UNAVAILABLE)
        try:
            hashes = published_hashes(url, ctype, body)
            attested = attested_files(ctype, body)
        except ValueError:
            raise DependencyPolicyError(DependencyFailureCode.METADATA_UNAVAILABLE) from None
        source = "pep691_json" if ctype.split(";")[0].strip() == _JSON else "pep503_html"
        return source, hashes, attested

    def project_status(self, name: str) -> int | None:
        """The HTTP status of the project's index page (same client as `verify`); None when the
        index could not be asked."""
        url = urljoin(self._index, f"{canonicalize_name(name)}/")
        try:
            return self._fetch(url)[0]
        except (DependencyPolicyError, httpx.HTTPError, OSError, ValueError) as exc:
            _log.warning("index_status_unavailable", package=name, error=type(exc).__name__)
            return None

    def verify(self, packages: Iterable[LockedPackage]) -> tuple[WheelVerification, ...]:
        results: list[WheelVerification] = []
        pages: dict[str, tuple[str, dict[str, str], frozenset[str]]] = {}
        for p in packages:
            if p.name not in pages:
                pages[p.name] = self._page(p.name)
            source, hashes, attested = pages[p.name]
            published = hashes.get(p.filename)
            if published is None:
                if not self._allow_unverified:
                    _log.error("wheel_hash_not_published", filename=p.filename)
                    raise DependencyPolicyError(DependencyFailureCode.METADATA_UNAVAILABLE)
                _log.warning("wheel_hash_unverified_allowed", filename=p.filename)
                results.append(WheelVerification(p.filename, p.sha256, None, "unverified"))
                continue
            if published != p.sha256:
                _log.error("wheel_hash_mismatch", filename=p.filename, source=source)
                raise DependencyPolicyError(DependencyFailureCode.HASH_MISMATCH)
            results.append(
                WheelVerification(
                    p.filename, p.sha256, published, source,  # type: ignore[arg-type]
                    attestation_published=p.filename in attested,
                )
            )  # fmt: skip
        return tuple(results)
