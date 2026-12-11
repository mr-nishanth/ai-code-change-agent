# DynamoDB, SQS and S3, matching the Floci bootstrap (infra/floci/init).

data "aws_caller_identity" "current" {}

data "aws_partition" "current" {}

# ---- DynamoDB: key schema, GSIs, billing and table class from infra/floci/schema ----------------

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

resource "aws_dynamodb_table" "this" {
  for_each                    = local.dynamodb_tables
  name                        = "${var.name}-${each.key}"
  billing_mode                = each.value.schema.BillingMode
  table_class                 = each.value.schema.TableClass
  hash_key                    = one([for k in each.value.schema.KeySchema : k.AttributeName if k.KeyType == "HASH"])
  range_key                   = one([for k in each.value.schema.KeySchema : k.AttributeName if k.KeyType == "RANGE"])
  deletion_protection_enabled = var.deletion_protection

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

  point_in_time_recovery {
    enabled = each.key == "app"
  }
}

# ---- SQS: job queue and dead-letter queue (as infra/floci/init/10-sqs.sh) -----------------------

resource "aws_sqs_queue" "jobs_dlq" {
  name = "${var.name}-jobs-dlq"
  # 14 days: expiry counts from the original enqueue time.
  message_retention_seconds = 1209600
}

resource "aws_sqs_queue" "jobs" {
  name                       = "${var.name}-jobs"
  visibility_timeout_seconds = 300
  receive_wait_time_seconds  = 20
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.jobs_dlq.arn
    maxReceiveCount     = 20
  })
}

resource "aws_cloudwatch_metric_alarm" "jobs_dlq" {
  alarm_name          = "${var.name}-jobs-dlq-depth"
  alarm_description   = "A job message reached the dead-letter queue."
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  dimensions          = { QueueName = aws_sqs_queue.jobs_dlq.name }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = var.alarm_actions
}

# ---- S3: artifacts/, checkpoints/ and releases/ (the worker's code) -----------------------------

resource "aws_s3_bucket" "this" {
  bucket        = "${var.name}-artifacts-${data.aws_caller_identity.current.account_id}"
  force_destroy = !var.deletion_protection
}

resource "aws_s3_bucket_public_access_block" "this" {
  bucket                  = aws_s3_bucket.this.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "this" {
  bucket = aws_s3_bucket.this.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# The rule the checkpoint saver (langgraph-checkpoint-aws 1.3.0) would add itself, with its id: it
# finds it and writes nothing, so the worker needs no s3:PutLifecycleConfiguration (which would let
# it expire artifacts).
resource "aws_s3_bucket_lifecycle_configuration" "this" {
  bucket = aws_s3_bucket.this.id

  rule {
    id     = "checkpoints-ttl-expiration-${var.checkpoint_ttl_days}d"
    status = "Enabled"

    filter {
      and {
        prefix = "checkpoints/"
        tags   = { "ttl-days" = tostring(var.checkpoint_ttl_days) }
      }
    }

    expiration {
      days = var.checkpoint_ttl_days
    }
  }
}
