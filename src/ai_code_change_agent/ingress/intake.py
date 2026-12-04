"""Intake wiring: the webhook use case over the application table. Built per process.

Kept apart from `composition` so the Lambda handler imports only what intake needs (no agents,
orchestration, execution, providers or HTTP clients); `composition` re-uses these functions."""

from ai_code_change_agent.application.webhooks.receive import ReceiveJiraWebhook
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.domain.webhooks.policy import ScopePolicy
from ai_code_change_agent.integrations.aws import AwsClients
from ai_code_change_agent.integrations.jira.webhook import JiraCloudSignatureVerifier
from ai_code_change_agent.persistence.dynamodb import Table
from ai_code_change_agent.persistence.dynamodb.webhook_repository import DynamoWebhookRepository


def app_table(settings: Settings, aws: AwsClients) -> Table:
    """The application table (ACCA_DYNAMODB_TABLE_NAME)."""
    return Table(aws.dynamodb, settings.dynamodb_table_name)


def build_webhook_service(settings: Settings, aws: AwsClients) -> ReceiveJiraWebhook:
    if settings.jira_webhook_secret is None:
        msg = "JIRA_WEBHOOK_SECRET is required for the webhook"
        raise ConfigurationError(msg)
    return ReceiveJiraWebhook(
        verifier=JiraCloudSignatureVerifier(settings.jira_webhook_secret.get_secret_value()),
        repository=DynamoWebhookRepository(
            app_table(settings, aws),
            job_max_attempts=settings.job_max_attempts,
            delivery_retention_days=settings.jira_delivery_retention_days,
        ),
        policy=ScopePolicy(
            supported_event=settings.jira_webhook_event,
            allowed_project_keys=settings.jira_project_keys,
            allowed_issue_types=settings.jira_story_issue_types,
            revision_event=settings.jira_revision_event,
            revision_allowed_account_ids=settings.jira_revision_allowed_account_ids,
            revision_max_feedback_chars=settings.jira_revision_max_feedback_chars,
        ),
    )
