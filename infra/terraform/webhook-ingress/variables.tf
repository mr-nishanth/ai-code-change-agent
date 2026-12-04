variable "aws_region" {
  description = "AWS region of the function, the API and the application table."
  type        = string
  default     = "us-east-1"
}

variable "name" {
  description = "Name of the function, its role and the HTTP API."
  type        = string
  default     = "acca-webhook-ingress"
}

variable "package_path" {
  description = "Path to the Lambda ZIP built by scripts/build_lambda_package.py."
  type        = string
}

variable "architecture" {
  description = "Lambda instruction set; the ZIP must be built for the same one."
  type        = string
  default     = "arm64"

  validation {
    condition     = contains(["arm64", "x86_64"], var.architecture)
    error_message = "architecture must be arm64 or x86_64."
  }
}

variable "memory_size" {
  description = "Function memory in MB."
  type        = number
  default     = 256
}

variable "timeout" {
  description = "Function timeout in seconds (API Gateway's integration limit is 30)."
  type        = number
  default     = 10
}

variable "log_retention_days" {
  description = "Retention of the function's CloudWatch log group."
  type        = number
  default     = 30
}

variable "throttling_burst_limit" {
  description = "Default route burst limit of the $default stage."
  type        = number
  default     = 50
}

variable "throttling_rate_limit" {
  description = "Default route steady-state requests per second of the $default stage."
  type        = number
  default     = 25
}

variable "app_env" {
  description = "APP_ENV of the function. Only real-AWS environments are valid here."
  type        = string
  default     = "staging"

  validation {
    condition     = contains(["staging", "production"], var.app_env)
    error_message = "app_env must be staging or production."
  }
}

variable "log_level" {
  description = "LOG_LEVEL of the function."
  type        = string
  default     = "INFO"
}

variable "log_json" {
  description = "LOG_JSON of the function (structured logs for CloudWatch)."
  type        = bool
  default     = true
}

variable "jira_webhook_secret" {
  description = "JIRA_WEBHOOK_SECRET: the HMAC secret Jira signs deliveries with."
  type        = string
  sensitive   = true
}

variable "jira_project_keys" {
  description = "JIRA_PROJECT_KEYS: Jira projects whose Stories are accepted."
  type        = list(string)
}

variable "jira_story_issue_types" {
  description = "JIRA_STORY_ISSUE_TYPES: issue types that create a change request."
  type        = list(string)
  default     = ["Story"]
}

variable "jira_webhook_event" {
  description = "JIRA_WEBHOOK_EVENT: the one webhook event that is processed."
  type        = string
  default     = "jira:issue_created"
}

variable "jira_revision_event" {
  description = "JIRA_REVISION_EVENT: the comment event that may carry an /acca revise command (ADR-022)."
  type        = string
  default     = "comment_created"

  validation {
    condition     = var.jira_revision_event == "comment_created"
    error_message = "jira_revision_event must be comment_created (edits and deletions never execute)."
  }
}

variable "jira_revision_allowed_account_ids" {
  description = "JIRA_REVISION_ALLOWED_ACCOUNT_IDS: Jira accountIds allowed to run /acca revise; empty = nobody (fail closed)."
  type        = list(string)
  default     = []
}

variable "jira_revision_max_feedback_chars" {
  description = "JIRA_REVISION_MAX_FEEDBACK_CHARS: longest /acca revise feedback accepted."
  type        = number
  default     = 4000

  validation {
    condition     = var.jira_revision_max_feedback_chars >= 100 && var.jira_revision_max_feedback_chars <= 8000
    error_message = "jira_revision_max_feedback_chars must be between 100 and 8000."
  }
}

variable "jira_webhook_max_body_bytes" {
  description = "JIRA_WEBHOOK_MAX_BODY_BYTES: largest webhook body; larger is 413 payload_too_large."
  type        = number
  default     = 1048576

  validation {
    condition     = var.jira_webhook_max_body_bytes >= 1024 && var.jira_webhook_max_body_bytes <= 10485760
    error_message = "jira_webhook_max_body_bytes must be between 1024 and 10485760."
  }
}

variable "jira_delivery_retention_days" {
  description = "ACCA_JIRA_DELIVERY_RETENTION_DAYS: days a delivery dedupe record lives (DynamoDB TTL)."
  type        = number
  default     = 30

  validation {
    condition     = var.jira_delivery_retention_days >= 1 && var.jira_delivery_retention_days <= 365
    error_message = "jira_delivery_retention_days must be between 1 and 365."
  }
}

variable "job_max_attempts" {
  description = "JOB_MAX_ATTEMPTS of the intake job the webhook enqueues."
  type        = number
  default     = 3
}

variable "dynamodb_table_name" {
  description = "ACCA_DYNAMODB_TABLE_NAME: the application table (created outside this root)."
  type        = string
}
