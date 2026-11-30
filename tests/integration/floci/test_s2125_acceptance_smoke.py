"""S2125 acceptance probe of the bootstrapped local Floci resources.

Unlike the other Floci tests, a missing emulator is a failure. The probe uses the
application client factory, dummy credentials, and an explicit loopback endpoint.
Ambient AWS profile, endpoint, and keys are set to values that must be ignored.
It never reads the developer AWS config and never calls production AWS.

Writes use a unique key prefix on the bootstrapped tables and bucket, then delete
those keys. The live job queue is described and not consumed.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any
from urllib.parse import urlsplit

import pytest
from botocore.exceptions import ClientError  # type: ignore[import-untyped]

from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.integrations.aws import AwsClients
from ai_code_change_agent.integrations.aws.identity import caller_arn
from tests.support.floci import FLOCI_ENDPOINT, floci_reachable

LOCAL_ACCOUNT = "000000000000"
LOCAL_ARN = "arn:aws:iam::000000000000:root"
APP_TABLE = "acca-local-app"
CHECKPOINT_TABLE = "acca-local-checkpoints"
JOB_QUEUE = "acca-local-jobs"
ARTIFACT_BUCKET = "acca-local-artifacts"
SCRATCH_BUCKET = "acca-local-scratch"


def _require_floci() -> str:
    reason = floci_reachable()
    if reason is not None:
        pytest.fail(reason)
    return FLOCI_ENDPOINT


def _clients(monkeypatch: pytest.MonkeyPatch, endpoint: str) -> AwsClients:
    monkeypatch.setenv("AWS_PROFILE", "does-not-exist")
    monkeypatch.setenv("AWS_DEFAULT_PROFILE", "does-not-exist")
    monkeypatch.setenv("AWS_ENDPOINT_URL", "https://dynamodb.us-east-1.amazonaws.com")
    monkeypatch.setenv("AWS_ENDPOINT_URL_DYNAMODB", "https://dynamodb.us-east-1.amazonaws.com")
    monkeypatch.setenv("AWS_ENDPOINT_URL_SQS", "https://sqs.us-east-1.amazonaws.com")
    monkeypatch.setenv("AWS_ENDPOINT_URL_S3", "https://s3.us-east-1.amazonaws.com")
    monkeypatch.setenv("AWS_ENDPOINT_URL_STS", "https://sts.us-east-1.amazonaws.com")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIA_NOT_A_REAL_KEY")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "not-a-real-secret")
    settings = Settings(
        _env_file=None,
        app_env="development",
        ACCA_AWS_ENDPOINT_URL=endpoint,
        ACCA_AWS_REGION="us-east-1",
        ACCA_DYNAMODB_TABLE_NAME=APP_TABLE,
        ACCA_DYNAMODB_CHECKPOINT_TABLE_NAME=CHECKPOINT_TABLE,
        ACCA_SQS_JOB_QUEUE_NAME=JOB_QUEUE,
        ACCA_S3_BUCKET_NAME=ARTIFACT_BUCKET,
    )
    aws = AwsClients(settings)
    for client in (aws.dynamodb, aws.sqs, aws.s3, aws.sts):
        assert client.meta.endpoint_url == endpoint
    assert aws.session.get_credentials().access_key == "test"
    return aws


def _ttl(client: Any, table: str) -> tuple[str, str]:
    described = client.describe_time_to_live(TableName=table)["TimeToLiveDescription"]
    return described["TimeToLiveStatus"], described.get("AttributeName", "")


def test_bootstrapped_floci_stays_on_loopback_and_round_trips(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    endpoint = _require_floci()
    aws = _clients(monkeypatch, endpoint)
    identity = aws.sts.get_caller_identity()
    assert identity["Account"] == LOCAL_ACCOUNT
    assert caller_arn(aws.sts) == LOCAL_ARN == identity["Arn"]

    tables = set(aws.dynamodb.list_tables()["TableNames"])
    assert {APP_TABLE, CHECKPOINT_TABLE} <= tables
    app = aws.dynamodb.describe_table(TableName=APP_TABLE)["Table"]
    assert app["TableStatus"] == "ACTIVE"
    assert [key["AttributeName"] for key in app["KeySchema"]] == ["PK", "SK"]
    assert {index["IndexName"] for index in app["GlobalSecondaryIndexes"]} == {
        "GSI1",
        "GSI2",
        "GSI3",
    }
    checkpoints = aws.dynamodb.describe_table(TableName=CHECKPOINT_TABLE)["Table"]
    assert checkpoints["TableStatus"] == "ACTIVE"
    assert [key["AttributeName"] for key in checkpoints["KeySchema"]] == ["PK", "SK"]
    assert _ttl(aws.dynamodb, APP_TABLE) == ("ENABLED", "expires_at")
    assert _ttl(aws.dynamodb, CHECKPOINT_TABLE) == ("ENABLED", "ttl")

    token = uuid.uuid4().hex
    pk = f"S2125SMOKE#{token}"
    item = {"PK": {"S": pk}, "SK": {"S": "probe"}, "marker": {"S": token}}
    aws.dynamodb.put_item(
        TableName=APP_TABLE,
        Item=item,
        ConditionExpression="attribute_not_exists(PK)",
    )
    with pytest.raises(ClientError) as conditional:
        aws.dynamodb.put_item(
            TableName=APP_TABLE,
            Item=item,
            ConditionExpression="attribute_not_exists(PK)",
        )
    assert conditional.value.response["Error"]["Code"] == "ConditionalCheckFailedException"
    other = {"PK": {"S": pk}, "SK": {"S": "txn"}, "marker": {"S": token}}
    try:
        aws.dynamodb.transact_write_items(
            TransactItems=[{"Put": {"TableName": APP_TABLE, "Item": other}}]
        )
        got = aws.dynamodb.get_item(TableName=APP_TABLE, Key={"PK": {"S": pk}, "SK": {"S": "txn"}})
        assert got["Item"]["marker"]["S"] == token
    finally:
        for sk in ("probe", "txn"):
            aws.dynamodb.delete_item(TableName=APP_TABLE, Key={"PK": {"S": pk}, "SK": {"S": sk}})

    jobs = aws.sqs.get_queue_url(QueueName=JOB_QUEUE)["QueueUrl"]
    dlq = aws.sqs.get_queue_url(QueueName=f"{JOB_QUEUE}-dlq")["QueueUrl"]
    parsed = urlsplit(jobs)
    assert parsed.hostname in {"127.0.0.1", "localhost", "::1"}
    assert parsed.path == f"/{LOCAL_ACCOUNT}/{JOB_QUEUE}"
    attrs = aws.sqs.get_queue_attributes(
        QueueUrl=jobs,
        AttributeNames=["VisibilityTimeout", "ReceiveMessageWaitTimeSeconds", "RedrivePolicy"],
    )["Attributes"]
    assert attrs["VisibilityTimeout"] == "300"
    assert attrs["ReceiveMessageWaitTimeSeconds"] == "20"
    redrive = json.loads(attrs["RedrivePolicy"])
    dlq_arn = aws.sqs.get_queue_attributes(QueueUrl=dlq, AttributeNames=["QueueArn"])["Attributes"][
        "QueueArn"
    ]
    assert redrive["deadLetterTargetArn"] == dlq_arn
    assert str(redrive["maxReceiveCount"]) == "20"

    probe_name = f"s2125-smoke-{token}"
    probe_url = aws.sqs.create_queue(QueueName=probe_name)["QueueUrl"]
    try:
        aws.sqs.send_message(QueueUrl=probe_url, MessageBody=token)
        received = aws.sqs.receive_message(
            QueueUrl=probe_url, MaxNumberOfMessages=1, WaitTimeSeconds=2
        )
        message = received["Messages"][0]
        assert message["Body"] == token
        aws.sqs.delete_message(QueueUrl=probe_url, ReceiptHandle=message["ReceiptHandle"])
        again = aws.sqs.receive_message(
            QueueUrl=probe_url, MaxNumberOfMessages=1, WaitTimeSeconds=1
        )
        assert "Messages" not in again
    finally:
        aws.sqs.delete_queue(QueueUrl=probe_url)

    for bucket in (ARTIFACT_BUCKET, SCRATCH_BUCKET):
        aws.s3.head_bucket(Bucket=bucket)
    body = token.encode()
    key = f"s2125-smoke/{token}.bin"
    aws.s3.put_object(Bucket=ARTIFACT_BUCKET, Key=key, Body=body)
    try:
        loaded = aws.s3.get_object(Bucket=ARTIFACT_BUCKET, Key=key)["Body"].read()
        assert loaded == body
        assert hashlib.sha256(loaded).hexdigest() == hashlib.sha256(body).hexdigest()
        with pytest.raises(ClientError) as missing:
            aws.s3.get_object(Bucket=ARTIFACT_BUCKET, Key=f"s2125-smoke/missing-{token}")
        assert missing.value.response["Error"]["Code"] in {"NoSuchKey", "404"}
    finally:
        aws.s3.delete_object(Bucket=ARTIFACT_BUCKET, Key=key)
