"""Repository mapping doubles: an in-memory mapping table and the Summary that declares a
repository through it."""

import re
from collections.abc import Mapping, Sequence
from typing import Any


def keyword_for(reference: str) -> str:
    """The test keyword of `owner/repo` (`acme/shop-service` is `acme-shop-service`)."""
    return re.sub(r"[^a-z0-9_]+", "-", reference.lower()).strip("-_")[:64]


def summary_for(*references: str, title: str = "Say goodbye") -> str:
    """`[keyword, ...] title`; no references is a Summary without a declaration."""
    if not references:
        return title
    return f"[{', '.join(keyword_for(r) for r in references)}] {title}"


def mapping_item(keyword: str, repository: str, **overrides: Any) -> dict[str, Any]:
    return {
        "keyword": keyword,
        "repository": repository,
        "description": f"What {keyword} is responsible for",
        "role": f"{keyword} service",
        "enabled": True,
        **overrides,
    }


class FakeMappings:
    """A RepositoryMappingReader built from `{keyword: "owner/repo"}`; records every read."""

    def __init__(self, mappings: Mapping[str, str] | None = None) -> None:
        self.items = {k: mapping_item(k, r) for k, r in (mappings or {}).items()}
        self.calls: list[tuple[str, ...]] = []

    @classmethod
    def of(cls, *references: str) -> "FakeMappings":
        """One mapping per reference, under `keyword_for` it."""
        return cls({keyword_for(r): r for r in references})

    async def get_many(self, keywords: Sequence[str]) -> dict[str, dict[str, Any]]:
        self.calls.append(tuple(keywords))
        return {k: dict(self.items[k]) for k in keywords if k in self.items}
