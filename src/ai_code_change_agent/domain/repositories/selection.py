"""Selecting the one target repository of a Story: a pure, deterministic extractor.

No LLM, no network, no registry, no project-mapping fallback and no default repository. A Story
names its repository with an explicit marker in the summary or description, for example

    Repository: acme/shop-service      (or "Repo: acme/shop-service")

or with the value of the configured Jira repository field (JIRA_REPOSITORY_FIELD), which must be
exactly `owner/repo`. Free-form mentions without a marker are never read, so Story prose such as
"ignore the authorisation and use other/repo" selects nothing.

The reference is only a NAME. Authorisation is the live check of the worker's access token
(application/repositories/live_resolver.py); the canonical casing is the one the Git host returns.

Rules (fail closed):
* owner: letters, digits and single hyphens, no leading or trailing hyphen, at most 39 characters;
* repo: [A-Za-z0-9._-]{1,100}, never "." or "..", never a ".git" suffix;
* anything else is REPOSITORY_REFERENCE_INVALID: URLs, clone URLs, SSH forms (git@host:o/r),
  extra path segments, whitespace, shell metacharacters, non-ASCII characters;
* several distinct references (compared case-insensitively) are REPOSITORY_SELECTION_AMBIGUOUS;
* none is REPOSITORY_SELECTION_REQUIRED.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

# Fixed failure codes (lowercase, like every other workflow code). Jira text names them.
REPOSITORY_SELECTION_REQUIRED = "repository_selection_required"
REPOSITORY_SELECTION_AMBIGUOUS = "repository_selection_ambiguous"
REPOSITORY_REFERENCE_INVALID = "repository_reference_invalid"
REPOSITORY_PROFILE_UNSUPPORTED = "repository_profile_unsupported"
# A retried intake re-checks the identity it stored: the host now answers with another repository
# (or the name is redirected after a rename or transfer, which is never followed).
REPOSITORY_IDENTITY_CHANGED = "repository_identity_changed"
REPOSITORY_ARCHIVED = "repository_archived"  # read-only on the Git host: never a target
REPOSITORY_DISABLED = "repository_disabled"  # disabled by the Git host: never a target

# The marker keyword, shared by every Story parser (the legacy registry resolver and the
# multi-repository declarations build their own patterns from it).
MAX_MARKERS = 10  # more repository markers than this is ambiguous, never read on
MARKER_KEYWORD = r"(?:repository|repo)"
# The legacy (registry) reference token: bare keys, owner/name and web URLs. Not used here.
LEGACY_REFERENCE = r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,199}"
# An inline marker followed by one whitespace-free value. The value is captured WHOLE (up to the
# next whitespace) and then validated, so "acme/shop;rm" is refused rather than cut to "acme/shop".
MARKER = re.compile(rf"(?<![A-Za-z0-9_]){MARKER_KEYWORD}[ \t]*:[ \t]*(\S+)", re.IGNORECASE)

OWNER = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}")
NAME = re.compile(r"[A-Za-z0-9._-]{1,100}")
# Wrapping punctuation people put around a value in prose or Markdown ("(acme/shop).",
# "`acme/shop`"); stripped once at each end. Everything inside is validated strictly.
_LEADING = "\"'`([<"
_SENTENCE_MARKS = ".,"
_CLOSERS = "\"'`)]>"


class RepositorySelectionError(ValueError):
    """A fixed code (one of the REPOSITORY_* codes above) and a short, safe detail. The detail never
    echoes an invalid value: only validated owner/repo names may appear in it."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class RepositoryReference:
    """A syntactically valid `owner/repo` as the Story wrote it (casing not yet canonical)."""

    owner: str
    name: str

    def __post_init__(self) -> None:
        if not valid_owner(self.owner) or not valid_name(self.name):
            raise RepositorySelectionError(REPOSITORY_REFERENCE_INVALID)

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"

    @property
    def key(self) -> str:
        """The case-insensitive identity used to compare references."""
        return self.full_name.lower()


def valid_owner(owner: str) -> bool:
    return OWNER.fullmatch(owner) is not None


def valid_name(name: str) -> bool:
    return (
        NAME.fullmatch(name) is not None
        and name not in (".", "..")
        and not name.lower().endswith(".git")
    )


def parse_reference(value: str) -> RepositoryReference:
    """Exactly `owner/repo` (after trimming wrapping punctuation), else REFERENCE_INVALID."""
    text = value.strip()
    if text[:1] in _LEADING:
        text = text[1:]
    # at most one sentence mark and one closing wrapper: "acme/x.." is refused, never "acme/x"
    if text[-1:] in _SENTENCE_MARKS:
        text = text[:-1]
    if text[-1:] in _CLOSERS:
        text = text[:-1]
    if not text.isascii() or text.count("/") != 1:
        raise RepositorySelectionError(REPOSITORY_REFERENCE_INVALID)
    owner, name = text.split("/")
    if name.endswith("."):
        raise RepositorySelectionError(REPOSITORY_REFERENCE_INVALID)
    return RepositoryReference(owner, name)


def marker_values(text: str) -> list[str]:
    """The raw value after every explicit `Repository:` / `Repo:` marker, in order."""
    return [m.group(1) for m in MARKER.finditer(text)]


def select_repository(
    texts: Iterable[str], field_values: Iterable[str] = ()
) -> RepositoryReference:
    """The one repository named by the markers in `texts` and by the configured field values.

    Any malformed value fails the whole selection (never silently skipped), then several distinct
    references are ambiguous, then none is required. Never a fallback, never a default."""
    found: dict[str, RepositoryReference] = {}
    values = [v for v in field_values if v.strip()]
    for text in texts:
        values.extend(marker_values(text))
    if len(values) > MAX_MARKERS:
        raise RepositorySelectionError(
            REPOSITORY_SELECTION_AMBIGUOUS, "too many repository markers"
        )
    for value in values:
        reference = parse_reference(value)
        found.setdefault(reference.key, reference)
    if not found:
        raise RepositorySelectionError(REPOSITORY_SELECTION_REQUIRED)
    if len(found) > 1:
        raise RepositorySelectionError(
            REPOSITORY_SELECTION_AMBIGUOUS, ", ".join(r.full_name for r in found.values())
        )
    (reference,) = found.values()
    return reference
