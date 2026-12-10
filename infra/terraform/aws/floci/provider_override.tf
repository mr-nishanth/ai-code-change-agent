# The local Floci override of this stack. scripts/aws_local_test.py copies the stack into
# dist/aws-local/ and puts this file next to it there; Terraform never loads it from this
# directory. Every endpoint is the loopback Floci, the credentials are the dummy test/test and the
# state is a separate file in the copy.
terraform {
  backend "local" {
    path = "floci.tfstate"
  }
}

provider "aws" {
  region     = "us-east-1"
  access_key = "test"
  secret_key = "test"

  skip_credentials_validation = true
  skip_metadata_api_check     = true
  # Without the account id the provider does not call S3 Control, whose host name carries it.
  skip_requesting_account_id = true
  s3_use_path_style          = true

  endpoints {
    apigatewayv2   = "http://127.0.0.1:4566"
    cloudwatch     = "http://127.0.0.1:4566"
    cloudwatchlogs = "http://127.0.0.1:4566"
    dynamodb       = "http://127.0.0.1:4566"
    ec2            = "http://127.0.0.1:4566"
    iam            = "http://127.0.0.1:4566"
    lambda         = "http://127.0.0.1:4566"
    s3             = "http://127.0.0.1:4566"
    secretsmanager = "http://127.0.0.1:4566"
    sqs            = "http://127.0.0.1:4566"
    ssm            = "http://127.0.0.1:4566"
    sts            = "http://127.0.0.1:4566"
  }
}
