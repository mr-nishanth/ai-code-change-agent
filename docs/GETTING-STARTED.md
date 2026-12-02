# Getting started: setup and run

## 1. Prerequisites

- **Local tools:** Python 3.12, [uv](https://docs.astral.sh/uv/), Docker Desktop, ngrok (or another public tunnel). Optional debugging tools: [DOCKER-DEBUGGING.md](DOCKER-DEBUGGING.md).
- **Accounts:** a Jira Cloud site, a GitHub fine-grained personal access token granted to the repositories you want to change ([SETUP-GITHUB-PAT.md](SETUP-GITHUB-PAT.md)), and an Anthropic API key (local) or AWS Bedrock access (staging and production).

## 2. Install and configure

```bash
uv sync --locked
cp .env.example .env && chmod 600 .env      # fill in values; never commit .env
```

Minimum `.env` values:
- **AWS (local Floci):** `ACCA_AWS_ENDPOINT_URL=http://127.0.0.1:4566` (required in development and test) and the `ACCA_*` table, queue and bucket names (the `.env.example` defaults match the bootstrap).
- **Jira:** `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_WEBHOOK_SECRET`, `JIRA_PROJECT_KEYS`.
- **GitHub:** `GITHUB_PAT_TOKEN` (fine-grained PAT: Metadata read, Contents read/write, Pull requests read/write).
- **Model:** `LLM_PROVIDER=anthropic`, `LLM_MODEL=claude-haiku-5-5`, `ANTHROPIC_API_KEY`. For production use `LLM_PROVIDER=bedrock` with `BEDROCK_REGION` and AWS credentials.
- **Workspaces:** `WORKSPACE_ROOT`, `ARTIFACT_ROOT` (absolute paths) and `WORKSPACE_IMAGE`.
- **Delivery:** `CODE_CHANGE_DELIVERY_ENABLED=true`, `GITHUB_PR_CREATE_ENABLED=true`, `JIRA_REPORTING_ENABLED=true`.

All variables are described in [CONFIGURATION.md](CONFIGURATION.md).

## 3. Local AWS (Floci), images and the webhook Lambda

```bash
docker compose -f infra/docker-compose.yml up -d --wait   # Floci: DynamoDB, SQS, S3 on 127.0.0.1:4566
sh infra/floci/init/bootstrap.sh                     # tables, job queue + DLQ, bucket (idempotent)
docker build -t ai-code-change-agent/execution-python:0.2.0 docker/execution
docker build -t ai-code-change-agent/browser:0.2.0 docker/browser       # restricted browser image (S2138; optional until browser access is enabled)
mkdir -p -m 700 var/workspaces var/artifacts
uv run python scripts/deploy_webhook_lambda_floci.py # webhook Lambda + HTTP API on Floci (section 10)
```

DynamoDB starts empty; the bootstrap creates the tables from `infra/floci/schema/` ([ADR-015](decisions/ADR-015-dynamodb-sqs-s3-persistence.md)). Floci data lives in its own volume until `docker compose -f infra/docker-compose.yml down -v`. Do not add `--remove-orphans` to `docker compose` for this project: it removes containers an older checkout left in the project.

There is no API container or HTTP server: webhook intake is a native Lambda behind an HTTP API ([ADR-016](decisions/ADR-016-native-lambda-webhook-ingress.md)). Section 10 explains what the deploy script creates, how to test it and how to tear it down.

Only Python repositories are supported; the Python image is the only execution image.

## 4. Jira webhook

```bash
ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566   # <apiId> from the deploy script; gives https://<id>.ngrok-free.dev
```

Never run a plain `ngrok http 4566`: it publishes all of Floci (DynamoDB, S3, IAM, and the Lambda configuration that holds the webhook secret) without authentication. With `--host-header` the tunnel reaches only this API, and any other path gets 404. See section 10, step 3.

In Jira, go to Settings → System → WebHooks:
- **URL:** `https://<id>.ngrok-free.dev/webhooks/jira`;
- **Event:** issue created;
- **Secret:** the value of `JIRA_WEBHOOK_SECRET`.

Details are in [SETUP-JIRA-WEBHOOK.md](SETUP-JIRA-WEBHOOK.md).

## 5. Onboard repositories (one command each)

```bash
uv run ai-code-change repositories register --from-provider <owner>/<repo> --project <JIRA_KEY> --enable
#   --test-command "..." via init-profile to override
uv run ai-code-change repositories list
```

## 6. Run the worker

```bash
caffeinate -i uv run ai-code-change worker     # macOS: keep the machine awake; Ctrl+C stops it
```

The worker prints a cost report per attempt and a session summary when it stops. Each job it claims is logged as `job_claimed` with `job_id`, `kind`, `attempt` and `max_attempts` (never the payload).

## 7. Create a Story

Single repository:

```text
Add a /health endpoint with a test.
Repository: <owner>/<repo>
```

Several repositories ([MULTI-REPOSITORY.md](MULTI-REPOSITORY.md)):

```text
Repositories:
- Repository: <owner>/backend
  Role: backend
  Responsibility: ...
- Repository: <owner>/client
  Role: client
  Depends on: backend
```

Result: the Story gets a Jira comment and each repository gets a draft PR to review.

Attachments: screenshots (PNG, JPEG, GIF, WebP) and PDF specifications attached to the Story are given to
the agent as evidence. Each file may be up to 5 MiB, with at most 5 files and 20 MiB per Story
(`JIRA_ATTACHMENT_*` in [CONFIGURATION.md](CONFIGURATION.md)). Other files are skipped, and the agent is
told which ones and why. `make run-story ISSUE=.. DRY_RUN=1` previews which attachments would be sent or
skipped ([S2137-MULTIMODAL-ATTACHMENTS.md](S2137-MULTIMODAL-ATTACHMENTS.md)).

## 8. Operate

```bash
uv run ai-code-change costs --issue <KEY>               # LLM cost per stage, attempt, repository
uv run ai-code-change changes show <attempt-id>
uv run ai-code-change changes reject <attempt-id> --gate PLAN --sha256 <hash> --reason "why"  # manual mode
uv run ai-code-change changes retry-child <child-id>    # re-run one failed repository of a Story
```

## 9. Quality checks

```bash
uv run pytest                      # unit + integration (coverage >= 90%; Floci up and bootstrapped)
uv run pytest -m floci -rs         # DynamoDB, SQS, S3 and checkpoint tests only
uv run pytest -m docker            # Docker sandbox tests (run when no worker sandbox is active)
uv run ruff check . && uv run ruff format --check . && uv run mypy
```

## 10. Local POC demo on Floci

Shortcut: the `Makefile` runs the steps below. `make local-prepare` does steps 1 and 2, and `make run-story ISSUE=..` does a whole local run without ngrok. For the optional Jira Cloud test (step 3), `make tunnel-start` opens the pinned tunnel and `make tunnel-status` prints the Jira webhook URL. `make local-down` stops the worker and the tunnel.

```bash
make local-prepare                     # Floci + bootstrap + webhook Lambda/HTTP API (no worker, no ngrok)
make run-story ISSUE=KAN-123 DRY_RUN=1 # environment checks + read-only preflight
make run-story ISSUE=KAN-123           # type the key to confirm; starts the worker and follows the run
make story-status ISSUE=KAN-123        # state of that Story's request and attempt
make local-status                      # Floci resources, Lambda/API, queue depth, worker
make local-down                        # stop the worker; `make infra-down` stops Floci
```

No ngrok is needed for a local run. The manual steps below include the optional Jira Cloud tunnel (level 3),
a separate test of real webhook delivery. Workflow, test levels and every target: [LOCAL-POC.md](LOCAL-POC.md).

The manual steps:

The whole flow runs locally with no real AWS: Jira → ngrok → Floci HTTP API (payload 2.0) → webhook Lambda on Floci → DynamoDB on Floci → worker → sandbox → draft PR → Jira report.

1. **Start Floci and bootstrap it** (section 3):

   ```bash
   docker compose -f infra/docker-compose.yml up -d --wait
   sh infra/floci/init/bootstrap.sh
   ```

2. **Deploy the webhook Lambda** to Floci. Run it again after a code or `.env` change: it updates the resources in place.

   ```bash
   uv run python scripts/deploy_webhook_lambda_floci.py
   ```

   The script refuses any endpoint that is not loopback and uses the dummy credentials `test`/`test`. It builds `dist/webhook-lambda.zip` for the host architecture (Floci runs functions on the Docker host's architecture), then creates or updates three resources:
   - the role `acca-local-webhook-lambda`, with the Terraform policy. Floci stores the policy but does not enforce IAM;
   - the function `acca-local-jira-webhook` (python3.12, 256 MB, 10 s). It reaches DynamoDB at `http://acca-floci:4566` from its container on the `acca-floci` network;
   - the HTTP API `acca-local-webhook`: `POST /webhooks/jira`, AWS_PROXY payload 2.0, auto-deploy `$default` stage.

   The function's `JIRA_WEBHOOK_SECRET`, `JIRA_PROJECT_KEYS`, `JIRA_STORY_ISSUE_TYPES`, `JIRA_WEBHOOK_EVENT`, `JOB_MAX_ATTEMPTS`, `LOG_LEVEL` and `ACCA_DYNAMODB_TABLE_NAME` come from your Settings (`.env`). The secret is never printed. The script prints the function ARN, the API id, the local invoke URLs and the ngrok command:

   ```text
   invoke URL (path form): POST http://127.0.0.1:4566/execute-api/<apiId>/$default/webhooks/jira
   invoke URL (host form): POST http://<apiId>.execute-api.localhost.floci.io:4566/webhooks/jira
   expose to Jira: ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566
   ```

3. **Expose the route to Jira** with the printed command:

   ```bash
   ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566
   ```

   Set the Jira webhook URL to `https://<id>.ngrok-free.dev/webhooks/jira`, with event *issue created* and the `JIRA_WEBHOOK_SECRET` value as the secret (section 4). Keep `--host-header`. It sends every tunnelled request to this API, so the tunnel reaches only `POST /webhooks/jira`, and any other path gets 404. A plain `ngrok http 4566` publishes all of Floci, without authentication: DynamoDB, S3, IAM and the rest.

4. **Start the worker** (section 6): `caffeinate -i uv run ai-code-change worker`.

5. **Send a test webhook**, without Jira. The script signs a synthetic `jira:issue_created` delivery with your secret and posts it to the local invoke URL:

   ```bash
   uv run python scripts/send_test_webhook.py                     # HTTP 200 {"status": "accepted", ...}
   uv run python scripts/send_test_webhook.py --delivery-id <id>  # the same delivery again: "duplicate"
   uv run python scripts/send_test_webhook.py --url https://<id>.ngrok-free.dev/webhooks/jira   # through the tunnel
   ```

   Options: `--project` (default: the alphabetically first of `JIRA_PROJECT_KEYS`), `--issue-key`, `--issue-id`, `--issue-type` (default `Story`). The script never calls Jira or GitHub. The worker does: it reads the issue from Jira. With the worker running, pass a real Story's key and id. A random issue key gives a job that fails.

6. **Watch the job.** The worker logs `job_claimed` for the `code_change.intake` job, and the request is in DynamoDB on Floci:

   ```bash
   export AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_DEFAULT_REGION=us-east-1   # dummy, this shell only
   aws --endpoint-url http://127.0.0.1:4566 dynamodb query --table-name acca-local-app --index-name GSI1 \
     --key-condition-expression 'GSI1PK = :k' --expression-attribute-values '{":k":{"S":"ISSUEKEY#<KEY>"}}' \
     --query 'Items[].PK.S' --output text
   uv run ai-code-change costs --issue <KEY>
   ```

   The draft PR and the Jira comment follow as in section 7.

7. **Tear down:** stop ngrok and the worker (Ctrl+C), then delete the function, the HTTP API and the role. Nothing else is deleted:

   ```bash
   uv run python scripts/deploy_webhook_lambda_floci.py --delete
   ```

   Floci and its data stay up. `docker compose -f infra/docker-compose.yml down` stops Floci, and `down -v` also wipes its data.
