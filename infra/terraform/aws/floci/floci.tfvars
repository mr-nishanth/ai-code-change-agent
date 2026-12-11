# Values for the local Floci test (make aws-local-test). Nothing here is real.
# A name of its own: it never touches the acca-local-* resources of the Floci bootstrap.
name                = "acca-tftest"
aws_region          = "us-east-1"
deletion_protection = false

# Floci's default network, and the local Ubuntu 24.04 systemd image (infra/floci/ec2).
vpc_id        = "vpc-default-us-east-1"
subnet_id     = "subnet-default-us-east-1-a"
ami_id        = "ami-acca-ubuntu2404"
instance_type = "t4g.medium"
# The approved browser image is linux/amd64.
browser_enabled = false

jira_project_keys         = ["SHOP"]
jira_base_url             = "https://jira.invalid"
jira_email                = "test@example.invalid"
git_commit_identity_name  = "ACCA Test"
git_commit_identity_email = "test@example.invalid"

llm_model          = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
bedrock_model_arns = ["arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-haiku-4-5-20251001-v1:0"]

# The function and the instance reach Floci by its container name. Floci's Bedrock is a stub.
lambda_extra_environment = {
  APP_ENV              = "development"
  APP_AWS_ENDPOINT_URL = "http://acca-floci:4566"
}
worker_environment = {
  APP_ENV              = "development"
  APP_AWS_ENDPOINT_URL = "http://acca-floci:4566"
  BEDROCK_ENDPOINT_URL = "http://acca-floci:4566"
  AWS_ENDPOINT_URL     = "http://acca-floci:4566" # AWS CLI and CloudWatch agent
  JOB_RELAY_SECONDS    = "5"
  # The approved images are linux/amd64; the test builds this one inside the instance.
  WORKSPACE_IMAGE = "ai-code-change-agent/execution-python:0.3.0"
}
