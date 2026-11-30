"""`ai-code-change acceptance local` writes the report and returns the technical decision."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import TextIO

from ai_code_change_agent.acceptance.model import AcceptanceError
from ai_code_change_agent.acceptance.pipeline import run_local


def add_acceptance_parser(top: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    acceptance = top.add_parser(
        "acceptance",
        help="evaluate local technical gates; this never grants owner authorization",
    )
    sub = acceptance.add_subparsers(dest="command", required=True)
    local = sub.add_parser(
        "local", help="run the local-only acceptance pipeline and write the report"
    )
    local.add_argument("--root", type=Path, default=Path.cwd())


def run_acceptance(args: argparse.Namespace, out: TextIO, err: TextIO) -> int:
    def emit(line: str) -> None:
        err.write(line + "\n")
        err.flush()

    try:
        report = run_local(Path(args.root).resolve(), emit=emit)
    except AcceptanceError as exc:
        err.write(f"error: {exc}\n")
        return 1
    if args.json:
        out.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    else:
        out.write(f"TECHNICAL_ACCEPTANCE={report['technical_acceptance']}\n")
        out.write("OWNER_OPERATIONAL_AUTHORIZATION=UNAUTHORIZED\n")
    return 0 if report["technical_acceptance"] == "APPROVED" else 1
