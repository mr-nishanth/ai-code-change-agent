"""`ai-code-change github verify`: a read-only check of the GitHub fine-grained PAT.

Loads Settings (the token from GITHUB_PAT_TOKEN; it is never printed), then GET requests only:
the authenticated login and token expiry, every repository the token can list, and whether it
can read each repository of the local registry (skipped with a message when DynamoDB is not
reachable). Exit 0 when the token is valid, 1 with a fixed error code otherwise.
"""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from pydantic import ValidationError

from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.integrations.github.authentication import (
    GitHubAuthError,
    GitHubTokenAuth,
)
from ai_code_change_agent.integrations.github.references import PROVIDER_KEY
from ai_code_change_agent.integrations.github.verify import GitHubAccessVerifier

PERMISSIONS_NOTE = (
    "note: for fine-grained PATs GitHub's permissions object reflects the user's role on the "
    "repository, not the token's grants (Metadata/Contents/Pull requests are set on the token)"
)


@dataclass(frozen=True)
class RegistryEntry:
    key: str
    owner: str
    name: str
    status: str


SettingsLoader = Callable[[Path | None], Settings]
RegistryLoader = Callable[[Settings], Awaitable[list[RegistryEntry]]]
VerifierFactory = Callable[[GitHubTokenAuth], GitHubAccessVerifier]


def add_github_parser(top: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    github = top.add_parser("github", help="GitHub token checks (read-only)")
    sub = github.add_subparsers(dest="command", required=True)
    verify = sub.add_parser(
        "verify",
        help="read-only: token owner and expiry, repositories it can access, registry access",
    )
    verify.add_argument(
        "--env-file", type=Path, default=None, help="settings file (default: .env in the CWD)"
    )


def _load_settings(env_file: Path | None) -> Settings:
    if env_file is None:
        return Settings()
    return Settings(_env_file=env_file)


async def _registry_entries(settings: Settings) -> list[RegistryEntry]:
    from ai_code_change_agent.cli.stores import CliStores

    repos = await CliStores(settings).registry_service().list_repositories()
    return [
        RegistryEntry(r.repository_key, r.owner, r.name, str(r.status))
        for r in repos
        if r.git_provider == PROVIDER_KEY
    ]


def run_github(
    args: argparse.Namespace,
    out: TextIO,
    err: TextIO,
    *,
    load_settings: SettingsLoader = _load_settings,
    load_registry: RegistryLoader = _registry_entries,
    verifier: VerifierFactory = lambda auth: GitHubAccessVerifier(auth=auth),
) -> int:
    try:
        settings = load_settings(args.env_file)
    except ValidationError as exc:
        # Only the validator's own message: never the input (hide_input_in_errors as well).
        err.write(f"error: settings: {exc.errors()[0].get('msg', 'invalid')}\n")
        return 1
    except (ConfigurationError, ValueError) as exc:
        err.write(f"error: settings: {str(exc).splitlines()[0]}\n")
        return 1
    if settings.github_pat_token is None:
        err.write("error: GITHUB_PAT_TOKEN is not set\n")
        return 1
    try:
        check = verifier(GitHubTokenAuth(settings.github_pat_token))
    except GitHubAuthError as exc:
        err.write(f"error: {exc.code}\n")
        return 1
    return asyncio.run(_verify(check, settings, load_registry, out, err))


async def _verify(
    check: GitHubAccessVerifier,
    settings: Settings,
    load_registry: RegistryLoader,
    out: TextIO,
    err: TextIO,
) -> int:
    try:
        who = await check.identity()
        out.write(f"authenticated as: {who.login}\n")
        out.write(f"token expiry: {who.expiry or 'no expiry reported'}\n\n")
        repos = await check.repositories()
        out.write(f"repositories the token can access: {len(repos)}\n")
        out.write(f"{'full_name':<48} {'visibility':<10} {'default':<12} permissions\n")
        for r in sorted(repos, key=lambda r: r.full_name.lower()):
            perms = ",".join(k for k, v in sorted(r.permissions.items()) if v) or "-"
            visibility = "private" if r.private else "public"
            out.write(f"{r.full_name:<48} {visibility:<10} {r.default_branch:<12} {perms}\n")
        out.write(PERMISSIONS_NOTE + "\n\n")
        try:
            entries = await load_registry(settings)
        except Exception as exc:  # any storage failure only skips this section
            out.write(f"registry: skipped, not reachable ({type(exc).__name__})\n")
            return 0
        if not entries:
            out.write("registry: no GitHub repositories registered\n")
            return 0
        reads = await check.can_read([(e.owner, e.name) for e in entries])
        out.write(f"{'registry key':<28} {'repository':<48} {'status':<9} read\n")
        for entry, read in zip(entries, reads, strict=True):
            verdict = "yes (200)" if read.readable else f"no ({read.status})"
            name = f"{entry.owner}/{entry.name}"
            out.write(f"{entry.key:<28} {name:<48} {entry.status:<9} {verdict}\n")
    except GitHubAuthError as exc:
        err.write(f"error: {exc.code}\n")
        return 1
    return 0
