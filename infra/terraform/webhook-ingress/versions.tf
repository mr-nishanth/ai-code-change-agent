# The Jira webhook ingress (S2134 Task 5): an API Gateway HTTP API in front of the native Lambda
# handler, with a least-privilege execution role. A module: apply it through infra/terraform/aws
# (docs/aws/DEPLOY.md), which also creates the table and the secret it needs.
#
# The provider constraint matches infra/terraform/local. .terraform.lock.hcl is committed (as
# there); .terraform/ and state files are git-ignored.
terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.0"
    }
  }
}
