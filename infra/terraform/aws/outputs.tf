output "webhook_url" {
  description = "URL to register as the Jira webhook (POST)."
  value       = module.webhook.webhook_url
}

output "webhook_api_id" {
  value = module.webhook.api_id
}

output "webhook_function_name" {
  value = module.webhook.function_name
}

output "worker_instance_id" {
  description = "aws ssm start-session --target <this>"
  value       = aws_instance.worker.id
}

output "worker_secret_name" {
  value = aws_secretsmanager_secret.worker.name
}

output "webhook_secret_name" {
  value = aws_secretsmanager_secret.webhook.name
}

output "worker_role_name" {
  value = aws_iam_role.worker.name
}

output "worker_log_group" {
  value = aws_cloudwatch_log_group.worker.name
}

output "dlq_alarm_name" {
  value = aws_cloudwatch_metric_alarm.jobs_dlq.alarm_name
}

output "dynamodb_table_names" {
  value = { for key, table in aws_dynamodb_table.this : key => table.name }
}

output "job_queue_name" {
  value = aws_sqs_queue.jobs.name
}

output "bucket_name" {
  value = aws_s3_bucket.this.id
}
