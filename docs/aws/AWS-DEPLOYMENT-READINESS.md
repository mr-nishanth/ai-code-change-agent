# AWS deployment readiness

Status: 2026-11-27. [Floci](https://github.com/floci-io/floci) 2.5.0 is the local AWS emulator
([ADR-014](../decisions/ADR-014-floci-local-aws-emulator.md)). The application persists to DynamoDB (the only
database), SQS with a DLQ (job delivery) and S3 (write-once artifacts and checkpoint offload), and `bedrock` can
run locally through the Floci proxy ([ADR-015](../decisions/ADR-015-dynamodb-sqs-s3-persistence.md)). No infrastructure
as code in this repository has been applied: `infra/terraform/local` is validate-only against Floci, and
`infra/terraform/webhook-ingress` (the webhook HTTP API, Lambda and role) is validate-only and never applied. Current architecture: [../architecture/HLD.md](../architecture/HLD.md),
[../architecture/LLD.md](../architecture/LLD.md).

Related: [DYNAMODB-DATA-MODEL.md](DYNAMODB-DATA-MODEL.md).

## 1. What is proven locally

Everything below runs against Floci on `http://127.0.0.1:4566` with the dummy credentials
`test`/`test` (region `us-east-1`, account `000000000000`). Nothing reaches a real AWS account.

| Area | Proven by | What it shows |
|---|---|---|
| Emulator runtime | [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | Pinned image digest, loopback-only ports, own project `acca-floci`, own network and volume, persistent storage, health check |
| Idempotent bootstrap | [`infra/floci/init/bootstrap.sh`](../../infra/floci/init/bootstrap.sh) (`make floci-bootstrap`) | The two DynamoDB tables, SQS + DLQ, S3 buckets, ECR repository, dummy secret, log groups; safe to rerun; refuses a non-loopback endpoint |
| STS / IAM | `tests/integration/floci/test_floci_core.py::test_sts_identity_and_iam_role_with_inline_policy` | Caller identity; role and inline policy CRUD (IAM policies are **not enforced** by default) |
| S3 | `...test_floci_core.py::test_s3_object_lifecycle_and_presigned_get` | Put, head (ETag), get, list, pre-signed GET, delete |
| SQS + DLQ | `...test_floci_core.py::test_sqs_dead_letter_redrive_and_move_back` | `maxReceiveCount` redrive to the DLQ and `StartMessageMoveTask` back |
| Secrets Manager | `...test_floci_core.py::test_secrets_manager_versions` | Create, get, new version with `AWSCURRENT`, describe, force delete |
| CloudWatch Logs | `...test_floci_core.py::test_cloudwatch_logs_put_get_and_filter` | Groups, streams, put, get, filter |
| CloudWatch Metrics | `...test_floci_core.py::test_cloudwatch_metrics_put_query_and_list` | Put, statistics, `GetMetricData`, list |
| ECR | `tests/integration/floci/test_floci_containers.py::test_ecr_push_and_pull_by_digest` | `docker login`/push/pull through `:4566`, digest consistency, pull by `@sha256:` |
| ECS | `...test_floci_containers.py::test_ecs_task_exit_code_and_stop` | `RunTask` exit code, `StopTask` with `stoppedReason` (Docker-backed, no Fargate isolation) |
| Lambda + API Gateway | `...test_floci_containers.py::test_lambda_invoke_and_api_gateway_http_and_rest` | Python function invoke; HTTP API (v2) and REST API (v1) proxy integrations |
| DynamoDB application store | `tests/integration/floci/test_*_dynamo.py`, `test_dynamo_foundations.py`, `test_dynamo_call_counts.py` | Every store adapter on the real table schema: conditions, transactions with fresh client tokens, GSIs, TTL attributes, pagination; call counts of the hot paths pinned |
| Job model | `test_job_queue_dynamo.py`, `test_worker_crash_dynamo.py` | Outbox relay and sweep, conditional claim, lease and heartbeat, retry by visibility, DLQ, worker crash; a 100-iteration chaos test without double execution |
| Checkpoints | `test_checkpointer_dynamo.py` | `DynamoDBSaver` 1.3.0 conformance, S3 offload at the 358,400-byte boundary and for states over 400 KB, resume on a fresh worker, TTL and lifecycle rule |
| Artifacts | `test_s3_artifacts.py` | Write-once `IfNoneMatch="*"`, re-hash on read, tamper detection, listing across pages |
| Composition and CLI | `test_composition_floci.py`, `test_cli_dynamo.py`, `test_aws_clients_floci.py` | API and worker built on Floci; operator commands; endpoint guard and dummy credentials |
| Bedrock via the Floci proxy | `test_bedrock_proxy.py` (fake upstream) and a 5-call owner-approved canary | Converse text, tool use, tool results, multi-turn, structured output; ledger provider `bedrock-floci` ([LLM-COST-TRACKING.md](../LLM-COST-TRACKING.md#bedrock-through-floci-local-only-provider-bedrock-floci)) |
| Terraform | [`infra/terraform/local`](../../infra/terraform/local), [`infra/terraform/webhook-ingress`](../../infra/terraform/webhook-ingress) | `init -backend=false`, `validate`, `fmt -check` only; never applied |
| Webhook Lambda package | `tests/unit/test_lambda_package.py`, `scripts/build_lambda_package.py` (`make lambda-build`) | Reproducible ZIP (sorted entries, fixed timestamps) of the hash-locked `webhook-lambda` dependency group for manylinux2014 CPython 3.12 plus the handler's module closure; secret-like file names refused |

**What local proof does not show:** real IAM enforcement, VPC/security-group behaviour, Fargate
isolation, KMS, quotas, latency, cost, regional failure, or anything about the real AWS account,
organisation or network. Floci is an emulator; a passing test proves the API shape and our client
code, not AWS behaviour.

## 2. Service-to-component map

| AWS service | Component | Today | Remaining for a real deployment |
|---|---|---|---|
| DynamoDB | All application state, usage ledger, job state and outbox; LangGraph checkpoints | **In use**: three on-demand tables (application, checkpoints, repository mappings) (`infra/floci/schema/*.json`), `persistence/dynamodb/`, `orchestration/langgraph/checkpointer.py` | Create the tables in the account (IaC), deletion protection on both tables, PITR on the application table (optional on the checkpoint table), encryption, IAM |
| SQS (+ DLQ) | Job delivery (`persistence/dynamodb/job_queue.py`) | **In use**: standard queue, `maxReceiveCount` 20 to the DLQ, relay and sweep in the worker | Queue and DLQ in the account, DLQ depth alarm, IAM |
| S3 | Artifacts (`execution/s3_artifacts.py`) and checkpoint offload | **In use**: `artifacts/` (write-once) and `checkpoints/` (lifecycle expiry) | Bucket with Block Public Access and encryption, IAM (no delete on `artifacts/`), decision on cleaning orphan blobs |
| Bedrock Runtime | LLM provider (`providers/llm/factory.py`) | Anthropic (dev/test); `bedrock` via the Floci proxy (dev/test); real Bedrock (staging/production) | Model access, a real model or inference-profile id, `LLM_PRICING_FILE` with Bedrock prices, streaming/caching review |
| EC2 with Docker (not Fargate, not Lambda) | Docker sandbox and browser (`execution/docker/*`, `execution/browser/*`) | `docker run` on the worker's host daemon | Security re-review of the sandbox (ADR C2, ADR-010): no network, read-only root, limits, no credentials |
| ECR | Execution image `execution-python` | Built locally with `docker build` | Only relevant once sandboxes run outside the worker host |
| Secrets Manager | GitHub fine-grained PATs, one per owner (`GITHUB_PAT_TOKENS` JSON owner -> token; legacy `GITHUB_PAT_TOKEN`), Jira token, webhook secret, LangSmith key | `.env` read by the worker | Inject `GITHUB_PAT_TOKENS` (one secret holding the JSON owner map) into the worker environment through the same existing mechanism (ECS task secret / SSM SecureString reference); adding an owner = updating that secret and restarting the worker; The repository mapping table (`ACCA_DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME`) must also exist: worker role `dynamodb:BatchGetItem` and `DescribeTable` on it; operators `PutItem`, `UpdateItem`, `Scan`, `BatchGetItem`; the ingress none. LIVE_ENVIRONMENT_UNVERIFIED: no deployed environment has run with several owners; worker role `secretsmanager:GetSecretValue` on that secret ARN only (plus `kms:Decrypt` for a customer-managed key); the ingress never gets it ([SETUP-GITHUB-PAT.md](../SETUP-GITHUB-PAT.md); worked example C in [CONFIGURATION.md](../CONFIGURATION.md#repository-mapping-and-github-tokens-how-to-configure)). Not built yet; not approved |
| CloudWatch Logs / Metrics | Worker and webhook Lambda logs, metrics | structlog JSON to stdout | A handler or agent sidecar; not approved |
| Lambda + API Gateway | Webhook intake (`ingress/lambda_handler.py`, [ADR-016](../decisions/ADR-016-native-lambda-webhook-ingress.md)) | **Native Lambda behind an HTTP API (payload 2.0)**; locally on Floci (`scripts/deploy_webhook_lambda_floci.py`, `make lambda-deploy`) behind ngrok (`make tunnel-start`, host-header form); target defined in `infra/terraform/webhook-ingress` (python3.12, arm64, 256 MB, 10 s) | Apply the Terraform in the account (owner approval), the webhook secret from a secret source instead of a plain environment variable, alarms on 5xx and throttles |
| IAM / STS | Credentials for all of the above | Default credential chain in staging/production; dummy `test`/`test` locally | Roles for API, worker, CI and operators: [SECURITY.md](../SECURITY.md#aws-access-iam) |

## 3. What a real deployment still needs (needs approval)

1. **The AWS account, region and IaC** for the two tables, the queue and DLQ and the bucket (the
   validate-only Terraform in `infra/terraform/local` covers the local resources only, and
   `infra/terraform/webhook-ingress` only the webhook ingress; the remaining real-AWS modules are deferred to
   the deployment milestone).
2. **IAM roles** per process as in [SECURITY.md](../SECURITY.md#aws-access-iam): the webhook Lambda only on
   intake items of the application table (defined in `infra/terraform/webhook-ingress`; ADR-022 adds the `JIRACOMMENT#*`
   leading key for review-revision comment guards; no new variable, and `jira_story_issue_types` was removed
   because every issue type is accepted: Terraform changed, not applied); the worker on both tables, the queue and the bucket, including
   `s3:PutObjectTagging` on `checkpoints/*` and `s3:GetLifecycleConfiguration`/`s3:PutLifecycleConfiguration` for the checkpoint saver and no
   `s3:DeleteObject` on `artifacts/`.
3. **Real Bedrock:** model access, the model or inference-profile id and its prices (`LLM_PRICING_FILE`).
   Streaming, prompt caching and error mapping through Bedrock are unverified.
4. **EC2 with Docker for the worker host process** (it drives the local Docker daemon for the sandbox and the browser). Fargate and Lambda cannot run it (no privileged mode, no host container runtime), and ECS on EC2 would need the Docker socket mounted into the worker, which the architecture forbids. Security re-review of the ADR C2 controls still applies. See [S2138 AWS deployment notes](../S2138-DYNAMIC-BROWSER-ARCHITECTURE.md#18-aws-deployment-notes-browser).
5. **Secrets Manager as the source for GitHub/Jira/webhook secrets.**
6. **CloudWatch as a log/metric sink**, including the DLQ depth alarm.
7. **Production table settings:** deletion protection on both tables, PITR on the application table (optional on the checkpoint table), encryption at rest, the
   billing mode review once real Story volume is known (DYNAMODB-DATA-MODEL.md section 13).
8. **Confirming the wording of the Docker-socket exception** in ADR-014.
9. **Review revisions (ADR-022):** the Jira admin webhook must add **Comment: created**; the worker's
   fine-grained PATs need no new permission (Contents write covers the fast-forward `PATCH git/refs`), but real
   GitHub PATCH-ref behaviour with a fine-grained PAT and the real `comment_created` payload are
   LIVE_ENVIRONMENT_UNVERIFIED. Authorisation is dynamic (the issue's reporter or assignee, read by the worker); nothing to configure.
10. **Enabling `FLOCI_SERVICES_IAM_ENFORCEMENT_ENABLED`, `FLOCI_TLS_ENABLED` or
   `FLOCI_SERVICES_ECS_TASK_ROLE_CREDENTIALS_ENABLED`** (not needed for the tests; they change Floci behaviour).

Beyond those decisions, a real deployment also needs networking (VPC, subnets, VPC endpoints for DynamoDB,
SQS and S3, egress control for the dependency resolver and documentation fetcher), KMS keys, a worker host
that satisfies the [future worker deployment](../ARCHITECTURE.md#future-worker-deployment-proposed-not-implemented) options, backups,
monitoring and a cost estimate. None of these can be proven on Floci.

## Cost (summary)

DynamoDB on-demand, `STANDARD` table class, three sparse GSIs with minimal projections. Hot items stay under
1 KB (one write unit). Idle cost per worker with the default intervals (relay 30 s, sweep 300 s) is about
1,872 read request units a day plus SQS long polls (about 4,320 `ReceiveMessage` per claim slot a day).
TTLs: terminal jobs 90 days, Jira delivery records 30 days, workflow checkpoints 30 days (item TTL plus S3 lifecycle; the coding agent is not checkpointed). Screenshot artifacts under `artifacts/` have no lifecycle rule yet (open owner decision).
The full reasoning, with request-unit counts instead of prices, is in
[DYNAMODB-DATA-MODEL.md](DYNAMODB-DATA-MODEL.md) section 13.

## 4. Floci gaps to remember

In short: IAM not enforced by default;
ECS has no Fargate isolation and task-role credentials are off; Lambda `InvokeWithResponseStream` and layer permissions are absent; API Gateway v1
authorizer testing, model templates, documentation versions and client certificates are absent;
STS session tags are not modelled; Bedrock Runtime is a stub or proxy (the `proxy` backend is used locally
by ADR-015). For the application's services (DYNAMODB-DATA-MODEL.md section 10.4): IAM is not enforced; GSIs are
immediately consistent; `TransactionConflict` and throttling never occur (covered by `Stubber` tests);
stale receipt handles and visibility timeouts over 43,200 s are accepted; TTL is swept every 60 s; the
Bedrock proxy has no prompt caching and no `InvokeModel`.
