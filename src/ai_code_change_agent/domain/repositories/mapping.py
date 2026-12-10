"""Keyword to repository mappings and the resolution of one Story's keywords.

Operations maintain one item per keyword. A mapping only NAMES a repository: authorisation is
the live check with the owner's credential, on every run. Resolution is all or nothing.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ai_code_change_agent.domain.repositories.declaration import normalise_keyword
from ai_code_change_agent.domain.repositories.selection import (
    RepositoryReference,
    RepositorySelectionError,
    valid_name,
    valid_owner,
)

KEYWORD_UNKNOWN = "repository_keyword_unknown"
MAPPING_DISABLED = "repository_mapping_disabled"
MAPPING_INVALID = "repository_mapping_invalid"

MAX_ROLE_CHARS = 100
MAX_DESCRIPTION_CHARS = 500


def _text(value: Any, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise RepositorySelectionError(MAPPING_INVALID)
    if not value.strip().isprintable():
        raise RepositorySelectionError(MAPPING_INVALID)
    return value.strip()


def _reference(value: Any) -> RepositoryReference:
    """Exactly `owner/repo`: no URL, no surrounding punctuation, no extra segment."""
    if isinstance(value, str):
        owner, _, name = value.partition("/")
        if valid_owner(owner) and valid_name(name):
            return RepositoryReference(owner, name)
    raise RepositorySelectionError(MAPPING_INVALID)


@dataclass(frozen=True)
class RepositoryMapping:
    keyword: str
    repository: str
    description: str
    role: str
    enabled: bool

    def __post_init__(self) -> None:
        if normalise_keyword(self.keyword) != self.keyword or not isinstance(self.enabled, bool):
            raise RepositorySelectionError(MAPPING_INVALID)
        _reference(self.repository)
        _text(self.description, MAX_DESCRIPTION_CHARS)
        _text(self.role, MAX_ROLE_CHARS)

    @classmethod
    def from_item(cls, item: Mapping[str, Any]) -> "RepositoryMapping":
        """A stored item; a missing or unusable attribute is `MAPPING_INVALID`."""
        keyword = item.get("keyword")
        if not isinstance(keyword, str):
            raise RepositorySelectionError(MAPPING_INVALID)
        return cls(
            keyword=keyword,
            repository=item.get("repository"),  # type: ignore[arg-type]  # validated
            description=item.get("description"),  # type: ignore[arg-type]
            role=item.get("role"),  # type: ignore[arg-type]
            enabled=item.get("enabled"),  # type: ignore[arg-type]
        )


@dataclass(frozen=True)
class MappedRepository:
    """One repository of a Story, with every declared keyword that named it. `description` and
    `role` are those of the first such keyword."""

    repository: str
    keywords: tuple[str, ...]
    description: str
    role: str

    @property
    def reference(self) -> RepositoryReference:
        return _reference(self.repository)


@dataclass(frozen=True)
class RepositoryResolution:
    """The snapshot stored once on the request: what the Summary declared and what it meant."""

    summary: str
    keywords: tuple[str, ...]
    repositories: tuple[MappedRepository, ...]
    resolved_at: str

    def as_document(self) -> dict[str, Any]:
        return {
            "status": "RESOLVED",
            "summary": self.summary,
            "keywords": list(self.keywords),
            "repositories": [
                {
                    "repository": r.repository,
                    "keywords": list(r.keywords),
                    "description": r.description,
                    "role": r.role,
                }
                for r in self.repositories
            ],
            "resolved_at": self.resolved_at,
        }

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> "RepositoryResolution":
        """A stored snapshot; a damaged one is `MAPPING_INVALID`, never re-resolved."""
        try:
            return cls._decode(document)
        except (KeyError, TypeError) as exc:
            raise RepositorySelectionError(MAPPING_INVALID, "stored snapshot") from exc

    @classmethod
    def _decode(cls, document: Mapping[str, Any]) -> "RepositoryResolution":
        return cls(
            summary=str(document["summary"]),
            keywords=tuple(str(k) for k in document["keywords"]),
            repositories=tuple(
                MappedRepository(
                    repository=str(r["repository"]),
                    keywords=tuple(str(k) for k in r["keywords"]),
                    description=str(r["description"]),
                    role=str(r["role"]),
                )
                for r in document["repositories"]
            ),
            resolved_at=str(document["resolved_at"]),
        )


def map_keywords(
    keywords: Sequence[str], items: Mapping[str, Mapping[str, Any]]
) -> tuple[MappedRepository, ...]:
    """The repositories of `keywords`, in declared order, one per repository (compared
    case-insensitively). Any unknown, unusable or disabled keyword refuses them all."""
    unknown = [k for k in keywords if k not in items]
    if unknown:
        raise RepositorySelectionError(KEYWORD_UNKNOWN, ", ".join(unknown))
    mappings: list[RepositoryMapping] = []
    invalid: list[str] = []
    for keyword in keywords:
        try:
            mappings.append(RepositoryMapping.from_item(items[keyword]))
        except RepositorySelectionError:
            invalid.append(keyword)
    if invalid:
        raise RepositorySelectionError(MAPPING_INVALID, ", ".join(invalid))
    disabled = [m.keyword for m in mappings if not m.enabled]
    if disabled:
        raise RepositorySelectionError(MAPPING_DISABLED, ", ".join(disabled))
    found: dict[str, MappedRepository] = {}
    for mapping in mappings:
        key = _reference(mapping.repository).key
        known = found.get(key)
        found[key] = MappedRepository(
            repository=known.repository if known else mapping.repository,
            keywords=(*(known.keywords if known else ()), mapping.keyword),
            description=known.description if known else mapping.description.strip(),
            role=known.role if known else mapping.role.strip(),
        )
    return tuple(found.values())
