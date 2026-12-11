variable "aws_region" {
  description = "Region of every resource."
  type        = string
  default     = "us-east-1"
}

variable "name" {
  description = "Prefix of every resource name."
  type        = string
  default     = "acca"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,20}$", var.name))
    error_message = "name must be 2-21 characters of a-z, 0-9 and '-', starting with a letter."
  }
}

variable "app_env" {
  description = "APP_ENV of the Lambda and the worker."
  type        = string
  default     = "staging"

  validation {
    condition     = contains(["staging", "production"], var.app_env)
    error_message = "app_env must be staging or production."
  }
}

variable "deletion_protection" {
  description = "true: tables cannot be deleted, a non-empty bucket is kept and deleted secrets can be recovered for 30 days. Set false (and apply) before destroy."
  type        = bool
  default     = true
}

# ---- Jira and GitHub (not secret) ---------------------------------------------------------------

variable "jira_project_keys" {
  description = "Jira projects whose issues are accepted."
  type        = list(string)
}

variable "jira_base_url" {
  description = "Jira site, https://<site>.atlassian.net."
  type        = string
}

variable "jira_email" {
  description = "Account the Jira API token belongs to."
  type        = string
}

variable "git_commit_identity_name" {
  description = "Author and committer name of the commits the worker creates."
  type        = string
}

variable "git_commit_identity_email" {
  description = "Author and committer email of the commits the worker creates."
  type        = string
}

# ---- model --------------------------------------------------------------------------------------

variable "llm_model" {
  description = "Bedrock model id or inference profile id (LLM_MODEL)."
  type        = string
}

variable "bedrock_model_arns" {
  description = "The only ARNs the worker may invoke. For a cross-region inference profile list the profile ARN and the foundation-model ARN of every region it routes to."
  type        = list(string)

  validation {
    condition     = length(var.bedrock_model_arns) > 0 && alltrue([for a in var.bedrock_model_arns : startswith(a, "arn:") && !strcontains(a, "*")])
    error_message = "bedrock_model_arns must list at least one full ARN, without wildcards."
  }
}

# ---- worker instance ----------------------------------------------------------------------------

variable "vpc_id" {
  description = "Existing VPC of the worker."
  type        = string
}

variable "subnet_id" {
  description = "Existing subnet of the worker. It needs outbound internet access (NAT gateway, or a public subnet with associate_public_ip_address = true)."
  type        = string
}

variable "ami_id" {
  description = "Ubuntu 24.04 x86_64 AMI of the worker. Default: Canonical's current one. The local Floci test sets its own."
  type        = string
  default     = null
}

variable "associate_public_ip_address" {
  description = "Give the worker a public IP (public subnet without NAT). Nothing can connect in either way."
  type        = bool
  default     = false
}

variable "instance_type" {
  description = "x86_64 instance type: the approved images (release/*.json) are linux/amd64."
  type        = string
  default     = "t3.large"
}

variable "root_volume_gb" {
  description = "Encrypted root volume: images, workspaces and dependency bundles."
  type        = number
  default     = 100
}

variable "browser_enabled" {
  description = "BROWSER_ENABLED (on by default, as in the application): also load the approved browser image (release/browser-image.json)."
  type        = bool
  default     = true
}

variable "worker_environment" {
  description = "Further non-secret worker settings (docs/CONFIGURATION.md), overriding the ones the stack sets. Never put a secret here: it ends up in the state and the user data."
  type        = map(string)
  default     = {}
}

variable "source_archive_path" {
  description = "The code the worker runs: git archive --format=tar.gz -o dist/acca-source.tar.gz HEAD. Default: that file."
  type        = string
  default     = null
}

# ---- webhook Lambda -----------------------------------------------------------------------------

variable "lambda_package_path" {
  description = "Lambda ZIP built by `make lambda-build`. Default: dist/webhook-lambda.zip."
  type        = string
  default     = null
}

variable "lambda_architecture" {
  description = "arm64 or x86_64; the ZIP must be built for the same one."
  type        = string
  default     = "arm64"
}

variable "lambda_extra_environment" {
  description = "Extra Lambda environment variables. Used by the local Floci test only."
  type        = map(string)
  default     = {}
}

# ---- retention and alarms -----------------------------------------------------------------------

variable "checkpoint_ttl_days" {
  description = "Days checkpoints live (DynamoDB TTL and the S3 rule on checkpoints/)."
  type        = number
  default     = 30
}

variable "log_retention_days" {
  description = "Retention of the worker and Lambda log groups."
  type        = number
  default     = 30
}

variable "alarm_actions" {
  description = "ARNs notified by the dead-letter queue alarm, for example an SNS topic."
  type        = list(string)
  default     = []
}
