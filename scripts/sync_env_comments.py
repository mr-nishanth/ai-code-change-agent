"""Put the .env.example comment block above every key of a dotenv file. Never reads out a value.

    uv run python scripts/sync_env_comments.py <dotenv file> [--example .env.example] \\
        [--apply [--overwrite-backup]]

Without --apply it is a dry run: it prints only key names and what would happen to them.
With --apply it first copies the file to <file>.bak (refused when that exists, unless
--overwrite-backup), then rewrites the file in .env.example order, by section: every key Settings
reads gets its comment block from .env.example above its original line(s), copied byte for byte
(values are never parsed or re-quoted; line endings are kept as written). Keys Settings does not
read are dropped and listed by name; the file's own comment lines are not carried over (the
backup keeps them). Missing required keys are listed by name; --deployed (a staging/production
worker file) skips the development/test-only requirements and lists the keys that must be unset
there. Lines that are not KEY=value
(including those after a quoted value that is never closed) stop --apply (exit status 2).
"""

import argparse
import shutil
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # mypy checks scripts/ as a package (scripts/__init__.py)
    from .env_contract import (
        DEFAULT_EXAMPLE,
        DotenvFile,
        Entry,
        EnvFileError,
        Section,
        empty_is_unset_keys,
        forbidden_when_deployed,
        read_dotenv,
        read_example,
        required_keys,
        settings_keys,
        write_text,
    )
else:  # python -m scripts.<name> (package) or python scripts/<name>.py (sibling module)
    try:
        from .env_contract import (
            DEFAULT_EXAMPLE,
            DotenvFile,
            Entry,
            EnvFileError,
            Section,
            empty_is_unset_keys,
            forbidden_when_deployed,
            read_dotenv,
            read_example,
            required_keys,
            settings_keys,
            write_text,
        )
    except ImportError:
        from env_contract import (
            DEFAULT_EXAMPLE,
            DotenvFile,
            Entry,
            EnvFileError,
            Section,
            empty_is_unset_keys,
            forbidden_when_deployed,
            read_dotenv,
            read_example,
            required_keys,
            settings_keys,
            write_text,
        )

DESCRIPTION = (
    "Put the .env.example comment block above every key of a dotenv file; never prints a value."
)


def render(target: DotenvFile, sections: list[Section], contract: frozenset[str]) -> str:
    """The rewritten file: known keys in example order under their comment blocks; a known key
    that .env.example does not document goes last, as it is. Inserted lines use the file's line
    ending (CRLF when its first entry ends with CRLF)."""
    nl = "\r\n" if target.entries and target.entries[0].text.endswith("\r\n") else "\n"
    by_key: dict[str, list[Entry]] = {}
    for entry in target.entries:
        if entry.key.upper() in contract:
            by_key.setdefault(entry.key.upper(), []).append(entry)
    parts: list[str] = []
    for section in sections:
        keys = [key for key in section.blocks if key in by_key]
        if not keys:
            continue
        chunk = [section.header + nl] if section.header else []
        for key in keys:
            block = section.blocks[key]
            chunk.append("".join(line + nl for line in block))
            chunk.extend(_line(entry.text, nl) for entry in by_key.pop(key))
            chunk.append(nl)
        parts.append("".join(chunk))
    rest = [_line(entry.text, nl) for entries in by_key.values() for entry in entries]
    if rest:
        parts.append("".join(rest))
    text = nl.join(parts)
    while text.endswith(nl + nl):
        text = text[: -len(nl)]
    return text


def _line(text: str, nl: str) -> str:
    return text if text.endswith("\n") else text + nl


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("dotenv", type=Path, help="the dotenv file to rewrite")
    parser.add_argument("--example", type=Path, default=DEFAULT_EXAMPLE)
    parser.add_argument("--apply", action="store_true", help="rewrite the file (default: dry run)")
    parser.add_argument("--overwrite-backup", action="store_true")
    parser.add_argument(
        "--deployed",
        action="store_true",
        help="a staging/production worker file: skip development/test-only requirements and "
        "list keys that must be unset there",
    )
    args = parser.parse_args(argv)

    contract = settings_keys()
    try:
        target = read_dotenv(args.dotenv, contract)
        sections = read_example(args.example)
    except EnvFileError as exc:
        print(exc, file=sys.stderr)
        return 2
    documented = {key for section in sections for key in section.blocks}
    seen: set[str] = set()
    for entry in target.entries:
        key = entry.key.upper()
        if key not in contract:
            action = "drop (Settings does not read it)"
        elif key in seen:
            action = "keep (duplicate: the last one wins)"
        elif key in documented:
            action = "keep, comment from .env.example"
        else:
            action = "keep, no .env.example comment"
        seen.add(key)
        print(f"{entry.key}: {action}")
    is_set = target.set_keys(empty_is_unset_keys())  # empty counts as unset, as in Settings
    for key in sorted(required_keys(sections, deployed=args.deployed) - is_set):
        print(f"{key}: missing (required)")
    if args.deployed:
        for key in sorted(forbidden_when_deployed(sections) & is_set):
            print(f"{key}: must not be set in a deployed environment")
    if target.comment_lines:
        print(f"{target.comment_lines} comment line(s) of the file are replaced by .env.example's")
    for number in target.unreadable_lines:
        print(f"line {number}: not a KEY=value line")

    if not args.apply:
        print("dry run: nothing written (use --apply)")
        return 0
    if target.unreadable_lines:
        print("refused: fix the lines above first", file=sys.stderr)
        return 2
    backup = args.dotenv.with_name(args.dotenv.name + ".bak")
    if backup.exists() and not args.overwrite_backup:
        print(f"refused: {backup} exists (use --overwrite-backup)", file=sys.stderr)
        return 1
    shutil.copy2(args.dotenv, backup)
    write_text(args.dotenv, render(target, sections, contract))
    print(f"written; the previous file is {backup}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
