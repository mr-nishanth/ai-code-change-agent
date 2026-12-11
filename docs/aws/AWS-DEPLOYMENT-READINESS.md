# AWS deployment readiness

Status: 2026-12-10. [Floci](https://github.com/floci-io/floci) 2.5.0 is the local AWS emulator
([ADR-014](../decisions/ADR-014-floci-local-aws-emulator.md)). The application persists to DynamoDB (the only
database), SQS with a DLQ (job delivery) and S3 (write-once artifacts and checkpoint offload), and `bedrock` can
run locally through the Floci proxy ([ADR-015](../decisions/ADR-015-dynamodb-sqs-s3-persistence.md)).
[`infra/terraform/aws`](../../infra/terraform/aws) defines the whole deployment. It has been applied and tested
end to end on Floci (`make aws-local-test`), **never on AWS**. How to deploy: [DEPLOY.md](DEPLOY.md). Current
architecture: [../architecture/HLD.md](../architecture/HLD.md), [../architecture/LLD.md](../architecture/LLD.md).

Related: [DYNAMODB-DATA-MODEL.md](DYNAMODB-DATA-MODEL.md).

## 1. What is proven locally

Everything below runs against Floci on `http://127.0.0.1:4566` with the dummy credentials
`test`/`test` (region `us-east-1`, account `000000000000`). Nothing reaches a real AWS account.

| Area | Proven by | What it shows |
|---|---|---|
| Emulator runtime | [`infra/docker-compose.yml`](../../infra/docker-compose.yml) | Pinned image digest, loopback-only ports, own project `acca-floci`, own network and volume, persistent storage, health check |
| Idempotent bootstrap | [`infra/floci/init/bootstrap.sh`](../../infra/floci/init/bootstrap.sh) (`make floci-bootstrap`) | The two DynamoDB tables, SQS + DLQ, the S3 bucket; safe to rerun; refuses a non-loopback endpoint |
| STS / IAM | `tests/integration/floci/test_floci_core.py::test_sts_identity_and_iam_role_with_inline_policy` | Caller identity; role and inline policy CRUD (IAM policies are **not enforced** by default) |
| S3 | `...test_floci_core.py::test_s3_object_lifecycle_and_presigned_get` | **In use**; in Terraform: Block Public Access, SSE-S3, the checkpoint lifecycle rule, no delete on `artifacts/` | Apply; decision on cleaning orphan blobs and expiring screenshots 
| SQS + DLQ | `...test_floci_core.py::test_sqs_dead_letter_redrive_and_move_back` | `maxReceiveCount` redrive to the DLQ and `StartMessageMoveTask` back |
| Webhook Lambda + HTTP API | `tests/integration/floci/test_webhook_lambda_floci.py` | The webhook ZIP deployed on Floci and invoked through the HTTP API |
| DynamoDB application store | `tests/integration/floci/test_*_dynamo.py`, `test_dynamo_foundations.py`, `test_dynamo_call_counts.py` | Every store adapter on the real table schema: conditions, transactions with fresh client tokens, GSIs, TTL attributes, pagination; call counts of the hot paths pinned |
| Job model | `test_job_queue_dynamo.py`, `test_worker_crash_dynamo.py` | Outbox relay and sweep, conditional claim, lease and heartbeat, retry by visibility, DLQ, worker crash; a 100-iteration chaos test without double execution |
| Checkpoints | `test_checkpointer_dynamo.py` | `DynamoDBSaver` 1.3.0 conformance, S3 offload at the 358,400-byte boundary and for states over 400 KB, resume on a fresh worker, TTL and lifecycle rule |
| Artifacts | `test_s3_artifacts.py` | Write-once `IfNoneMatch="*"`, re-hash on read, tamper detection, listing across pages |
| Composition and CLI | `test_composition_floci.py`, `test_cli_dynamo.py`, `test_aws_clients_floci.py` | API and worker built on Floci; operator commands; endpoint guard and dummy credentials |
| Bedrock via the Floci proxy | `test_bedrock_proxy.py` (fake upstream) and a 5-call owner-approved canary | Converse text, tool use, tool results, multi-turn, structured output; ledger provider `bedrock-floci` ([LLM-COST-TRACKING.md](../LLM-COST-TRACKING.md#bedrock-through-floci-local-only-provider-bedrock-floci)) |
| Terraform: the whole stack | [`infra/terraform/aws`](../../infra/terraform/aws), `scripts/aws_local_test.py` (`make aws-local-test`) | Applied to Floci and destroyed: tables, queue, bucket, API + Lambda with the secret wrapper, secrets, IAM role, log group, alarm, and an EC2 instance that runs the install script, its own Docker, the worker service (it takes the webhook's job from SQS) and the sandbox acceptance tests. No plan drift after apply |
| Webhook Lambda package | `tests/unit/test_lambda_package.py`, `scripts/build_lambda_package.py` (`make lambda-build`) | Reproducible ZIP (sorted entries, fixed timestamps) of the hash-locked `webhook-lambda` dependency group for manylinux2014 CPython 3.12 plus the handler's module closure; secret-like file names refused |

**What local proof does not show:** real IAM enforcement, VPC/security-group behaviour, Fargate
isolation, KMS, quotas, latency, cost, regional failure, or anything about the real AWS account,
organisation or network. Floci is an emulator; a passing test proves the API shape and our client
code, not AWS behaviour.

## 2. Service-to-component map

| AWS service | Component | Today | Remaining for a real deployment |
|---|---|---|---|
| DynamoDB | All application state, usage ledger, job state and outbox; LangGraph checkpoints | **In use** (`persistence/dynamodb/`); in Terraform: three on-demand tables from `infra/floci/schema/*.json`, deletion protection, PITR on the application table | Apply |
| SQS (+ DLQ) | Job delivery (`persistence/dynamodb/job_queue.py`) | **In use**; in Terraform: queue, DLQ (`maxReceiveCount` 20), alarm on DLQ depth, IAM | Apply; give `alarm_actions` a notification target |
| S3 | Artifacts (`execution/s3_artifacts.py`) and checkpoint offload | **In use**: `artifacts/` (write-once) and `checkpoints/` (lifecycle expiry) | Bucket with Block Public Access and encryption, IAM (no delete on `artifacts/`), decision on cleaning orphan blobs |
| Bedrock Runtime | LLM provider (`providers/llm/factory.py`) | Anthropic (dev/test); `bedrock` via the Floci proxy (dev/test); real Bedrock (staging/production) | Model access, a real model or inference-profile id, `LLM_PRICING_FILE` with Bedrock prices, streaming/caching review |
| EC2 with Docker (not Fargate, not Lambda) | Docker sandbox and browser (`execution/docker/*`, `execution/browser/*`) | `docker run` on the worker's host daemon; in Terraform: one Ubuntu 24.04 x86_64 instance (the approved images are linux/amd64), no inbound ports, SSM, IMDSv2 with hop limit 1, encrypted volume, systemd service | Apply; sandbox acceptance on the real instance; security re-review (ADR C2, ADR-010) |
| ECR | Execution image `execution-python` | Not used: the instance pulls the approved GHCR images by digest | Nothing, unless GHCR is not allowed |
| Secrets Manager | GitHub token (`APP_GITHUB_TOKEN`), Jira token, webhook secret | In Terraform: empty `acca/worker` and `acca/jira-webhook-secret`; the service start script writes the first to a root-only env file, the Lambda wrapper reads the second | The operator sets the values ([DEPLOY.md](DEPLOY.md) part 4) |
| CloudWatch Logs / Metrics | Worker and webhook Lambda logs, metrics | In Terraform: Lambda and worker log groups (CloudWatch agent on the instance), DLQ alarm | Metrics, alarms on Lambda errors and API 5xx |
| Lambda + API Gateway | Webhook intake (`ingress/lambda_handler.py`, [ADR-016](../decisions/ADR-016-native-lambda-webhook-ingress.md)) | **Native Lambda behind an HTTP API (payload 2.0)**; locally on Floci; in `infra/terraform/webhook-ingress`, a module of the stack (python3.12, arm64, 256 MB, 10 s) | Apply; alarms on 5xx and throttles |
| IAM / STS | Credentials for all of the above | Default credential chain in staging/production; Terraform defines the Lambda and worker roles | Operator and CI roles: [SECURITY.md](../SECURITY.md#aws-access-iam); a policy that separates approving from the worker role |

## 3. What a real deployment still needs (needs approval)

1. **Applying the stack** to an account and region ([DEPLOY.md](DEPLOY.md)): the owner provides the account,
   VPC and subnet, secret values, Bedrock model access and pull access to the approved images.
2. **Real Bedrock:** model access, the model or inference-profile id and its prices (`LLM_PRICING_FILE`).
   Streaming, prompt caching and error mapping through Bedrock are unverified.
3. **UNVERIFIED until the first real apply** (Floci cannot show them): IAM enforcement of both roles (including
   the `LeadingKeys` conditions; a read of a missing artifact may answer AccessDenied instead of NoSuchKey
   because `s3:ListBucket` is limited to the `artifacts/` prefix), the Ubuntu AMI lookup and boot on real
   EC2, SSM Session Manager, security groups, the IMDS hop limit, volume encryption, pulling the approved
   images and the release identity check on them, the DLQ alarm firing.
4. **Security re-review** of the ADR C2 sandbox controls on the real instance
   ([S2138 AWS deployment notes](../S2138-DYNAMIC-BROWSER-ARCHITECTURE.md#18-aws-deployment-notes-browser)).
   Fargate and Lambda cannot run the worker, and ECS on EC2 would need the Docker socket mounted into it.
5. **Confirming the wording of the Docker-socket exception** in ADR-014, now also covering the privileged Floci
   EC2 guest of `make aws-local-test`.
6. **Review revisions (ADR-022):** the Jira admin webhook must add **Comment: created**; real GitHub PATCH-ref
   behaviour with a fine-grained PAT and the real `comment_created` payload are LIVE_ENVIRONMENT_UNVERIFIED.

Not in the stack, by decision for now: VPC endpoints, customer-managed KMS keys, autoscaling, several
environments, a deployment pipeline, a remote state backend.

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
