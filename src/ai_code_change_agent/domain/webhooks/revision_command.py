"""The `/revise <feedback>` Jira comment command (ADR-022). Pure: no I/O.

Only a comment whose text BEGINS with `/revise` (after leading whitespace, case-insensitive) is a
command; anything else is an ordinary comment and never executes. The feedback is required and
bounded: a missing or an over-long one is an invalid command. The command text is never
authorisation: the worker allows only the issue's reporter or assignee (read from Jira REST)."""

import re
from dataclasses import dataclass
from enum import StrEnum

_REVISE = re.compile(r"\A\s*/revise(?![A-Za-z0-9_])[ \t:]*(.*)\Z", re.I | re.S)
# Controls other than tab and newline, zero-width and bidi marks: removed from the feedback.
_UNSAFE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
# The platform's own reports carry this marker (application/jira/reports.py); never a command.
REPORT_MARKER = "Report ID: aica-report-"
MAX_FEEDBACK_CHARS = 4000  # fixed (ADR-022 ruling R13): no setting
DEFAULT_MAX_FEEDBACK_CHARS = MAX_FEEDBACK_CHARS


class CommandError(StrEnum):
    NOT_A_COMMAND = "not_a_command"
    FEEDBACK_MISSING = "feedback_missing"
    FEEDBACK_TOO_LONG = "feedback_too_long"


@dataclass(frozen=True)
class ReviseCommand:
    feedback: str


def is_command(text: str) -> bool:
    """True when the text starts with `/revise` (a command, valid or not)."""
    return _REVISE.match(text) is not None


def is_platform_report(text: str) -> bool:
    return REPORT_MARKER in text


def parse_revise(
    text: str, *, max_chars: int = DEFAULT_MAX_FEEDBACK_CHARS
) -> ReviseCommand | CommandError:
    match = _REVISE.match(text)
    if match is None:
        return CommandError.NOT_A_COMMAND
    feedback = _UNSAFE.sub("", match.group(1)).strip()
    if not feedback:
        return CommandError.FEEDBACK_MISSING
    if len(feedback) > max_chars:
        return CommandError.FEEDBACK_TOO_LONG
    return ReviseCommand(feedback)
