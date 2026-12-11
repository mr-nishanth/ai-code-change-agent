"""Operator CLI: `ai-code-change changes ...`, `ai-code-change worker`,
`ai-code-change acceptance local`, `ai-code-change github verify`.

Administration is CLI-only until operator SSO exists (ADR-P22). The actor is the OS user.
When STS GetCallerIdentity succeeds, that Arn is stored and `actor_verified` is true. That is
attribution, not authentication. An accepted approval also needs an HMAC seal from
`APPROVAL_SIGNING_KEY` whenever that key is required. A DynamoDB writer who does not hold the
key cannot forge a seal the worker will accept. The CLI never prints credentials and never
executes profile commands. There is no repository registry: a Story names its repository and the
worker checks it live with its token.
"""

import argparse
import sys
from collections.abc import Sequence
from typing import TextIO

from ai_code_change_agent.application.multirepo.coordinator import MultiRepoBlockedError
from ai_code_change_agent.cli import operations
from ai_code_change_agent.cli.acceptance import add_acceptance_parser, run_acceptance
from ai_code_change_agent.cli.github import add_github_parser, run_github
from ai_code_change_agent.cli.mappings import add_mappings_parser, run_mappings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.domain.changes.errors import ChangeError
from ai_code_change_agent.domain.webhooks.models import PersistenceError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-code-change",
        description="ACCA operator CLI (CLI only; no HTTP admin API).",
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    top = parser.add_subparsers(dest="area", required=True)
    operations.add_parsers(top)
    add_acceptance_parser(top)
    add_github_parser(top)
    add_mappings_parser(top)
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    out: TextIO | None = None,
    err_out: TextIO | None = None,
) -> int:
    out, err_out = out or sys.stdout, err_out or sys.stderr
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2
    if args.area == "acceptance":
        return run_acceptance(args, out, err_out)
    if args.area == "github":
        return run_github(args, out, err_out)
    if args.area == "mappings":
        return run_mappings(args, out, err_out)
    try:
        return operations.run(args, out)
    except (
        ChangeError,
        ConfigurationError,
        MultiRepoBlockedError,
        operations.ApproverIdentityError,
    ) as exc:
        err_out.write(f"error: {exc}\n")
        return 1
    except PersistenceError as exc:  # the message is a fixed or AWS error code only
        err_out.write(f"error: storage: {exc}\n")
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
