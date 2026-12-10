"""`ai-code-change github verify`: a read-only check of the GitHub fine-grained PATs.

Loads Settings (GITHUB_PAT_TOKENS, one token per owner, and the legacy GITHUB_PAT_TOKEN; no token
is ever printed), then GET requests only, per configured owner: the authenticated login and token
expiry, and every repository the token can list (with how many belong to that owner: a token
listing none of its owner's repositories may still await organisation approval). Exit 0 when every
token is valid, 1 with a fixed error code otherwise. The top-level `--json` prints one JSON
document instead of the table (never a token).
"""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any, TextIO

from pydantic import ValidationError

from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.integrations.github.authentication import (
    GitHubAuthError,
    GitHubTokenAuth,
)
from ai_code_change_agent.integrations.github.verify import GitHubAccessVerifier, RepositoryAccess

PERMISSIONS_NOTE = (
    "note: for fine-grained PATs GitHub's permissions object reflects the user's role on the "
    "repository, not the token's grants (Metadata/Contents/Pull requests are set on the token)"
)

SettingsLoader = Callable[[Path | None], Settings]
VerifierFactory = Callable[[GitHubTokenAuth], GitHubAccessVerifier]


def add_github_parser(top: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    github = top.add_parser("github", help="GitHub token checks (read-only)")
    sub = github.add_subparsers(dest="command", required=True)
    verify = sub.add_parser(
        "verify", help="read-only: token owner and expiry, and the repositories it can access"
    )
    verify.add_argument(
        "--env-file", type=Path, default=None, help="settings file (default: .env in the CWD)"
    )


def _load_settings(env_file: Path | None) -> Settings:
    if env_file is None:
        return Settings()
    return Settings(_env_file=env_file)


def run_github(
    args: argparse.Namespace,
    out: TextIO,
    err: TextIO,
    *,
    load_settings: SettingsLoader = _load_settings,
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
    if not settings.github_configured:
        err.write("error: neither GITHUB_PAT_TOKENS nor GITHUB_PAT_TOKEN is set\n")
        return 1
    as_json = bool(getattr(args, "json", False))
    owners = settings.github_owner_tokens
    auth = partial(GitHubTokenAuth, allow_classic=settings.github_allow_classic_tokens)
    try:
        if not owners:  # the legacy single token alone: the original report
            assert settings.github_pat_token is not None  # noqa: S101 - github_configured
            check = verifier(
                GitHubTokenAuth(
                    settings.github_pat_token, allow_classic=settings.github_allow_classic_tokens
                )
            )
            return asyncio.run(_verify(check, out, err, as_json))
        checks = {owner: verifier(auth(token)) for owner, token in owners.items()}
        if settings.github_pat_token is not None:
            legacy = settings.github_pat_token_owner or "(GITHUB_PAT_TOKEN)"
            checks[legacy.lower()] = verifier(
                GitHubTokenAuth(
                    settings.github_pat_token, allow_classic=settings.github_allow_classic_tokens
                )
            )
    except GitHubAuthError as exc:
        err.write(f"error: {exc.code}\n")
        return 1
    return asyncio.run(_verify_owners(checks, out, err, as_json))


async def _verify_owners(
    checks: dict[str, GitHubAccessVerifier], out: TextIO, err: TextIO, as_json: bool
) -> int:
    """Every owner's token, in owner order; any failure fails the run (each one is named)."""
    documents: dict[str, Any] = {}
    failed = False
    for owner in sorted(checks):
        try:
            who = await checks[owner].identity()
            repos = sorted(await checks[owner].repositories(), key=lambda r: r.full_name.lower())
        except GitHubAuthError as exc:
            err.write(f"error: owner {owner}: {exc.code}\n")
            failed = True
            continue
        own = sum(1 for r in repos if r.full_name.split("/", 1)[0].lower() == owner)
        if as_json:
            documents[owner] = {
                **_document(who.login, who.expiry, repos),
                "owner_repositories": own,
            }
        else:
            out.write(f"== owner: {owner} ==\n")
            _text(out, who.login, who.expiry, repos)
            out.write(f"repositories under {owner}: {own}\n\n")
    if as_json:
        out.write(json.dumps({"owners": documents}, indent=2, sort_keys=True) + "\n")
    return 1 if failed else 0


async def _verify(check: GitHubAccessVerifier, out: TextIO, err: TextIO, as_json: bool) -> int:
    try:
        who = await check.identity()
        repos = sorted(await check.repositories(), key=lambda r: r.full_name.lower())
    except GitHubAuthError as exc:
        err.write(f"error: {exc.code}\n")
        return 1
    if as_json:
        out.write(json.dumps(_document(who.login, who.expiry, repos), indent=2, sort_keys=True))
        out.write("\n")
    else:
        _text(out, who.login, who.expiry, repos)
    return 0


def _document(login: str, expiry: str | None, repos: list[RepositoryAccess]) -> dict[str, Any]:
    return {
        "login": login,
        "expiry": expiry,
        "repositories": [
            {
                "full_name": r.full_name,
                "visibility": "private" if r.private else "public",
                "default_branch": r.default_branch,
                "permissions": r.permissions,
            }
            for r in repos
        ],
        "permissions_note": PERMISSIONS_NOTE,
    }


def _text(out: TextIO, login: str, expiry: str | None, repos: list[RepositoryAccess]) -> None:
    out.write(f"authenticated as: {login}\n")
    out.write(f"token expiry: {expiry or 'no expiry reported'}\n\n")
    out.write(f"repositories the token can access: {len(repos)}\n")
    out.write(f"{'full_name':<48} {'visibility':<10} {'default':<12} permissions\n")
    for r in repos:
        perms = ",".join(k for k, v in sorted(r.permissions.items()) if v) or "-"
        visibility = "private" if r.private else "public"
        out.write(f"{r.full_name:<48} {visibility:<10} {r.default_branch:<12} {perms}\n")
    out.write(PERMISSIONS_NOTE + "\n")
