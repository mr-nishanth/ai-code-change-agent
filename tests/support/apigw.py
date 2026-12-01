"""API Gateway HTTP API (payload format 2.0) events for the webhook Lambda handler. Synthetic.

A text body is carried as the decoded UTF-8 string and a binary one base64-encoded
(`isBase64Encoded`), as API Gateway delivers them."""

import base64
import json
from typing import Any

from ai_code_change_agent.ingress.lambda_handler import WebhookHandler

ROUTE = "/webhooks/jira"


def http_api_event(
    body: bytes | str | None,
    headers: Any,
    *,
    method: str = "POST",
    b64: bool = False,
    request_id: str = "apigw-req-1",
) -> dict[str, Any]:
    if isinstance(body, bytes):
        body = base64.b64encode(body).decode() if b64 else body.decode("utf-8")
    return {
        "version": "2.0",
        "routeKey": f"POST {ROUTE}",
        "rawPath": ROUTE,
        "headers": headers,
        "requestContext": {"http": {"method": method}, "requestId": request_id},
        "body": body,
        "isBase64Encoded": b64,
    }


def post(handler: WebhookHandler, body: bytes, headers: dict[str, str]) -> tuple[int, Any]:
    """POST one webhook through the handler: (status code, decoded JSON body)."""
    response = handler(http_api_event(body, headers), None)
    return response["statusCode"], json.loads(response["body"])
