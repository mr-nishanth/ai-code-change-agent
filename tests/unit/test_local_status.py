"""scripts/local_status.py against stub clients: read-only calls only, clear missing-resource hints."""

from typing import Any

import pytest
from botocore.exceptions import ClientError, EndpointConnectionError  # type: ignore[import-untyped]
from scripts import local_status


class _Stub:
    def __init__(self, **answers: Any) -> None:
        self._answers = answers

    def __getattr__(self, name: str) -> Any:
        answer = self._answers[name]
        return answer if callable(answer) else (lambda **_: answer)


def _missing(**_: object) -> Any:
    raise ClientError({"Error": {"Code": "ResourceNotFoundException"}}, "op")


def _client(services: dict[str, _Stub]) -> local_status.Client:
    return lambda service: services[service]


HEALTHY = {
    "dynamodb": _Stub(list_tables={"TableNames": ["acca-local-app"]}),
    "s3": _Stub(list_buckets={"Buckets": [{"Name": "acca-local-artifacts"}]}),
    "sqs": _Stub(
        list_queues={
            "QueueUrls": ["http://x/000/acca-local-jobs", "http://x/000/acca-local-jobs-dlq"]
        },
        get_queue_url={"QueueUrl": "http://x/q"},
        get_queue_attributes={
            "Attributes": {
                "ApproximateNumberOfMessages": "2",
                "ApproximateNumberOfMessagesNotVisible": "1",
            }
        },
    ),
    "lambda": _Stub(
        get_function_configuration={
            "State": "Active",
            "Runtime": "python3.12",
            "Architectures": ["arm64"],
            "LastModified": "now",
        }
    ),
    "apigatewayv2": _Stub(
        get_apis={"Items": [{"Name": "acca-local-webhook", "ApiId": "abc123"}]},
        get_routes={"Items": [{"RouteKey": "POST /webhooks/jira"}]},
    ),
}


@pytest.mark.parametrize("section", ["infra", "lambda", "queue"])
def test_healthy_sections_pass(section: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert local_status.main([section], client=_client(HEALTHY)) == 0
    out = capsys.readouterr().out
    expected = {"infra": "acca-local-app", "lambda": "abc123", "queue": "2 waiting, 1 in flight"}
    assert expected[section] in out


def test_lambda_shows_the_pinned_ngrok_command_never_a_bare_port(
    capsys: pytest.CaptureFixture[str],
) -> None:
    local_status.main(["lambda"], client=_client(HEALTHY))
    out = capsys.readouterr().out
    assert "--host-header=abc123.execute-api.localhost.floci.io:4566" in out


def test_missing_function_and_queue_point_at_the_make_target(
    capsys: pytest.CaptureFixture[str],
) -> None:
    services = {
        **HEALTHY,
        "lambda": _Stub(get_function_configuration=_missing),
        "sqs": _Stub(get_queue_url=_missing),
    }
    assert local_status.main(["lambda"], client=_client(services)) == 1
    assert local_status.main(["queue"], client=_client(services)) == 1
    out = capsys.readouterr().out
    assert "make lambda-deploy-local" in out and "make infra-bootstrap" in out


def test_unreachable_floci_is_reported_without_a_traceback(
    capsys: pytest.CaptureFixture[str],
) -> None:
    def down(service: str) -> Any:
        raise EndpointConnectionError(endpoint_url="http://127.0.0.1:4566/")

    assert local_status.main(["infra"], client=down) == 1
    assert "Floci not reachable" in capsys.readouterr().err


@pytest.fixture(autouse=True)
def _default_queue_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(local_status, "job_queue_name", lambda: "acca-local-jobs")


def _queue_with(waiting: str, in_flight: str) -> local_status.Client:
    sqs = _Stub(
        get_queue_url={"QueueUrl": "http://x/q"},
        get_queue_attributes={
            "Attributes": {
                "ApproximateNumberOfMessages": waiting,
                "ApproximateNumberOfMessagesNotVisible": in_flight,
            }
        },
    )
    return _client({**HEALTHY, "sqs": sqs})


@pytest.mark.parametrize(
    ("waiting", "in_flight", "code"), [("0", "0", 0), ("1", "0", 1), ("0", "2", 1)]
)
def test_idle_only_when_nothing_waits_or_is_in_flight(
    waiting: str, in_flight: str, code: int
) -> None:
    assert local_status.main(["idle"], client=_queue_with(waiting, in_flight)) == code


def test_idle_fails_closed_on_a_missing_queue_or_unreachable_floci() -> None:
    missing = _client({**HEALTHY, "sqs": _Stub(get_queue_url=_missing)})
    assert local_status.main(["idle"], client=missing) == 1

    def down(service: str) -> Any:
        raise EndpointConnectionError(endpoint_url="http://127.0.0.1:4566/")

    assert local_status.main(["idle"], client=down) == 1
