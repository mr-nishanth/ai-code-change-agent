output "webhook_url" {
  description = "URL to register as the Jira webhook (POST)."
  value       = "${trimsuffix(aws_apigatewayv2_stage.default.invoke_url, "/")}/webhooks/jira"
}

output "api_id" {
  description = "Id of the HTTP API."
  value       = aws_apigatewayv2_api.webhook.id
}

output "function_name" {
  description = "Name of the webhook Lambda function."
  value       = aws_lambda_function.webhook.function_name
}

output "role_arn" {
  description = "ARN of the function's least-privilege execution role."
  value       = aws_iam_role.webhook.arn
}
