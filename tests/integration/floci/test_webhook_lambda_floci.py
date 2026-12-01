"""The webhook Lambda deployed to Floci by scripts/deploy_webhook_lambda_floci.py, end to end.

Builds the real ZIP, deploys it under unique names (function, role, HTTP API) pointing at a
per-test application table, sends signed Jira deliveries through Floci's HTTP API (both local
invoke URL forms) and deletes everything it created. The Lambda runs as a sibling container on the
acca-floci network and reaches DynamoDB at http://acca-floci:4566."""

import json
import subprocess
import uuid
from pathlib import Path
from typing import Any

import httpx
import pytest
from botocore.exceptions import ClientError  # type: ignore[import-untyped]
from scripts.build_lambda_package import build_package
from scripts.deploy_webhook_lambda_floci import (
    Names,
    delete,
    deploy,
    find_api_ids,
    floci_clients,
    host_architecture,
)

from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.integrations.aws import AwsClients
from ai_code_change_agent.persistence.dynamodb import Table
from ai_code_change_agent.persistence.dynamodb.table import deserialize_item
from tests.support import jira
from tests.support.floci import FLOCI_ENDPOINT, unique_name

pytestmark = [pytest.mark.floci, pytest.mark.docker, pytest.mark.integration]

LAMBDA_PYTHON_IMAGE = "public.ecr.aws/lambda/python:3.12"  # Floci's python3.12 runtime image
INTAKE_PARTITIONS = {"DELIVERY", "JIRAISSUE", "REQ", "JOBKEY", "JOB"}


@pytest.fixture
def runtime_image(docker_ready: None) -> None:
    """Floci would pull the runtime on first invoke; this test only runs when it is cached."""
    found = subprocess.run(  # noqa: S603 - fixed docker argv in a test helper
        ["docker", "image", "inspect", LAMBDA_PYTHON_IMAGE],  # noqa: S607
        capture_output=True,
        timeout=30,
        check=False,
    )
    if found.returncode != 0:
        pytest.skip(f"{LAMBDA_PYTHON_IMAGE} is not cached locally; Floci would have to pull it")


def _items(settings: Settings) -> list[dict[str, Any]]:
    """Every item of the test table, through a client built from the deploy settings."""
    dynamodb = AwsClients(settings).dynamodb
    found: list[dict[str, Any]] = []
    for page in dynamodb.get_paginator("scan").paginate(
        TableName=settings.dynamodb_table_name, ConsistentRead=True
    ):
        found.extend(deserialize_item(raw) or {} for raw in page["Items"])
    return found


def _post(url: str, body: bytes, delivery_id: str, *, signature: str = "auto", **kw: Any) -> Any:
    headers = jira.headers(body, delivery_id=delivery_id, signature=signature)
    return httpx.post(url, content=body, headers={**headers, **kw}, timeout=60.0)


def test_signed_delivery_through_the_floci_http_api(
    floci: str, runtime_image: None, app_table: Table, tmp_path: Path
) -> None:
    package = build_package(tmp_path / "webhook-lambda.zip", host_architecture())
    names = Names(
        function=unique_name("acca-test-webhook"),
        role=unique_name("acca-test-webhook-role"),
        api=unique_name("acca-test-webhook-api"),
    )
    settings = Settings(
        _env_file=None,
        app_env="test",
        ACCA_AWS_ENDPOINT_URL=floci,
        ACCA_DYNAMODB_TABLE_NAME=app_table.name,
        jira_webhook_secret=jira.SECRET,
        jira_project_keys=jira.PROJECT,
    )
    try:
        deployment = deploy(
            settings, package.path.read_bytes(), host_architecture(), names, FLOCI_ENDPOINT
        )
        again = deploy(
            settings, package.path.read_bytes(), host_architecture(), names, FLOCI_ENDPOINT
        )
        assert again == deployment  # re-running updates in place

        delivery_id = f"delivery-{uuid.uuid4()}"
        body = jira.body_bytes(issue_id="10042", key=f"{jira.PROJECT}-42")
        accepted = _post(deployment.path_url, body, delivery_id)
        assert accepted.status_code == 200, accepted.text
        assert accepted.json() == {"status": "accepted", "deliveryId": delivery_id}

        items = _items(settings)
        assert {str(i["PK"]).split("#")[0] for i in items} == INTAKE_PARTITIONS
        by_pk = {str(i["PK"]).split("#")[0]: i for i in items}
        assert by_pk["DELIVERY"]["processing_result"] == "ACCEPTED"
        assert by_pk["REQ"]["entity"] == "code_change_request"
        assert by_pk["JOB"]["kind"] == "code_change.intake"
        assert json.loads(by_pk["JOB"]["payload_json"])["jira_issue_key"] == f"{jira.PROJECT}-42"

        # The same delivery again, through the execute-api host form of the invoke URL.
        port = FLOCI_ENDPOINT.rsplit(":", 1)[1]
        duplicate = _post(
            f"{FLOCI_ENDPOINT}/webhooks/jira",
            body,
            delivery_id,
            Host=f"{deployment.api_id}.execute-api.localhost.floci.io:{port}",
        )
        assert duplicate.status_code == 200, duplicate.text
        assert duplicate.json() == {"status": "duplicate", "deliveryId": delivery_id}
        assert len(_items(settings)) == len(items)

        forged = _post(deployment.path_url, body, f"delivery-{uuid.uuid4()}", signature="sha256=00")
        assert forged.status_code == 401, forged.text
        assert forged.json()["error"]["code"] == "unauthorized"
        assert len(_items(settings)) == len(items)
    finally:
        delete(names, FLOCI_ENDPOINT)

    clients = floci_clients(FLOCI_ENDPOINT)
    assert find_api_ids(clients, names.api) == []
    with pytest.raises(ClientError):
        clients.lambda_.get_function(FunctionName=names.function)
    with pytest.raises(ClientError):
        clients.iam.get_role(RoleName=names.role)
