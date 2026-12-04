"""The native Lambda handler: API Gateway HTTP API (payload 2.0) events in, HTTP responses out.

Uses the real ReceiveJiraWebhook, JiraCloudSignatureVerifier and ScopePolicy over an in-memory
repository; every signature is an HMAC over the exact bytes the event carries."""

import asyncio
import hashlib
import json
import subprocess
import sys
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
import structlog
from structlog.testing import capture_logs

from ai_code_change_agent import composition
from ai_code_change_agent.application.webhooks.receive import ReceiveJiraWebhook
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.logging import configure_logging
from ai_code_change_agent.domain.webhooks.models import (
    Outcome,
    PersistenceError,
    ReceivedDelivery,
)
from ai_code_change_agent.domain.webhooks.policy import ScopePolicy
from ai_code_change_agent.ingress import intake, lambda_handler
from ai_code_change_agent.ingress.lambda_handler import WebhookHandler
from ai_code_change_agent.integrations.jira.webhook import JiraCloudSignatureVerifier
from tests.support.apigw import http_api_event as event
from tests.support.jira import EVENT, ISSUE_TYPE, PROJECT, SECRET, body_bytes, headers, payload
from tests.support.memory_repo import InMemoryWebhookRepository

LIMIT = 2048
CONTEXT = SimpleNamespace(aws_request_id="lambda-req-1")


def settings(**overrides: Any) -> Settings:
    return Settings.model_validate(
        {
            "app_env": "test",
            "jira_webhook_secret": SECRET,
            "jira_project_keys": PROJECT,
            "jira_story_issue_types": ISSUE_TYPE,
            "jira_webhook_event": EVENT,
            "jira_webhook_max_body_bytes": LIMIT,
            **overrides,
        }
    )


def service(repo: InMemoryWebhookRepository) -> ReceiveJiraWebhook:
    return ReceiveJiraWebhook(
        JiraCloudSignatureVerifier(SECRET),
        repo,
        ScopePolicy(EVENT, frozenset({PROJECT}), frozenset({ISSUE_TYPE})),
    )


@pytest.fixture
def repo() -> InMemoryWebhookRepository:
    return InMemoryWebhookRepository()


@pytest.fixture
def handler(repo: InMemoryWebhookRepository) -> Any:
    h = WebhookHandler(service(repo), settings())
    yield h
    h.close()


def call(h: Any, ev: Any, context: Any = CONTEXT) -> tuple[int, dict[str, Any], dict[str, str]]:
    response = h(ev, context)
    assert set(response) == {"statusCode", "headers", "body", "isBase64Encoded"}
    assert response["isBase64Encoded"] is False
    return response["statusCode"], json.loads(response["body"]), response["headers"]


def error_code(h: Any, ev: Any) -> tuple[int, str]:
    status, body, _ = call(h, ev)
    return status, body["error"]["code"]


# ---- outcomes --------------------------------------------------------------------------------
def test_valid_webhook_is_accepted(handler: Any, repo: InMemoryWebhookRepository) -> None:
    body = body_bytes()
    status, content, hdrs = call(handler, event(body, headers(body)))
    assert status == 200
    assert content == {"status": "accepted", "deliveryId": "delivery-0001"}
    assert hdrs == {"content-type": "application/json", "x-request-id": "apigw-req-1"}
    assert repo.jobs == ["10001"]


@pytest.mark.parametrize(
    ("kw", "reason"),
    [
        ({"event": "jira:issue_updated"}, "event_not_supported"),
        ({"project": "ZZZ"}, "project_out_of_scope"),
        ({"issue_type": "Bug"}, "issue_type_out_of_scope"),
    ],
)
def test_out_of_scope_deliveries_are_ignored_with_a_reason(
    handler: Any, kw: dict[str, Any], reason: str
) -> None:
    body = body_bytes(**kw)
    status, content, _ = call(handler, event(body, headers(body, delivery_id="d-2")))
    assert (status, content) == (200, {"status": "ignored", "deliveryId": "d-2", "reason": reason})


def test_redelivery_is_duplicate(handler: Any, repo: InMemoryWebhookRepository) -> None:
    body = body_bytes()
    call(handler, event(body, headers(body)))
    status, content, _ = call(handler, event(body, headers(body)))
    assert (status, content) == (200, {"status": "duplicate", "deliveryId": "delivery-0001"})
    assert len(repo.jobs) == 1


def test_a_reused_delivery_id_with_another_body_is_422_and_changes_nothing(
    handler: Any, repo: InMemoryWebhookRepository
) -> None:
    first = body_bytes()
    call(handler, event(first, headers(first)))
    other = body_bytes(issue_id="20002", key="TST-2")
    with capture_logs() as logs:
        status, content, _ = call(handler, event(other, headers(other)))
    assert (status, content["error"]["code"]) == (422, "delivery_id_conflict")
    assert repo.jobs == ["10001"] and list(repo.code_change_requests) == ["10001"]
    (warning,) = [e for e in logs if e["event"] == "webhook_delivery_id_reused"]
    assert warning["log_level"] == "warning"
    assert warning["delivery_id"] == "delivery-0001" and warning["issue_key"] == "TST-2"
    assert warning["stored_sha256"] == hashlib.sha256(first).hexdigest()[:12]
    assert warning["received_sha256"] == hashlib.sha256(other).hexdigest()[:12]
    assert "body" not in warning and len(str(warning)) < 600


def test_two_delivery_ids_with_the_same_body_are_both_processed_normally(
    handler: Any, repo: InMemoryWebhookRepository
) -> None:
    body = body_bytes()
    first = call(handler, event(body, headers(body, delivery_id="d-a")))
    second = call(handler, event(body, headers(body, delivery_id="d-b")))
    assert first[0] == second[0] == 200
    assert (first[1]["status"], second[1]["status"]) == ("accepted", "duplicate")  # one Story


# ---- rejections from the use case -------------------------------------------------------------
@pytest.mark.parametrize(
    "signature",
    [None, "sha256=" + "0" * 64, "sha256=not-hex", "garbage", "sha1=" + "0" * 40],
    ids=["missing", "mismatch", "malformed", "no-method", "sha1"],
)
def test_bad_signatures_are_401_with_a_generic_body(handler: Any, signature: str | None) -> None:
    body = body_bytes()
    status, content, hdrs = call(handler, event(body, headers(body, signature=signature)))
    assert status == 401
    assert content == {"error": {"code": "unauthorized", "request_id": hdrs["x-request-id"]}}


def test_wrong_content_type_is_415(handler: Any) -> None:
    body = body_bytes()
    assert error_code(handler, event(body, headers(body, content_type="text/plain"))) == (
        415,
        "unsupported_media_type",
    )


@pytest.mark.parametrize("body", [b"", None])
def test_empty_or_missing_body_is_400(handler: Any, body: bytes | None) -> None:
    ev = event(body, headers(b""))
    assert error_code(handler, ev) == (400, "body_missing")


def test_body_key_absent_is_400_body_missing(handler: Any) -> None:
    ev = event(None, headers(b""))
    del ev["body"]
    assert error_code(handler, ev) == (400, "body_missing")


@pytest.mark.parametrize("delivery_id", [None, "has space", "x" * 256])
def test_missing_or_invalid_delivery_id_is_400(handler: Any, delivery_id: str | None) -> None:
    body = body_bytes()
    ev = event(body, headers(body, delivery_id=delivery_id))
    assert error_code(handler, ev) == (400, "delivery_id_invalid")


def test_invalid_json_is_400(handler: Any) -> None:
    body = b"{oops"
    assert error_code(handler, event(body, headers(body))) == (400, "payload_invalid")


# ---- exact bytes --------------------------------------------------------------------------------
def test_base64_body_is_verified_over_the_decoded_bytes(handler: Any) -> None:
    body = body_bytes()
    status, content, _ = call(handler, event(body, headers(body), b64=True))
    assert (status, content["status"]) == (200, "accepted")


def test_invalid_base64_is_400(handler: Any) -> None:
    ev = event("not base64!!", headers(b"x"), b64=True)
    assert error_code(handler, ev) == (400, "body_encoding_invalid")


def test_unpaired_surrogate_in_a_text_body_is_400(handler: Any) -> None:
    ev = event("\ud800", headers(b"x"))
    assert error_code(handler, ev) == (400, "body_encoding_invalid")


def test_non_ascii_body_is_verified_over_its_utf8_bytes(handler: Any) -> None:
    body = json.dumps(payload(summary="Café ✓ 日本語 😀"), ensure_ascii=False).encode()
    assert not body.isascii()
    status, content, _ = call(handler, event(body, headers(body)))
    assert (status, content["status"]) == (200, "accepted")


def test_escaped_characters_survive_unchanged(handler: Any) -> None:
    raw = json.dumps(payload(summary='caf\u00e9 "quoted"\nnext'), ensure_ascii=True).encode()
    assert b"\\u00e9" in raw and b"\\n" in raw and b'\\"' in raw
    status, content, _ = call(handler, event(raw, headers(raw)))
    assert (status, content["status"]) == (200, "accepted")


@pytest.mark.parametrize("indent", [None, 2, 4])
def test_pretty_and_compact_bodies_each_verify_over_their_own_bytes(
    handler: Any, indent: int | None
) -> None:
    raw = json.dumps(payload(), indent=indent, separators=None if indent else (",", ":")).encode()
    status, content, _ = call(handler, event(raw, headers(raw, delivery_id=f"d-{indent}")))
    assert (status, content["status"]) == (200, "accepted")


def test_a_re_serialised_body_fails_the_signature(handler: Any) -> None:
    original = body_bytes()  # indented
    reserialised = json.dumps(json.loads(original)).encode()
    assert reserialised != original
    ev = event(reserialised, headers(original))  # signature over the original bytes
    assert error_code(handler, ev) == (401, "unauthorized")


# ---- event shape ---------------------------------------------------------------------------------
def test_header_names_are_case_insensitive(handler: Any) -> None:
    body = body_bytes()
    mixed = {
        "Content-Type": "application/json",
        "X-Hub-Signature": headers(body)["x-hub-signature"],
        "X-Atlassian-Webhook-Identifier": "delivery-0001",
    }
    status, content, _ = call(handler, event(body, mixed))
    assert (status, content["status"]) == (200, "accepted")


def test_non_string_header_values_are_ignored(handler: Any) -> None:
    body = body_bytes()
    h: dict[str, Any] = {**headers(body), "x-retries": 3, "x-list": ["a"]}
    assert call(handler, event(body, h))[0] == 200


@pytest.mark.parametrize("hdrs", ["absent", None])
def test_missing_or_null_headers_are_treated_as_empty(handler: Any, hdrs: Any) -> None:
    body = body_bytes()
    ev = event(body, None)
    if hdrs == "absent":
        del ev["headers"]
    assert error_code(handler, ev) == (415, "unsupported_media_type")


@pytest.mark.parametrize("ev", [None, [], "body", 7])
def test_non_dict_event_is_400(handler: Any, ev: Any) -> None:
    assert error_code(handler, ev) == (400, "event_invalid")


def test_non_dict_headers_are_400(handler: Any) -> None:
    assert error_code(handler, event(b"{}", ["content-type"])) == (400, "event_invalid")


@pytest.mark.parametrize("body", [{"a": 1}, 12, ["x"]])
def test_non_string_body_is_400(handler: Any, body: Any) -> None:
    ev = event(None, headers(b"{}"))
    ev["body"] = body
    assert error_code(handler, ev) == (400, "event_invalid")


@pytest.mark.parametrize("method", ["GET", "PUT", "post"])
def test_methods_other_than_post_are_405(
    handler: Any, repo: InMemoryWebhookRepository, method: str
) -> None:
    body = body_bytes()
    assert error_code(handler, event(body, headers(body), method=method)) == (
        405,
        "method_not_allowed",
    )
    assert repo.calls == 0


# ---- limits, configuration and failures --------------------------------------------------------
def test_oversize_body_is_413_even_when_signed(
    handler: Any, repo: InMemoryWebhookRepository
) -> None:
    body = body_bytes(summary="x" * (LIMIT + 10))
    assert error_code(handler, event(body, headers(body))) == (413, "payload_too_large")
    assert error_code(handler, event(body, headers(body), b64=True)) == (413, "payload_too_large")
    assert repo.calls == 0


def test_oversize_encoded_bodies_are_refused_before_decoding(handler: Any) -> None:
    assert error_code(handler, event("!" * (LIMIT * 4 // 3 + 5), {}, b64=True)) == (
        413,
        "payload_too_large",
    )
    assert error_code(handler, event("x" * (LIMIT + 1), {})) == (413, "payload_too_large")


class _NoEncode(str):
    __slots__ = ()

    def encode(self, *_args: Any, **_kwargs: Any) -> bytes:
        raise AssertionError("encode must not be called for an oversized text body")


def test_an_oversized_text_body_is_refused_before_encoding(handler: Any) -> None:
    ev = event(None, {})
    ev["body"] = _NoEncode("x" * (LIMIT + 1))
    assert error_code(handler, ev) == (413, "payload_too_large")


def test_multibyte_body_over_the_byte_limit_is_413(handler: Any) -> None:
    text = "é" * (LIMIT // 2 + 1)  # under the limit in characters, over it in UTF-8 bytes
    assert len(text) < LIMIT
    assert error_code(handler, event(text, {})) == (413, "payload_too_large")


def test_body_exactly_at_the_limit_is_accepted(handler: Any) -> None:
    base = len(body_bytes(summary=""))
    body = body_bytes(summary="y" * (LIMIT - base))
    assert len(body) == LIMIT
    assert call(handler, event(body, headers(body)))[0] == 200


def test_unconfigured_webhook_is_503(capsys: pytest.CaptureFixture[str]) -> None:
    h = WebhookHandler(None, settings())
    try:
        body = body_bytes()
        assert error_code(h, event(body, headers(body))) == (503, "webhook_not_configured")
    finally:
        h.close()
    assert "webhook_unavailable" in capsys.readouterr().out


def test_persistence_failure_is_500_without_driver_text(
    repo: InMemoryWebhookRepository, capsys: pytest.CaptureFixture[str]
) -> None:
    repo.fail = True
    h = WebhookHandler(service(repo), settings())
    try:
        body = body_bytes()
        response = h(event(body, headers(body)), CONTEXT)
    finally:
        h.close()
    assert response["statusCode"] == 500
    assert json.loads(response["body"])["error"]["code"] == "internal_error"
    assert "boom" not in response["body"]
    assert "webhook_failed" in capsys.readouterr().out


class _Exploding:
    async def handle(self, raw_body: bytes, headers: Any) -> Any:
        raise RuntimeError("secret driver text")


def test_unexpected_exception_is_500_and_logs_only_the_class_name(
    capsys: pytest.CaptureFixture[str],
) -> None:
    h = WebhookHandler(_Exploding(), settings())  # type: ignore[arg-type]
    try:
        body = body_bytes()
        response = h(event(body, headers(body)), CONTEXT)
    finally:
        h.close()
    assert response["statusCode"] == 500
    assert json.loads(response["body"])["error"]["code"] == "internal_error"
    out = capsys.readouterr().out
    assert "RuntimeError" in out and "secret driver text" not in out
    assert "secret driver text" not in response["body"]


# ---- request id ------------------------------------------------------------------------------------
def test_a_valid_request_id_header_wins(handler: Any) -> None:
    body = body_bytes()
    ev = event(body, headers(body, extra={"X-Request-ID": "client.req_1-a"}))
    assert call(handler, ev)[2]["x-request-id"] == "client.req_1-a"


def test_an_invalid_request_id_header_falls_back_to_the_api_gateway_id(handler: Any) -> None:
    body = body_bytes()
    ev = event(body, headers(body, extra={"x-request-id": "bad id!"}))
    assert call(handler, ev)[2]["x-request-id"] == "apigw-req-1"


def test_then_the_lambda_request_id(handler: Any) -> None:
    body = body_bytes(project="ZZZ")
    ev = event(body, headers(body, signature=None), request_id="not valid!")
    _, content, hdrs = call(handler, ev)
    assert hdrs["x-request-id"] == "lambda-req-1"
    assert content["error"]["request_id"] == "lambda-req-1"


def test_then_a_generated_id(handler: Any) -> None:
    ev = event(b"", {}, request_id="")
    _, content, hdrs = call(handler, ev, context=None)
    rid = hdrs["x-request-id"]
    assert len(rid) == 32 and int(rid, 16) >= 0
    assert content["error"]["request_id"] == rid


@pytest.fixture
def json_logging() -> Iterator[None]:
    saved = structlog.get_config()
    configure_logging("INFO", json_output=True)
    yield
    structlog.configure(**saved)


@pytest.mark.usefixtures("json_logging")
def test_the_request_id_is_bound_to_the_logs(
    handler: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    body = body_bytes()
    call(handler, event(body, headers(body, extra={"x-request-id": "trace-me"})))
    lines = [json.loads(x) for x in capsys.readouterr().out.splitlines() if x.startswith("{")]
    processed = [x for x in lines if x["event"] == "webhook_processed"]
    assert processed and processed[0]["request_id"] == "trace-me"


# ---- warm path --------------------------------------------------------------------------------------
class _LoopRecordingRepository(InMemoryWebhookRepository):
    def __init__(self) -> None:
        super().__init__()
        self.loops: list[asyncio.AbstractEventLoop] = []

    async def record(self, delivery: ReceivedDelivery) -> Outcome:
        self.loops.append(asyncio.get_running_loop())
        return await super().record(delivery)


def test_one_event_loop_serves_every_warm_invocation() -> None:
    repo = _LoopRecordingRepository()
    h = WebhookHandler(service(repo), settings())
    try:
        for n in range(2):
            body = body_bytes(issue_id=str(n), key=f"TST-{n}")
            assert call(h, event(body, headers(body, delivery_id=f"d-{n}")))[0] == 200
    finally:
        h.close()
    assert len(repo.loops) == 2 and repo.loops[0] is repo.loops[1]


def test_the_entry_point_builds_once_and_reuses_the_handler(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    builds: list[Settings] = []

    def fake_settings() -> Settings:
        cfg = Settings.model_validate({"app_env": "test"})  # webhook not configured
        builds.append(cfg)
        return cfg

    monkeypatch.setattr(lambda_handler, "get_settings", fake_settings)
    lambda_handler.reset()
    try:
        body = body_bytes()
        first = lambda_handler.lambda_handler(event(body, headers(body)), CONTEXT)
        second = lambda_handler.lambda_handler(event(body, headers(body)), CONTEXT)
    finally:
        lambda_handler.reset()
    assert first["statusCode"] == second["statusCode"] == 503
    assert len(builds) == 1


@pytest.mark.parametrize("env", ["staging", "production"])
def test_a_deployed_lambda_without_webhook_config_refuses_to_start(
    env: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ACCA_AWS_ENDPOINT_URL")
    unconfigured = Settings.model_validate({"app_env": env, "jira_project_keys": PROJECT})
    with pytest.raises(lambda_handler.WebhookNotConfiguredError, match="JIRA_WEBHOOK_SECRET"):
        WebhookHandler.from_settings(unconfigured)


def test_a_deployed_cold_start_without_webhook_config_is_503_and_retried(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("ACCA_AWS_ENDPOINT_URL")
    builds: list[Settings] = []

    def fake_settings() -> Settings:
        cfg = Settings.model_validate({"app_env": "staging"})  # no secret, no project keys
        builds.append(cfg)
        return cfg

    monkeypatch.setattr(lambda_handler, "get_settings", fake_settings)
    lambda_handler.reset()
    try:
        body = body_bytes()
        first = lambda_handler.lambda_handler(event(body, headers(body)), CONTEXT)
        second = lambda_handler.lambda_handler(event(body, headers(body)), CONTEXT)
        assert lambda_handler._handler is None
    finally:
        lambda_handler.reset()
    for response in (first, second):
        assert response["statusCode"] == 503
        assert json.loads(response["body"]) == {
            "error": {"code": "webhook_not_configured", "request_id": "apigw-req-1"}
        }
        assert response["headers"]["x-request-id"] == "apigw-req-1"
    assert len(builds) == 2  # the failed cold start is not cached
    # the cold start configures JSON logging before it refuses, so the lines are on stdout
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line]
    unavailable = [x for x in lines if x["event"] == "webhook_unavailable"]
    assert [(x["level"], x["reason"], x["request_id"]) for x in unavailable] == [
        ("error", "not_configured", "apigw-req-1")
    ] * 2


def test_an_invalid_configuration_at_cold_start_is_500_and_logs_only_the_class(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[int] = []

    def broken_settings() -> Settings:
        calls.append(1)
        if len(calls) == 1:
            # a Settings ValidationError whose message would quote the offending value
            return Settings.model_validate({"app_env": "test", "llm_provider": "secret-value"})
        return Settings.model_validate({"app_env": "test"})

    monkeypatch.setattr(lambda_handler, "get_settings", broken_settings)
    lambda_handler.reset()
    try:
        body = body_bytes()
        ev = event(body, {**headers(body), "x-request-id": "req-cfg-1"})
        with capture_logs() as logs:
            failed = lambda_handler.lambda_handler(ev, CONTEXT)
        recovered = lambda_handler.lambda_handler(event(body, headers(body)), CONTEXT)
    finally:
        lambda_handler.reset()
    assert failed["statusCode"] == 500
    assert json.loads(failed["body"]) == {
        "error": {"code": "internal_error", "request_id": "req-cfg-1"}
    }
    unavailable = [x for x in logs if x["event"] == "webhook_unavailable"]
    assert unavailable == [
        {
            "event": "webhook_unavailable",
            "log_level": "error",
            "reason": "config_invalid",
            "error": "ValidationError",
        }
    ]
    assert "secret-value" not in repr(logs) and "secret-value" not in failed["body"]
    # the next invocation builds again (development without webhook config: 503 per request)
    assert recovered["statusCode"] == 503 and len(calls) == 2


def test_a_settings_failure_before_logging_is_configured_logs_one_json_line(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken_settings() -> Settings:
        return Settings.model_validate({"app_env": "test", "llm_provider": "secret-value"})

    monkeypatch.setattr(lambda_handler, "get_settings", broken_settings)
    saved = structlog.get_config()
    structlog.reset_defaults()  # a fresh execution environment: nothing configured yet
    lambda_handler.reset()
    try:
        body = body_bytes()
        failed = lambda_handler.lambda_handler(event(body, headers(body)), CONTEXT)
    finally:
        lambda_handler.reset()
        structlog.configure(**saved)
    assert failed["statusCode"] == 500
    out = capsys.readouterr().out
    lines = [json.loads(line) for line in out.splitlines() if line]  # every line is JSON
    unavailable = [x for x in lines if x["event"] == "webhook_unavailable"]
    assert len(unavailable) == 1
    assert unavailable[0]["reason"] == "config_invalid"
    assert unavailable[0]["error"] == "ValidationError"
    assert "secret-value" not in out


def test_the_handler_logs_delivery_ids_with_the_public_printable_helper() -> None:
    from ai_code_change_agent.application.webhooks import receive

    assert receive.printable is receive._printable
    assert vars(lambda_handler)["printable"] is receive.printable
    assert receive.printable("a\x00b\u00e9", 64) == "a?b?"


# ---- wiring and isolation -----------------------------------------------------------------------
def test_composition_reuses_the_ingress_wiring() -> None:
    assert composition.build_webhook_service is intake.build_webhook_service
    assert composition.app_table is intake.app_table


def test_the_handler_imports_no_web_framework_or_agent_stack() -> None:
    banned = (
        "fastapi",
        "starlette",
        "uvicorn",
        "mangum",
        "langchain",
        "langchain_core",
        "langgraph",
        "deepagents",
        "anthropic",
        "httpx",
    )
    code = (
        "import sys, ai_code_change_agent.ingress.lambda_handler\n"
        f"print(sorted(m for m in {banned!r} if m in sys.modules))"
    )
    out = subprocess.run(  # noqa: S603 - our own interpreter, fixed arguments
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert out.stdout.strip() == "[]"


# ---- log hygiene -----------------------------------------------------------------------------------
class _FailingRepository(InMemoryWebhookRepository):
    async def record(self, delivery: ReceivedDelivery) -> Outcome:
        raise PersistenceError("boom-driver-text", aws_code="ProvisionedThroughputExceeded")


def test_persistence_failure_logs_only_the_class_and_aws_code() -> None:
    h = WebhookHandler(service(_FailingRepository()), settings())
    try:
        body = body_bytes()
        with capture_logs() as logs:
            response = h(event(body, headers(body)), CONTEXT)
    finally:
        h.close()
    assert response["statusCode"] == 500
    failed = [x for x in logs if x["event"] == "webhook_failed"]
    assert failed == [
        {
            "event": "webhook_failed",
            "log_level": "error",
            "reason": "database_error",
            "delivery_id": "delivery-0001",
            "error": "PersistenceError",
            "aws_code": "ProvisionedThroughputExceeded",
        }
    ]
    assert "boom-driver-text" not in repr(logs) and "boom-driver-text" not in response["body"]


def _malformed(kind: str) -> Any:
    body = b'{"secret-payload": 1}'
    if kind == "event":
        return ["secret-payload"]
    if kind == "headers":
        return event(body, ["secret-payload"])
    if kind == "body":
        ev = event(None, headers(body))
        ev["body"] = {"secret-payload": 1}
        return ev
    if kind == "method":
        return event(body, headers(body), method="GET")
    return event("secret-payload!!", headers(body), b64=True)


@pytest.mark.parametrize(
    ("kind", "status", "reason"),
    [
        ("event", 400, "event_invalid"),
        ("headers", 400, "event_invalid"),
        ("body", 400, "event_invalid"),
        ("method", 405, "method_not_allowed"),
        ("encoding", 400, "body_encoding_invalid"),
    ],
)
def test_malformed_events_are_logged_as_rejections_without_content(
    handler: Any, kind: str, status: int, reason: str
) -> None:
    with capture_logs() as logs:
        assert error_code(handler, _malformed(kind)) == (status, reason)
    rejected = [x for x in logs if x["event"] == "webhook_rejected"]
    assert len(rejected) == 1
    assert rejected[0]["log_level"] == "warning" and rejected[0]["reason"] == reason
    assert "secret-payload" not in repr(logs)


def test_comment_events_map_to_http_200_with_their_outcome(repo: InMemoryWebhookRepository) -> None:
    """ADR-022 through the native handler: an ordinary comment and an unauthorised author are
    `ignored`, an authorised `/acca revise` is `accepted` (a revise job), a redelivery
    `duplicate`; every one is HTTP 200, so Jira never retries them."""
    from tests.support.jira import ALLOWED_ACCOUNT, comment_payload

    svc = ReceiveJiraWebhook(
        JiraCloudSignatureVerifier(SECRET),
        repo,
        ScopePolicy(
            EVENT,
            frozenset({PROJECT}),
            frozenset({ISSUE_TYPE}),
            revision_allowed_account_ids=frozenset({ALLOWED_ACCOUNT}),
        ),
    )
    h = WebhookHandler(svc, settings(jira_webhook_max_body_bytes=8192))
    story = body_bytes()
    assert h(event(story, headers(story, delivery_id="s")), CONTEXT)["statusCode"] == 200

    def send(data: dict[str, Any], delivery_id: str) -> dict[str, Any]:
        body = json.dumps(data).encode()
        response = h(event(body, headers(body, delivery_id=delivery_id)), CONTEXT)
        assert response["statusCode"] == 200
        return dict(json.loads(response["body"]))

    assert send(comment_payload("nice work"), "c0")["status"] == "ignored"
    assert send(comment_payload(author="557058:x"), "c1")["status"] == "ignored"
    assert send(comment_payload(), "c2")["status"] == "accepted"
    assert send(comment_payload(), "c3")["status"] == "duplicate"
    assert repo.revision_jobs == ["20001"]


def test_the_webhook_service_takes_its_revision_policy_from_settings() -> None:
    """ADR-022 wiring: Settings -> ScopePolicy (event, allowed accounts, feedback bound)."""
    built = intake.build_webhook_service(
        settings(
            jira_revision_allowed_account_ids="557058:aaaa,557058:bbbb",
            jira_revision_max_feedback_chars=1500,
        ),
        SimpleNamespace(dynamodb=object()),  # type: ignore[arg-type]
    )
    policy = built._policy
    assert policy.revision_event == "comment_created"
    assert policy.revision_allowed_account_ids == {"557058:aaaa", "557058:bbbb"}
    assert policy.revision_max_feedback_chars == 1500
    empty = intake.build_webhook_service(settings(), SimpleNamespace(dynamodb=object()))  # type: ignore[arg-type]
    assert empty._policy.revision_allowed_account_ids == frozenset()  # fail closed by default
