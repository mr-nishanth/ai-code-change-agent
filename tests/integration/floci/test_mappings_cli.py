"""`ai-code-change mappings` over a real mapping table on Floci."""

import io
import json
from collections.abc import Iterator

import pytest

from ai_code_change_agent.cli.main import build_parser
from ai_code_change_agent.cli.mappings import run_mappings
from ai_code_change_agent.persistence.dynamodb import Table
from ai_code_change_agent.persistence.dynamodb.repository_mapping_store import (
    DynamoRepositoryMappingStore,
)
from tests.support.dynamo import create_table, local_clients


@pytest.fixture
def table(floci: str) -> Iterator[Table]:
    client = local_clients(floci).dynamodb
    name = create_table(client, "acca-repository-mappings")
    yield Table(client, name)
    client.delete_table(TableName=name)


def run(table: Table, *argv: str) -> tuple[int, str, str]:
    args = build_parser().parse_args(list(argv))
    out, err = io.StringIO(), io.StringIO()
    code = run_mappings(args, out, err, open_store=lambda: DynamoRepositoryMappingStore(table))
    return code, out.getvalue(), err.getvalue()


def listed(table: Table) -> list[dict[str, object]]:
    code, out, err = run(table, "--json", "mappings", "list")
    assert code == 0, err
    items: list[dict[str, object]] = json.loads(out)
    return items


ADD = ("mappings", "add", "Billing", "--repository", "acme/billing", "--role", "Billing backend",
       "--description", "Invoices and payments")  # fmt: skip


def test_add_list_update_disable_and_enable(table: Table) -> None:
    assert run(table, *ADD)[:2] == (0, "add: billing\n")
    assert listed(table) == [
        {
            "keyword": "billing",
            "repository": "acme/billing",
            "enabled": True,
            "role": "Billing backend",
            "description": "Invoices and payments",
        }
    ]
    code, out, _ = run(table, "mappings", "list")
    assert code == 0
    assert out == "billing\tacme/billing\tTrue\tBilling backend\tInvoices and payments\n"
    assert run(table, "mappings", "update", "billing", "--repository", "acme/billing-v2")[0] == 0
    assert run(table, "mappings", "disable", "billing")[:2] == (0, "disable: billing\n")
    (item,) = listed(table)
    assert item["repository"] == "acme/billing-v2" and item["enabled"] is False
    assert item["role"] == "Billing backend"
    assert run(table, "mappings", "enable", "billing")[0] == 0
    assert listed(table)[0]["enabled"] is True


def test_a_second_add_fails_and_keeps_the_first(table: Table) -> None:
    assert run(table, *ADD)[0] == 0
    code, out, err = run(table, *ADD[:4], "acme/other", *ADD[5:])
    assert code == 1 and out == "" and "mapping exists" in err
    assert listed(table)[0]["repository"] == "acme/billing"


@pytest.mark.parametrize("repository", ["billing", "https://github.com/acme/billing", "a/b/c"])
def test_an_invalid_repository_is_never_stored(table: Table, repository: str) -> None:
    code, _, err = run(table, *ADD[:4], repository, *ADD[5:])
    assert code == 1 and "repository_mapping_invalid" in err
    assert listed(table) == []
    assert run(table, *ADD)[0] == 0
    code, _, err = run(table, "mappings", "update", "billing", "--repository", repository)
    assert code == 1 and "repository_mapping_invalid" in err
    assert listed(table)[0]["repository"] == "acme/billing"


@pytest.mark.parametrize(
    "argv",
    [("update", "nothing", "--role", "x"), ("disable", "nothing"), ("enable", "nothing")],
)
def test_an_unknown_keyword_fails_and_creates_nothing(table: Table, argv: tuple[str, ...]) -> None:
    code, _, err = run(table, "mappings", *argv)
    assert code == 1 and "no mapping for keyword nothing" in err
    assert listed(table) == []


def test_an_invalid_keyword_and_an_empty_update_are_refused(table: Table) -> None:
    code, _, err = run(table, "mappings", "disable", "not a keyword")
    assert code == 1 and "repository_keyword_invalid" in err
    code, _, err = run(table, "mappings", "update", "billing")
    assert code == 1 and "nothing to update" in err
