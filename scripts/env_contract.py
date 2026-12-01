"""Shared by check_env_keys.py and sync_env_comments.py: the environment contract, read by key name.

The contract is the set of environment variables Settings reads (core/config.py: each field's
`validation_alias`, or its name in upper case). Required keys and the comment block of every key
come from .env.example (its metadata line `# Read by: ... | Required: yes ...`).

A dotenv file is split into entries without interpreting any value: an entry is the original text
of one assignment (several lines when a quoted value spans lines). Nothing here returns, prints or
logs a value; callers only ever see key names, line numbers and the verbatim entry text to copy.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

from ai_code_change_agent.core.config import Settings

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EXAMPLE = ROOT / ".env.example"
_ASSIGNMENT = re.compile(r"[ \t]*(?:export[ \t]+)?([A-Za-z_][A-Za-z0-9_]*)[ \t]*=")
_SECTION = "# ----"
_REQUIRED = re.compile(r"^# Read by: .*\| Required: yes\b")


def settings_keys() -> frozenset[str]:
    """The environment variable names Settings reads (upper case; Settings is case-insensitive)."""
    names = set()
    for name, info in Settings.model_fields.items():
        alias = info.validation_alias
        names.add((alias if isinstance(alias, str) else name).upper())
    return frozenset(names)


@dataclass(frozen=True)
class Entry:
    """One assignment of a dotenv file: its key and its original text, newlines included."""

    key: str
    text: str


@dataclass
class DotenvFile:
    entries: list[Entry] = field(default_factory=list)
    comment_lines: int = 0
    unreadable_lines: list[int] = field(default_factory=list)  # 1-based line numbers

    def key_names(self) -> list[str]:
        return [entry.key for entry in self.entries]


def _value_end(lines: list[str], start: int, offset: int) -> int:
    """Index of the last line of the value that starts at lines[start][offset:].

    A value opening with a quote runs to the matching unescaped quote, possibly on a later line
    (python-dotenv's rule); anything else ends with its line. An unclosed quote ends the entry at
    its first line, so the following lines show up as unreadable instead of being swallowed."""
    rest = lines[start][offset:].lstrip(" \t")
    if not rest or rest[0] not in "'\"":
        return start
    quote = rest[0]
    text = rest[1:]
    index = start
    while True:
        escaped = False
        for char in text:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                return index
        index += 1
        if index >= len(lines):
            return start
        text = lines[index]


def read_dotenv(path: Path) -> DotenvFile:
    """Split a dotenv file into entries without interpreting (or exposing) any value."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    parsed = DotenvFile()
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped or stripped.startswith("#"):
            parsed.comment_lines += bool(stripped)
            index += 1
            continue
        match = _ASSIGNMENT.match(lines[index])
        if match is None:
            parsed.unreadable_lines.append(index + 1)
            index += 1
            continue
        end = _value_end(lines, index, match.end())
        parsed.entries.append(Entry(match.group(1), "".join(lines[index : end + 1])))
        index = end + 1
    return parsed


@dataclass
class Section:
    header: str
    blocks: dict[str, list[str]] = field(default_factory=dict)  # KEY -> comment lines above it


def read_example(path: Path) -> list[Section]:
    """The sections of .env.example (`# ---- name ----` lines) with each key's comment block:
    the comment lines directly above its assignment. Commented-out lines are never keys."""
    sections = [Section(header="")]
    pending: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(_SECTION):
            sections.append(Section(header=line))
            pending = []
        elif line.startswith("#"):
            pending.append(line)
        elif match := _ASSIGNMENT.match(line):
            sections[-1].blocks[match.group(1).upper()] = pending
            pending = []
        else:
            pending = []
    return [section for section in sections if section.blocks]


def required_keys(sections: list[Section]) -> frozenset[str]:
    """Keys whose metadata line says `Required: yes` (the local worker refuses to start
    without them)."""
    return frozenset(
        key
        for section in sections
        for key, block in section.blocks.items()
        if block and _REQUIRED.match(block[-1])
    )
