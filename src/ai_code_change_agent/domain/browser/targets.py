"""Dynamic browser targets: which website a Jira Story asks ACCA to look at.

Pure functions, no I/O, no model. The Story is the source of the URL; there is no list of permitted
sites. Every URL is untrusted text: it is normalised and structurally validated here, and the
network policy (destinations.py, enforced by the proxy) still judges every connection the browser
makes. Distinguishing the application under test from documentation and other links is a
deterministic heuristic; when it cannot decide, the result says so (AMBIGUOUS) and nothing is
browsed.
"""

import ipaddress
import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import unquote, urlsplit

from ai_code_change_agent.domain.browser.destinations import (
    DestinationPolicy,
    canonical_host,
    parse_ip,
    valid_host_name,
)

MAX_URL_CHARS = 2048
MAX_TARGETS = 5
_DEFAULT_PORTS = {"http": 80, "https": 443}

_URL = re.compile(r"(?i)\b[a-z][a-z0-9+.-]{1,20}://[^\s<>\"'`|]+")
_DANGEROUS_SCHEME = re.compile(r"(?i)\b(?:javascript|data|vbscript|file|blob|about):[^\s<>\"'`]+")
_BARE_HOST_URL = re.compile(r"(?i)\bhttps?:[^\s/<>\"'`]")  # "http:evil" style, no slashes
_TRAILING = ".,;:!?'\""
_PAIRS = {")": "(", "]": "[", "}": "{"}
_TARGET_WORDS = re.compile(
    r"(?i)\b(?:web\s*sites?|sites?|urls?|app(?:lication)?|staging|stage|qa|uat|preprod|dev|"
    r"test(?:ing)?|environment|env|pages?|dashboard|portal|console|frontend|ui|open|visit|"
    r"navigate|go\s+to|browse|reproduce|repro)\b"
)
_REFERENCE_WORDS = re.compile(
    r"(?i)\b(?:docs?|documentation|reference|specs?|specification|design|figma|mock-?ups?|wiki|"
    r"confluence|see|ref|rfc|prs?|pull\s+request|commit|issues?|tickets?|jira|related|readme|"
    r"guide|changelog|swagger|openapi|source|repo(?:sitory)?|branch|diff|log|trace|screenshot)\b"
)


class UrlSource(StrEnum):
    FIELD = "field"
    DESCRIPTION = "description"
    ACCEPTANCE_CRITERIA = "acceptance_criteria"
    ENVIRONMENT = "environment"


class UrlRole(StrEnum):
    TARGET = "target"  # labelled as the application, or an explicit field
    CANDIDATE = "candidate"  # unlabelled, not obviously a reference
    REFERENCE = "reference"  # documentation, ticket, design, repository...


class Rejection(StrEnum):
    MALFORMED = "malformed_url"
    TOO_LONG = "url_too_long"
    UNSUPPORTED_SCHEME = "unsupported_scheme"
    EMBEDDED_CREDENTIALS = "embedded_credentials"
    INVALID_HOST = "invalid_host"
    INVALID_PORT = "invalid_port"
    DESTINATION_DENIED = "destination_denied"
    TOO_MANY = "too_many_targets"


class Outcome(StrEnum):
    NONE = "none"  # no usable URL in the Story: browser not used, nothing to report
    SELECTED = "selected"  # one or more application targets
    AMBIGUOUS = "ambiguous"  # several plausible targets, none labelled: nothing is browsed
    REJECTED_ONLY = "rejected_only"  # URLs were present but none passed validation


@dataclass(frozen=True)
class NormalizedUrl:
    scheme: str
    host: str  # canonical: lower-case punycode name, or canonical IP literal (no brackets)
    port: int
    path_query: str  # begins with "/"
    url: str  # canonical text: default port omitted, fragment dropped, IPv6 bracketed


@dataclass(frozen=True)
class BrowserTarget:
    url: NormalizedUrl
    sources: tuple[UrlSource, ...]
    role: UrlRole
    label: str  # the words that preceded the URL (one line, at most 80 chars), "" for a field


@dataclass(frozen=True)
class RejectedUrl:
    text: str  # safe to show: credentials removed, at most 200 chars
    reason: Rejection
    detail: str | None = None  # policy code for DESTINATION_DENIED


@dataclass(frozen=True)
class TargetExtraction:
    outcome: Outcome
    targets: tuple[BrowserTarget, ...] = ()
    ambiguous: tuple[BrowserTarget, ...] = ()
    references: tuple[BrowserTarget, ...] = ()
    rejected: tuple[RejectedUrl, ...] = ()


def decode_percent(text: str) -> str:
    """Percent-decoding to a fixed point (at most 10 rounds): what a server may finally see."""
    for _ in range(10):
        decoded = unquote(text)
        if decoded == text:
            break
        text = decoded
    return text


def plain_text(text: str) -> str:
    """Comparable form of text a page or an agent supplies: percent-decoding (to a fixed point),
    compatibility and accent splitting (NFKD), no invisible, combining or control characters,
    case-folded, separators and whitespace as single spaces."""
    text = unicodedata.normalize("NFKD", decode_percent(text))
    text = "".join(
        " " if c.isspace() else c
        for c in text
        if c.isspace() or unicodedata.category(c) not in ("Cf", "Mn", "Cc")
    )
    return " ".join(text.casefold().replace("/", " ").replace("-", " ").replace("_", " ").split())


def normalize_url(raw: str) -> NormalizedUrl | Rejection:
    """Structural validation and canonical form of one URL. No DNS, no network."""
    text = raw.strip()
    if len(text) > MAX_URL_CHARS:
        return Rejection.TOO_LONG
    if not text or any(ord(c) <= 0x20 or ord(c) == 0x7F or c == "\\" for c in text):
        return Rejection.MALFORMED
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError as exc:
        return Rejection.INVALID_PORT if "port" in str(exc).lower() else Rejection.MALFORMED
    if parts.scheme not in _DEFAULT_PORTS:
        return Rejection.UNSUPPORTED_SCHEME
    if "@" in parts.netloc:
        return Rejection.EMBEDDED_CREDENTIALS
    raw_host = parts.hostname
    if not raw_host or "%" in raw_host:
        return Rejection.INVALID_HOST
    host = _canonical_target_host(raw_host, bracketed=parts.netloc.startswith("["))
    if host is None:
        return Rejection.INVALID_HOST
    if port == 0:
        return Rejection.INVALID_PORT
    port = port or _DEFAULT_PORTS[parts.scheme]
    path_query = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    shown = f"[{host}]" if ":" in host else host
    netloc = shown if port == _DEFAULT_PORTS[parts.scheme] else f"{shown}:{port}"
    return NormalizedUrl(
        parts.scheme, host, port, path_query, f"{parts.scheme}://{netloc}{path_query}"
    )


def _canonical_target_host(raw_host: str, *, bracketed: bool) -> str | None:
    if bracketed:
        try:
            return str(ipaddress.IPv6Address(raw_host))
        except ValueError:
            return None
    ip = parse_ip(raw_host)
    if ip is not None:
        return str(ip)
    name = raw_host.rstrip(".").lower()
    if not name:
        return None
    try:
        encoded = name.encode("idna")
        # Python's codec follows IDNA 2003 and turns some names into another domain (ß becomes
        # ss) where a browser does not: refuse a name that does not survive the round trip.
        if not name.isascii() and encoded.decode("idna") != name:
            return None
        name = encoded.decode("ascii")
    except UnicodeError:
        return None
    return name if valid_host_name(name) else None


def _redacted(text: str) -> str:
    """The URL text for a report: userinfo removed, and no query or fragment (they can carry
    tokens), at most 200 characters."""
    text = re.sub(r"(?i)^([a-z][a-z0-9+.-]*://)[^@]*@", r"\1***@", text)
    return text.split("?", 1)[0].split("#", 1)[0][:200]


def _strip_trailing(url: str) -> str:
    while url:
        last = url[-1]
        unbalanced = last in _PAIRS and url.count(last) > url.count(_PAIRS[last])
        if last not in _TRAILING and not unbalanced:
            break
        url = url[:-1]
    return url


def _label_before(text: str, start: int) -> str:
    """The words in front of the URL on its line; when the URL stands alone on its line, the
    previous non-empty line (`Website:` newline `https://...`)."""
    line_start = text.rfind("\n", 0, start) + 1
    prefix = text[line_start:start].strip()
    if not prefix.strip("-*•>#|:\t "):
        previous = text[:line_start].rstrip().rsplit("\n", 1)[-1]
        prefix = previous.strip()
    return " ".join(prefix.split())[-80:]


def _role(label: str) -> UrlRole:
    target_hit = list(_TARGET_WORDS.finditer(label))
    reference_hit = list(_REFERENCE_WORDS.finditer(label))
    last_target = target_hit[-1].end() if target_hit else -1
    last_reference = reference_hit[-1].end() if reference_hit else -1
    if last_target > last_reference:  # the word nearest to the URL decides
        return UrlRole.TARGET
    if last_reference >= 0:
        return UrlRole.REFERENCE
    return UrlRole.CANDIDATE


def _scan(
    text: str, source: UrlSource, ignore_hosts: frozenset[str]
) -> list[tuple[NormalizedUrl | RejectedUrl, UrlSource, str, UrlRole | None]]:
    found: list[tuple[NormalizedUrl | RejectedUrl, UrlSource, str, UrlRole | None]] = []
    spans: list[tuple[int, int]] = []
    for pattern in (_URL, _DANGEROUS_SCHEME):
        for m in pattern.finditer(text):
            if any(s <= m.start() < e for s, e in spans):
                continue
            raw = _strip_trailing(m.group(0))
            spans.append((m.start(), m.end()))
            label = _label_before(text, m.start())
            # Jira's Environment field describes where the application runs.
            context = f"environment {label}" if source is UrlSource.ENVIRONMENT else label
            result = normalize_url(raw)
            if isinstance(result, Rejection):
                found.append((RejectedUrl(_redacted(raw), result), source, label, None))
                continue
            role = _role(context)
            if result.host in ignore_hosts:
                role = UrlRole.REFERENCE
            found.append((result, source, label, role))
    for m in _BARE_HOST_URL.finditer(text):  # http:example.com (no slashes): never a target
        if not any(s <= m.start() < e for s, e in spans):
            snippet = text[m.start() : m.start() + 60].split()[0]
            found.append((RejectedUrl(_redacted(snippet), Rejection.MALFORMED), source, "", None))
    return found


def extract_targets(
    *,
    description: str | None,
    acceptance_criteria: Sequence[str] = (),
    environment: str | None = None,
    field_values: Iterable[str] = (),
    ignore_hosts: Iterable[str] = (),
    policy: DestinationPolicy | None = None,
) -> TargetExtraction:
    """The browser targets of a Jira issue.

    - `field_values`: text of an explicitly configured Jira field; every URL in it is a target.
    - URLs in the description and acceptance criteria are targets when labelled as the application
      (`Website:`, `Staging URL`, `Test at`...), references when labelled as documentation, and
      candidates when unlabelled. A lone candidate is a target; several candidates with no
      labelled target are AMBIGUOUS and nothing is selected.
    - URLs in the Environment field are targets unless labelled as documentation.
    - `ignore_hosts`: hosts that are references whatever their label (the Jira site itself).
    - `policy`: literal destinations (an IP, a name, a port) that the hard-deny policy refuses are
      rejected here already; the proxy judges the resolved addresses at connection time.
    """
    ignored = frozenset(canonical_host(h) for h in ignore_hosts)
    rule = policy or DestinationPolicy()
    scanned: list[tuple[NormalizedUrl | RejectedUrl, UrlSource, str, UrlRole | None]] = []
    for value in field_values:
        scanned += [
            (u, UrlSource.FIELD, "", UrlRole.TARGET)
            for u, *_ in _scan(value, UrlSource.FIELD, ignored)
        ]
    scanned += _scan(description or "", UrlSource.DESCRIPTION, ignored)
    for criterion in acceptance_criteria:
        scanned += _scan(criterion, UrlSource.ACCEPTANCE_CRITERIA, ignored)
    scanned += _scan(environment or "", UrlSource.ENVIRONMENT, ignored)

    rejected: list[RejectedUrl] = []
    merged: dict[str, BrowserTarget] = {}
    for item, source, label, role in scanned:
        if isinstance(item, RejectedUrl):
            rejected.append(item)
            continue
        assert role is not None  # noqa: S101 - set for every normalised URL
        denial = rule.check_name(item.host) or rule.check_port(item.port)
        if denial is not None:
            rejected.append(RejectedUrl(_redacted(item.url), Rejection.DESTINATION_DENIED, denial))
            continue
        known = merged.get(item.url)
        if known is None:
            merged[item.url] = BrowserTarget(item, (source,), role, label)
        else:
            sources = known.sources if source in known.sources else (*known.sources, source)
            best = known.role if _rank(known.role) <= _rank(role) else role
            merged[item.url] = BrowserTarget(item, sources, best, known.label or label)

    found = tuple(merged.values())
    targets = [t for t in found if t.role is UrlRole.TARGET]
    candidates = [t for t in found if t.role is UrlRole.CANDIDATE]
    references = tuple(t for t in found if t.role is UrlRole.REFERENCE)
    if not targets and len(candidates) == 1 and not rejected:  # a refused URL may be the real one
        targets = candidates
        candidates = []
    if len(targets) > MAX_TARGETS:
        for extra in targets[MAX_TARGETS:]:
            rejected.append(RejectedUrl(_redacted(extra.url.url), Rejection.TOO_MANY))
        targets = targets[:MAX_TARGETS]
    if targets:
        outcome = Outcome.SELECTED
    elif candidates:
        outcome = Outcome.AMBIGUOUS
    elif rejected:
        outcome = Outcome.REJECTED_ONLY
    else:
        outcome = Outcome.NONE
    return TargetExtraction(
        outcome=outcome,
        targets=tuple(targets),
        ambiguous=tuple(candidates) if outcome is Outcome.AMBIGUOUS else (),
        references=references,
        rejected=tuple(rejected),
    )


def _rank(role: UrlRole) -> int:
    return {UrlRole.TARGET: 0, UrlRole.CANDIDATE: 1, UrlRole.REFERENCE: 2}[role]
