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

variable "job_max_attempts" {
  description = "JOB_MAX_ATTEMPTS of the intake job the webhook enqueues."
  type        = number
  default     = 3
}

variable "dynamodb_table_name" {
  description = "ACCA_DYNAMODB_TABLE_NAME: the application table (created outside this root)."
  type        = string
}
