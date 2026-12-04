"""Deploy the Jira webhook Lambda to the local Floci emulator, for local end-to-end runs.

    uv run python scripts/deploy_webhook_lambda_floci.py [--architecture arm64|x86_64] [--delete]

Floci only: the endpoint must be a loopback URL (default http://127.0.0.1:4566) and the clients use
the dummy credentials test/test with no AWS profile or config file, so real AWS is never contacted.
The script builds the ZIP with scripts/build_lambda_package.py (for the host's architecture: Floci
runs functions on the Docker host's architecture) and creates, or updates in place when they
exist:

* the IAM role `acca-local-webhook-lambda` with the policy of
  infra/terraform/webhook-ingress/policy.json.tftpl (stored only: Floci does not enforce IAM);
* the function `acca-local-jira-webhook` (python3.12, 256 MB, 10 s), which reaches DynamoDB at
  http://acca-floci:4566 from its container on the acca-floci network;
* the HTTP API `acca-local-webhook`: `POST /webhooks/jira` -> AWS_PROXY payload 2.0, an
  auto-deploy `$default` stage and the function's invoke permission.

The function's settings come from the developer's Settings (.env, read in-process). The webhook
secret is passed to the function and never printed. `--delete` removes only these three
resources."""

import argparse
import json
import platform
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from string import Template
from typing import Any
from urllib.parse import urlsplit

from botocore.config import Config  # type: ignore[import-untyped]
from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]
from pydantic import ValidationError

from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.integrations.aws.clients import local_session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:  # run as a file: make the scripts package importable
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.build_lambda_package import PackageError, build_package  # noqa: E402

FLOCI_ENDPOINT = "http://127.0.0.1:4566"
LAMBDA_AWS_ENDPOINT = "http://acca-floci:4566"  # Floci as seen from the function's container
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
REGION = "us-east-1"
ACCOUNT_ID = "000000000000"  # Floci's account
RUNTIME = "python3.12"
HANDLER = "ai_code_change_agent.ingress.lambda_handler.lambda_handler"
MEMORY_MB = 256
TIMEOUT_SECONDS = 10
ROUTE_PATH = "/webhooks/jira"
ROUTE_KEY = f"POST {ROUTE_PATH}"
STAGE = "$default"
PERMISSION_ID = "AllowJiraWebhookRoute"
POLICY_TEMPLATE = PROJECT_ROOT / "infra" / "terraform" / "webhook-ingress" / "policy.json.tftpl"
ASSUME_ROLE_POLICY = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Principal": {"Service": "lambda.amazonaws.com"},
            "Action": "sts:AssumeRole",
        }
    ],
}
ARCHITECTURES = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "x86_64", "amd64": "x86_64"}


class DeployError(Exception):
    """The deployment cannot proceed; the message never contains the webhook secret."""


@dataclass(frozen=True)
class Names:
    function: str = "acca-local-jira-webhook"
    role: str = "acca-local-webhook-lambda"
    api: str = "acca-local-webhook"


@dataclass(frozen=True)
class Deployment:
    function_arn: str
    api_id: str
    endpoint: str

    @property
    def path_url(self) -> str:
        """The invoke URL with the API in the path (any Host header)."""
        return f"{self.endpoint}/execute-api/{self.api_id}/{STAGE}{ROUTE_PATH}"

    @property
    def host_url(self) -> str:
        """The invoke URL on Floci's execute-api host (it resolves to loopback)."""
        return f"http://{self.execute_api_host}{ROUTE_PATH}"

    @property
    def execute_api_host(self) -> str:
        return f"{self.api_id}.execute-api.localhost.floci.io:{urlsplit(self.endpoint).port}"


@dataclass(frozen=True)
class FlociClients:
    iam: Any
    lambda_: Any
    apigw: Any


def require_loopback(url: str) -> str:
    """Return url without a trailing slash when it is http:// on a loopback host, else refuse."""
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in LOOPBACK_HOSTS or parts.port is None:
        msg = f"refusing a non-Floci endpoint {url!r}: expected http://127.0.0.1:<port>"
        raise DeployError(msg)
    return url.rstrip("/")


def host_architecture() -> str:
    """The Lambda architecture matching this machine (Floci follows the Docker host's)."""
    machine = platform.machine().lower()
    if machine not in ARCHITECTURES:
        msg = f"unknown machine architecture {machine!r}; pass --architecture"
        raise DeployError(msg)
    return ARCHITECTURES[machine]


def floci_clients(endpoint: str) -> FlociClients:
    session = local_session(REGION)  # test/test, no profile, no AWS config or credentials file
    config = Config(
        connect_timeout=3,
        read_timeout=60,
        retries={"max_attempts": 2, "mode": "standard"},
        ignore_configured_endpoint_urls=True,
    )
    url = require_loopback(endpoint)

    def client(service: str) -> Any:
        return session.client(service, endpoint_url=url, config=config)

    return FlociClients(iam=client("iam"), lambda_=client("lambda"), apigw=client("apigatewayv2"))


def lambda_environment(settings: Settings) -> dict[str, str]:
    """The function's variables (names as read by core/config.py, as in the Terraform root), for
    APP_ENV=development against Floci."""
    secret = settings.jira_webhook_secret
    if secret is None or not settings.jira_project_keys:
        msg = "JIRA_WEBHOOK_SECRET and JIRA_PROJECT_KEYS must be set (in .env)"
        raise DeployError(msg)
    return {
        "APP_ENV": "development",
        "LOG_LEVEL": settings.log_level,
        "LOG_JSON": "true" if settings.log_json else "false",
        "ACCA_AWS_ENDPOINT_URL": LAMBDA_AWS_ENDPOINT,
        "ACCA_AWS_REGION": settings.aws_region,
        "ACCA_DYNAMODB_TABLE_NAME": settings.dynamodb_table_name,
        "JIRA_WEBHOOK_SECRET": secret.get_secret_value(),
        "JIRA_WEBHOOK_EVENT": settings.jira_webhook_event,
        "JIRA_PROJECT_KEYS": ",".join(sorted(settings.jira_project_keys)),
        "JIRA_STORY_ISSUE_TYPES": ",".join(sorted(settings.jira_story_issue_types)),
        "JIRA_WEBHOOK_MAX_BODY_BYTES": str(settings.jira_webhook_max_body_bytes),
        "JIRA_REVISION_EVENT": settings.jira_revision_event,
        "JIRA_REVISION_ALLOWED_ACCOUNT_IDS": ",".join(
            sorted(settings.jira_revision_allowed_account_ids)
        ),
        "JIRA_REVISION_MAX_FEEDBACK_CHARS": str(settings.jira_revision_max_feedback_chars),
        "ACCA_JIRA_DELIVERY_RETENTION_DAYS": str(settings.jira_delivery_retention_days),
        "JOB_MAX_ATTEMPTS": str(settings.job_max_attempts),
    }


def role_policy(settings: Settings, function_name: str) -> str:
    """The Terraform policy document, rendered for the Floci table and the function's log group."""
    table = settings.dynamodb_table_name
    region = settings.aws_region
    table_arn = f"arn:aws:dynamodb:{region}:{ACCOUNT_ID}:table/{table}"
    log_group_arn = f"arn:aws:logs:{region}:{ACCOUNT_ID}:log-group:/aws/lambda/{function_name}"
    return Template(POLICY_TEMPLATE.read_text()).substitute(
        table_arn=table_arn, log_group_arn=log_group_arn
    )


def _code(exc: ClientError) -> str:
    return str(exc.response.get("Error", {}).get("Code", ""))


def _ensure_role(iam: Any, settings: Settings, names: Names) -> str:
    trust = json.dumps(ASSUME_ROLE_POLICY)
    try:
        arn = iam.get_role(RoleName=names.role)["Role"]["Arn"]
        iam.update_assume_role_policy(RoleName=names.role, PolicyDocument=trust)
    except ClientError as exc:
        if _code(exc) != "NoSuchEntity":
            raise
        arn = iam.create_role(RoleName=names.role, AssumeRolePolicyDocument=trust)["Role"]["Arn"]
    iam.put_role_policy(
        RoleName=names.role,
        PolicyName=f"{names.role}-intake",
        PolicyDocument=role_policy(settings, names.function),
    )
    return str(arn)


def _wait_until_ready(lam: Any, function: str, timeout: float = 60.0) -> None:
    """State Active and no update in progress; fail on Failed or at the deadline."""
    deadline = time.monotonic() + timeout
    while True:
        config = lam.get_function_configuration(FunctionName=function)
        state, update = config.get("State"), config.get("LastUpdateStatus")
        if state == "Failed" or update == "Failed":
            msg = f"function {function} failed: {config.get('StateReason') or update}"
            raise DeployError(msg)
        if state == "Active" and update in (None, "Successful"):
            return
        if time.monotonic() >= deadline:
            msg = f"function {function} not Active within {timeout:.0f}s (state {state})"
            raise DeployError(msg)
        time.sleep(0.5)


def _ensure_function(
    lam: Any, settings: Settings, zip_bytes: bytes, architecture: str, role_arn: str, name: str
) -> str:
    configuration: dict[str, Any] = {
        "Role": role_arn,
        "Runtime": RUNTIME,
        "Handler": HANDLER,
        "MemorySize": MEMORY_MB,
        "Timeout": TIMEOUT_SECONDS,
        "Environment": {"Variables": lambda_environment(settings)},
    }
    try:
        lam.get_function(FunctionName=name)
    except ClientError as exc:
        if _code(exc) != "ResourceNotFoundException":
            raise
        lam.create_function(
            FunctionName=name,
            Code={"ZipFile": zip_bytes},
            Architectures=[architecture],
            PackageType="Zip",
            **configuration,
        )
    else:
        lam.update_function_code(FunctionName=name, ZipFile=zip_bytes, Architectures=[architecture])
        _wait_until_ready(lam, name)
        lam.update_function_configuration(FunctionName=name, **configuration)
    _wait_until_ready(lam, name)
    return str(lam.get_function_configuration(FunctionName=name)["FunctionArn"])


def _remove_stale_integrations(v2: Any, api_id: str, keep: str) -> None:
    """Delete this API's integrations other than keep that no route targets any more (left by a
    function that was recreated under a new ARN)."""
    targeted = {str(r.get("Target", "")) for r in v2.get_routes(ApiId=api_id).get("Items", [])}
    for item in v2.get_integrations(ApiId=api_id).get("Items", []):
        integration_id = str(item["IntegrationId"])
        if integration_id != keep and f"integrations/{integration_id}" not in targeted:
            v2.delete_integration(ApiId=api_id, IntegrationId=integration_id)


def find_api_ids(clients: FlociClients, name: str) -> list[str]:
    """Ids of the HTTP APIs called name."""
    ids: list[str] = []
    kwargs: dict[str, str] = {}
    while True:
        page = clients.apigw.get_apis(**kwargs)
        ids.extend(str(a["ApiId"]) for a in page.get("Items", []) if a.get("Name") == name)
        if not page.get("NextToken"):
            return ids
        kwargs = {"NextToken": page["NextToken"]}


def _ensure_api(clients: FlociClients, name: str, function_arn: str, function: str) -> str:
    v2 = clients.apigw
    existing = find_api_ids(clients, name)
    if len(existing) > 1:
        msg = f"{len(existing)} HTTP APIs are named {name}; run with --delete first"
        raise DeployError(msg)
    if existing:
        api_id = existing[0]
    else:
        api_id = str(v2.create_api(Name=name, ProtocolType="HTTP")["ApiId"])

    integration = {
        "IntegrationType": "AWS_PROXY",
        "IntegrationUri": function_arn,
        "IntegrationMethod": "POST",
        "PayloadFormatVersion": "2.0",
    }
    found = [
        i
        for i in v2.get_integrations(ApiId=api_id).get("Items", [])
        if i.get("IntegrationUri") == function_arn
    ]
    if found:
        integration_id = str(found[0]["IntegrationId"])
        v2.update_integration(ApiId=api_id, IntegrationId=integration_id, **integration)
    else:
        integration_id = str(v2.create_integration(ApiId=api_id, **integration)["IntegrationId"])

    target = f"integrations/{integration_id}"
    routes = [r for r in v2.get_routes(ApiId=api_id).get("Items", []) if r["RouteKey"] == ROUTE_KEY]
    if routes:
        v2.update_route(ApiId=api_id, RouteId=routes[0]["RouteId"], Target=target)
    else:
        v2.create_route(ApiId=api_id, RouteKey=ROUTE_KEY, Target=target)
    _remove_stale_integrations(v2, api_id, keep=integration_id)

    stages = [s for s in v2.get_stages(ApiId=api_id).get("Items", []) if s["StageName"] == STAGE]
    if stages:
        v2.update_stage(ApiId=api_id, StageName=STAGE, AutoDeploy=True)
    else:
        v2.create_stage(ApiId=api_id, StageName=STAGE, AutoDeploy=True)

    try:
        clients.lambda_.remove_permission(FunctionName=function, StatementId=PERMISSION_ID)
    except ClientError as exc:
        if _code(exc) != "ResourceNotFoundException":
            raise
    clients.lambda_.add_permission(
        FunctionName=function,
        StatementId=PERMISSION_ID,
        Action="lambda:InvokeFunction",
        Principal="apigateway.amazonaws.com",
        SourceArn=f"arn:aws:execute-api:{REGION}:{ACCOUNT_ID}:{api_id}/*/POST{ROUTE_PATH}",
    )
    return api_id


def deploy(
    settings: Settings,
    zip_bytes: bytes,
    architecture: str,
    names: Names = Names(),
    endpoint: str = FLOCI_ENDPOINT,
) -> Deployment:
    """Create or update the role, the function and the HTTP API on Floci."""
    endpoint = require_loopback(endpoint)
    clients = floci_clients(endpoint)
    role_arn = _ensure_role(clients.iam, settings, names)
    function_arn = _ensure_function(
        clients.lambda_, settings, zip_bytes, architecture, role_arn, names.function
    )
    api_id = _ensure_api(clients, names.api, function_arn, names.function)
    return Deployment(function_arn=function_arn, api_id=api_id, endpoint=endpoint)


def delete(names: Names = Names(), endpoint: str = FLOCI_ENDPOINT) -> list[str]:
    """Remove the HTTP API(s), the function and the role named in names; nothing else."""
    clients = floci_clients(endpoint)
    removed: list[str] = []
    for api_id in find_api_ids(clients, names.api):
        clients.apigw.delete_api(ApiId=api_id)
        removed.append(f"HTTP API {names.api} ({api_id})")
    try:
        clients.lambda_.delete_function(FunctionName=names.function)
        removed.append(f"function {names.function}")
    except ClientError as exc:
        if _code(exc) != "ResourceNotFoundException":
            raise
    try:
        for policy in clients.iam.list_role_policies(RoleName=names.role)["PolicyNames"]:
            clients.iam.delete_role_policy(RoleName=names.role, PolicyName=policy)
        clients.iam.delete_role(RoleName=names.role)
        removed.append(f"role {names.role}")
    except ClientError as exc:
        if _code(exc) != "NoSuchEntity":
            raise
    return removed


def load_settings() -> Settings:
    """Settings from the environment and .env. Errors are reported without input values, so a
    secret can never be echoed by a validation message."""
    try:
        return Settings()
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in e['loc']) or 'settings'}: {e['msg']}"
            for e in exc.errors(include_input=False, include_url=False)
        )
        raise DeployError(f"invalid settings: {problems}") from None
    except ConfigurationError as exc:
        raise DeployError(str(exc)) from None


def ngrok_command(deployment: Deployment) -> str:
    """The tunnel for Jira. --host-header pins every request to this API's execute-api host, so
    the tunnel reaches only its routes and never the rest of Floci (DynamoDB, S3, IAM, ...)."""
    return f"ngrok http 4566 --host-header={deployment.execute_api_host}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deploy the webhook Lambda to local Floci.")
    parser.add_argument("--architecture", choices=sorted(set(ARCHITECTURES.values())))
    parser.add_argument("--endpoint", default=FLOCI_ENDPOINT, help="Floci URL (loopback only)")
    parser.add_argument("--delete", action="store_true", help="remove the function, API and role")
    args = parser.parse_args(argv)
    try:
        endpoint = require_loopback(args.endpoint)
        if args.delete:
            removed = delete(Names(), endpoint)
            print("\n".join(f"deleted {r}" for r in removed) or "nothing to delete")
            return 0
        settings = load_settings()
        lambda_environment(settings)  # fail before building when the webhook is not configured
        architecture = args.architecture or host_architecture()
        package = build_package(PROJECT_ROOT / "dist" / "webhook-lambda.zip", architecture)
        print(f"package: {package.path} ({package.size} bytes, sha256 {package.sha256})")
        deployment = deploy(settings, package.path.read_bytes(), architecture, Names(), endpoint)
    except (DeployError, PackageError, ClientError) as exc:
        print(f"deploy failed: {exc}", file=sys.stderr)
        return 1
    except BotoCoreError as exc:  # Floci unreachable, timeouts: no traceback
        print(f"deploy failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(f"function ARN: {deployment.function_arn} ({architecture})")
    print(f"HTTP API id: {deployment.api_id}")
    print(f"table: {settings.dynamodb_table_name}; JIRA_WEBHOOK_SECRET: set (not shown)")
    print(f"invoke URL (path form): POST {deployment.path_url}")
    print(f"invoke URL (host form): POST {deployment.host_url}")
    print(f"expose to Jira: {ngrok_command(deployment)}")
    print(f"Jira webhook URL: https://<your-ngrok-host>{ROUTE_PATH}")
    print("never run a plain `ngrok http 4566`: it would publish every Floci service")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
