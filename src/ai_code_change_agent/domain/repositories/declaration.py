"""The repository declaration of a Jira Summary: `[automation, billing] Migrate the workflow`.

Only the leading bracket group is read, and it only names KEYWORDS: the mapping table turns them
into repositories (domain/repositories/mapping.py). Brackets later in the Summary are task text.
Nothing else in the Story ever selects a repository (ADR-023).
"""

import re

from ai_code_change_agent.domain.repositories.selection import RepositorySelectionError

DECLARATION_MISSING = "repository_declaration_missing"
DECLARATION_MALFORMED = "repository_declaration_malformed"
DECLARATION_AMBIGUOUS = "repository_declaration_ambiguous"
KEYWORD_EMPTY = "repository_keyword_empty"
KEYWORD_INVALID = "repository_keyword_invalid"
KEYWORD_LIMIT = "repository_keyword_limit"

MAX_KEYWORDS = 20  # far above ACCA_MULTI_REPO_MAX_REPOSITORIES; the coordinator caps further
KEYWORD = re.compile(r"[a-z0-9](?:[a-z0-9_-]{0,62}[a-z0-9])?")


def normalise_keyword(value: str) -> str:
    """Trimmed and lowercased, or `KEYWORD_EMPTY` / `KEYWORD_INVALID`. Non-ASCII is refused before
    lowercasing, so a look-alike letter never turns into an ASCII keyword."""
    keyword = value.strip()
    if not keyword:
        raise RepositorySelectionError(KEYWORD_EMPTY)
    if not keyword.isascii() or not KEYWORD.fullmatch(keyword.lower()):
        raise RepositorySelectionError(KEYWORD_INVALID)
    return keyword.lower()


def parse_declaration(summary: str) -> tuple[str, ...]:
    """The declared keywords, deduplicated in first-seen order."""
    text = summary.strip()
    if not text.startswith("["):
        raise RepositorySelectionError(DECLARATION_MISSING)
    end = text.find("]")
    if end < 0 or "[" in text[1:end]:
        raise RepositorySelectionError(DECLARATION_MALFORMED)
    rest = text[end + 1 :].lstrip()
    if rest.startswith("]"):
        raise RepositorySelectionError(DECLARATION_MALFORMED)
    if rest.startswith("["):  # a second group right after the first competes with it
        closed = "]" in rest
        raise RepositorySelectionError(DECLARATION_AMBIGUOUS if closed else DECLARATION_MALFORMED)
    keywords = dict.fromkeys(normalise_keyword(part) for part in text[1:end].split(","))
    if len(keywords) > MAX_KEYWORDS:
        raise RepositorySelectionError(KEYWORD_LIMIT)
    return tuple(keywords)
