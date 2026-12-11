"""The AWS stack (infra/terraform/aws): the worker's IAM policy, the environment variable names it
sets and the script that turns the worker secret into an env file. No Terraform or AWS needed."""

import json
import os
import re
import stat
import subprocess
from pathlib import Path
from string import Template
from typing import Any

import pytest

from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.persistence.dynamodb.access_policy import approval_delete_statements

REPO = Path(__file__).resolve().parents[2]
STACK = REPO / "infra" / "terraform" / "aws"
PREPARE = STACK / "worker" / "acca-prepare.sh"
ARNS = {
    name: f"arn:aws:test:::{name}"
    for name in (
        "app_table_arn",
        "checkpoint_table_arn",
        "mappings_table_arn",
        "queue_arn",
        "bucket_arn",
        "secret_arn",
        "log_group_arn",
    )
}
MODELS = ["arn:aws:bedrock:us-east-1::foundation-model/example"]
# Read by the deployment itself, not by core/config.py.
NOT_SETTINGS = {
    "AWS_ENDPOINT_URL",  # the AWS CLI on the instance (local Floci test only)
    "AWS_LAMBDA_EXEC_WRAPPER",
    "JIRA_WEBHOOK_SECRET_ARN",
    "WORKER_SECRET_ID",
    "WORKER_SECRET_REGION",
}


def statements() -> list[dict[str, Any]]:
    template = Template((STACK / "worker-policy.json.tftpl").read_text())
    rendered = template.substitute(ARNS, bedrock_model_arns=json.dumps(MODELS))
    result: list[dict[str, Any]] = json.loads(rendered)["Statement"]
    return result


def allowed(resource_suffix: str) -> set[str]:
    """Every action allowed on resources ending in `resource_suffix`."""
    actions: set[str] = set()
    for statement in statements():
        resources = statement["Resource"]
        resources = [resources] if isinstance(resources, str) else resources
        if statement["Effect"] == "Allow" and any(r.endswith(resource_suffix) for r in resources):
            action = statement["Action"]
            actions |= {action} if isinstance(action, str) else set(action)
    return actions


def test_artifacts_are_write_once() -> None:
    assert allowed("/artifacts/*") == {"s3:PutObject", "s3:GetObject"}


def test_the_bucket_itself_grants_no_delete_and_no_lifecycle_write() -> None:
    assert allowed(ARNS["bucket_arn"]) == {"s3:ListBucket", "s3:GetLifecycleConfiguration"}


def test_delete_item_matches_the_application_access_policy() -> None:
    expected = approval_delete_statements(ARNS["app_table_arn"])
    assert [s for s in statements() if "Delete" in s["Sid"]] == expected


def test_only_the_configured_models_may_be_invoked() -> None:
    bedrock = [s for s in statements() if "bedrock" in json.dumps(s["Action"])]
    assert [(s["Action"], s["Resource"]) for s in bedrock] == [("bedrock:InvokeModel", MODELS)]


def test_no_wildcard_action_resource_or_scan() -> None:
    for statement in statements():
        text = json.dumps(statement["Action"])
        assert "*" not in text and "dynamodb:Scan" not in text, statement["Sid"]
        assert statement["Resource"] != "*", statement["Sid"]


def setting_names() -> set[str]:
    names = set()
    for name, field in Settings.model_fields.items():
        alias = field.validation_alias
        names.add(alias if isinstance(alias, str) else name.upper())
    return names


@pytest.mark.parametrize(
    "path",
    [
        STACK / "worker.tf",
        STACK / "floci" / "floci.tfvars",
        STACK.parent / "webhook-ingress/main.tf",
    ],
    ids=lambda p: p.name,
)
def test_every_environment_variable_the_stack_sets_is_a_setting(path: Path) -> None:
    """A renamed setting fails here instead of being silently ignored on the instance."""
    names = set(re.findall(r"^\s+([A-Z][A-Z0-9_]+)\s+=", path.read_text(), re.M))
    assert names
    assert names - NOT_SETTINGS <= setting_names()


def run_prepare(tmp_path: Path, secret: str) -> subprocess.CompletedProcess[str]:
    """acca-prepare.sh with stand-ins for the AWS CLI and docker."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (tmp_path / "secret").write_text(secret)
    for name, body in (("aws", f'cat "{tmp_path}/secret"'), ("docker", "exit 0")):
        (bin_dir / name).write_text(f"#!/bin/sh\n{body}\n")
        (bin_dir / name).chmod(0o755)
    env = {
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "ACCA_RUN_DIR": str(tmp_path / "run"),
        "WORKER_SECRET_ID": "acca/worker",
        "WORKER_SECRET_REGION": "us-east-1",
        "WORKSPACE_IMAGE": "example/image",
    }
    return subprocess.run(  # noqa: S603 - our own script
        ["/bin/sh", str(PREPARE)], env=env, capture_output=True, text=True, check=False
    )


def test_prepare_writes_a_private_quoted_env_file(tmp_path: Path) -> None:
    secret = {"JIRA_API_TOKEN": 'a"b\\c$d`e', "APPROVAL_SIGNING_KEY": "plain"}
    done = run_prepare(tmp_path, json.dumps(secret))

    assert done.returncode == 0, done.stderr
    env_file = tmp_path / "run" / "secrets.env"
    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600
    assert env_file.read_text().splitlines() == [
        'JIRA_API_TOKEN="a\\"b\\\\c\\$d\\`e"',
        'APPROVAL_SIGNING_KEY="plain"',
    ]
    assert done.stdout == ""


@pytest.mark.parametrize(
    "secret",
    ['{"LD_PRELOAD": "hunter2"}', '{"JIRA_API_TOKEN": "hunter2\\nPATH=x"}', "hunter2"],
    ids=["unknown key", "newline", "not json"],
)
def test_prepare_refuses_a_bad_secret_without_printing_it(tmp_path: Path, secret: str) -> None:
    done = run_prepare(tmp_path, secret)

    assert done.returncode != 0
    assert "hunter2" not in done.stdout + done.stderr
    assert not (tmp_path / "run" / "secrets.env").exists()
