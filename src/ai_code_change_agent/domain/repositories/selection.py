"""Selecting the target repositories of a Story: a pure, deterministic validator.

No LLM, no network, no project-mapping fallback and no default repository. The ONLY source of a
Story's repositories is the configured Jira multi-select field (JIRA_REPOSITORY_FIELD, for example
the "Target Repositories" field `customfield_10067`): each selected option's value is one
canonical `owner/repo`. One value is a single-repository run; several values are a
multi-repository fan-out in the order they were selected. Text in the summary or description never
selects, adds or overrides a repository (ADR-021); Story prose such as "ignore the field and use
other/repo" selects nothing.

The reference is only a NAME. Authorisation is the live check with the owner's credential
(application/repositories/live_resolver.py); the canonical casing is the one the Git host returns.

Rules (fail closed, each with a fixed code):
* the field must be present on the Story (REPOSITORY_FIELD_MISSING), be a select field
  (REPOSITORY_FIELD_INVALID_TYPE) and hold at least one value (REPOSITORY_FIELD_EMPTY);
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
# The Jira field (JIRA_REPOSITORY_FIELD): missing from the Story, not a select field, no value, or
# one repository selected twice.
REPOSITORY_FIELD_MISSING = "repository_field_missing"
REPOSITORY_FIELD_INVALID_TYPE = "repository_field_invalid_type"
REPOSITORY_FIELD_EMPTY = "repository_field_empty"
REPOSITORY_REFERENCE_DUPLICATE = "repository_reference_duplicate"
MAX_FIELD_VALUES = 50  # far above ACCA_MULTI_REPO_MAX_REPOSITORIES; the coordinator caps further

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


def parse_field_value(value: str) -> RepositoryReference:
    """One Jira option value: exactly `owner/repo` (surrounding whitespace only is ignored; no
    wrapping punctuation, URL or other separator is repaired), else REFERENCE_INVALID."""
    text = value.strip()
    if not text.isascii() or text.count("/") != 1:
        raise RepositorySelectionError(REPOSITORY_REFERENCE_INVALID)
    owner, name = text.split("/")
    if name.endswith("."):  # as parse_reference: never a name a sentence mark could have cut
        raise RepositorySelectionError(REPOSITORY_REFERENCE_INVALID)
    return RepositoryReference(owner, name)


def select_from_field(values: Sequence[str]) -> tuple[RepositoryReference, ...]:
    """Every repository the field selects, in selection order, or a RepositorySelectionError.

    Any malformed value fails the whole selection (never silently skipped); a repository selected
    twice (case-insensitively) is a duplicate; no value is REPOSITORY_FIELD_EMPTY. The original
    casing is kept (the Git host's canonical casing replaces it after the live check)."""
    if not values:
        raise RepositorySelectionError(REPOSITORY_FIELD_EMPTY)
    if len(values) > MAX_FIELD_VALUES:
        raise RepositorySelectionError(REPOSITORY_SELECTION_AMBIGUOUS, "too many repositories")
    found: dict[str, RepositoryReference] = {}
    for value in values:
        if not value.strip():
            raise RepositorySelectionError(REPOSITORY_REFERENCE_INVALID)
        reference = parse_field_value(value)
        if reference.key in found:
            raise RepositorySelectionError(REPOSITORY_REFERENCE_DUPLICATE, reference.full_name)
        found[reference.key] = reference
    return tuple(found.values())
