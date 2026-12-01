"""AWS Lambda entry point for POST /webhooks/jira behind an API Gateway HTTP API.

Only the HTTP API **payload format 2.0** event is supported (REST API v1 events are not). The
handler maps the event to `ReceiveJiraWebhook.handle(raw_body, headers)` and its outcome to the
webhook's HTTP contract (`ingress.http`); it never runs agents.

Raw bytes: API Gateway delivers a binary payload base64-encoded (`isBase64Encoded: true`), which is
decoded strictly; any other payload arrives as the decoded UTF-8 string, so encoding it as UTF-8
gives back the exact bytes Jira signed. The body is never parsed and re-serialised before the
signature check.

Per execution environment, the first invocation builds Settings, logging, the AWS clients, the
webhook service and ONE asyncio event loop; warm invocations reuse them (`run_until_complete` on
that loop). There are no background threads, processes or servers.

Logging is JSON from the first cold start (a minimal fallback until Settings configures it), so
even a Settings failure is logged as one JSON line. A cold start that fails (invalid Settings, or
staging/production without the webhook secret and project keys) never escapes to API Gateway: the
entry point logs `webhook_unavailable` and answers with the contract body (503
`webhook_not_configured` when not configured, else 500 `internal_error`), keeps no handler and
builds again on the next invocation."""

import asyncio
import base64
import binascii
import json
import re
import uuid
from collections.abc import Mapping
from typing import Any

import structlog

from ai_code_change_agent.application.webhooks.receive import (
    DELIVERY_ID_HEADER,
    ReceiveJiraWebhook,
    printable,
)
from ai_code_change_agent.core.config import Settings, get_settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.core.logging import configure_logging, get_logger
from ai_code_change_agent.domain.webhooks.models import PersistenceError, WebhookRejected
from ai_code_change_agent.ingress.http import REJECTIONS, error_body, result_body
from ai_code_change_agent.ingress.intake import build_webhook_service
from ai_code_change_agent.integrations.aws import AwsClients

REQUEST_ID_HEADER = "x-request-id"
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
_log = get_logger("webhook")


class WebhookNotConfiguredError(ConfigurationError):
    """Staging/production cold start without JIRA_WEBHOOK_SECRET or JIRA_PROJECT_KEYS."""


class _Refused(Exception):  # noqa: N818 - control flow inside the handler, never escapes
    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code


def _valid_id(value: object) -> str | None:
    return value if isinstance(value, str) and _VALID_REQUEST_ID.match(value) else None


def _request_id(headers: Mapping[str, str], context_info: Mapping[str, Any], ctx: Any) -> str:
    return (
        _valid_id(headers.get(REQUEST_ID_HEADER))
        or _valid_id(context_info.get("requestId"))
        or _valid_id(getattr(ctx, "aws_request_id", None))
        or uuid.uuid4().hex
    )


def _headers(event: Mapping[str, Any]) -> dict[str, str] | None:
    """Lower-cased str -> str headers; None when the event's headers are not an object."""
    raw = event.get("headers")
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        return None
    return {k.lower(): v for k, v in raw.items() if isinstance(k, str) and isinstance(v, str)}


def _method(context_info: Mapping[str, Any]) -> object:
    http = context_info.get("http")
    return http.get("method") if isinstance(http, dict) else None


def _event_parts(event: Any, context: Any) -> tuple[dict[str, str] | None, Mapping[str, Any], str]:
    """The event's headers (None when not an object), its request context and the request id."""
    event_ok = isinstance(event, dict)
    headers = _headers(event) if event_ok else None
    info = event.get("requestContext") if event_ok else None
    info = info if isinstance(info, dict) else {}
    return headers, info, _request_id(headers or {}, info, context)


def _response(status: int, content: dict[str, Any], request_id: str) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json", REQUEST_ID_HEADER: request_id},
        "body": json.dumps(content),
        "isBase64Encoded": False,
    }


class WebhookHandler:
    """Turns one HTTP API event into one response. Holds the warm state: the service (None when
    the webhook is not configured), the body limit and the event loop every invocation runs on."""

    def __init__(self, service: ReceiveJiraWebhook | None, settings: Settings) -> None:
        self._service = service
        self._limit = settings.jira_webhook_max_body_bytes
        self._loop = asyncio.new_event_loop()

    @classmethod
    def from_settings(cls, settings: Settings) -> "WebhookHandler":
        """Development and test without webhook configuration answer 503 per request; staging and
        production refuse to start (WebhookNotConfiguredError), failing closed."""
        configure_logging(settings.log_level, json_output=settings.log_json)
        if settings.app_env in ("staging", "production") and not settings.jira_webhook_configured:
            msg = f"{settings.app_env} requires JIRA_WEBHOOK_SECRET and JIRA_PROJECT_KEYS"
            raise WebhookNotConfiguredError(msg)
        service = (
            build_webhook_service(settings, AwsClients(settings))
            if settings.jira_webhook_configured
            else None
        )
        return cls(service, settings)

    def close(self) -> None:
        self._loop.close()

    def __call__(self, event: Any, context: Any) -> dict[str, Any]:
        headers, info, request_id = _event_parts(event, context)
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        try:
            if headers is None:
                _log.warning("webhook_rejected", reason="event_invalid")
                raise _Refused(400, "event_invalid")
            status, content = self._handle(event, headers, info)
        except _Refused as refused:
            status, content = refused.status, error_body(refused.code, request_id)
        except Exception as exc:
            _log.error("webhook_failed", reason="unexpected_error", error=type(exc).__name__)
            status, content = 500, error_body("internal_error", request_id)
        return _response(status, content, request_id)

    def _handle(
        self, event: Mapping[str, Any], headers: dict[str, str], info: Mapping[str, Any]
    ) -> tuple[int, dict[str, Any]]:
        delivery = printable(headers.get(DELIVERY_ID_HEADER), 64)
        if _method(info) not in (None, "POST"):
            _log.warning("webhook_rejected", reason="method_not_allowed", delivery_id=delivery)
            raise _Refused(405, "method_not_allowed")
        body = event.get("body")
        if body is not None and not isinstance(body, str):
            _log.warning("webhook_rejected", reason="event_invalid", delivery_id=delivery)
            raise _Refused(400, "event_invalid")
        if self._service is None:
            _log.error("webhook_unavailable", reason="not_configured")
            raise _Refused(503, "webhook_not_configured")

        raw = self._raw_body(body or "", base64_encoded=event.get("isBase64Encoded") is True)
        if raw is None:
            _log.warning("webhook_rejected", reason="payload_too_large", delivery_id=delivery)
            raise _Refused(413, "payload_too_large")

        try:
            result = self._loop.run_until_complete(self._service.handle(raw, headers))
        except WebhookRejected as rejected:
            status, code = REJECTIONS[rejected.code]
            _log.warning(
                "webhook_rejected",
                reason=rejected.code.value,
                delivery_id=delivery,
                body_bytes=len(raw),
            )
            raise _Refused(status, code) from None
        except PersistenceError as exc:
            _log.error(
                "webhook_failed",
                reason="database_error",
                delivery_id=delivery,
                error=type(exc).__name__,
                aws_code=exc.aws_code,
            )
            raise _Refused(500, "internal_error") from None
        return 200, result_body(result)

    def _raw_body(self, body: str, *, base64_encoded: bool) -> bytes | None:
        """The exact request bytes, or None when they exceed the limit. Oversized text is refused
        before decoding/encoding to bound the work: base64 holds 3 bytes per 4 characters, and
        every code point is at least one UTF-8 byte."""
        if base64_encoded:
            if len(body) > self._limit * 4 // 3 + 4:
                return None
            try:
                raw = base64.b64decode(body, validate=True)
            except (binascii.Error, ValueError):
                _log.warning("webhook_rejected", reason="body_encoding_invalid")
                raise _Refused(400, "body_encoding_invalid") from None
        else:
            if len(body) > self._limit:
                return None
            try:
                raw = body.encode("utf-8")
            except UnicodeEncodeError:
                _log.warning("webhook_rejected", reason="body_encoding_invalid")
                raise _Refused(400, "body_encoding_invalid") from None
        return raw if len(raw) <= self._limit else None


_handler: WebhookHandler | None = None


def reset() -> None:
    """Drop the warm handler (tests); the next invocation builds a fresh one."""
    global _handler
    if _handler is not None:
        _handler.close()
    _handler = None


def _unavailable(event: Any, context: Any, exc: Exception) -> dict[str, Any]:
    """The cold start failed: log the reason and the error class only (never the message, which
    may quote configuration) and answer with the contract body."""
    _, _, request_id = _event_parts(event, context)
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id)
    if isinstance(exc, WebhookNotConfiguredError):
        _log.error("webhook_unavailable", reason="not_configured")
        return _response(503, error_body("webhook_not_configured", request_id), request_id)
    _log.error("webhook_unavailable", reason="config_invalid", error=type(exc).__name__)
    return _response(500, error_body("internal_error", request_id), request_id)


def lambda_handler(event: Any, context: Any) -> dict[str, Any]:
    global _handler
    if _handler is None:
        if not structlog.is_configured():
            # JSON from the first line, even when Settings itself fails; from_settings then
            # reconfigures logging from Settings
            configure_logging("INFO", json_output=True)
        try:
            _handler = WebhookHandler.from_settings(get_settings())
        except Exception as exc:  # cold start; the next invocation tries again
            return _unavailable(event, context, exc)
    return _handler(event, context)
