"""The Floci deploy and test-webhook scripts, without Floci: the loopback guard, the function's
environment and policy, the signature and payload, and settings errors that never echo a secret."""

import json
from pathlib import Path

import pytest
from scripts import deploy_webhook_lambda_floci as deploy_script
from scripts import send_test_webhook
from scripts.deploy_webhook_lambda_floci import (
    DeployError,
    Deployment,
    lambda_environment,
    load_settings,
    ngrok_command,
    require_loopback,
    role_policy,
)

from ai_code_change_agent.application.webhooks.payload import envelope_event, issue_ref
from ai_code_change_agent.core.config import Settings
from tests.support import jira


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "app_env": "test",
        "ACCA_AWS_ENDPOINT_URL": "http://127.0.0.1:4566",
        "ACCA_DYNAMODB_TABLE_NAME": "acca-local-app",
        "jira_webhook_secret": jira.SECRET,
        "jira_project_keys": "KAN,ABC",
        "jira_story_issue_types": "Story,Bug",
        **overrides,
    }
    return Settings(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "url",
    [
        "https://dynamodb.us-east-1.amazonaws.com",
        "http://10.0.0.5:4566",
        "http://acca-floci:4566",
        "https://127.0.0.1:4566",
        "http://127.0.0.1",
    ],
)
def test_only_a_loopback_http_endpoint_is_accepted(url: str) -> None:
    with pytest.raises(DeployError):
        require_loopback(url)
    with pytest.raises(DeployError):
        deploy_script.deploy(_settings(), b"zip", "arm64", endpoint=url)
    with pytest.raises(DeployError):
        deploy_script.delete(endpoint=url)


def test_loopback_endpoint_is_normalised() -> None:
    assert require_loopback("http://127.0.0.1:4566/") == "http://127.0.0.1:4566"
    assert require_loopback("http://localhost:4566") == "http://localhost:4566"


def test_function_environment_targets_floci_from_the_docker_network() -> None:
    assert lambda_environment(_settings()) == {
        "APP_ENV": "development",
        "LOG_LEVEL": "INFO",
        "LOG_JSON": "true",
        "ACCA_AWS_ENDPOINT_URL": "http://acca-floci:4566",
        "ACCA_AWS_REGION": "us-east-1",
        "ACCA_DYNAMODB_TABLE_NAME": "acca-local-app",
        "JIRA_WEBHOOK_SECRET": jira.SECRET,
        "JIRA_WEBHOOK_EVENT": "jira:issue_created",
        "JIRA_PROJECT_KEYS": "ABC,KAN",
        "JIRA_STORY_ISSUE_TYPES": "Bug,Story",
        "JOB_MAX_ATTEMPTS": "3",
    }


def test_the_function_environment_is_valid_lambda_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name, value in lambda_environment(_settings()).items():
        monkeypatch.setenv(name, value)
    settings = Settings(_env_file=None)
    assert settings.jira_webhook_configured
    assert settings.aws_endpoint_url == "http://acca-floci:4566"


def test_an_unconfigured_webhook_is_refused() -> None:
    with pytest.raises(DeployError, match="JIRA_WEBHOOK_SECRET"):
        lambda_environment(_settings(jira_webhook_secret=None))
    with pytest.raises(DeployError, match="JIRA_PROJECT_KEYS"):
        lambda_environment(_settings(jira_project_keys=""))


def test_role_policy_is_the_terraform_document_for_the_local_table() -> None:
    policy = json.loads(role_policy(_settings(), "acca-local-jira-webhook"))
    statements = {s["Sid"]: s for s in policy["Statement"]}
    assert set(statements) == {"IntakeTableItems", "FunctionLogs"}
    assert (
        statements["IntakeTableItems"]["Resource"]
        == "arn:aws:dynamodb:us-east-1:000000000000:table/acca-local-app"
    )
    assert statements["FunctionLogs"]["Resource"] == (
        "arn:aws:logs:us-east-1:000000000000:log-group:/aws/lambda/acca-local-jira-webhook:*"
    )


def test_invoke_urls_and_the_ngrok_command_pin_the_execute_api_host() -> None:
    deployment = Deployment("arn:fn", "abc123", "http://127.0.0.1:4566")
    assert deployment.path_url == "http://127.0.0.1:4566/execute-api/abc123/$default/webhooks/jira"
    assert deployment.host_url == "http://abc123.execute-api.localhost.floci.io:4566/webhooks/jira"
    assert ngrok_command(deployment) == (
        "ngrok http 4566 --host-header=abc123.execute-api.localhost.floci.io:4566"
    )


def test_host_architecture(monkeypatch: pytest.MonkeyPatch) -> None:
    for machine, expected in (("arm64", "arm64"), ("aarch64", "arm64"), ("x86_64", "x86_64")):
        monkeypatch.setattr("platform.machine", lambda m=machine: m)
        assert deploy_script.host_architecture() == expected
    monkeypatch.setattr("platform.machine", lambda: "riscv64")
    with pytest.raises(DeployError):
        deploy_script.host_architecture()


def test_settings_errors_never_echo_input_values(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)  # no .env here
    monkeypatch.setenv("JIRA_WEBHOOK_SECRET", "do-not-print-this-secret")
    monkeypatch.setenv("JIRA_PROJECT_KEYS", "not a key")
    monkeypatch.setenv("ACCA_AWS_ENDPOINT_URL", "http://127.0.0.1:4566")
    with pytest.raises(DeployError) as raised:
        load_settings()
    assert "do-not-print-this-secret" not in str(raised.value)
    assert "jira_project_keys" in str(raised.value)


def test_test_webhook_is_signed_like_jira_and_parses_as_a_story() -> None:
    body = send_test_webhook.payload("KAN", "KAN-900001", "900001", "Story")
    assert send_test_webhook.signature(body, jira.SECRET) == jira.sign(body)
    data = json.loads(body)
    assert envelope_event(data) == "jira:issue_created"
    ref = issue_ref(data)
    assert (ref.project_key, ref.issue_key, ref.issue_id, ref.issue_type) == (
        "KAN",
        "KAN-900001",
        "900001",
        "Story",
    )
