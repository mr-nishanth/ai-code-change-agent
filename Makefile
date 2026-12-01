# ACCA local POC: one command per service.
#
#   make help       list every target
#   make up         Floci + bootstrap + webhook Lambda on Floci + ngrok tunnel + worker
#   make status     what is running, the public webhook URL, the queue
#   make down       stop the worker and the tunnel (Floci keeps running; `make floci-down` stops it)
#
# Flow: Jira -> ngrok -> Floci API Gateway (HTTP API v2) -> webhook Lambda -> DynamoDB job
#       -> worker -> Deep Agent -> Docker sandbox -> validation -> GitHub draft PR -> Jira report.
# Real AWS is never used: every AWS call goes to Floci on 127.0.0.1:4566.
# Secrets come from .env through the Settings class; no target prints them.

SHELL := /bin/bash
.DEFAULT_GOAL := help

UV          ?= uv
FLOCI_URL   := http://127.0.0.1:4566
COMPOSE     := docker compose -f infra/docker-compose.yml
API_NAME    := acca-local-webhook
RUN_DIR     := var/run
LOG_DIR     := var/log
WORKER_LOG  := $(LOG_DIR)/worker.log
TUNNEL_LOG  := $(LOG_DIR)/ngrok.log
WORKER_PID  := $(RUN_DIR)/worker.pid
TUNNEL_PID  := $(RUN_DIR)/ngrok.pid

# Floci HTTP API id of the webhook (empty until `make lambda-deploy` has run).
API_ID = $(shell $(UV) run python -c "import boto3; c = boto3.client('apigatewayv2', endpoint_url='$(FLOCI_URL)', region_name='us-east-1', aws_access_key_id='test', aws_secret_access_key='test'); print(next((a['ApiId'] for a in c.get_apis()['Items'] if a['Name'] == '$(API_NAME)'), ''))" 2>/dev/null)

.PHONY: help
help: ## list targets
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z_-]+:.*## / {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# ---- setup ---------------------------------------------------------------------------------

.PHONY: install
install: ## install the locked Python dependencies (uv sync)
	$(UV) sync

# ---- whole stack ---------------------------------------------------------------------------

.PHONY: up
up: floci-up floci-bootstrap lambda-deploy tunnel-start worker-start status ## start everything for the Jira demo

.PHONY: down
down: worker-stop tunnel-stop ## stop the worker and the ngrok tunnel (Floci keeps running)

.PHONY: status
status: ## show containers, worker, tunnel, webhook URL and queue depth
	@echo "== containers"; docker ps --format '  {{.Names}}\t{{.Status}}' | grep -E 'acca-floci|floci-aws' || echo "  Floci is not running"
	@echo "== worker";  pgrep -f 'ai-code-change worker' >/dev/null && echo "  running (log: $(WORKER_LOG))" || echo "  stopped"
	@echo "== tunnel";  curl -s -m 3 localhost:4040/api/tunnels | $(UV) run python -c "import sys, json; t = json.load(sys.stdin)['tunnels']; print('  Jira webhook URL: ' + t[0]['public_url'] + '/webhooks/jira' if t else '  stopped')" 2>/dev/null || echo "  stopped"
	@echo "== queue";   $(UV) run python -c "import boto3; s = boto3.client('sqs', endpoint_url='$(FLOCI_URL)', region_name='us-east-1', aws_access_key_id='test', aws_secret_access_key='test'); [print('  ' + q + ': ' + s.get_queue_attributes(QueueUrl=s.get_queue_url(QueueName=q)['QueueUrl'], AttributeNames=['ApproximateNumberOfMessages'])['Attributes']['ApproximateNumberOfMessages'] + ' waiting') for q in ('acca-local-jobs', 'acca-local-jobs-dlq')]" 2>/dev/null || echo "  Floci not reachable"

# ---- Floci (local AWS: DynamoDB, SQS, S3, Lambda, API Gateway) -------------------------------

.PHONY: floci-up
floci-up: ## start Floci and wait until it is healthy
	$(COMPOSE) up -d --wait

.PHONY: floci-bootstrap
floci-bootstrap: ## create tables, queue + DLQ, buckets (idempotent)
	sh infra/floci/init/bootstrap.sh

.PHONY: floci-down
floci-down: ## stop Floci (data stays in its volume)
	$(COMPOSE) stop

# ---- webhook Lambda on Floci -----------------------------------------------------------------

.PHONY: lambda-build
lambda-build: ## build the reproducible Lambda ZIP into dist/webhook-lambda.zip
	$(UV) run python scripts/build_lambda_package.py --output dist/webhook-lambda.zip

.PHONY: lambda-deploy
lambda-deploy: ## build and deploy (or update) the webhook Lambda + HTTP API on Floci
	$(UV) run python scripts/deploy_webhook_lambda_floci.py

.PHONY: lambda-delete
lambda-delete: ## remove the webhook Lambda, HTTP API and role from Floci
	$(UV) run python scripts/deploy_webhook_lambda_floci.py --delete

.PHONY: test-webhook
test-webhook: ## send one signed synthetic webhook to the local Floci URL (creates a real job!)
	$(UV) run python scripts/send_test_webhook.py

# ---- ngrok tunnel (Jira -> Floci API Gateway only) -------------------------------------------
# The --host-header pins every request to the webhook API, so only POST /webhooks/jira is reachable.
# Never run a plain `ngrok http 4566`: it would publish every Floci service, including the
# Lambda configuration that holds the webhook secret.

.PHONY: tunnel-start
tunnel-start: ## start ngrok for the webhook API (background, log in var/log/ngrok.log)
	@mkdir -p $(RUN_DIR) $(LOG_DIR)
	@if pgrep -f 'ngrok http 4566' >/dev/null; then echo "tunnel already running"; exit 0; fi; \
	api="$(API_ID)"; if [ -z "$$api" ]; then echo "no webhook API on Floci: run 'make lambda-deploy' first"; exit 1; fi; \
	nohup ngrok http 4566 --host-header=$$api.execute-api.localhost.floci.io:4566 --log stdout > $(TUNNEL_LOG) 2>&1 & echo $$! > $(TUNNEL_PID); \
	sleep 3; echo "tunnel started for API $$api"

.PHONY: tunnel-stop
tunnel-stop: ## stop the ngrok tunnel
	@pkill -f 'ngrok http 4566' && echo "tunnel stopped" || echo "tunnel was not running"; rm -f $(TUNNEL_PID)

# ---- worker (runs agents, sandboxes, PRs, Jira reports) ---------------------------------------
# Runs under caffeinate on macOS so the Mac does not sleep mid-run (a sleeping Mac loses the job lease).

.PHONY: worker-start
worker-start: ## start the worker in the background (log in var/log/worker.log)
	@mkdir -p $(RUN_DIR) $(LOG_DIR)
	@if pgrep -f 'ai-code-change worker' >/dev/null; then echo "worker already running"; exit 0; fi; \
	if command -v caffeinate >/dev/null; then keep="caffeinate -i"; else keep=""; fi; \
	nohup $$keep $(UV) run ai-code-change worker > $(WORKER_LOG) 2>&1 & echo $$! > $(WORKER_PID); \
	echo "worker started (log: $(WORKER_LOG))"

.PHONY: worker-stop
worker-stop: ## stop the worker gracefully (SIGTERM; waits up to 60 s for the current step to release)
	@if pkill -TERM -f 'ai-code-change worker'; then \
		echo -n "worker stopping"; \
		for i in $$(seq 60); do pgrep -f 'ai-code-change worker' >/dev/null || break; echo -n "."; sleep 1; done; echo; \
		pgrep -f 'ai-code-change worker' >/dev/null && echo "worker still running after 60 s; check 'make logs'" || echo "worker stopped"; \
	else echo "worker was not running"; fi; rm -f $(WORKER_PID)

.PHONY: logs
logs: ## follow the worker log
	tail -f $(WORKER_LOG)

# ---- checks ---------------------------------------------------------------------------------

.PHONY: github-verify
github-verify: ## read-only check of the GitHub PAT and registry repositories
	$(UV) run ai-code-change github verify

.PHONY: env-check
env-check: ## compare .env key NAMES with the settings contract (values are never printed)
	$(UV) run python scripts/check_env_keys.py .env

.PHONY: lint
lint: ## ruff lint + format check
	$(UV) run ruff check . && $(UV) run ruff format --check .

.PHONY: typecheck
typecheck: ## mypy
	$(UV) run mypy

.PHONY: test
test: ## full test suite (needs Floci up and bootstrapped)
	$(UV) run pytest

.PHONY: check
check: lint typecheck test ## lint + typecheck + tests
