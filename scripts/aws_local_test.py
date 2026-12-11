"""Apply infra/terraform/aws to the local Floci, test it end to end, destroy it.

    make aws-local-test        (builds the instance image and restarts Floci with EC2 enabled)
    uv run python scripts/aws_local_test.py [--keep | --apply-only] [--var-file F]

The stack is copied to dist/aws-local/ with infra/terraform/aws/floci/provider_override.tf (every
endpoint on 127.0.0.1:4566, credentials test/test, its own state file). Terraform runs with an
environment built from scratch: no AWS profile, config file or TF_VAR_* of the shell reaches it.
Real AWS is never contacted, every secret value is a dummy and resources are named acca-tftest*.

The worker runs on a Floci EC2 instance: a privileged container with systemd and its own Docker
daemon, installed by the same user data as on AWS. The code under test is the committed HEAD.

Not covered, because Floci cannot show it: IAM enforcement, a real model, GitHub or Jira, SSM
Session Manager, alarm evaluation, real network rules and the approved linux/amd64 images.
"""

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:  # run as a file: make the scripts package importable
    sys.path.insert(0, str(PROJECT_ROOT))

from ai_code_change_agent.integrations.aws.clients import local_session  # noqa: E402
from ai_code_change_agent.persistence.dynamodb import keys  # noqa: E402
from scripts.build_lambda_package import build_package  # noqa: E402
from scripts.deploy_webhook_lambda_floci import (  # noqa: E402
    FLOCI_ENDPOINT,
    REGION,
    Deployment,
    host_architecture,
)
from scripts.send_test_webhook import payload, signature  # noqa: E402

WORK = PROJECT_ROOT / "dist" / "aws-local"
STACK = Path("infra/terraform/aws")
COPIED = (
    STACK,
    Path("infra/terraform/webhook-ingress"),
    Path("infra/floci/schema"),
    Path("release"),
)
# Never copied: real variable values, state and provider caches of the real stack.
SKIPPED = shutil.ignore_patterns(".terraform", "*.tfstate*", "*.tfvars", "floci")
SANDBOX_IMAGE = "ai-code-change-agent/execution-python:0.3.0"
BOOTSTRAP_TIMEOUT_SECONDS = 1200
INSTANCE_ID = re.compile(r"i-[0-9a-f]{8,}")
ANONYMOUS_VOLUME = re.compile(r"[0-9a-f]{64}")


def terraform_env() -> dict[str, str]:
    """Only what Terraform needs. AWS_ENDPOINT_URL also catches a service the override misses."""
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR") if k in os.environ}
    return env | {
        "AWS_ACCESS_KEY_ID": "test",
        "AWS_SECRET_ACCESS_KEY": "test",
        "AWS_REGION": REGION,
        "AWS_ENDPOINT_URL": FLOCI_ENDPOINT,
        "AWS_CONFIG_FILE": os.devnull,
        "AWS_SHARED_CREDENTIALS_FILE": os.devnull,
        "AWS_EC2_METADATA_DISABLED": "true",
        "TF_IN_AUTOMATION": "1",
    }


def prepare_workdir() -> Path:
    """A fresh copy of the sources; the state and the provider cache of earlier runs stay."""
    for relative in COPIED:
        target = WORK / relative
        if target.is_dir():
            for old in target.iterdir():
                if (
                    old.is_file()
                    and ".tfstate" not in old.name
                    and old.name != ".terraform.lock.hcl"
                ):
                    old.unlink()
        shutil.copytree(PROJECT_ROOT / relative, target, ignore=SKIPPED, dirs_exist_ok=True)
    stack = WORK / STACK
    for name in ("provider_override.tf", "floci.tfvars"):
        shutil.copy(PROJECT_ROOT / STACK / "floci" / name, stack / name)
    return stack


def run(command: list[str], *, env: dict[str, str] | None = None, timeout: float = 600) -> str:
    result = subprocess.run(  # noqa: S603 - fixed programs, our own arguments
        command, env=env, capture_output=True, text=True, check=False, timeout=timeout
    )
    if result.returncode != 0:
        tail = "\n".join((result.stdout + result.stderr).splitlines()[-40:])
        raise SystemExit(f"FAIL {' '.join(command[:6])} (exit {result.returncode}):\n{tail}")
    return result.stdout


def terraform(stack: Path, *args: str) -> str:
    return run(["terraform", f"-chdir={stack}", *args], env=terraform_env(), timeout=900)


def check(condition: object, what: str) -> None:
    if not condition:
        raise SystemExit(f"FAIL {what}")
    print(f"ok   {what}", flush=True)


def wait_for(probe: Callable[[], object], what: str, timeout: float, interval: float = 5) -> None:
    deadline = time.monotonic() + timeout
    while not probe():
        if time.monotonic() > deadline:
            raise SystemExit(f"FAIL timed out after {timeout:.0f} s: {what}")
        time.sleep(interval)
    check(True, what)


class Instance:
    """The container Floci started for the EC2 instance; `docker exec` stands in for SSM."""

    def __init__(self, instance_id: str) -> None:
        if not INSTANCE_ID.fullmatch(instance_id):  # an empty filter would match every container
            raise SystemExit("FAIL no instance id")
        names = run(["docker", "ps", "--filter", f"name={instance_id}", "--format", "{{.Names}}"])
        check(len(names.split()) == 1, f"instance {instance_id} is running ({names.strip()})")
        self.name = names.strip()

    def inspect(self) -> dict[str, Any]:
        result: dict[str, Any] = json.loads(run(["docker", "inspect", self.name]))[0]
        return result

    def sh(self, script: str, *, timeout: float = 600) -> str:
        return run(["docker", "exec", self.name, "bash", "-c", script], timeout=timeout)

    def ok(self, script: str) -> bool:
        command = ["docker", "exec", self.name, "bash", "-c", script]
        return subprocess.run(command, capture_output=True, check=False).returncode == 0  # noqa: S603

    def diagnostics(self) -> str:
        script = (
            "tail -n 30 /var/log/acca-bootstrap.log; echo ---- worker; "
            "tail -n 30 /var/log/acca/worker.log; echo ---- journal; "
            "journalctl -u acca-worker -n 20 --no-pager; systemctl --failed --no-pager"
        )
        command = ["docker", "exec", self.name, "bash", "-c", script]
        done = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
        return done.stdout + done.stderr


def check_resources(client: Callable[[str], Any], outputs: dict[str, Any]) -> None:
    tables = outputs["dynamodb_table_names"]
    for name in tables.values():
        status = client("dynamodb").describe_table(TableName=name)["Table"]["TableStatus"]
        check(status == "ACTIVE", f"table {name}")

    sqs = client("sqs")
    queue_url = sqs.get_queue_url(QueueName=outputs["job_queue_name"])["QueueUrl"]
    attributes = sqs.get_queue_attributes(QueueUrl=queue_url, AttributeNames=["RedrivePolicy"])
    redrive = json.loads(attributes["Attributes"]["RedrivePolicy"])
    check(int(redrive["maxReceiveCount"]) == 20, "job queue redrives to the DLQ after 20 receives")

    s3 = client("s3")
    bucket = outputs["bucket_name"]
    block = s3.get_public_access_block(Bucket=bucket)["PublicAccessBlockConfiguration"]
    check(all(block.values()), f"bucket {bucket}: public access blocked")
    check(s3.get_bucket_encryption(Bucket=bucket), "bucket encryption")
    rules = s3.get_bucket_lifecycle_configuration(Bucket=bucket)["Rules"]
    check(
        any(r["ID"] == "checkpoints-ttl-expiration-30d" for r in rules), "checkpoint lifecycle rule"
    )

    iam = client("iam")
    role = outputs["worker_role_name"]
    check(iam.get_role(RoleName=role)["Role"], f"IAM role {role}")
    check(role in iam.list_role_policies(RoleName=role)["PolicyNames"], "worker role policy")

    group = outputs["worker_log_group"]
    groups = client("logs").describe_log_groups(logGroupNamePrefix=group)["logGroups"]
    check(any(g["logGroupName"] == group for g in groups), f"log group {group}")
    alarm = outputs["dlq_alarm_name"]
    alarms = client("cloudwatch").describe_alarms(AlarmNames=[alarm])["MetricAlarms"]
    check(len(alarms) == 1, f"alarm {alarm}")


def check_instance(instance: Instance) -> None:
    """Boot, user data, the instance's own Docker, the sandbox image."""
    details = instance.inspect()
    sources = [m.get("Source", "") + " " + m.get("Destination", "") for m in details["Mounts"]]
    check(not any("docker.sock" in s for s in sources), "no host Docker socket in the instance")

    def bootstrapped() -> bool:
        if instance.ok("grep -q 'acca-bootstrap: failed' /var/log/acca-bootstrap.log"):
            raise SystemExit("FAIL user data failed")
        return instance.ok("grep -q 'acca-bootstrap: done' /var/log/acca-bootstrap.log")

    wait_for(bootstrapped, "instance booted and user data succeeded", BOOTSTRAP_TIMEOUT_SECONDS, 10)
    info = instance.sh("docker info --format '{{.ServerVersion}}, {{.Driver}}'").strip()
    check(info, f"Docker inside the instance: {info}")
    # AWS pulls the approved image by digest; here it is built on the instance.
    instance.sh(f"docker build -q -t {SANDBOX_IMAGE} /opt/acca/app/docker/execution", timeout=900)
    check(True, "sandbox image built inside the instance")


def check_worker(instance: Instance) -> None:
    instance.sh("systemctl restart acca-worker")

    def stable() -> bool:
        if not instance.ok("systemctl is-active --quiet acca-worker"):
            return False
        before = instance.sh("systemctl show -p MainPID --value acca-worker")
        time.sleep(20)
        return before == instance.sh("systemctl show -p MainPID --value acca-worker")

    wait_for(stable, "worker service active on the instance", 300)
    mode = instance.sh("stat -c '%U %a' /run/acca/secrets.env").strip()
    check(mode == "root 600", f"secret env file is {mode}")


def check_webhook_to_worker(
    client: Callable[[str], Any], outputs: dict[str, Any], secret: str
) -> None:
    """API Gateway -> Lambda -> DynamoDB, then the instance's worker relays the job to SQS and
    takes it from there. The job itself then fails: jira.invalid does not exist."""
    url = Deployment(
        function_arn="", api_id=outputs["webhook_api_id"], endpoint=FLOCI_ENDPOINT
    ).path_url
    issue_id = str(secrets.randbelow(10**8) + 1)
    body = payload("SHOP", f"SHOP-{secrets.randbelow(10**6) + 1}", issue_id, "Story")

    def post(signing_secret: str, delivery_id: str) -> httpx.Response:
        headers = {
            "Content-Type": "application/json",
            "X-Hub-Signature": signature(body, signing_secret),
            "X-Atlassian-Webhook-Identifier": delivery_id,
        }
        return httpx.post(url, content=body, headers=headers, timeout=90.0)

    delivery_id = str(uuid.uuid4())
    accepted = post(secret, delivery_id)
    check(
        accepted.status_code == 200,
        f"signed webhook through API Gateway and Lambda: HTTP {accepted.status_code}",
    )
    refused = post("not-the-secret", str(uuid.uuid4()))
    check(refused.status_code in (401, 403), f"wrong signature refused: HTTP {refused.status_code}")

    dynamodb = client("dynamodb")
    table = outputs["dynamodb_table_names"]["app"]
    key = keys.delivery(delivery_id)
    item = dynamodb.get_item(
        TableName=table, Key={"PK": {"S": key.pk}, "SK": {"S": key.sk}}, ConsistentRead=True
    )
    check("Item" in item, f"delivery record in DynamoDB table {table}")

    def claimed() -> bool:
        jobs = dynamodb.scan(
            TableName=table,
            FilterExpression="begins_with(PK, :job) AND attempts > :zero",
            ExpressionAttributeValues={":job": {"S": "JOB#"}, ":zero": {"N": "0"}},
            ConsistentRead=True,
        )
        return bool(jobs["Items"])

    wait_for(claimed, "worker on the instance took the job from SQS", 180)

    def shipped() -> bool:
        group = outputs["worker_log_group"]
        streams = client("logs").describe_log_streams(logGroupName=group)["logStreams"]
        return any(s["logStreamName"] == outputs["worker_instance_id"] for s in streams)

    wait_for(shipped, "worker log shipped to CloudWatch by the agent", 120)


def check_sandbox(instance: Instance) -> None:
    """The repository's sandbox acceptance, run on the instance as the worker's user."""
    instance.sh(
        "cd /opt/acca/app && UV_PROJECT_ENVIRONMENT=/var/lib/acca/check-venv "
        "/opt/acca/uv/bin/uv sync -q --frozen --no-python-downloads --python /usr/bin/python3.12",
        timeout=900,
    )
    image_id = instance.sh(f"docker image inspect --format '{{{{.Id}}}}' {SANDBOX_IMAGE}").strip()
    output = instance.sh(
        "cd /opt/acca/app && runuser -u acca -- "
        f"env HOME=/var/lib/acca WORKSPACE_IMAGE={SANDBOX_IMAGE} WORKSPACE_IMAGE_ID={image_id} "
        "/var/lib/acca/check-venv/bin/python scripts/linux_sandbox_acceptance.py "
        "--require-linux --evidence /tmp/sandbox-evidence.json 2>&1",
        timeout=1200,
    )
    print("\n".join(output.splitlines()[-6:]))
    check(True, "sandbox check passed inside the instance")


def smoke(outputs: dict[str, Any]) -> None:
    session = local_session(REGION)

    def client(service: str) -> Any:
        return session.client(service, endpoint_url=FLOCI_ENDPOINT)

    check_resources(client, outputs)

    # The operator's step: set the secrets. Dummy values only.
    webhook_secret = secrets.token_hex(24)
    worker_secret = {
        "APP_GITHUB_TOKEN": "github_pat_" + "0" * 40,
        "JIRA_API_TOKEN": "dummy-token",
        "APPROVAL_SIGNING_KEY": secrets.token_hex(32),
    }
    for name, value in (
        (outputs["webhook_secret_name"], webhook_secret),
        (outputs["worker_secret_name"], json.dumps(worker_secret)),
    ):
        client("secretsmanager").put_secret_value(SecretId=name, SecretString=value)
    check(True, "dummy values set in both secrets")

    instance = Instance(outputs["worker_instance_id"])
    try:
        check_instance(instance)
        check_worker(instance)
        check_webhook_to_worker(client, outputs, webhook_secret)
        check_sandbox(instance)
    except SystemExit:
        print(instance.diagnostics(), file=sys.stderr)
        raise


def instance_volumes(stack: Path) -> list[str]:
    """The anonymous /var/lib/docker volume of this run's instance container, which Floci's
    terminate leaves behind. Nothing else is ever selected: without a well-formed instance id
    (a failed apply) the answer is empty, because an empty name filter matches every container."""
    done = subprocess.run(  # noqa: S603 - fixed program, our own arguments
        ["terraform", f"-chdir={stack}", "output", "-raw", "worker_instance_id"],  # noqa: S607
        env=terraform_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    instance_id = done.stdout.strip()
    if done.returncode != 0 or not INSTANCE_ID.fullmatch(instance_id):
        return []
    listed = ["docker", "ps", "-a", "--filter", f"name={instance_id}", "--format", "{{.Names}}"]
    volumes: list[str] = []
    for name in run(listed).split():
        mounts = json.loads(run(["docker", "inspect", name]))[0]["Mounts"]
        volumes += [
            m["Name"]
            for m in mounts
            if m["Type"] == "volume"
            and m["Destination"] == "/var/lib/docker"
            and ANONYMOUS_VOLUME.fullmatch(m["Name"])
        ]
    return volumes


def remove_volume_helper() -> None:
    """Floci keeps a privileged helper container for EBS volumes; remove it once no instance is
    left. Floci starts a new one when it needs it."""
    listed = ["docker", "ps", "-a", "--filter", "name=floci-aws-ec2-", "--format", "{{.Names}}"]
    if run(listed).split() == ["floci-aws-ec2-volume-helper"]:
        run(["docker", "rm", "-f", "floci-aws-ec2-volume-helper"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--keep", action="store_true", help="do not destroy afterwards")
    parser.add_argument(
        "--apply-only", action="store_true", help="apply and keep; set no secrets, run no tests"
    )
    parser.add_argument("--var-file", type=Path, help="your own values, over floci.tfvars")
    args = parser.parse_args(argv)
    try:
        httpx.get(f"{FLOCI_ENDPOINT}/_floci/health", timeout=5.0).raise_for_status()
    except httpx.HTTPError:
        print(f"Floci is not running at {FLOCI_ENDPOINT}: make aws-local-test", file=sys.stderr)
        return 1

    stack = prepare_workdir()
    architecture = host_architecture()  # Floci runs functions on the Docker host's architecture
    package = build_package(WORK / "webhook-lambda.zip", architecture)
    source = WORK / "acca-source.tar.gz"
    run(["git", "-C", str(PROJECT_ROOT), "archive", "--format=tar.gz", "-o", str(source), "HEAD"])
    variables = [
        "-var-file=floci.tfvars",
        f"-var=lambda_package_path={package.path.resolve()}",
        f"-var=lambda_architecture={architecture}",
        f"-var=source_archive_path={source.resolve()}",
    ]
    if args.var_file:
        variables.append(f"-var-file={args.var_file.expanduser().resolve()}")
    terraform(stack, "init", "-input=false", "-no-color")
    try:
        terraform(stack, "apply", "-auto-approve", "-input=false", "-no-color", *variables)
        check(True, "terraform apply")
        raw = json.loads(terraform(stack, "output", "-json"))
        outputs = {name: value["value"] for name, value in raw.items()}
        if args.apply_only:
            print(json.dumps(outputs, indent=2))
        else:
            smoke(outputs)
    except SystemExit as failure:
        print(failure, file=sys.stderr)  # before the clean-up, which could fail too
        raise
    finally:
        if args.keep or args.apply_only:
            print(f"kept (state in {stack}); run again without --keep to destroy")
        else:
            volumes = instance_volumes(stack)
            terraform(stack, "destroy", "-auto-approve", "-input=false", "-no-color", *variables)
            if volumes:
                run(["docker", "volume", "rm", *volumes])
            remove_volume_helper()
            check(True, "terraform destroy (instance terminated, its volumes removed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
