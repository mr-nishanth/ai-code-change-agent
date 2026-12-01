"""Compare a dotenv file's KEY NAMES with the Settings contract. Never reads out a value.

    uv run python scripts/check_env_keys.py <dotenv file> [--example .env.example]

Prints the keys that Settings does not read (unknown or obsolete: delete them) and the required
keys that are missing (`Required: yes` in .env.example: the local development worker refuses to
start without them). --deployed skips the conditional ones (`Required: yes (...)`, such as the
development/test-only ACCA_AWS_ENDPOINT_URL) for a staging or production env file.
Exit status 0 when there is neither, 1 otherwise, 2 for unreadable lines.
"""

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # mypy checks scripts/ as top-level modules
    from env_contract import (
        DEFAULT_EXAMPLE,
        read_dotenv,
        read_example,
        required_keys,
        settings_keys,
    )
else:  # python -m scripts.<name> (package) or python scripts/<name>.py (sibling module)
    try:
        from .env_contract import (
            DEFAULT_EXAMPLE,
            read_dotenv,
            read_example,
            required_keys,
            settings_keys,
        )
    except ImportError:
        from env_contract import (
            DEFAULT_EXAMPLE,
            read_dotenv,
            read_example,
            required_keys,
            settings_keys,
        )

DESCRIPTION = "Compare a dotenv file's KEY NAMES with the Settings contract; never prints a value."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("dotenv", type=Path, help="the dotenv file to check (key names only)")
    parser.add_argument("--example", type=Path, default=DEFAULT_EXAMPLE)
    parser.add_argument(
        "--deployed",
        action="store_true",
        help="a staging/production file: skip keys required only conditionally (development/test)",
    )
    args = parser.parse_args(argv)

    contract = settings_keys()
    target = read_dotenv(args.dotenv, contract)
    present = {key.upper() for key in target.key_names()}
    unknown = sorted({key for key in target.key_names() if key.upper() not in contract})
    required = required_keys(read_example(args.example), deployed=args.deployed)
    missing = sorted(required - present)

    for number in target.unreadable_lines:
        print(f"line {number}: not a KEY=value line")
    if unknown:
        print("unknown or obsolete keys (Settings does not read them):")
        for key in unknown:
            print(f"  {key}")
    if missing:
        if args.deployed:
            print("missing keys a deployed process requires:")
        else:
            print("missing keys the local development worker requires:")
        for key in missing:
            print(f"  {key}")
    if target.unreadable_lines:
        return 2
    if unknown or missing:
        return 1
    print(f"ok: {len(present)} known keys, none unknown, no required key missing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
