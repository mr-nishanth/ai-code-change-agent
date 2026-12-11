# CLAUDE.md

Follow [AGENTS.md](AGENTS.md). Before changing behaviour, read the authoritative architecture: [docs/architecture/HLD.md](docs/architecture/HLD.md) and [docs/architecture/LLD.md](docs/architecture/LLD.md), plus [docs/ARCHITECTURE-DECISIONS.md](docs/ARCHITECTURE-DECISIONS.md) and [docs/SECURITY.md](docs/SECURITY.md). [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) is a short summary of those documents.

```bash
make help                                                 # all local targets; `make local-prepare`, `make run-issue ISSUE=..`, `make local-status`
uv sync
uv run pytest                                             # needs Floci up and bootstrapped
uv run ruff check . && uv run ruff format --check .
uv run mypy
docker compose -f infra/docker-compose.yml up -d --wait   # Floci: DynamoDB, SQS, S3 on 127.0.0.1:4566
sh infra/floci/init/bootstrap.sh                          # tables, queue + DLQ, bucket (idempotent)
uv run pytest tests/unit/ingress                          # the Lambda webhook handler, invoked in-process
uv run python scripts/build_lambda_package.py --output dist/webhook-lambda.zip   # reproducible Lambda ZIP
uv run python scripts/deploy_webhook_lambda_floci.py      # Floci only: HTTP API -> webhook Lambda
uv run python scripts/send_test_webhook.py                # signed synthetic webhook to the local invoke URL
make run-issue ISSUE=KAN-123 [DRY_RUN=1]                 # one real Jira issue end to end locally, no key retyping; DRY_RUN=1 sends nothing, no ngrok (docs/LOCAL-POC.md)
make aws-local-test                                       # whole AWS stack on local Floci (Terraform, EC2 worker), then destroyed (docs/aws/DEPLOY.md)
uv run ai-code-change worker
uv run ai-code-change mappings list                       # keyword -> repository table (add|update|enable|disable)
uv run pytest tests/unit/browser                           # browser targets and destination policy
uv run pytest tests/integration/test_browser_runtime_docker.py tests/integration/test_cross_runtime_docker.py   # needs Docker and both images; on genuine Linux: the linux-sandbox-acceptance workflow (manual)
make graphify-setup                                       # once per clone: pre-commit hook for the committed code graph (docs/GRAPHIFY.md)
make graphify-refresh                                     # after a merge or rebase, or on a graph.json conflict; `make graphify-check` only verifies
```

Do not:
- read, print or modify secrets in `.env`;
- perform real GitHub or Jira writes or real model calls without explicit authorisation;
- add agent roles, Redis or a static repository allowlist;
- weaken sandbox hardening or tests.
