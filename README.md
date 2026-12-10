# AI Code Change Agent

Turns a Jira issue of any type (Story, Bug, Task, Epic, Sub-task or a custom type) into **draft pull requests**, for one repository or several. One LangGraph workflow, one Deep Agent and one independent Python validation engine. The coding agent works in an offline, hardened Docker sandbox, every change is validated independently, and nothing is merged automatically.

**Status (2026-11-26):** verified end to end with claude-haiku-5-5:
- KAN-7 and KAN-8: single repository;
- KAN-9: backend and client repositories, with the backend's API contract handed to the client.

## Components

| Component | Technology | Role |
|---|---|---|
| Webhook ingress | API Gateway HTTP API → native Python Lambda | Jira webhook intake only; never runs agents ([ADR-016](docs/decisions/ADR-016-native-lambda-webhook-ingress.md)) |
| Workflow | Python / LangGraph | One workflow per attempt, gates, retries |
| Coding agent | Python / Deep Agents | Plans and implements inside the sandbox; also sees the issue's validated image/PDF attachments as untrusted evidence ([ADR-017](docs/decisions/ADR-017-multimodal-jira-attachments.md)) and, when an issue names a website and the browser is enabled, investigates it through read-only browser tools with real screenshots and host-bound login ([ADR-018](docs/decisions/ADR-018-browser-credentials-login-and-screenshot-evidence.md)) |
| Execution sandbox | Python Docker image (`execution-python:0.3.0`) | Offline, hardened; runs **Python repositories only** |
| Validation | Python, independent of the agent | Fresh offline container; runs the profile's Python commands |
| Persistence | AWS DynamoDB, SQS, S3 (locally the Floci emulator) | DynamoDB: requests, attempts (with the authorised repository target), job state, cost ledger, LangGraph checkpoints; SQS (+ DLQ): job delivery; S3: artifacts and large checkpoints ([ADR-015](docs/decisions/ADR-015-dynamodb-sqs-s3-persistence.md)) |

**Scope:** an issue names its repositories with keywords at the start of its Jira Summary (`[billing] Title`, `[automation, billing] Title`), mapped to repositories in a DynamoDB table (`ai-code-change mappings`, [docs/MULTI-REPOSITORY.md](docs/MULTI-REPOSITORY.md#choosing-repositories-summary-keywords)). Each repository is authorised live with its owner's GitHub token (`GITHUB_PAT_TOKENS`, one per owner, fine-grained recommended; legacy single token: `GITHUB_PAT_TOKEN` + `GITHUB_PAT_TOKEN_OWNER`; examples in [docs/CONFIGURATION.md](docs/CONFIGURATION.md#repository-mapping-and-github-tokens-how-to-configure)). Multi-repository means several **Python** repositories per issue, possibly of different owners, all or nothing (for example a backend API and a Python client, SDK or worker). Node.js, React/Next.js, Android, Kotlin/Java, Flutter and iOS/Swift repositories are out of scope.

## Start here

| Doc | What |
|---|---|
| [docs/architecture/README.md](docs/architecture/README.md) · [docs/architecture/HLD.md](docs/architecture/HLD.md) · [docs/architecture/LLD.md](docs/architecture/LLD.md) | **Authoritative current architecture** (high-level and low-level design, diagrams) |
| [docs/PROJECT-FLOW.md](docs/PROJECT-FLOW.md) | How the whole flow works, issue to PR |
| [docs/GETTING-STARTED.md](docs/GETTING-STARTED.md) | Setup and run guide |
| [docs/CONFIGURATION.md](docs/CONFIGURATION.md) | Every environment variable |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/ARCHITECTURE-DECISIONS.md](docs/ARCHITECTURE-DECISIONS.md) | Architecture summary and decisions (ADRs) |
| [docs/SECURITY.md](docs/SECURITY.md) | Security model |
| [docs/AUTOMATED-PIPELINE.md](docs/AUTOMATED-PIPELINE.md) | Automatic gates, retries, onboarding |
| [docs/MULTI-REPOSITORY.md](docs/MULTI-REPOSITORY.md) | Issues across several repositories |
| [docs/PYTHON-EXECUTION-AND-RESEARCH.md](docs/PYTHON-EXECUTION-AND-RESEARCH.md) | Python execution image, sandbox, documentation search |
| [docs/DYNAMIC-DEPENDENCY-PROVISIONING.md](docs/DYNAMIC-DEPENDENCY-PROVISIONING.md) | Offline dependency bundles |
| [docs/LLM-COST-TRACKING.md](docs/LLM-COST-TRACKING.md) | Cost ledger, reports, runaway-cost guards |
| [docs/aws/DYNAMODB-DATA-MODEL.md](docs/aws/DYNAMODB-DATA-MODEL.md) · [docs/aws/AWS-DEPLOYMENT-READINESS.md](docs/aws/AWS-DEPLOYMENT-READINESS.md) | DynamoDB/SQS/S3 design, cost, AWS readiness |
| [docs/GRAPHIFY.md](docs/GRAPHIFY.md) | Committed code graph: setup, pre-commit hook, opt-in CI check |
| [docs/DOCKER-DEBUGGING.md](docs/DOCKER-DEBUGGING.md) | Inspecting containers, images, sandboxes and the Floci console |
| [docs/SETUP-GITHUB-PAT.md](docs/SETUP-GITHUB-PAT.md) · [docs/SETUP-JIRA-WEBHOOK.md](docs/SETUP-JIRA-WEBHOOK.md) · [docs/EXTERNAL-INTEGRATIONS.md](docs/EXTERNAL-INTEGRATIONS.md) | External setup |

## Quick start

New machine: [fresh-clone checklist](docs/GETTING-STARTED.md#fresh-clone-checklist) (`make doctor`, `make install`, `make infra-up infra-bootstrap`, `make image-build`; grant the repository to its owner's token, map a keyword to it with `make repo-add`, and start the issue's Summary with `[keyword]`). [Register repositories and make a real run](docs/LOCAL-POC.md#register-repositories-and-make-a-real-run) lists the commands and the `.env` settings. One command per service (see `make help`):

```bash
make local-prepare                     # Floci + bootstrap + webhook Lambda/HTTP API (no worker, no ngrok)
make repo-add KEY=shop REPO=owner/shop-service ROLE="Shop backend" DESC="Orders API"  # once per repository
make run-issue ISSUE=KAN-123 DRY_RUN=1 # checks + read-only preflight of an issue you created in Jira
make run-issue ISSUE=KAN-123           # no prompt: webhook -> worker -> draft PR -> Jira report (real writes if enabled; use DRY_RUN=1 first)
make issue-status ISSUE=KAN-123        # where that issue is now
make local-status                      # Floci resources, Lambda/API id, queue depth, worker
make help                              # every target
```

The local end-to-end run needs no ngrok: the simulator posts the signed event straight to the Floci HTTP API.
It does not prove that Jira Cloud itself delivers webhooks; that is the separate, optional tunnel test.
Workflow and test levels: [docs/LOCAL-POC.md](docs/LOCAL-POC.md). Every make command, what it writes and an example: [Command reference](docs/LOCAL-POC.md#command-reference).

Or step by step:

```bash
make install && cp .env.example .env                  # fill in .env
docker compose -f infra/docker-compose.yml up -d --wait   # Floci (DynamoDB, SQS, S3) on 127.0.0.1:4566
sh infra/floci/init/bootstrap.sh                          # tables, job queue + DLQ, bucket; idempotent
make image-build                                          # execution image (FORCE=1 rebuilds; behind TLS inspection set ACCA_CORPORATE_CA_FILE)
uv run python scripts/deploy_webhook_lambda_floci.py   # webhook Lambda + HTTP API on Floci; prints the API id and ngrok command
ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566   # Jira webhook: https://<id>.ngrok-free.dev/webhooks/jira
uv run ai-code-change worker
```

Never run a plain `ngrok http 4566`: it publishes every Floci service (DynamoDB, S3, IAM, Lambda configuration
with the webhook secret) without authentication. `--host-header` pins the tunnel to the webhook API, so any other
path gets 404. Full walkthrough: [docs/GETTING-STARTED.md](docs/GETTING-STARTED.md#10-local-poc-demo-on-floci).

## Code graph (Graphify)

`graphify-out/` holds a knowledge graph of this repository, so a fresh clone can be queried at once (`graphify query "..."`). After cloning, run `make graphify-setup` once: a pre-commit hook then keeps the graph in the same commit as your changes. Details: [docs/GRAPHIFY.md](docs/GRAPHIFY.md).

## Webhook ingress (Lambda)

Jira posts to `POST /webhooks/jira` on an API Gateway HTTP API (payload format 2.0), which invokes a
native Python Lambda (`ai_code_change_agent.ingress.lambda_handler.lambda_handler`). It verifies the HMAC
over the exact raw body, de-duplicates and records the delivery, request and intake job in one DynamoDB
transaction, and answers at once; it never calls SQS, S3, Jira REST, GitHub or a model. There is no FastAPI
app, no API container and no health endpoint ([ADR-016](docs/decisions/ADR-016-native-lambda-webhook-ingress.md)).

```bash
uv run python scripts/build_lambda_package.py --output dist/webhook-lambda.zip   # reproducible ZIP (arm64 default)
terraform -chdir=infra/terraform/webhook-ingress init -backend=false && terraform -chdir=infra/terraform/webhook-ingress validate
```

`infra/terraform/webhook-ingress` describes the AWS target (python3.12, arm64, 256 MB, 10 s, least-privilege
role) and is **validate-only**: it has never been applied. Locally the same handler runs on Floci
(`scripts/deploy_webhook_lambda_floci.py`); see [docs/GETTING-STARTED.md](docs/GETTING-STARTED.md).

## Local AWS emulator (Floci)

[Floci](https://github.com/floci-io/floci) 2.5.0, pinned by digest, is the **local AWS endpoint** of the webhook
Lambda and the worker in development and test ([ADR-014](docs/decisions/ADR-014-floci-local-aws-emulator.md),
[ADR-015](docs/decisions/ADR-015-dynamodb-sqs-s3-persistence.md)). It runs as its own Compose project
`acca-floci` on `127.0.0.1:4566` with the dummy credentials `test`/`test`. Host processes use
`ACCA_AWS_ENDPOINT_URL=http://127.0.0.1:4566`; the webhook Lambda, which Floci runs as a sibling container on the
`acca-floci` network, uses `http://acca-floci:4566`. Settings refuse any non-local endpoint in development and test and any endpoint
override in staging and production.

```bash
docker compose -f infra/docker-compose.yml up -d --wait   # own project "acca-floci"
sh infra/floci/init/bootstrap.sh                          # idempotent; loopback + test/test only
uv run pytest -m floci -rs                                # skips with a reason when Floci is down
```

The web console opens on demand at `http://127.0.0.1:4566/_floci/ui` (a pinned `floci-ui` sidecar on
`127.0.0.1:4500`); see [docs/DOCKER-DEBUGGING.md](docs/DOCKER-DEBUGGING.md).

When a schema change alters a DynamoDB index (for example a GSI projection), the bootstrap refuses the
existing local table (exit 5) because DynamoDB cannot change a projection in place. Floci holds local
dev data only; recreate the tables from `infra/floci/schema` (their items are lost):

```bash
ACCA_DYNAMODB_RECREATE_ON_DRIFT=1 sh infra/floci/init/60-dynamodb.sh
```

Stop and clean up (Floci-spawned containers and volumes are labelled `floci=true` and are not part of the Compose project). `down -v` deletes all local application data (tables, queue, bucket):

```bash
docker rm -f $(docker ps -aq --filter label=floci=true)   # e.g. the ECR registry sidecar
docker compose -f infra/docker-compose.yml down -v        # Floci container, network and data volume
docker volume ls --filter label=floci=true                # remove leftovers with docker volume rm
```

- Never export `AWS_ENDPOINT_URL` in the shell that runs the worker: the DynamoDB, SQS, S3 and Floci-mode Bedrock clients ignore it, but the real-Bedrock client (`LLM_PROVIDER=bedrock` without `ACCA_BEDROCK_ENDPOINT_URL`) uses the standard AWS chain and would follow it.
- Never run `docker compose ... --remove-orphans` on project `ai-code-change-agent`: containers left in that project by an older checkout count as orphans and would be removed.
