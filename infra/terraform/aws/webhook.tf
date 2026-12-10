# The container only. The operator sets the value (docs/aws/DEPLOY.md).
resource "aws_secretsmanager_secret" "webhook" {
  name                    = "${var.name}/jira-webhook-secret"
  description             = "HMAC secret of the Jira webhook (plain string)."
  recovery_window_in_days = var.deletion_protection ? 30 : 0
}

module "webhook" {
  source = "../webhook-ingress"

  aws_region              = var.aws_region
  name                    = "${var.name}-webhook-ingress"
  app_env                 = var.app_env
  package_path            = coalesce(var.lambda_package_path, "${path.module}/../../../dist/webhook-lambda.zip")
  architecture            = var.lambda_architecture
  log_retention_days      = var.log_retention_days
  jira_project_keys       = var.jira_project_keys
  jira_webhook_secret_arn = aws_secretsmanager_secret.webhook.arn
  dynamodb_table_name     = aws_dynamodb_table.this["app"].name
  extra_environment       = var.lambda_extra_environment
}
