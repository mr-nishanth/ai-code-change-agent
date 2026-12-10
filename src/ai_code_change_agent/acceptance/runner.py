"""Run a catalog command. Refused argv never reaches the process table."""

from __future__ import annotations

import os
import subprocess
import time
from collections.abc import Sequence
from pathlib import Path

from ai_code_change_agent.acceptance.model import AcceptanceCommandError, CommandResult

_EXTERNAL = ("amazonaws.com", "api.anthropic.com", "api.github.com", "atlassian.net")
# The acceptance run does not publish. GitHub and Jira writes happen exactly when their
# credentials are configured, so acceptance removes the credentials: from its own Settings, and
# from every child process as empty variables, which override .env. .env is not modified.
VENDOR_CREDENTIALS = (
    "github_pat_tokens",
    "github_pat_token",
    "github_pat_token_owner",
    "jira_base_url",
    "jira_email",
    "jira_api_token",
)


def guard_argv(argv: Sequence[str]) -> None:
    """Refuse apply, git writes, gh, and vendor hosts before a process starts."""
    if not argv or any(part == "" for part in argv):
        raise AcceptanceCommandError("empty command")
    head = Path(argv[0]).name
    if head == "terraform" and "apply" in argv:
        raise AcceptanceCommandError("terraform apply is not part of local acceptance")
    if head == "git" and any(
        part in {"push", "merge", "rebase", "reset", "commit"} for part in argv
    ):
        raise AcceptanceCommandError("git writes are not part of local acceptance")
    if head in {"gh", "aws"}:
        raise AcceptanceCommandError(f"{head} is not part of local acceptance")
    text = " ".join(argv)
    for host in _EXTERNAL:
        if host in text:
            raise AcceptanceCommandError(f"refused external host in command: {host}")


class SubprocessRunner:
    def run(self, argv: Sequence[str], *, cwd: Path, timeout: float) -> CommandResult:
        command = tuple(argv)
        guard_argv(command)
        started = time.monotonic()
        env = os.environ.copy()
        env.update({name.upper(): "" for name in VENDOR_CREDENTIALS})
        try:
            done = subprocess.run(  # noqa: S603 - catalog argv, shell is never used
                command,
                cwd=cwd,
                timeout=timeout,
                capture_output=True,
                text=True,
                check=False,
                env=env,
            )
        except subprocess.TimeoutExpired as exc:
            elapsed = time.monotonic() - started
            stdout = exc.stdout if isinstance(exc.stdout, str) else ""
            stderr = exc.stderr if isinstance(exc.stderr, str) else ""
            return CommandResult(command, 124, elapsed, stdout, stderr + "\ntimeout")
        return CommandResult(
            command,
            done.returncode,
            time.monotonic() - started,
            done.stdout,
            done.stderr,
        )
