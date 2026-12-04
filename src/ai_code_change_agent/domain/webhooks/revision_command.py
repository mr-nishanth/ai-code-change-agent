"""The `/acca revise <feedback>` Jira comment command (ADR-022). Pure: no I/O.

Only a comment whose text BEGINS with `/acca` (after leading whitespace, case-insensitive) is a
command at all; anything else is an ordinary comment and never executes. `/acca revise` must be
followed by feedback (required, bounded); any other `/acca` word, a missing or an over-long
feedback is an invalid command. The command text is never authorisation: the worker allows only the
issue's reporter or assignee (read from Jira REST)."""

import re
from dataclasses import dataclass
from enum import StrEnum

PREFIX = re.compile(r"\A\s*/acca(?![A-Za-z0-9_])", re.IGNORECASE)
_REVISE = re.compile(r"\A\s*/acca[ \t]+revise(?![A-Za-z0-9_])[ \t:]*(.*)\Z", re.I | re.S)
# Controls other than tab and newline, zero-width and bidi marks: removed from the feedback.
_UNSAFE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
# The platform's own reports carry this marker (application/jira/reports.py); never a command.
REPORT_MARKER = "Report ID: aica-report-"
MAX_FEEDBACK_CHARS = 4000  # fixed (ADR-022 ruling R13): no setting
DEFAULT_MAX_FEEDBACK_CHARS = MAX_FEEDBACK_CHARS


class CommandError(StrEnum):
    NOT_A_COMMAND = "not_a_command"
    UNKNOWN_COMMAND = "unknown_command"
    FEEDBACK_MISSING = "feedback_missing"
    FEEDBACK_TOO_LONG = "feedback_too_long"


@dataclass(frozen=True)
class ReviseCommand:
    feedback: str


def is_command(text: str) -> bool:
    """True when the text starts with `/acca` (a command, valid or not)."""
    return PREFIX.match(text) is not None


def is_platform_report(text: str) -> bool:
    return REPORT_MARKER in text


def parse_revise(
    text: str, *, max_chars: int = DEFAULT_MAX_FEEDBACK_CHARS
) -> ReviseCommand | CommandError:
    if not is_command(text):
        return CommandError.NOT_A_COMMAND
    match = _REVISE.match(text)
    if match is None:
        return CommandError.UNKNOWN_COMMAND
    feedback = _UNSAFE.sub("", match.group(1)).strip()
    if not feedback:
        return CommandError.FEEDBACK_MISSING
    if len(feedback) > max_chars:
        return CommandError.FEEDBACK_TOO_LONG
    return ReviseCommand(feedback)
