"""`ai-code-change mappings`: maintain the keyword to repository table.

A mapping names a repository; it does not grant access to it. The worker still authorises every
repository live with the owner's GitHub token.
"""

import argparse
import asyncio
import json
from collections.abc import Callable
from typing import TextIO

from pydantic import ValidationError

from ai_code_change_agent.composition import build_repository_mappings
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.domain.repositories.declaration import normalise_keyword
from ai_code_change_agent.domain.repositories.mapping import RepositoryMapping
from ai_code_change_agent.domain.repositories.selection import RepositorySelectionError
from ai_code_change_agent.integrations.aws import AwsClients
from ai_code_change_agent.persistence.dynamodb import PersistenceError
from ai_code_change_agent.persistence.dynamodb.repository_mapping_store import (
    DynamoRepositoryMappingStore,
    MappingExistsError,
    MappingNotFoundError,
)

_COLUMNS = ("keyword", "repository", "enabled", "role", "description")


def _default_store() -> DynamoRepositoryMappingStore:
    settings = Settings()
    return build_repository_mappings(settings, AwsClients(settings))


def add_mappings_parser(top: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    parser = top.add_parser("mappings", help="maintain the keyword to repository mappings")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="every mapping")
    add = sub.add_parser("add", help="create a mapping (never overwrites one)")
    add.add_argument("keyword")
    add.add_argument("--repository", required=True, help="owner/repo")
    add.add_argument("--role", required=True, help="short role, for example 'Billing backend'")
    add.add_argument("--description", required=True, help="what the repository is responsible for")
    update = sub.add_parser("update", help="change fields of an existing mapping")
    update.add_argument("keyword")
    update.add_argument("--repository")
    update.add_argument("--role")
    update.add_argument("--description")
    for name in ("enable", "disable"):
        sub.add_parser(name, help=f"{name} a mapping").add_argument("keyword")


async def _run(args: argparse.Namespace, store: DynamoRepositoryMappingStore, out: TextIO) -> None:
    if args.command == "list":
        items = [{k: item.get(k) for k in _COLUMNS} for item in await store.list_all()]
        if args.json:
            out.write(json.dumps(items) + "\n")
            return
        for item in items:
            out.write("\t".join(str(item[k]) for k in _COLUMNS) + "\n")
        return
    keyword = normalise_keyword(args.keyword)
    if args.command == "add":
        await store.create(
            RepositoryMapping(keyword, args.repository, args.description, args.role, True)
        )
    elif args.command == "update":
        changes = {
            name: value
            for name in ("repository", "role", "description")
            if (value := getattr(args, name)) is not None
        }
        if not changes:
            raise ValueError("nothing to update: give --repository, --role or --description")
        await store.update(keyword, **changes)
    else:
        await store.update(keyword, enabled=args.command == "enable")
    out.write(f"{args.command}: {keyword}\n")


def run_mappings(
    args: argparse.Namespace,
    out: TextIO,
    err: TextIO,
    *,
    open_store: Callable[[], DynamoRepositoryMappingStore] = _default_store,
) -> int:
    try:
        asyncio.run(_run(args, open_store(), out))
    except MappingExistsError as exc:
        err.write(f"error: mapping exists or changed concurrently: {exc}\n")
    except MappingNotFoundError as exc:
        err.write(f"error: no mapping for keyword {exc}\n")
    except RepositorySelectionError as exc:
        err.write(f"error: {exc.code}\n")
    except ValidationError as exc:  # settings: the validator's message only, never the input
        err.write(f"error: settings: {exc.errors()[0].get('msg', 'invalid')}\n")
    except (ConfigurationError, ValueError) as exc:
        err.write(f"error: {exc}\n")
    except PersistenceError as exc:  # a fixed or AWS error code only
        err.write(f"error: storage: {exc}\n")
    else:
        return 0
    return 1
