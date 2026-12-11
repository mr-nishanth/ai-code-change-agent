"""Shared by check_env_keys.py and sync_env_comments.py: the environment contract, read by key name.

The contract is the set of environment variables Settings reads (core/config.py: each field's
`validation_alias`, or its name in upper case). Required keys and the comment block of every key
come from .env.example (`Required: yes` in a key's comment). Settings that are not in
.env.example are still part of the contract: the default is fine, and a file may set them.

A dotenv file is split into entries without interpreting any value: an entry is the original text
of one assignment (several lines when a quoted value spans lines). Files are read and written with
newline="" and split on "\n" only (as python-dotenv does), so CRLF, lone "\r" and other Unicode
line separators inside values survive byte for byte. Nothing here returns, prints or logs a value;
callers only ever see key names, line numbers and the verbatim entry text to copy.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

from ai_code_change_agent.core.config import _EMPTY_IS_UNSET, Settings

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EXAMPLE = ROOT / ".env.example"
# python-dotenv's whitespace: any whitespace except line breaks (so also \x0c, \x0b, \xa0 ...).
_WS = r"[^\S\r\n]"
_ASSIGNMENT = re.compile(rf"{_WS}*(?:export{_WS}+)?([A-Za-z_][A-Za-z0-9_]*){_WS}*=")
_LEADING_WS = re.compile(rf"^{_WS}*")
# A value Settings sees as empty after python-dotenv and str.strip(): only whitespace, or a quoted
# string of whitespace (double quotes may spell it with escapes) optionally followed by a comment.
_EMPTY_VALUE = re.compile(rf"(?:(?:\"(?:\s|\\[fnrtv])*\"|'\s*'){_WS}*(?:#[^\r\n]*)?)?{_WS}*\r?\n?")
_SECTION = "# ----"
_REQUIRED = re.compile(r"^#.*\bRequired: (?P<marker>yes.*)$")
_FORBIDDEN_DEPLOYED = "must be unset in staging/production"
# Local-only overrides that .env.example does not list.
_LOCAL_ONLY = frozenset({"BEDROCK_ENDPOINT_URL"})


class EnvFileError(Exception):
    """A file the scripts cannot read; the message names the path only, never its content."""


def _env_name(name: str) -> str:
    alias = Settings.model_fields[name].validation_alias
    return (alias if isinstance(alias, str) else name).upper()


def settings_keys() -> frozenset[str]:
    """The environment variable names Settings reads (upper case; Settings is case-insensitive)."""
    return frozenset(_env_name(name) for name in Settings.model_fields)


def empty_is_unset_keys() -> frozenset[str]:
    """Keys whose empty (or whitespace-only) value Settings treats as unset (_EMPTY_IS_UNSET)."""
    return frozenset(_env_name(name) for name in _EMPTY_IS_UNSET)


@dataclass(frozen=True)
class Entry:
    """One assignment of a dotenv file: its key and its original text, newlines included."""

    key: str
    text: str

    def is_empty(self) -> bool:
        """True when the value is empty once stripped: only whitespace, or a quoted string of
        whitespace, optionally followed by a comment. Returns a bool only, never the value."""
        match = _ASSIGNMENT.match(self.text)
        if match is None:
            return False
        rest = _LEADING_WS.sub("", self.text[match.end() :], count=1)
        return _EMPTY_VALUE.fullmatch(rest) is not None


@dataclass
class DotenvFile:
    entries: list[Entry] = field(default_factory=list)
    comment_lines: int = 0
    unreadable_lines: list[int] = field(default_factory=list)  # 1-based line numbers

    def key_names(self) -> list[str]:
        return [entry.key for entry in self.entries]

    def set_keys(self, empty_is_unset: frozenset[str]) -> frozenset[str]:
        """Upper-case keys Settings would see as set: the last assignment of a key wins, and an
        empty value of a key in `empty_is_unset` counts as unset (as in Settings)."""
        last = {entry.key.upper(): entry for entry in self.entries}
        return frozenset(
            key for key, entry in last.items() if not (key in empty_is_unset and entry.is_empty())
        )


def read_text(path: Path) -> str:
    """The file's text with every line ending as written (no newline translation)."""
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            return handle.read()
    except UnicodeDecodeError:
        # no byte, position or excerpt: those could be part of a value
        raise EnvFileError(f"{path}: not valid UTF-8") from None


def write_text(path: Path, text: str) -> None:
    """Write text exactly as given (no newline translation)."""
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def split_lines(text: str) -> list[str]:
    """Lines split on "\n" only, each keeping its line end (str.splitlines would also split on
    "\r", "\x0c", "\u2028" and others, which python-dotenv keeps inside a value)."""
    parts = text.split("\n")
    lines = [part + "\n" for part in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    return lines


def _value_end(lines: list[str], start: int, offset: int) -> int | None:
    """Index of the last line of the value that starts at lines[start][offset:], or None when a
    quoted value is never closed.

    A value opening with a quote runs to the matching unescaped quote, possibly on a later line
    (python-dotenv's rule); anything else ends with its line."""
    rest = _LEADING_WS.sub("", lines[start][offset:], count=1)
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
            return None
        text = lines[index]


def read_dotenv(path: Path, contract: frozenset[str]) -> DotenvFile:
    """Split a dotenv file into entries without interpreting (or exposing) any value.

    After a quoted value that is never closed, the following lines are unreadable (reported by
    line number only) until a line that assigns a key of the contract: a continuation line such
    as `abcDEF0123=` is part of a value, never a key name."""
    lines = split_lines(read_text(path))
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
        if end is None:
            parsed.entries.append(Entry(match.group(1), lines[index]))
            index = _skip_unclosed(lines, index + 1, contract, parsed.unreadable_lines)
            continue
        parsed.entries.append(Entry(match.group(1), "".join(lines[index : end + 1])))
        index = end + 1
    return parsed


def _skip_unclosed(lines: list[str], index: int, contract: frozenset[str], bad: list[int]) -> int:
    """Mark lines unreadable from index up to the next line that assigns a contract key."""
    while index < len(lines):
        match = _ASSIGNMENT.match(lines[index])
        if match is not None and match.group(1).upper() in contract:
            return index
        bad.append(index + 1)
        index += 1
    return index


@dataclass
class Section:
    header: str
    blocks: dict[str, list[str]] = field(default_factory=dict)  # KEY -> comment lines above it


def read_example(path: Path) -> list[Section]:
    """The sections of .env.example (`# ---- name ----` lines) with each key's comment block:
    the comment lines directly above its assignment. Commented-out lines are never keys."""
    sections = [Section(header="")]
    pending: list[str] = []
    for line in (line.rstrip("\r\n") for line in split_lines(read_text(path))):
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


def required_keys(sections: list[Section], *, deployed: bool = False) -> frozenset[str]:
    """Keys whose comment says `Required: yes`: the local development worker refuses to
    start without them. `deployed` skips the conditional ones (`Required: yes (...)`, such as
    the development/test-only Floci endpoint), for staging and production env files."""
    return frozenset(
        key
        for key, marker in _markers(sections).items()
        if marker == "yes" or (not deployed and marker.startswith("yes ("))
    )


def _markers(sections: list[Section]) -> dict[str, str]:
    """Each documented key's Required marker (the text after `Required: `; "" if none)."""
    markers = {}
    for section in sections:
        for key, block in section.blocks.items():
            found = (m.group("marker") for m in map(_REQUIRED.match, block) if m)
            markers[key] = next(found, "")
    return markers


def forbidden_when_deployed(sections: list[Section]) -> frozenset[str]:
    """Keys that must be unset in staging/production."""
    return _LOCAL_ONLY | {
        key for key, marker in _markers(sections).items() if _FORBIDDEN_DEPLOYED in marker
    }
