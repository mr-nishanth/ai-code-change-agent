"""A Story's repositories from its Summary declaration and the mapping table, all or nothing."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any, Protocol

from ai_code_change_agent.domain.changes.multirepo import RepositoryDeclaration, declarations_for
from ai_code_change_agent.domain.repositories.declaration import parse_declaration
from ai_code_change_agent.domain.repositories.mapping import RepositoryResolution, map_keywords

MAX_SUMMARY_CHARS = 255  # Jira's own limit for a summary


class RepositoryMappingReader(Protocol):
    async def get_many(self, keywords: Sequence[str]) -> Mapping[str, Mapping[str, Any]]: ...


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


async def resolve_summary(
    summary: str | None,
    mappings: RepositoryMappingReader,
    *,
    now: Callable[[], str] = _now,
) -> RepositoryResolution:
    """Raises RepositorySelectionError for a bad declaration or an unusable mapping; a storage
    failure propagates unchanged (the job is retried)."""
    text = summary or ""
    keywords = parse_declaration(text)
    repositories = map_keywords(keywords, await mappings.get_many(keywords))
    return RepositoryResolution(text[:MAX_SUMMARY_CHARS], keywords, repositories, now())


def declarations_of(resolution: RepositoryResolution, text: str) -> list[RepositoryDeclaration]:
    """Multi-repository declarations in declared order. The description's annotations come first;
    the mapping's role and description fill what they leave out."""
    found = declarations_for([r.repository for r in resolution.repositories], text)
    return [
        replace(
            declaration,
            role=declaration.role or mapped.role,
            responsibility=declaration.responsibility or mapped.description,
        )
        for declaration, mapped in zip(found, resolution.repositories, strict=True)
    ]
