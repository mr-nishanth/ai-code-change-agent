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


def redact_sensitive(
    _logger: object, _method: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    for key in list(event_dict):
        if _SENSITIVE.search(key):
            event_dict[key] = REDACTED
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
            redact_sensitive,
            structlog.processors.format_exc_info,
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
