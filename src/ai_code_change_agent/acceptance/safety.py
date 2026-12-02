"""G01: this checkout and this process are local, and delivery is off."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from ai_code_change_agent.acceptance.model import (
    LOCAL_ENDPOINT,
    AcceptanceError,
    GitInfo,
)
from ai_code_change_agent.acceptance.runner import guard_argv
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.integrations.aws.clients import (
    LOCAL_ACCESS_KEY_ID,
    LOCAL_SECRET_ACCESS_KEY,
    AwsClients,
)

_BACKUPS = "acca-backups"  # the backup copies' directory name, beside the primary checkout
Loader = Callable[[], Settings]
CredentialCheck = Callable[[Settings], bool]


@dataclass(frozen=True)
class Safety:
    local_only: bool
    may_run_suite: bool
    may_run_static: bool
    may_write_report: bool
    reason: str | None
    endpoint: str | None
    app_env: str
    branch: str
    commit: str
    delivery_enabled: bool
    pr_create_enabled: bool
    jira_reporting_enabled: bool
    dummy_credentials: bool


def read_git(root: Path) -> GitInfo:
    branch = _git(root, ["branch", "--show-current"]).strip()
    commit = _git(root, ["rev-parse", "HEAD"]).strip()
    porcelain = _git(root, ["status", "--porcelain"])
    listing = _git(root, ["worktree", "list", "--porcelain"])
    primary = _primary(listing)
    return GitInfo(branch, commit, porcelain, primary)


def credentials_are_dummy(settings: Settings) -> bool:
    """True when the session is the Floci dummy key. No network call."""
    if settings.aws_endpoint_url != LOCAL_ENDPOINT:
        return False
    aws = AwsClients(settings)
    creds = aws.session.get_credentials()
    if creds is None:
        return False
    frozen = creds.get_frozen_credentials()
    return bool(
        frozen.access_key == LOCAL_ACCESS_KEY_ID and frozen.secret_key == LOCAL_SECRET_ACCESS_KEY
    )


def inspect_safety(
    root: Path,
    git: GitInfo,
    *,
    settings: Settings | None = None,
    loader: Loader | None = None,
    credentials: CredentialCheck | None = None,
) -> Safety:
    place = _place(root, git)
    if place is not None:
        return _stopped(git, place, suite=False, static=False, write=False)
    loaded, error = _load(settings, loader)
    if loaded is None:
        return _stopped(git, error or "settings refused", suite=False, static=True, write=True)
    reasons: list[str] = []
    if git.porcelain.strip():
        reasons.append("working tree is dirty")
    if loaded.app_env not in ("development", "test"):
        reasons.append(f"APP_ENV={loaded.app_env} is not local")
    if loaded.aws_endpoint_url != LOCAL_ENDPOINT:
        reasons.append("ACCA_AWS_ENDPOINT_URL is not http://127.0.0.1:4566")
    checker = credentials or credentials_are_dummy
    dummy = checker(loaded)
    if not dummy:
        reasons.append("AWS credentials are not the local dummy key")
    if loaded.code_change_delivery_enabled:
        reasons.append("CODE_CHANGE_DELIVERY_ENABLED is on")
    if loaded.github_pr_create_enabled:
        reasons.append("GITHUB_PR_CREATE_ENABLED is on")
    if loaded.jira_reporting_enabled:
        reasons.append("JIRA_REPORTING_ENABLED is on")
    if loaded.llm_provider == "bedrock" and loaded.bedrock_endpoint_url is None:
        reasons.append("bedrock without a local endpoint would call AWS")
    # A dirty tree is still a local run. Delivery, endpoint, and credential failures are not.
    unsafe = [item for item in reasons if item != "working tree is dirty"]
    return Safety(
        local_only=not unsafe,
        may_run_suite=not unsafe,
        may_run_static=True,
        may_write_report=True,
        reason="; ".join(reasons) or None,
        endpoint=loaded.aws_endpoint_url,
        app_env=loaded.app_env,
        branch=git.branch,
        commit=git.commit,
        delivery_enabled=loaded.code_change_delivery_enabled,
        pr_create_enabled=loaded.github_pr_create_enabled,
        jira_reporting_enabled=loaded.jira_reporting_enabled,
        dummy_credentials=dummy,
    )


def _place(root: Path, git: GitInfo) -> str | None:
    resolved = root.resolve()
    if resolved == git.primary_worktree.resolve():
        return "forbidden checkout: primary worktree"
    if any(part == _BACKUPS for part in resolved.parts):
        return "forbidden checkout: backups"
    # Derived from git, never a fixed path: the primary checkout and its sibling backups folder.
    # (worktrees may live inside the primary checkout, so only the checkout itself is refused)
    primary = git.primary_worktree.resolve()
    backups = primary.parent / _BACKUPS
    if resolved in (primary, backups) or backups in resolved.parents:
        return "forbidden checkout: primary worktree or backups"
    return None


def _load(settings: Settings | None, loader: Loader | None) -> tuple[Settings | None, str | None]:
    if settings is not None:
        return settings, None
    try:
        return (loader or Settings)(), None
    except (ConfigurationError, ValidationError) as exc:
        return None, str(exc)


def _stopped(git: GitInfo, reason: str, *, suite: bool, static: bool, write: bool) -> Safety:
    return Safety(
        local_only=False,
        may_run_suite=suite,
        may_run_static=static,
        may_write_report=write,
        reason=reason,
        endpoint=None,
        app_env="unknown",
        branch=git.branch,
        commit=git.commit,
        delivery_enabled=True,
        pr_create_enabled=True,
        jira_reporting_enabled=True,
        dummy_credentials=False,
    )


def _git(root: Path, args: list[str]) -> str:
    command = ["git", *args]
    guard_argv(command)
    done = subprocess.run(  # noqa: S603 - fixed git read, shell is never used
        command,
        cwd=root,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if done.returncode != 0:
        detail = done.stderr.strip() or "git failed"
        raise AcceptanceError(detail)
    return done.stdout


def _primary(listing: str) -> Path:
    for line in listing.splitlines():
        if line.startswith("worktree "):
            return Path(line.removeprefix("worktree ")).resolve()
    raise AcceptanceError("git worktree list returned no worktree")
