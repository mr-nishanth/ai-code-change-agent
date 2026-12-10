"""Read-only status of the local Floci POC resources (no secrets, no writes).

    uv run python scripts/local_status.py infra    # DynamoDB tables, SQS queues, S3 buckets
    uv run python scripts/local_status.py lambda   # webhook function, HTTP API, route, invoke URL
    uv run python scripts/local_status.py queue    # job queue/DLQ depth and DynamoDB outbox counts
    uv run python scripts/local_status.py idle     # exit 0 only if no work is pending

Every call goes to Floci on the loopback endpoint with the dummy test/test credentials, through
the same client guard as scripts/deploy_webhook_lambda_floci.py. Environment variables of the
function (they hold the webhook secret) are never read. Exit code 1 when Floci is unreachable or a
resource is missing.
"""

import argparse
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from botocore.config import Config  # type: ignore[import-untyped]
from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

from ai_code_change_agent.integrations.aws.clients import local_session
from ai_code_change_agent.persistence.dynamodb import keys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:  # run as a file: make the scripts package importable
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.deploy_webhook_lambda_floci import (  # noqa: E402
    FLOCI_ENDPOINT,
    REGION,
    ROUTE_KEY,
    DeployError,
    Deployment,
    Names,
    load_settings,
    require_loopback,
)


def job_queue_name() -> str:
    """The job queue the worker uses: ACCA_SQS_JOB_QUEUE_NAME from Settings (.env), else the shell
    variable the bootstrap scripts read, else the local default."""
    try:
        return load_settings().sqs_job_queue_name
    except DeployError:
        return os.environ.get("ACCA_SQS_JOB_QUEUE_NAME", "acca-local-jobs")


def app_table_name() -> str:
    """The application table (job state, outbox): ACCA_DYNAMODB_TABLE_NAME from Settings, else the
    local default."""
    try:
        return load_settings().dynamodb_table_name
    except DeployError:
        return os.environ.get("ACCA_DYNAMODB_TABLE_NAME", "acca-local-app")


NAMES = Names()

Client = Callable[[str], Any]


def floci(endpoint: str = FLOCI_ENDPOINT) -> Client:
    url = require_loopback(endpoint)
    session = local_session(REGION)
    config = Config(connect_timeout=3, read_timeout=10, retries={"max_attempts": 1})
    return lambda service: session.client(service, endpoint_url=url, config=config)


def infra(client: Client) -> tuple[bool, list[str]]:
    job_queue = job_queue_name()
    tables = client("dynamodb").list_tables().get("TableNames", [])
    queues = [u.rsplit("/", 1)[-1] for u in client("sqs").list_queues().get("QueueUrls", [])]
    buckets = [b["Name"] for b in client("s3").list_buckets().get("Buckets", [])]
    lines = [
        f"dynamodb tables: {', '.join(sorted(tables)) or 'none'}",
        f"sqs queues:      {', '.join(sorted(queues)) or 'none'}",
        f"s3 buckets:      {', '.join(sorted(buckets)) or 'none'}",
    ]
    ok = bool(tables) and {job_queue, f"{job_queue}-dlq"} <= set(queues) and bool(buckets)
    if not ok:
        lines.append("missing resources: run 'make infra-bootstrap'")
    return ok, lines


def lambda_status(client: Client, names: Names = NAMES) -> tuple[bool, list[str]]:
    lines: list[str] = []
    try:
        conf = client("lambda").get_function_configuration(FunctionName=names.function)
    except ClientError:
        return False, [f"function {names.function}: not deployed (run 'make lambda-deploy-local')"]
    lines.append(
        f"function {names.function}: {conf.get('State', '?')}, {conf.get('Runtime')}, "
        f"{conf.get('Architectures', ['?'])[0]}, last modified {conf.get('LastModified')}"
    )
    apigw = client("apigatewayv2")
    ids = [a["ApiId"] for a in apigw.get_apis().get("Items", []) if a.get("Name") == names.api]
    if len(ids) != 1:
        lines.append(f"http api {names.api}: expected one, found {len(ids)}")
        return False, lines
    routes = [r["RouteKey"] for r in apigw.get_routes(ApiId=ids[0]).get("Items", [])]
    deployment = Deployment(function_arn="", api_id=ids[0], endpoint=FLOCI_ENDPOINT)
    lines += [
        f"http api {names.api}: id {ids[0]}, routes {', '.join(routes) or 'none'}",
        f"invoke URL: POST {deployment.path_url}",
        f"ngrok (Level 3 only): ngrok http 4566 --host-header={deployment.execute_api_host}",
    ]
    return ROUTE_KEY in routes, lines


def _depths(client: Client) -> list[tuple[str, int, int]]:
    """(queue, waiting, in flight) for the job queue and its DLQ; ClientError if one is missing."""
    sqs = client("sqs")
    job_queue = job_queue_name()
    depths = []
    for name in (job_queue, f"{job_queue}-dlq"):
        url = sqs.get_queue_url(QueueName=name)["QueueUrl"]
        attrs = sqs.get_queue_attributes(
            QueueUrl=url,
            AttributeNames=["ApproximateNumberOfMessages", "ApproximateNumberOfMessagesNotVisible"],
        )["Attributes"]
        waiting = int(attrs["ApproximateNumberOfMessages"])
        in_flight = int(attrs["ApproximateNumberOfMessagesNotVisible"])
        depths.append((name, waiting, in_flight))
    return depths


# The actionable states of the job outbox (sparse index GSI3; terminal jobs, SUCCEEDED, DEAD with
# its hook run, and cancelled, carry no GSI3 keys and are never counted; a Jira report still to
# post is also work the next worker would do, and it too carries a GSI3 key):
OUTBOX_PARTITIONS = (
    (keys.GSI_DISPATCH, "not yet relayed to SQS"),
    (keys.GSI_SWEEP, "dispatched or running, not finished"),
    (keys.GSI_DEAD, "dead, dead-job hook still to run"),
    (keys.GSI_REPORT, "Jira report not yet posted (a worker would post it to Jira)"),
)


def _outbox(client: Client) -> list[tuple[str, str, int]]:
    """(partition, meaning, count) from one GSI3 Query per partition (Select=COUNT, paginated).
    A GSI is read eventually consistent, so a job written a moment ago may not show yet."""
    dynamodb = client("dynamodb")
    table = app_table_name()
    counts = []
    for partition, meaning in OUTBOX_PARTITIONS:
        total = 0
        start: dict[str, Any] = {}
        while True:
            page = dynamodb.query(
                TableName=table,
                IndexName="GSI3",
                KeyConditionExpression="GSI3PK = :p",
                ExpressionAttributeValues={":p": {"S": partition}},
                Select="COUNT",
                **start,
            )
            total += int(page["Count"])
            if not page.get("LastEvaluatedKey"):
                break
            start = {"ExclusiveStartKey": page["LastEvaluatedKey"]}
        counts.append((partition, meaning, total))
    return counts


def _outbox_lines(counts: list[tuple[str, str, int]]) -> list[str]:
    return [f"outbox {p}: {n} ({meaning})" for p, meaning, n in counts]


def queue(client: Client) -> tuple[bool, list[str]]:
    try:
        depths = _depths(client)
        outbox = _outbox(client)
    except ClientError:
        return False, ["job queue, DLQ or application table missing (run 'make infra-bootstrap')"]
    return True, [f"{n}: {w} waiting, {f} in flight" for n, w, f in depths] + _outbox_lines(outbox)


def idle(client: Client) -> tuple[bool, list[str]]:
    """Safe to start a worker: the job queue exists, has nothing waiting or in flight, and the
    DynamoDB outbox holds no actionable job (pending relay, dispatched but unfinished, dead with its
    hook still to run). Completed, permanently failed (hook run) and cancelled jobs do not block.
    Any error or missing resource counts as not idle."""
    try:
        name, waiting, in_flight = _depths(client)[0]
        outbox = _outbox(client)
    except ClientError:
        return False, ["job queue or application table missing (run 'make infra-bootstrap')"]
    blocking = [f"{name}: {waiting} waiting, {in_flight} in flight"] if waiting or in_flight else []
    blocking += _outbox_lines([c for c in outbox if c[2]])
    if blocking:
        return False, [*blocking, "pending work would run at once; wait, or FORCE=1 to override"]
    return True, [f"{name}: idle (queue and outbox empty; outbox reads are eventually consistent)"]


SECTIONS = {"infra": infra, "lambda": lambda_status, "queue": queue, "idle": idle}


def main(argv: list[str] | None = None, client: Client | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only status of the local Floci POC.")
    parser.add_argument("section", choices=sorted(SECTIONS))
    args = parser.parse_args(argv)
    try:
        ok, lines = SECTIONS[args.section](client or floci())
    except (DeployError, ClientError) as exc:
        print(f"status failed: {exc}", file=sys.stderr)
        return 1
    except BotoCoreError as exc:  # Floci unreachable
        print(f"status failed: Floci not reachable ({type(exc).__name__})", file=sys.stderr)
        return 1
    for line in lines:
        print(f"  {line}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
