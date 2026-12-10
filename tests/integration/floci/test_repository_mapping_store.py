from collections.abc import Iterator
from typing import Any

import pytest

from ai_code_change_agent.domain.repositories.mapping import RepositoryMapping
from ai_code_change_agent.domain.repositories.selection import RepositorySelectionError
from ai_code_change_agent.persistence.dynamodb import Table
from ai_code_change_agent.persistence.dynamodb.errors import PersistenceError, RetryPolicy
from ai_code_change_agent.persistence.dynamodb.repository_mapping_store import (
    DynamoRepositoryMappingStore,
    MappingExistsError,
    MappingNotFoundError,
)
from tests.support.dynamo import create_table, local_clients


@pytest.fixture
def table(floci: str) -> Iterator[Table]:
    client = local_clients(floci).dynamodb
    name = create_table(client, "acca-repository-mappings")
    yield Table(client, name)
    client.delete_table(TableName=name)


def mapping(keyword: str, repository: str = "acme/automation") -> RepositoryMapping:
    return RepositoryMapping(keyword, repository, "Scheduled work", "Automation backend", True)


async def test_get_many_returns_only_the_keywords_that_exist(table: Table) -> None:
    store = DynamoRepositoryMappingStore(table)
    await store.create(mapping("automation"))
    await store.create(mapping("billing", "acme/billing"))
    found = await store.get_many(["billing", "automation", "billing", "nothing"])
    assert {k: v["repository"] for k, v in found.items()} == {
        "automation": "acme/automation",
        "billing": "acme/billing",
    }


async def test_more_than_one_batch_of_keywords_is_read(table: Table) -> None:
    store = DynamoRepositoryMappingStore(table)
    keywords = [f"k{i}" for i in range(101)]
    for keyword in keywords:
        await store.create(mapping(keyword))
    assert len(await store.get_many(keywords)) == 101


async def test_create_never_overwrites(table: Table) -> None:
    store = DynamoRepositoryMappingStore(table)
    await store.create(mapping("automation"))
    with pytest.raises(MappingExistsError):
        await store.create(mapping("automation", "acme/other"))
    assert (await store.get_many(["automation"]))["automation"]["repository"] == "acme/automation"


async def test_update_changes_only_what_it_names(table: Table) -> None:
    times = iter(["2026-12-10T00:00:00Z", "2026-12-11T00:00:00Z"])
    store = DynamoRepositoryMappingStore(table, now=lambda: next(times))
    await store.create(mapping("automation"))
    await store.update("automation", enabled=False)
    stored = (await store.get_many(["automation"]))["automation"]
    assert stored["enabled"] is False
    assert stored["role"] == "Automation backend"
    assert stored["created_at"] == "2026-12-10T00:00:00Z"
    assert stored["updated_at"] == "2026-12-11T00:00:00Z"


async def test_an_update_never_recreates_a_mapping_deleted_in_between(table: Table) -> None:
    store = DynamoRepositoryMappingStore(table)
    await store.create(mapping("automation"))
    read = store.get_many

    async def read_then_delete(keywords: Any) -> Any:
        found = await read(keywords)
        table._client.delete_item(TableName=table.name, Key={"keyword": {"S": "automation"}})
        return found

    store.get_many = read_then_delete  # type: ignore[method-assign]
    with pytest.raises(MappingExistsError, match="changed concurrently"):
        await store.update("automation", enabled=False)
    assert await store.list_all() == []


async def test_two_updates_in_the_same_second_have_different_versions(table: Table) -> None:
    store = DynamoRepositoryMappingStore(table)
    await store.create(mapping("automation"))
    seen = []
    for enabled in (False, True):
        await store.update("automation", enabled=enabled)
        seen.append((await store.list_all())[0]["updated_at"])
    assert seen[0] != seen[1]


async def test_update_refuses_an_unknown_keyword_and_an_invalid_value(table: Table) -> None:
    store = DynamoRepositoryMappingStore(table)
    with pytest.raises(MappingNotFoundError):
        await store.update("automation", enabled=False)
    await store.create(mapping("automation"))
    with pytest.raises(RepositorySelectionError):
        await store.update("automation", repository="not a repository")
    with pytest.raises(ValueError, match="update needs"):
        await store.update("automation", keyword="other")
    assert (await store.list_all())[0]["repository"] == "acme/automation"


class Throttled:
    """BatchGetItem that leaves every key unprocessed `times` times, then answers."""

    def __init__(self, times: int) -> None:
        self.times, self.calls = times, 0

    def batch_get_item(self, RequestItems: dict[str, Any]) -> dict[str, Any]:  # noqa: N803
        self.calls += 1
        if self.calls <= self.times:
            return {"UnprocessedKeys": RequestItems}
        return {"Responses": {"t": [{"keyword": {"S": "automation"}}]}}


async def _no_sleep(_: float) -> None:
    return None


async def test_unprocessed_keys_are_retried() -> None:
    client = Throttled(times=2)
    store = DynamoRepositoryMappingStore(Table(client, "t", retry=RetryPolicy(sleep=_no_sleep)))
    assert list(await store.get_many(["automation"])) == ["automation"]
    assert client.calls == 3


async def test_unprocessed_keys_stop_at_the_attempt_limit() -> None:
    client = Throttled(times=99)
    retry = RetryPolicy(attempts=3, sleep=_no_sleep)
    store = DynamoRepositoryMappingStore(Table(client, "t", retry=retry))
    with pytest.raises(PersistenceError, match="batch_get_unprocessed_keys"):
        await store.get_many(["automation"])
    assert client.calls == 3
