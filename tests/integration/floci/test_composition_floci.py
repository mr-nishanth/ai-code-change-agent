"""The switched composition against Floci: webhook intake (the Lambda handler) and the worker.

Each test uses its own `s2116-<uuid>` tables, queue (+ DLQ) and bucket, deleted afterwards; Settings carry an
explicit loopback endpoint and `app_table` sets `AWS_PROFILE`/`AWS_ENDPOINT_URL` to unusable values
to prove they are ignored."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.composition import require_execution_image, worker_app
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.ingress.lambda_handler import WebhookHandler
from ai_code_change_agent.persistence.dynamodb import Table
from tests.support.apigw import post
from tests.support.dynamo import JobQueues, create_table, local_clients
from tests.support.fake_github import FAKE_PAT
from tests.support.floci import FLOCI_ENDPOINT, unique_name
from tests.support.jira import EVENT, PROJECT, SECRET, body_bytes, headers

pytestmark = [pytest.mark.floci, pytest.mark.integration]
ENV_EXAMPLE = (Path(__file__).resolve().parents[3] / ".env.example").read_text()


def _settings(floci: str, **kw: Any) -> Settings:
    return Settings.model_validate(
        {"app_env": "test", "log_json": True, "APP_AWS_ENDPOINT_URL": floci} | kw
    )


def _items(table: Table) -> list[dict[str, Any]]:
    client = local_clients(FLOCI_ENDPOINT).dynamodb
    items: list[dict[str, Any]] = []
    kwargs: dict[str, Any] = {"TableName": table.name, "ConsistentRead": True}
    while True:
        page = client.scan(**kwargs)
        items.extend(page.get("Items", []))
        if "LastEvaluatedKey" not in page:
            return items
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def _count(items: list[dict[str, Any]], prefix: str) -> int:
    return sum(1 for i in items if i["PK"]["S"].startswith(prefix))


@pytest.fixture
def handler(floci: str, app_table: Table) -> Iterator[WebhookHandler]:
    cfg = _settings(
        floci,
        DYNAMODB_TABLE_NAME=app_table.name,
        jira_webhook_secret=SECRET,
        jira_project_keys=PROJECT,
        jira_webhook_event=EVENT,
    )
    h = WebhookHandler.from_settings(cfg)
    try:
        yield h
    finally:
        h.close()


def test_a_signed_webhook_is_one_dynamodb_transaction(
    handler: WebhookHandler, app_table: Table, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    body = body_bytes()
    status, content = post(handler, body, headers(body))
    assert status == 200 and content["status"] == "accepted"
    assert post(handler, body, headers(body))[1]["status"] == "duplicate"
    wrong = body_bytes(project="OTHER", issue_id="2", key="OTHER-2")
    _, ignored = post(handler, wrong, headers(wrong, delivery_id="d-2"))
    assert ignored["status"] == "ignored"
    bad, _ = post(handler, body, headers(body, delivery_id="d-3", signature="sha256=" + "0" * 64))
    assert bad == 401
    items = _items(app_table)
    assert _count(items, "REQ#") == 1
    jobs = [i for i in items if i["PK"]["S"].startswith("JOB#")]
    assert len(jobs) == 1 and jobs[0]["kind"]["S"] == "code_change.intake"
    assert jobs[0]["GSI3PK"]["S"] == "DISPATCH"  # intake never calls SQS: the relay sends it
    assert _count(items, "DELIVERY#") == 2  # the rejected delivery is not stored


@pytest.fixture
def worker_settings(
    floci: str, app_table: Table, job_queues: JobQueues, tmp_path: Path
) -> Iterator[Settings]:
    aws = local_clients(floci)
    checkpoints = create_table(aws.dynamodb, "acca-checkpoints")
    mappings = create_table(aws.dynamodb, "acca-repository-mappings")
    bucket = unique_name("s2116")
    aws.s3.create_bucket(Bucket=bucket)
    try:
        yield _settings(
            floci,
            DYNAMODB_TABLE_NAME=app_table.name,
            DYNAMODB_CHECKPOINT_TABLE_NAME=checkpoints,
            DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME=mappings,
            SQS_JOB_QUEUE_NAME=job_queues.url.rstrip("/").rsplit("/", 1)[-1],
            S3_BUCKET_NAME=bucket,
            jira_base_url="https://jira.invalid",
            jira_email="a@b.c",
            jira_api_token="t",
            app_github_token=FAKE_PAT,
            git_commit_identity_name="Example Committer",
            git_commit_identity_email="committer@example.invalid",
            approval_signing_key="composition-test-signing-key-32b!",
            workspace_root=str(tmp_path / "ws"),
            artifact_root=str(tmp_path / "artifacts"),
            workspace_image="img:1",
            llm_provider="anthropic",
            llm_model="claude-test",
            anthropic_api_key="sk-test",
        )
    finally:
        for page in aws.s3.get_paginator("list_objects_v2").paginate(Bucket=bucket):
            for obj in page.get("Contents", []):
                aws.s3.delete_object(Bucket=bucket, Key=obj["Key"])
        aws.s3.delete_bucket(Bucket=bucket)
        aws.dynamodb.delete_table(TableName=checkpoints)
        aws.dynamodb.delete_table(TableName=mappings)


async def test_the_worker_app_enters_and_exits_cleanly_against_floci(
    worker_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    async with worker_app(worker_settings) as app:
        assert app.worker is not None and app.runner is not None
        assert app.costs.session_id is not None
    async with worker_app(worker_settings):  # a second process start on the same resources
        pass


async def test_a_filled_copy_of_env_example_starts_a_worker(
    worker_settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """.env.example is all a new user copies: filling in what it marks as needed is enough."""
    filled = {
        "JIRA_API_TOKEN": "jira-token",
        "APP_GITHUB_TOKEN": FAKE_PAT,
        "GIT_COMMIT_IDENTITY_NAME": "Example Committer",
        "GIT_COMMIT_IDENTITY_EMAIL": "committer@example.invalid",
        "ANTHROPIC_API_KEY": "sk-test",
        "APPROVAL_SIGNING_KEY": "k" * 64,
    }
    lines = [
        f"{key}={filled[key]}" if (key := line.split("=", 1)[0]) in filled else line
        for line in ENV_EXAMPLE.splitlines()
    ]
    env = tmp_path / "copied.env"
    env.write_text("\n".join(lines) + "\n")
    # this test's own Floci resources and folders, never the developer's
    for name, value in {
        "DYNAMODB_TABLE_NAME": worker_settings.dynamodb_table_name,
        "DYNAMODB_CHECKPOINT_TABLE_NAME": worker_settings.dynamodb_checkpoint_table_name,
        "DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME": (
            worker_settings.dynamodb_repository_mappings_table_name
        ),
        "SQS_JOB_QUEUE_NAME": worker_settings.sqs_job_queue_name,
        "S3_BUCKET_NAME": worker_settings.s3_bucket_name,
        "WORKSPACE_ROOT": str(tmp_path / "ws"),
        "ARTIFACT_ROOT": str(tmp_path / "artifacts"),
    }.items():
        monkeypatch.setenv(name, value)
    settings = Settings(_env_file=env)
    require_execution_image(settings, check=lambda _image: "present")
    async with worker_app(settings) as app:
        assert app.worker is not None


async def test_the_worker_refuses_to_start_on_a_missing_checkpoint_table(
    worker_settings: Settings,
) -> None:
    missing = unique_name("s2116")
    cfg = worker_settings.model_copy(update={"dynamodb_checkpoint_table_name": missing})
    with pytest.raises(ConfigurationError, match=missing):
        async with worker_app(cfg):
            pass  # pragma: no cover - never entered
