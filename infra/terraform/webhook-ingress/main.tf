# The provider is configured by the caller (infra/terraform/aws).

data "aws_caller_identity" "current" {}

data "aws_partition" "current" {}

locals {
  table_arn = "arn:${data.aws_partition.current.partition}:dynamodb:${var.aws_region}:${data.aws_caller_identity.current.account_id}:table/${var.dynamodb_table_name}"
  route_key = "POST /webhooks/jira"
}

# ---- function -----------------------------------------------------------------------------------

# The function's default log group, created here so retention is set and the role can be scoped
# to it (no logs:CreateLogGroup).
resource "aws_cloudwatch_log_group" "function" {
  name              = "/aws/lambda/${var.name}"
  retention_in_days = var.log_retention_days
}

resource "aws_lambda_function" "webhook" {
  function_name    = var.name
  role             = aws_iam_role.webhook.arn
  runtime          = "python3.12"
  handler          = "ai_code_change_agent.ingress.lambda_handler.lambda_handler"
  filename         = var.package_path
  source_code_hash = filebase64sha256(var.package_path)
  architectures    = [var.architecture]
  memory_size      = var.memory_size
  timeout          = var.timeout

  layers = [aws_lambda_layer_version.load_secret.arn]

  # Names as read by core/config.py Settings. The handler never calls a model, so there is no
  # LLM_PROVIDER: only the worker requires bedrock in staging/production. JIRA_WEBHOOK_SECRET is
  # not here: the wrapper script reads it from Secrets Manager when the runtime starts, so the
  # value is in neither the function configuration nor the Terraform state.
  environment {
    variables = merge({
      APP_ENV                      = var.app_env
      LOG_LEVEL                    = var.log_level
      LOG_JSON                     = tostring(var.log_json)
      AWS_LAMBDA_EXEC_WRAPPER      = "/opt/load-secret"
      JIRA_WEBHOOK_SECRET_ARN      = var.jira_webhook_secret_arn
      JIRA_PROJECT_KEYS            = join(",", var.jira_project_keys)
      JIRA_WEBHOOK_EVENT           = var.jira_webhook_event
      JIRA_WEBHOOK_MAX_BODY_BYTES  = tostring(var.jira_webhook_max_body_bytes)
      JIRA_DELIVERY_RETENTION_DAYS = tostring(var.jira_delivery_retention_days)
      JOB_MAX_ATTEMPTS             = tostring(var.job_max_attempts)
      APP_AWS_REGION               = var.aws_region
      DYNAMODB_TABLE_NAME          = var.dynamodb_table_name
    }, var.extra_environment)
  }

  depends_on = [
    aws_cloudwatch_log_group.function,
    aws_iam_role_policy.webhook,
    aws_iam_role_policy.webhook_secret,
  ]
}

# ---- webhook secret -----------------------------------------------------------------------------

# A layer with one wrapper script (/opt/load-secret):
# https://docs.aws.amazon.com/lambda/latest/dg/runtimes-modify.html#runtime-wrapper
data "archive_file" "load_secret" {
  type             = "zip"
  output_path      = "${path.root}/.terraform/${var.name}-load-secret.zip"
  output_file_mode = "0755"

  source {
    filename = "load-secret"
    content  = file("${path.module}/load-secret.sh")
  }
}

resource "aws_lambda_layer_version" "load_secret" {
  layer_name       = "${var.name}-load-secret"
  filename         = data.archive_file.load_secret.output_path
  source_code_hash = data.archive_file.load_secret.output_base64sha256
}

data "aws_iam_policy_document" "webhook_secret" {
  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [var.jira_webhook_secret_arn]
  }
}

resource "aws_iam_role_policy" "webhook_secret" {
  name   = "${var.name}-secret"
  role   = aws_iam_role.webhook.id
  policy = data.aws_iam_policy_document.webhook_secret.json
}

# ---- execution role -----------------------------------------------------------------------------

data "aws_iam_policy_document" "assume_lambda" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "webhook" {
  name               = "${var.name}-role"
  assume_role_policy = data.aws_iam_policy_document.assume_lambda.json
}

# policy.json.tftpl is also rendered by the policy unit test and the local Floci deploy script,
# so the policy lives in one file.
#
# DynamoDB: intake calls PutItem (an ignored delivery, a DUPLICATE_ISSUE delivery), GetItem (the
# consistent read of the issue guard) and TransactWriteItems with five Put items. A transaction is
# authorised per item by the underlying action ("Permissions for Put, Update, Delete, and Get
# actions are governed by the permissions used for the underlying PutItem, UpdateItem, DeleteItem,
# and GetItem operations"; ConditionCheck needs dynamodb:ConditionCheckItem, which intake does not
# use):
# https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis-iam.html
# dynamodb:LeadingKeys limits every item to the partitions intake writes (persistence/dynamodb/
# keys.py: DELIVERY#, JIRAISSUE#, REQ#, JOBKEY#, JOB#); the Null guard makes a request without a
# partition key fail the condition instead of passing ForAllValues on an empty set:
# https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/specifying-conditions.html
resource "aws_iam_role_policy" "webhook" {
  name = "${var.name}-intake"
  role = aws_iam_role.webhook.id
  policy = templatefile("${path.module}/policy.json.tftpl", {
    table_arn     = local.table_arn
    log_group_arn = aws_cloudwatch_log_group.function.arn
  })
}

# ---- HTTP API -----------------------------------------------------------------------------------

resource "aws_apigatewayv2_api" "webhook" {
  name          = var.name
  protocol_type = "HTTP"
}

resource "aws_apigatewayv2_integration" "webhook" {
  api_id                 = aws_apigatewayv2_api.webhook.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.webhook.invoke_arn
  payload_format_version = "2.0"
}

# The only route: any other method or path gets API Gateway's 404 without invoking the function.
resource "aws_apigatewayv2_route" "jira" {
  api_id    = aws_apigatewayv2_api.webhook.id
  route_key = local.route_key
  target    = "integrations/${aws_apigatewayv2_integration.webhook.id}"
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.webhook.id
  name        = "$default"
  auto_deploy = true

  default_route_settings {
    throttling_burst_limit = var.throttling_burst_limit
    throttling_rate_limit  = var.throttling_rate_limit
  }
}

# Only this API, on any stage, and only POST /webhooks/jira may invoke the function.
resource "aws_lambda_permission" "api" {
  statement_id  = "AllowJiraWebhookRoute"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.webhook.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.webhook.execution_arn}/*/POST/webhooks/jira"
}
