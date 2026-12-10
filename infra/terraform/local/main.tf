# Mirrors infra/floci/init (Task 2) with a "tf-" prefix so it never collides
# with the bootstrap scripts' resources. Validate-only: not applied.

locals {
  prefix = "tf-acca"
}

# SQS: job queue with a dead-letter queue (lease 300 s, long polling 20 s, maxReceiveCount 20).
resource "aws_sqs_queue" "jobs_dlq" {
  name = "${local.prefix}-local-jobs-dlq"
  # 14 days: longer than the job queue, since expiry counts from the original enqueue time.
  message_retention_seconds = 1209600
}

resource "aws_sqs_queue" "jobs" {
  name                       = "${local.prefix}-local-jobs"
  visibility_timeout_seconds = 300
  receive_wait_time_seconds  = 20
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.jobs_dlq.arn
    maxReceiveCount     = 20
  })
}

# S3: artifact and scratch buckets.
resource "aws_s3_bucket" "local" {
  for_each      = toset(["artifacts", "scratch"])
  bucket        = "${local.prefix}-local-${each.key}"
  force_destroy = true
}

# ECR: smoke-test repository.
resource "aws_ecr_repository" "smoke" {
  name         = "${local.prefix}/local-smoke"
  force_delete = true
}

# Secrets Manager: one test-only dummy secret. Never a real credential.
resource "aws_secretsmanager_secret" "dummy" {
  name                    = "${local.prefix}/local/test-only-dummy"
  description             = "Local Floci test-only dummy, not a credential"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "dummy" {
  secret_id     = aws_secretsmanager_secret.dummy.id
  secret_string = jsonencode({ note = "test-only, not a credential" })
}

# CloudWatch Logs: worker and API log groups with 1-day retention.
resource "aws_cloudwatch_log_group" "local" {
  for_each          = toset(["worker", "api"])
  name              = "/${local.prefix}/local/${each.key}"
  retention_in_days = 1
}

# DynamoDB: the application and checkpoint tables, from the same CreateTable input the bootstrap
# script uses (infra/floci/schema), so the two cannot drift: key schema, GSIs with their
# projections (GSI1 and GSI3 KEYS_ONLY, GSI2 INCLUDE entity_type/entity_id), billing mode
# (PAY_PER_REQUEST) and table class (STANDARD). TTL: expires_at resp. ttl (as 60-dynamodb.sh).
# Point-in-time recovery and deletion protection are production choices (DYNAMODB-DATA-MODEL.md 11).
locals {
  dynamodb_tables = {
    app = {
      schema        = jsondecode(file("${path.module}/../../floci/schema/acca-app.json"))
      ttl_attribute = "expires_at"
    }
    checkpoints = {
      schema        = jsondecode(file("${path.module}/../../floci/schema/acca-checkpoints.json"))
      ttl_attribute = "ttl"
    }
    repository-mappings = {
      schema        = jsondecode(file("${path.module}/../../floci/schema/acca-repository-mappings.json"))
      ttl_attribute = null # mappings never expire
    }
  }
}

resource "aws_dynamodb_table" "local" {
  for_each     = local.dynamodb_tables
  name         = "${local.prefix}-local-${each.key}"
  billing_mode = each.value.schema.BillingMode
  table_class  = each.value.schema.TableClass
  hash_key     = one([for k in each.value.schema.KeySchema : k.AttributeName if k.KeyType == "HASH"])
  range_key    = one([for k in each.value.schema.KeySchema : k.AttributeName if k.KeyType == "RANGE"])

  dynamic "attribute" {
    for_each = each.value.schema.AttributeDefinitions
    content {
      name = attribute.value.AttributeName
      type = attribute.value.AttributeType
    }
  }

  dynamic "global_secondary_index" {
    for_each = try(each.value.schema.GlobalSecondaryIndexes, [])
    content {
      name               = global_secondary_index.value.IndexName
      hash_key           = one([for k in global_secondary_index.value.KeySchema : k.AttributeName if k.KeyType == "HASH"])
      range_key          = one([for k in global_secondary_index.value.KeySchema : k.AttributeName if k.KeyType == "RANGE"])
      projection_type    = global_secondary_index.value.Projection.ProjectionType
      non_key_attributes = try(global_secondary_index.value.Projection.NonKeyAttributes, null)
    }
  }

  dynamic "ttl" {
    for_each = each.value.ttl_attribute == null ? [] : [each.value.ttl_attribute]
    content {
      enabled        = true
      attribute_name = ttl.value
    }
  }
}
