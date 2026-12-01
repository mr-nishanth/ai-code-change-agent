# ACCA local POC: one command per service.
#
#   make help                     list every target
#   make poc-prepare              Floci + bootstrap + webhook Lambda (no worker, no tunnel, no model)
#   make worker                   run the worker in the foreground (Ctrl-C stops it)
#   make jira-sim ISSUE=KAN-35    fetch a real Story and post its signed webhook to local Floci
#   make poc-status               containers, Lambda/API, queue depth, worker
#   make up / make down           full Jira Cloud demo incl. ngrok tunnel (Level 3) / stop worker + tunnel
#
# Test levels: 1 `make webhook-synthetic` (no Jira), 2 `make jira-sim ISSUE=..` (real Story, no
# ngrok), 3 `make up` + a Jira Cloud webhook pointing at the ngrok URL (owner authorisation).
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
ISSUE       ?=
ISSUE_KEY   ?=
DRY_RUN     ?=
FORCE       ?=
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
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z_-]+:.*## / {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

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
	@echo "== queue";   $(UV) run python scripts/local_status.py queue || true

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

# ---- aliases matching the S2135 runbook names (same recipes as above) -------------------------

.PHONY: infra-up infra-down infra-bootstrap infra-logs infra-status
infra-up: floci-up ## alias of floci-up: start Floci (DynamoDB, SQS, S3, Lambda, API Gateway)
infra-bootstrap: floci-bootstrap ## alias of floci-bootstrap: tables, queue + DLQ, buckets (idempotent)
infra-down: floci-down ## alias of floci-down: stop Floci (data stays in its volume)
infra-logs: ## follow the Floci container log (Ctrl-C stops following)
	$(COMPOSE) logs -f --tail=200 floci
infra-status: ## Floci container + DynamoDB tables, SQS queues, S3 buckets (read-only)
	@docker ps --format '  {{.Names}}\t{{.Status}}' | grep -E 'acca-floci|floci-aws' || echo "  Floci is not running"
	@$(UV) run python scripts/local_status.py infra

.PHONY: lambda-deploy-local lambda-status
lambda-deploy-local: lambda-deploy ## alias of lambda-deploy: build + deploy/update the webhook Lambda on Floci
lambda-status: ## webhook function state, HTTP API id, route, invoke URL (read-only)
	@$(UV) run python scripts/local_status.py lambda

.PHONY: webhook-synthetic
webhook-synthetic: ## Level 1: signed SYNTHETIC delivery, no Jira call (ISSUE_KEY=KAN-999 optional; creates a job)
	$(UV) run python scripts/send_test_webhook.py $(if $(ISSUE_KEY),--issue-key $(ISSUE_KEY))

.PHONY: jira-sim
jira-sim: ## Level 2: fetch REAL Story ISSUE=KAN-35 from Jira, sign, post to local Floci (DRY_RUN=1: no send)
	@if [ -z "$(ISSUE)" ]; then echo "usage: make jira-sim ISSUE=KAN-35 [DRY_RUN=1]"; exit 2; fi
	$(UV) run python -m scripts.jira_webhook_simulator.cli --issue $(ISSUE) --target local-api $(if $(DRY_RUN),--dry-run)

.PHONY: worker worker-status queue-status
worker: ## run the worker in the FOREGROUND (Ctrl-C stops it; it also runs the outbox relay). Background: worker-start
	@if pgrep -f 'ai-code-change worker' >/dev/null; then echo "a worker is already running (make worker-stop first)"; exit 1; fi
	@if command -v caffeinate >/dev/null; then exec caffeinate -i $(UV) run ai-code-change worker; else exec $(UV) run ai-code-change worker; fi
worker-status: ## is the worker running, and the last lines of its background log
	@pgrep -fl 'bin/ai-code-change worker' || echo "  worker stopped"
	@[ -f $(WORKER_LOG) ] && { echo "== last lines of $(WORKER_LOG)"; tail -n 5 $(WORKER_LOG); } || true
queue-status: ## job queue and DLQ depth, waiting and in flight (read-only)
	@$(UV) run python scripts/local_status.py queue

.PHONY: acceptance
# Gate G01 refuses the primary checkout, so the committed HEAD is checked out into a temporary
# worktree on a temporary branch test/acceptance-<sha>; both are removed afterwards. No .env there:
# only the Floci endpoint is passed, vendor writes stay off.
acceptance: ## full local acceptance gates on the committed HEAD in a temp worktree (~10 min; stop the worker first)
	@if pgrep -f 'ai-code-change worker' >/dev/null; then echo "stop the worker first (make worker-stop): live sandboxes clash with the Docker tests"; exit 1; fi
	@sha=$$(git rev-parse --short HEAD); branch=test/acceptance-$$sha; tmp=$$(mktemp -d); dir=$$tmp/acc-wt; \
	repo=$$(pwd); cleanup() { cd "$$repo"; git worktree remove --force "$$dir" 2>/dev/null; git branch -q -D "$$branch" 2>/dev/null; rm -rf "$$tmp"; }; \
	trap cleanup EXIT; trap 'exit 130' INT TERM; \
	git worktree add -q -B $$branch $$dir HEAD || exit 1; echo "acceptance of $$sha in $$dir (branch $$branch)"; \
	cd $$dir && ACCA_AWS_ENDPOINT_URL=$(FLOCI_URL) $(UV) run ai-code-change acceptance local


# ---- local POC: infrastructure first, agent execution only on demand ----------------------------
# None of these sends a webhook, writes to GitHub or Jira, or calls a model by itself.

.PHONY: poc-prepare poc-synthetic poc-jira poc-status poc-up poc-down
poc-prepare: infra-up infra-bootstrap lambda-deploy-local lambda-status ## Floci + bootstrap + webhook Lambda, then show it
poc-synthetic: webhook-synthetic ## Level 1 webhook test (see webhook-synthetic)
poc-jira: jira-sim ## Level 2 real-Story test: make poc-jira ISSUE=KAN-35
poc-status: infra-status lambda-status queue-status worker-status ## everything the POC needs, read-only
poc-up: poc-prepare ## poc-prepare + background worker (refuses unless the job queue is verifiably empty; FORCE=1 overrides)
	@if [ -z "$(FORCE)" ] && ! $(UV) run python scripts/local_status.py idle; then \
		echo "not starting the worker: the job queue is not verifiably empty (it would run those jobs: model calls). Inspect with 'make queue-status', or rerun with FORCE=1"; exit 1; fi

	@$(MAKE) --no-print-directory worker-start
poc-down: down ## stop the worker and the tunnel (Floci keeps running)

# ---- cleanup ---------------------------------------------------------------------------------------

.PHONY: clean clean-floci-data
clean: ## remove build output and tool caches only (never .env, .work/, var/, Docker volumes, backups)
	rm -rf dist build .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage coverage.xml
	find src tests scripts -type d -name __pycache__ -prune -exec rm -rf {} +
clean-floci-data: ## DESTRUCTIVE: delete Floci and its data volume (all local jobs, tables, artifacts); asks first
	@read -r -p "Delete the Floci container AND volume acca_floci_data (all local POC state)? type 'delete': " answer; \
	if [ "$$answer" = "delete" ]; then $(COMPOSE) down -v; else echo "aborted"; exit 1; fi
