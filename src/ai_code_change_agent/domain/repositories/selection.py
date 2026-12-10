"""Repository references: strict `owner/repo` names and the fixed selection failure codes.

A Story selects repositories only through its Summary's `[keyword, ...]` declaration and the
mapping table (declaration.py, mapping.py; ADR-023). No LLM, no network, no default repository.

The reference is only a NAME. Authorisation is the live check with the owner's credential
(application/repositories/live_resolver.py); the canonical casing is the one the Git host returns.

Rules (fail closed, each with a fixed code):
* owner: letters, digits and single hyphens, no leading or trailing hyphen, at most 39 characters;
* repo: [A-Za-z0-9._-]{1,100}, never "." or "..", never a ".git" suffix;
* anything else is REPOSITORY_REFERENCE_INVALID: URLs, clone URLs, SSH forms (git@host:o/r),
  extra path segments, other separators, whitespace inside, non-ASCII characters;
* the same repository twice (compared case-insensitively) is REPOSITORY_REFERENCE_DUPLICATE.
"""

import re
from collections.abc import Sequence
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

# The keyword of the description's per-repository annotation blocks (Role, Depends on...). The
# annotations never select a repository (domain/changes/multirepo.py).
MARKER_KEYWORD = r"(?:repository|repo)"
REPOSITORY_REFERENCE_DUPLICATE = "repository_reference_duplicate"
MAX_REFERENCES = 50  # far above ACCA_MULTI_REPO_MAX_REPOSITORIES; the coordinator caps further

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


def select_references(values: Sequence[str]) -> tuple[RepositoryReference, ...]:
    """Every value as exactly one repository (surrounding whitespace only is ignored; no wrapping
    punctuation, URL or other separator is repaired), in order, or a RepositorySelectionError.
    Any malformed value fails the whole selection; a repository named twice (case-insensitively)
    is a duplicate."""
    if not values:
        raise RepositorySelectionError(REPOSITORY_SELECTION_REQUIRED)
    if len(values) > MAX_REFERENCES:
        raise RepositorySelectionError(REPOSITORY_SELECTION_AMBIGUOUS, "too many repositories")
    found: dict[str, RepositoryReference] = {}
    for value in values:
        text = value.strip()
        if not text.isascii() or text.count("/") != 1 or text.endswith("."):
            raise RepositorySelectionError(REPOSITORY_REFERENCE_INVALID)
        reference = RepositoryReference(*text.split("/"))
        if reference.key in found:
            raise RepositorySelectionError(REPOSITORY_REFERENCE_DUPLICATE, reference.full_name)
        found[reference.key] = reference
    return tuple(found.values())
