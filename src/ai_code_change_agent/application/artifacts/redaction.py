"""Central secret detection and redaction.

One scanner is used by artifact storage (redact or refuse) and, later, by validation (secret scan of
a diff). Patterns are deliberately conservative: a false positive blocks or masks, a false negative
leaks, so unclear cases are treated as secrets.
"""

import json
import re
from dataclasses import dataclass
from typing import Literal

REDACTION_VERSION = "1"
MARKER = "[REDACTED:{kind}]"

_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "private_key",
        re.compile(
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)"
        ),
    ),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA|AIDA|AROA)[0-9A-Z]{16}\b")),
    (
        "github_token",
        # classic, OAuth, user/server-to-server (ghs_: GitHub App installation, including the
        # newer ghs_<app id>_<jwt> form) and fine-grained (github_pat_) tokens
        # (github_pat_ from 20 characters, as Settings accepts 20..250)
        re.compile(
            r"(?<![A-Za-z0-9])(?:gh[pousr]_[A-Za-z0-9_.-]{30,}|github_pat_[A-Za-z0-9_]{20,})"
        ),
    ),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("api_key", re.compile(r"\bsk-[A-Za-z0-9]{24,}\b")),
    ("slack_token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("url_credentials", re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s/:@]{1,64}:[^\s/@]{3,}@")),
    (
        "assigned_secret",
        re.compile(
            r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?key|auth[_-]?token|token)"
            r"[\"']?\s*[:=]\s*[\"']?([^\s\"'#,;]{8,})"
        ),
    ),
)
# A value that is a code expression (call, subscript, dotted attribute) is a reference to a secret,
# not the secret itself: `token = get_token()`, `password = config.password`.
_EXPRESSION = re.compile(r"[A-Za-z_][\w]*(?:\.[A-Za-z_]\w*)+|.*[()\[\]].*")
# Values that look like placeholders in docs and tests are not secrets.
_PLACEHOLDER = re.compile(
    r"(?i)^(?:<.*>|\$\{.*\}|\{\{.*\}\}|x{4,}|\*{4,}|changeme|example|placeholder|none|null|true|false)"
)


@dataclass(frozen=True)
class SecretFinding:
    kind: str
    start: int
    end: int


def find_secrets(text: str) -> list[SecretFinding]:
    found: list[SecretFinding] = []
    for kind, pattern in _PATTERNS:
        for m in pattern.finditer(text):
            span = m.span(1) if kind == "assigned_secret" else m.span()
            if kind == "assigned_secret" and (
                _PLACEHOLDER.match(m.group(1)) or _EXPRESSION.fullmatch(m.group(1))
            ):
                continue
            found.append(SecretFinding(kind, *span))
    found.sort(key=lambda f: (f.start, -f.end))
    merged: list[SecretFinding] = []
    for f in found:  # drop findings contained in an earlier one
        if merged and f.start < merged[-1].end:
            continue
        merged.append(f)
    return merged


def redact_text(text: str) -> tuple[str, int]:
    findings = find_secrets(text)
    out: list[str] = []
    last = 0
    for f in findings:
        out.append(text[last : f.start])
        out.append(MARKER.format(kind=f.kind))
        last = f.end
    out.append(text[last:])
    return "".join(out), len(findings)


_STORABLE_ROUNDS = 6
WITHHELD = MARKER.format(kind="output_withheld")


def storable_text(text: str, limit: int, *, keep: Literal["head", "tail"] = "tail") -> str:
    """`text` made safe for a string field of a stored JSON artifact: secrets redacted, then cut to
    `limit` characters (the head or the tail), so the artifact layer's redaction of the serialised
    JSON finds nothing left to change. Without this, that later redaction can swallow the backslash
    of an escaped quote (invalid JSON) or grow a field past its limit (schema invalid), and the
    stored report would no longer load.

    Each round redacts, cuts and then checks the JSON-escaped form too (escaping can turn a short,
    harmless value into a match). Text that does not settle is withheld rather than stored."""
    if limit <= 0:
        return ""
    out = text
    for _ in range(_STORABLE_ROUNDS):
        out, _ = redact_text(out)
        out = out[-limit:] if keep == "tail" else out[:limit]
        encoded = json.dumps(out)  # ASCII, as canonical_json writes it
        if not find_secrets(out) and not find_secrets(encoded):
            return out
        cleaned, _ = redact_text(encoded)
        try:
            decoded = json.loads(cleaned)
        except ValueError:
            decoded = None
        # a match that ended inside an escaped quote breaks the JSON: quotes become apostrophes
        out = decoded if isinstance(decoded, str) else out.replace('"', "'")
    return WITHHELD[:limit]
