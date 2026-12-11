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
    "dynamodb": _Stub(list_tables={"TableNames": ["acca-local-app"]}, query={"Count": 0}),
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
    monkeypatch.setattr(local_status, "app_table_name", lambda: "acca-local-app")


def _outbox_client(counts: dict[str, int], pages: int = 1) -> local_status.Client:
    """Empty SQS, DynamoDB answering the GSI3 count of each partition (split over `pages`)."""
    seen: dict[str, int] = {}

    def query(**kw: Any) -> Any:
        assert kw["IndexName"] == "GSI3" and kw["Select"] == "COUNT"
        partition = kw["ExpressionAttributeValues"][":p"]["S"]
        page = seen.get(partition, 0)
        seen[partition] = page + 1
        total = counts.get(partition, 0)
        share = total // pages + (total % pages if page == pages - 1 else 0)
        response: dict[str, Any] = {"Count": share}
        if page < pages - 1:
            response["LastEvaluatedKey"] = {"PK": {"S": "x"}}
        return response

    return _client({**HEALTHY, "dynamodb": _Stub(query=query), "sqs": _queue_stub("0", "0")})


def _queue_stub(waiting: str, in_flight: str) -> _Stub:
    return _Stub(
        get_queue_url={"QueueUrl": "http://x/q"},
        get_queue_attributes={
            "Attributes": {
                "ApproximateNumberOfMessages": waiting,
                "ApproximateNumberOfMessagesNotVisible": in_flight,
            }
        },
    )


@pytest.mark.parametrize("partition", ["DISPATCH", "SWEEP", "DEADHOOK", "REPORTDUE"])
def test_an_actionable_outbox_item_is_not_idle_even_with_an_empty_queue(
    partition: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert local_status.main(["idle"], client=_outbox_client({partition: 3}, pages=2)) == 1
    out = capsys.readouterr().out
    assert f"outbox {partition}: 3" in out and "FORCE=1" in out
    assert out.count("outbox ") == 1  # only the blocking partition is named


def test_terminal_jobs_carry_no_outbox_keys_so_completed_or_dead_only_is_idle(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert local_status.main(["idle"], client=_outbox_client({})) == 0
    assert "idle" in capsys.readouterr().out


def test_sqs_in_flight_and_an_outbox_item_are_both_reported(
    capsys: pytest.CaptureFixture[str],
) -> None:
    client = _client(
        {**HEALTHY, "dynamodb": _Stub(query={"Count": 1}), "sqs": _queue_stub("0", "1")}
    )
    assert local_status.main(["idle"], client=client) == 1
    out = capsys.readouterr().out
    assert "0 waiting, 1 in flight" in out and "outbox DISPATCH: 1" in out


def test_queue_shows_the_outbox_counts(capsys: pytest.CaptureFixture[str]) -> None:
    assert local_status.main(["queue"], client=_outbox_client({"SWEEP": 2})) == 0
    assert "outbox SWEEP: 2" in capsys.readouterr().out


def test_idle_fails_closed_when_the_application_table_is_missing() -> None:
    client = _client({**HEALTHY, "dynamodb": _Stub(query=_missing), "sqs": _queue_stub("0", "0")})
    assert local_status.main(["idle"], client=client) == 1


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
