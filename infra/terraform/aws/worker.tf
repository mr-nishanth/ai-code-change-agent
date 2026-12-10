# The worker: one EC2 instance running `ai-code-change worker` under systemd, driving the local
# Docker daemon (S2138 section 18). No inbound ports; access is SSM Session Manager.

locals {
  worker_name = "${var.name}-worker"

  execution_image = jsondecode(file("${path.module}/../../../release/execution-image.json"))
  browser_image   = jsondecode(file("${path.module}/../../../release/browser-image.json"))

  source_archive = coalesce(var.source_archive_path, "${path.module}/../../../dist/acca-source.tar.gz")
}

# The container only. The operator sets the value (docs/aws/DEPLOY.md).
resource "aws_secretsmanager_secret" "worker" {
  name                    = "${var.name}/worker"
  description             = "JSON object: APP_GITHUB_TOKEN, JIRA_API_TOKEN, APPROVAL_SIGNING_KEY."
  recovery_window_in_days = var.deletion_protection ? 30 : 0
}

resource "aws_cloudwatch_log_group" "worker" {
  name              = "/acca/${var.name}/worker"
  retention_in_days = var.log_retention_days
}

# ---- role ---------------------------------------------------------------------------------------

data "aws_iam_policy_document" "assume_ec2" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "worker" {
  name               = local.worker_name
  assume_role_policy = data.aws_iam_policy_document.assume_ec2.json
}

# docs/SECURITY.md "AWS access (IAM)". No s3:DeleteObject on artifacts/, no Scan.
resource "aws_iam_role_policy" "worker" {
  name = local.worker_name
  role = aws_iam_role.worker.id
  policy = templatefile("${path.module}/worker-policy.json.tftpl", {
    app_table_arn        = aws_dynamodb_table.this["app"].arn
    checkpoint_table_arn = aws_dynamodb_table.this["checkpoints"].arn
    mappings_table_arn   = aws_dynamodb_table.this["repository-mappings"].arn
    queue_arn            = aws_sqs_queue.jobs.arn
    bucket_arn           = aws_s3_bucket.this.arn
    secret_arn           = aws_secretsmanager_secret.worker.arn
    log_group_arn        = aws_cloudwatch_log_group.worker.arn
    bedrock_model_arns   = jsonencode(var.bedrock_model_arns)
  })
}

# ---- instance -----------------------------------------------------------------------------------

resource "aws_iam_role_policy_attachment" "worker_ssm" {
  role       = aws_iam_role.worker.name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "worker" {
  name = local.worker_name
  role = aws_iam_role.worker.name
}

# https://documentation.ubuntu.com/aws/aws-how-to/instances/find-ubuntu-images/
data "aws_ssm_parameter" "ubuntu" {
  count = var.ami_id == null ? 1 : 0
  name  = "/aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id"
}

data "aws_vpc" "worker" {
  id = var.vpc_id
}

resource "aws_security_group" "worker" {
  name        = local.worker_name
  description = "ACCA worker: no inbound rules, all outbound."
  vpc_id      = data.aws_vpc.worker.id
}

resource "aws_vpc_security_group_egress_rule" "worker" {
  security_group_id = aws_security_group.worker.id
  ip_protocol       = "-1"
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_s3_object" "source" {
  bucket      = aws_s3_bucket.this.id
  key         = "releases/${filesha256(local.source_archive)}.tar.gz"
  source      = local.source_archive
  source_hash = filemd5(local.source_archive)
}

locals {
  # Non-secret settings, as core/config.py reads them. Secrets come from Secrets Manager.
  worker_environment = merge(
    {
      APP_ENV                                 = var.app_env
      LOG_JSON                                = "true"
      APP_AWS_REGION                          = var.aws_region
      DYNAMODB_TABLE_NAME                     = aws_dynamodb_table.this["app"].name
      DYNAMODB_CHECKPOINT_TABLE_NAME          = aws_dynamodb_table.this["checkpoints"].name
      DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME = aws_dynamodb_table.this["repository-mappings"].name
      SQS_JOB_QUEUE_NAME                      = aws_sqs_queue.jobs.name
      S3_BUCKET_NAME                          = aws_s3_bucket.this.id
      CHECKPOINT_TTL_DAYS                     = tostring(var.checkpoint_ttl_days)
      LLM_PROVIDER                            = "bedrock"
      LLM_MODEL                               = var.llm_model
      BEDROCK_REGION                          = var.aws_region
      JIRA_BASE_URL                           = var.jira_base_url
      JIRA_EMAIL                              = var.jira_email
      JIRA_PROJECT_KEYS                       = join(",", var.jira_project_keys)
      GIT_COMMIT_IDENTITY_NAME                = var.git_commit_identity_name
      GIT_COMMIT_IDENTITY_EMAIL               = var.git_commit_identity_email
      WORKSPACE_ROOT                          = "/var/lib/acca/workspaces"
      ARTIFACT_ROOT                           = "/var/lib/acca/artifacts"
      WORKSPACE_IMAGE                         = "${local.execution_image.repository}@${local.execution_image.digest}"
      BROWSER_ENABLED                         = tostring(var.browser_enabled)
      BROWSER_IMAGE                           = var.browser_enabled ? "${local.browser_image.repository}@${local.browser_image.digest}" : ""
      # The browser must never reach the VPC (S2138 section 18).
      BROWSER_DENY_CIDRS = join(",", [for a in data.aws_vpc.worker.cidr_block_associations : a.cidr_block])
      # Read by worker/acca-prepare.sh.
      WORKER_SECRET_ID     = aws_secretsmanager_secret.worker.arn
      WORKER_SECRET_REGION = var.aws_region
    },
    var.worker_environment,
  )
}

resource "aws_instance" "worker" {
  ami                         = var.ami_id != null ? var.ami_id : nonsensitive(data.aws_ssm_parameter.ubuntu[0].value)
  instance_type               = var.instance_type
  subnet_id                   = var.subnet_id
  vpc_security_group_ids      = [aws_security_group.worker.id]
  associate_public_ip_address = var.associate_public_ip_address
  iam_instance_profile        = aws_iam_instance_profile.worker.name

  # New code or settings replace the instance. Jobs it held are redelivered after their lease.
  user_data_replace_on_change = true
  user_data = templatefile("${path.module}/user-data.sh.tftpl", {
    region      = var.aws_region
    bucket      = aws_s3_bucket.this.id
    source_key  = aws_s3_object.source.key
    source_hash = filesha256(local.source_archive)
    log_group   = aws_cloudwatch_log_group.worker.name
    environment = local.worker_environment
    # Set only by the local Floci test; empty on AWS.
    endpoint_url = lookup(local.worker_environment, "AWS_ENDPOINT_URL", "")
  })

  # IMDSv2 only; hop limit 1 keeps containers away from the role's credentials.
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  root_block_device {
    encrypted   = true
    volume_type = "gp3"
    volume_size = var.root_volume_gb
  }

  tags = { Name = local.worker_name }

  depends_on = [
    aws_iam_role_policy.worker,
    aws_iam_role_policy_attachment.worker_ssm,
    aws_s3_bucket_lifecycle_configuration.this,
    aws_vpc_security_group_egress_rule.worker,
  ]

  lifecycle {
    # A newer Ubuntu AMI alone does not replace a running worker.
    ignore_changes = [ami]
  }
}
