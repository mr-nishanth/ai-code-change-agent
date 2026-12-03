"""Structured JSON logging with secret redaction."""

import contextlib
import logging
import re
from collections.abc import MutableMapping
from typing import Any

import structlog

_SENSITIVE = re.compile(
    r"(secret|token|password|passwd|authorization|signature|api[_-]?key|signing[_-]?key|credential)",
    re.IGNORECASE,
)
REDACTED = "[REDACTED]"
# A GitHub token in any logged string value (fine-grained PATs, classic and app tokens, including
# the newer `ghs_<app id>_<jwt>` form): masked whatever the key is named.
# Not preceded by a letter or digit (after an underscore, as in X_github_pat_..., it still matches).
_GITHUB_TOKEN = re.compile(
    r"(?<![A-Za-z0-9])(?:github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9_.-]{20,})"
)
_MAX_DEPTH = 8


def _scrub(value: Any, depth: int = 0) -> Any:
    """Token-shaped substrings masked in strings, nested dicts, lists, tuples and sets; any other
    object (an exception, for example) by its text when that text holds a token."""
    if depth > _MAX_DEPTH:
        return value
    if isinstance(value, str):
        return _GITHUB_TOKEN.sub(REDACTED, value) if _GITHUB_TOKEN.search(value) else value
    if isinstance(value, dict):
        return {
            k: REDACTED if isinstance(k, str) and _SENSITIVE.search(k) else _scrub(v, depth + 1)
            for k, v in value.items()
        }
    if isinstance(value, list | tuple | set | frozenset):
        return type(value)(_scrub(v, depth + 1) for v in value)
    if isinstance(value, int | float | bool) or value is None:
        return value
    text = str(value)
    return _GITHUB_TOKEN.sub(REDACTED, text) if _GITHUB_TOKEN.search(text) else value


def redact_sensitive(
    _logger: object, _method: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    """Secret-like keys masked; GitHub-token-shaped text masked in every value, nested ones and
    the formatted traceback included (this processor runs after `format_exc_info`)."""
    for key in list(event_dict):
        if _SENSITIVE.search(key):
            event_dict[key] = REDACTED
        else:
            event_dict[key] = _scrub(event_dict[key])
    return event_dict


def configure_logging(level: str = "INFO", *, json_output: bool = True) -> None:
    renderer: structlog.types.Processor = (
        structlog.processors.JSONRenderer() if json_output else structlog.dev.ConsoleRenderer()
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.format_exc_info,
            redact_sensitive,  # after format_exc_info: the traceback text is scanned too
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level)),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=False,
    )


def bound_log_context(**fields: str) -> contextlib.AbstractContextManager[None]:
    """Correlation ids (job, request, attempt, issue key) on every log line of the block, and of
    the tasks it starts. Ids only; the redaction processor still runs on the merged event."""
    return structlog.contextvars.bound_contextvars(**fields)


def bind_log_context(**fields: str) -> None:
    """Add ids to the current task's log context (dropped when the task ends)."""
    structlog.contextvars.bind_contextvars(**fields)


def get_logger(name: str | None = None) -> structlog.typing.FilteringBoundLogger:
    logger: structlog.typing.FilteringBoundLogger = structlog.get_logger(name)
    return logger
