"""The repository mapping table: partition key `keyword`, one item per keyword.

The worker only reads. Operators write through `ai-code-change mappings`: a create never
overwrites, an update changes only the named attributes of an existing item.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from ai_code_change_agent.domain.repositories.mapping import RepositoryMapping
from ai_code_change_agent.persistence.dynamodb.errors import Item
from ai_code_change_agent.persistence.dynamodb.table import Table

_UPDATABLE = frozenset({"repository", "description", "role", "enabled"})


class MappingExistsError(Exception):
    pass


class MappingNotFoundError(Exception):
    pass


@dataclass(frozen=True)
class _MappingKey:
    keyword: str

    def as_dict(self) -> dict[str, str]:
        return {"keyword": self.keyword}


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")  # also the update lock


class DynamoRepositoryMappingStore:
    def __init__(self, table: Table, *, now: Callable[[], str] = _now) -> None:
        self._table = table
        self._now = now

    async def get_many(self, keywords: Sequence[str]) -> dict[str, Item]:
        """The stored items of `keywords` that exist, by keyword."""
        wanted = [_MappingKey(k).as_dict() for k in dict.fromkeys(keywords)]
        items = await self._table.batch_get_items(wanted)
        return {str(item["keyword"]): item for item in items}

    async def create(self, mapping: RepositoryMapping) -> None:
        now = self._now()
        await self._table.put(
            {
                "keyword": mapping.keyword,
                "repository": mapping.repository,
                "description": mapping.description,
                "role": mapping.role,
                "enabled": mapping.enabled,
                "created_at": now,
                "updated_at": now,
            },
            condition="attribute_not_exists(#k)",
            names={"#k": "keyword"},
            on_failed=MappingExistsError(mapping.keyword),
        )

    async def update(self, keyword: str, /, **changes: Any) -> RepositoryMapping:
        """Change the named attributes. The resulting item is validated before it is written, and
        the write is refused when the item changed in between."""
        if not changes or set(changes) - _UPDATABLE:
            raise ValueError("update needs repository, description, role or enabled")
        current = (await self.get_many([keyword])).get(keyword)
        if current is None:
            raise MappingNotFoundError(keyword)
        merged = RepositoryMapping.from_item({**current, **changes})
        names = {f"#{name}": name for name in (*changes, "updated_at")}
        values: dict[str, Any] = {f":{name}": value for name, value in changes.items()}
        values[":updated_at"] = self._now()
        expression = "SET " + ", ".join(f"{alias} = :{alias[1:]}" for alias in names)
        seen = current.get("updated_at")
        unchanged = "attribute_not_exists(#updated_at)"
        if seen is not None:
            unchanged, values[":seen"] = "#updated_at = :seen", seen
        condition = f"attribute_exists(#keyword) AND {unchanged}"  # never recreates a deleted one
        names["#keyword"] = "keyword"
        await self._table.update(
            _MappingKey(keyword),  # type: ignore[arg-type]  # same `as_dict` contract as Key
            update=expression,
            condition=condition,
            names=names,
            values=values,
            on_failed=MappingExistsError("changed concurrently; retry"),
            return_values="NONE",
        )
        return merged

    async def list_all(self) -> list[Item]:
        return sorted(await self._table.scan(), key=lambda item: str(item.get("keyword")))
