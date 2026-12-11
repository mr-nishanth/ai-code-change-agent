# ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API

Status: accepted (2026-12-01, owner decision, milestone S2134). Supersedes the FastAPI API process of
[ADR-015](ADR-015-dynamodb-sqs-s3-persistence.md) and [ADR-014](ADR-014-floci-local-aws-emulator.md) (the
`acca-api` container). Current architecture: [architecture/HLD.md](../architecture/HLD.md),
[architecture/LLD.md](../architecture/LLD.md).

> Superseded in part: `infra/terraform/webhook-ingress` is now a module of [`infra/terraform/aws`](../../infra/terraform/aws), which has been applied to Floci (never to AWS), and the webhook secret now comes from Secrets Manager ([DEPLOY.md](../aws/DEPLOY.md)).

## Context

- The FastAPI application (`main.py`, `api/`, `docker/api/Dockerfile`, `compose.yaml`, container
  `acca-api`) served exactly three routes: `POST /webhooks/jira`, `GET /health/live` and
  `GET /health/ready`. All decisions were already in `ReceiveJiraWebhook`
  (`application/webhooks/receive.py`) and one DynamoDB transaction
  (`persistence/dynamodb/webhook_repository.py`); the route only mapped HTTP to that use case.
- Keeping a long-running web server, its container image and its health probes for one webhook route cost
  a framework, a server and a container to harden and host, for traffic of a few requests per Story.
- The target is AWS, and the rest of the application already uses DynamoDB, SQS and S3 (ADR-015).
- Deep Agent Studio (`studio/`, `deep-agent-ui/`, `langgraph.json`) was a development-only UI that the
  owner no longer needs; it was removed in the same milestone (owner decision).

## Decision

- **Ingress is an API Gateway HTTP API (v2) in front of a native Python Lambda.** One route,
  `POST /webhooks/jira`, an `AWS_PROXY` integration with **payload format 2.0**, an auto-deployed
  `$default` stage with route throttling. Any other method or path gets API Gateway's 404 without invoking
  the function. REST API (v1) events are not supported.
- **Handler:** `ai_code_change_agent.ingress.lambda_handler.lambda_handler` (python3.12, arm64, 256 MB,
  10 s). It maps the event to the **same** `ReceiveJiraWebhook.handle(raw_body, headers)` and the **same**
  DynamoDB transaction (delivery record, issue guard, request, job guard and intake job written together;
  ignored and duplicate-issue deliveries as single conditional puts). Signature verification, scope policy,
  dedupe and the job model are unchanged. Repository resolution stays in the worker.
- **Same HTTP contract.** 200 `{"status": "accepted" | "ignored" | "duplicate", "deliveryId", "reason"?}`;
  errors `{"error": {"code", "request_id"}}`: 503 `webhook_not_configured`, 413 `payload_too_large`,
  415 `unsupported_media_type`, 400 `body_missing`, 401 `unauthorized`, 400 `delivery_id_invalid`,
  400 `payload_invalid`, 500 `internal_error` (`ingress/http.py`). The same log events
  (`webhook_rejected`, `webhook_failed`, `webhook_unavailable`). A request id from `X-Request-ID`, the
  API Gateway request id or the Lambda request id is returned in `x-request-id`.
- **No adapter, no framework, no second ingress.** No Mangum, FastAPI, Starlette, uvicorn or other HTTP
  adapter; the handler reads the event dictionary itself. There is no other webhook endpoint.
- **Raw body.** Signature verification receives the exact bytes Jira signed: a body with
  `isBase64Encoded: true` is base64-decoded strictly (else 400 `body_encoding_invalid`); any other body
  arrives as the decoded UTF-8 string and is encoded back to UTF-8. The JSON is never parsed and
  re-serialised before verification. The body cap `JIRA_WEBHOOK_MAX_BODY_BYTES` is applied to the raw
  bytes, and oversized encoded text is refused before decoding.
- **Warm state.** The first invocation of an execution environment builds Settings, logging,
  `AwsClients`, the webhook service and one asyncio event loop; later invocations reuse them. No
  background threads, processes or servers.
- **Fail closed at cold start.** In staging and production the handler refuses to start without
  `JIRA_WEBHOOK_SECRET` and `JIRA_PROJECT_KEYS` (503 `webhook_not_configured`); invalid Settings answer
  500 `internal_error`. Both log `webhook_unavailable` (reason and error class only), are never cached,
  and the next invocation builds again. These requirements belong to the Lambda only; the worker's
  staging/production requirement is `LLM_PROVIDER=bedrock`, which the Lambda does not read.
- **IAM scope.** The execution role may only `dynamodb:PutItem` and `dynamodb:GetItem` on the
  application table, with `dynamodb:LeadingKeys` limited to `DELIVERY#*`, `JIRAISSUE#*`, `REQ#*`,
  `JOBKEY#*` and `JOB#*` (`TransactWriteItems` is authorised per item by the underlying `PutItem`), and
  `logs:CreateLogStream` / `logs:PutLogEvents` on its own log group. No SQS, S3, checkpoint table,
  Secrets Manager, KMS, Bedrock, STS or IAM. The Lambda permission is scoped to that API and route
  (`infra/terraform/webhook-ingress/policy.json.tftpl`, `main.tf`).
- **Packaging.** A ZIP, not a container image: `scripts/build_lambda_package.py` installs the hash-locked
  `webhook-lambda` dependency group (`pyproject.toml`: boto3, pydantic, pydantic-settings, pyyaml,
  structlog) as manylinux2014 CPython 3.12 wheels for the target architecture, adds only the
  `ai_code_change_agent` modules the handler imports, refuses secret-like file names, and writes a
  deterministic archive (sorted entries, fixed timestamps and modes), so the same lock file and sources
  give the same bytes.
- **Infrastructure.** `infra/terraform/webhook-ingress` defines the function, its log group, the role, the
  HTTP API and the permission. It is **validate-only** (`init -backend=false`, `fmt -check`, `validate`)
  and has never been applied; a real deployment needs owner approval.
- **Local runs.** The same handler runs on Floci 2.5.0 (ADR-014):
  `scripts/deploy_webhook_lambda_floci.py` creates or updates the function, an HTTP API and its `$default`
  stage on `http://127.0.0.1:4566` only (Floci runs the function as a sibling container on the
  `acca-floci` network, endpoint `http://acca-floci:4566`); the local invoke URL
  `http://127.0.0.1:4566/execute-api/<apiId>/$default/webhooks/jira` is for `scripts/send_test_webhook.py`.
  Jira reaches the API through
  `ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566` at
  `https://<ngrok-host>/webhooks/jira`; the host header pins the tunnel to this API, so other paths get 404.
  A plain `ngrok http 4566` must never be used: it publishes every Floci service (DynamoDB, S3, IAM, the
  Lambda configuration holding the webhook secret) without authentication. `scripts/send_test_webhook.py` posts a signed synthetic event. Floci does not enforce
  IAM, so the role is only stored there. The `Makefile` wraps these steps: `make lambda-deploy`,
  `make tunnel-start` (the host-header form above), `make test-webhook` (creates a real job), `make lambda-delete`.

## Consequences

- No local HTTP endpoint exists unless Floci's API Gateway serves the Lambda (or the handler is invoked
  in-process, as the unit tests do). `docker compose up api` and `127.0.0.1:8000` are gone.
- `GET /health/live` and `GET /health/ready` are removed, and so are `APP_HOST`, `APP_PORT` and
  `READINESS_TIMEOUT_SECONDS`. Lambda and API Gateway metrics replace liveness; the worker still fails fast
  on missing tables.
- The FastAPI `/docs` and `/openapi.json` exposure (LLD finding F8) no longer exists.
- Deep Agent Studio is removed by owner decision; there is no UI. Operations stay in the CLI.
- Cold starts add latency to the first webhook of an execution environment. Jira retries failed deliveries
  and the delivery id makes a retry a `duplicate`, so the 10 s timeout is ample for one transaction.
- The webhook secret is a **plain Lambda environment variable** in the Terraform target: it is stored in
  the Terraform state and anyone with `lambda:GetFunctionConfiguration` on the function can read it.
  Moving it to Secrets Manager is an open follow-up before a real deployment
  ([AWS-DEPLOYMENT-READINESS.md](../aws/AWS-DEPLOYMENT-READINESS.md#3-what-a-real-deployment-still-needs-needs-approval),
  item 5).

## Rejected alternatives

- **Mangum (FastAPI inside Lambda):** keeps a framework and an adapter for one route, a larger package and
  a second translation layer between the event and the raw body the signature needs.
- **Keeping FastAPI for local development next to the Lambda:** two ingress paths with one contract to keep
  identical; the local path would not exercise the code that runs in AWS. Floci runs the real handler
  behind a real HTTP API event instead.
- **A Lambda container image:** needs ECR, an image build and scanning for five dependencies (two ship compiled wheels: pydantic-core and PyYAML);
  a reproducible ZIP is smaller and simpler to audit.
