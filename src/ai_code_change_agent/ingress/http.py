"""The webhook's HTTP contract: rejection code -> (status, error code), and the JSON bodies."""

from typing import Any

from ai_code_change_agent.domain.webhooks.models import RejectionCode, WebhookResult

REJECTIONS: dict[RejectionCode, tuple[int, str]] = {
    RejectionCode.CONTENT_TYPE_UNSUPPORTED: (415, "unsupported_media_type"),
    RejectionCode.BODY_MISSING: (400, "body_missing"),
    RejectionCode.SIGNATURE_MISSING: (401, "unauthorized"),
    RejectionCode.SIGNATURE_MALFORMED: (401, "unauthorized"),
    RejectionCode.SIGNATURE_UNSUPPORTED_METHOD: (401, "unauthorized"),
    RejectionCode.SIGNATURE_MISMATCH: (401, "unauthorized"),
    RejectionCode.DELIVERY_ID_INVALID: (400, "delivery_id_invalid"),
    RejectionCode.PAYLOAD_INVALID: (400, "payload_invalid"),
    RejectionCode.DELIVERY_ID_CONFLICT: (422, "delivery_id_conflict"),  # not 409: Jira retries it
}


def error_body(code: str, request_id: str | None) -> dict[str, Any]:
    return {"error": {"code": code, "request_id": request_id}}


def result_body(result: WebhookResult) -> dict[str, Any]:
    content: dict[str, Any] = {"status": result.outcome.value, "deliveryId": result.delivery_id}
    if result.reason:
        content["reason"] = result.reason
    return content
