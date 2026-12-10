"""The webhook Lambda's IAM policy (infra/terraform/webhook-ingress/policy.json.tftpl).

Terraform renders the template with `templatefile`; Python renders the same file with
`string.Template` (both use `${name}`), so the policy checked here is the one Terraform attaches.
These checks run without Terraform or AWS."""

import json
import re
import uuid
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from string import Template
from typing import Any

from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.domain.changes.models import CodeChangeRequest
from ai_code_change_agent.persistence.dynamodb import keys
from ai_code_change_agent.persistence.dynamodb.change_store import request_item

REPO = Path(__file__).resolve().parents[3]
STACK = REPO / "infra" / "terraform" / "webhook-ingress"
POLICY = STACK / "policy.json.tftpl"
TABLE_ARN = "arn:aws:dynamodb:us-east-1:123456789012:table/acca-app"
LOG_GROUP_ARN = "arn:aws:logs:us-east-1:123456789012:log-group:/aws/lambda/acca-webhook"
INTAKE_PREFIXES = ["DELIVERY#*", "JIRAISSUE#*", "JIRACOMMENT#*", "REQ#*", "JOBKEY#*", "JOB#*"]
FORBIDDEN_SERVICES = {"sqs", "s3", "secretsmanager", "kms", "bedrock", "sts", "iam"}


@cache
def _policy() -> dict[str, Any]:
    """Rendered and parsed once; callers only read it."""
    rendered = Template(POLICY.read_text()).substitute(
        table_arn=TABLE_ARN, log_group_arn=LOG_GROUP_ARN
    )
    policy: dict[str, Any] = json.loads(rendered)
    return policy


def _actions(statement: dict[str, Any]) -> set[str]:
    action = statement["Action"]
    return {action} if isinstance(action, str) else set(action)


def _statement(sid: str) -> dict[str, Any]:
    matches = [s for s in _policy()["Statement"] if s["Sid"] == sid]
    assert len(matches) == 1
    statement: dict[str, Any] = matches[0]
    return statement


def test_policy_has_only_the_dynamodb_and_logs_statements() -> None:
    policy = _policy()
    assert policy["Version"] == "2012-10-17"
    assert [s["Sid"] for s in policy["Statement"]] == ["IntakeTableItems", "FunctionLogs"]
    assert all(s["Effect"] == "Allow" for s in policy["Statement"])


def test_dynamodb_grants_exactly_the_intake_actions_on_the_table_only() -> None:
    """TransactWriteItems is authorised per item (Put -> PutItem); intake only puts and reads the
    issue guard, so nothing else is granted: no index ARN, Query, Scan, Update, Delete or
    DescribeTable."""
    statement = _statement("IntakeTableItems")
    assert _actions(statement) == {"dynamodb:PutItem", "dynamodb:GetItem"}
    assert statement["Resource"] == TABLE_ARN


def test_dynamodb_is_limited_to_the_intake_partitions() -> None:
    condition = _statement("IntakeTableItems")["Condition"]
    assert condition == {
        "Null": {"dynamodb:LeadingKeys": "false"},
        "ForAllValues:StringLike": {"dynamodb:LeadingKeys": INTAKE_PREFIXES},
    }


def test_every_partition_intake_touches_matches_a_leading_key_prefix() -> None:
    """Derived from the key builders, so a renamed prefix fails here instead of in AWS."""
    request = CodeChangeRequest(uuid.uuid4(), "10001", "KAN-1", "KAN")
    partitions = [
        keys.delivery("d-1").pk,
        keys.issue_guard("10001").pk,
        request_item(request, created_at=datetime.now(UTC))["PK"],
        keys.job_dedupe_guard(f"code_change.intake:{request.id}").pk,
        keys.job(uuid.uuid4()).pk,
        # ADR-022: the revision comment transaction
        keys.comment_guard("20001").pk,
        keys.revision(request.id, uuid.uuid4()).pk,
        keys.job_dedupe_guard(f"code_change.revise:{uuid.uuid4()}").pk,
    ]
    for pk in partitions:
        assert any(pk.startswith(prefix.removesuffix("*")) for prefix in INTAKE_PREFIXES), pk


def test_logs_are_limited_to_the_function_log_group() -> None:
    statement = _statement("FunctionLogs")
    assert _actions(statement) == {"logs:CreateLogStream", "logs:PutLogEvents"}
    assert statement["Resource"] == f"{LOG_GROUP_ARN}:*"
    assert "Condition" not in statement


def test_no_other_service_is_granted() -> None:
    actions = set().union(*(_actions(s) for s in _policy()["Statement"]))
    assert {action.split(":")[0] for action in actions} == {"dynamodb", "logs"}
    assert not {a for a in actions if a.split(":")[0] in FORBIDDEN_SERVICES}
    assert not any("*" in action for action in actions)


def test_terraform_attaches_the_same_template() -> None:
    main_tf = (STACK / "main.tf").read_text()
    assert 'templatefile("${path.module}/policy.json.tftpl"' in main_tf


def _variable_default(name: str) -> str:
    match = re.search(
        rf'variable "{name}" \{{.*?\n  default\s+=\s+(\S+)\n',
        (STACK / "variables.tf").read_text(),
        re.S,
    )
    assert match, name
    return match.group(1)


def test_the_function_environment_passes_every_lambda_setting_it_needs() -> None:
    env = re.search(r"variables = merge\(\{(.*?)\n    \}", (STACK / "main.tf").read_text(), re.S)
    assert env
    names = set(re.findall(r"^\s+([A-Z][A-Z0-9_]+)\s+=", env.group(1), re.M))
    assert {"JIRA_WEBHOOK_MAX_BODY_BYTES", "JIRA_DELIVERY_RETENTION_DAYS"} <= names
    assert not {n for n in names if n.startswith("JIRA_REVISION_") or "ISSUE_TYPES" in n}
    assert "LLM_PROVIDER" not in names  # a worker-side requirement; the Lambda calls no model
    for name in ("JIRA_WEBHOOK_MAX_BODY_BYTES", "JIRA_DELIVERY_RETENTION_DAYS"):
        assert re.search(rf"{name}\s+= tostring\(var\.{name.lower()}\)", env.group(1)), name


def test_the_webhook_secret_comes_from_secrets_manager_only() -> None:
    """The value is in neither the function configuration nor the Terraform state."""
    main_tf = (STACK / "main.tf").read_text()
    assert not re.search(r"^\s+JIRA_WEBHOOK_SECRET\s+=", main_tf, re.M)
    assert "JIRA_WEBHOOK_SECRET_ARN" in main_tf
    assert '"secretsmanager:GetSecretValue"' in main_tf
    assert "resources = [var.jira_webhook_secret_arn]" in main_tf


def test_the_new_variables_default_to_the_settings_defaults() -> None:
    fields = Settings.model_fields
    assert _variable_default("jira_webhook_max_body_bytes") == str(
        fields["jira_webhook_max_body_bytes"].default
    )
    assert _variable_default("jira_delivery_retention_days") == str(
        fields["jira_delivery_retention_days"].default
    )
