# Target-state Terraform for the Jira webhook ingress (S2134 Task 5): an API Gateway HTTP API in
# front of the native Lambda handler, with a least-privilege execution role.
#
# VALIDATE ONLY. This root has never been applied: run `init -backend=false`, `fmt -check` and
# `validate`, never `plan` against an account or `apply`. It documents the deployment target.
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
  }
}
