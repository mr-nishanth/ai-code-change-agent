# ACCA local stack: one command per service; everything runs on this machine, no real AWS.
#
#   make help                       list every target
#   make local-prepare              Floci + bootstrap + webhook Lambda (no worker, no model, no ngrok)
#   make run-issue ISSUE=KAN-123    whole local E2E for one real Jira issue (any type): checks, preflight, signed
#                                   webhook to local Floci, worker, progress (no key retyping;
#                                   DRY_RUN=1 sends nothing)
#   make run-issue ISSUE=KAN-123 DRY_RUN=1   checks + read-only preflight only
#   make local-status               Floci resources, Lambda/API, queue depth, worker
#   make repo-add KEY=shop REPO=owner/shop-service ROLE="..." DESC="..."   register a repository
#                                   (repo-list, repo-update, repo-disable, repo-enable)
#
# Local E2E needs no ngrok: the simulator posts straight to the Floci HTTP API on 127.0.0.1.
# ngrok (tunnel-start) is only for the separate, optional test of real Jira Cloud delivery.
#
# Flow: issue -> simulator (fetch, sign) -> Floci API Gateway (HTTP API v2) -> webhook Lambda
#       -> DynamoDB request + job + outbox -> worker relay -> SQS -> worker -> Jira re-read
#       -> Deep Agent -> Docker sandbox -> validation -> GitHub draft PR -> Jira report.
# Secrets come from .env through the Settings class; no target prints them.
#
# Side effects: only targets marked LLM/GITHUB/JIRA in their help line can cause model calls or
# external writes, and only through the worker as configured (.env) and within its per-phase caps.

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
KEY         ?=
REPO        ?=
ROLE        ?=
DESC        ?=
ID          ?=
GATE        ?=
SHA256      ?=
REASON      ?=
APPROVAL    ?=
STATE       ?=
APPLY       ?=
RUN_DIR     := var/run
LOG_DIR     := var/log
WORKER_LOG  := $(LOG_DIR)/worker.log
TUNNEL_LOG  := $(LOG_DIR)/ngrok.log
WORKER_PID  := $(RUN_DIR)/worker.pid
TUNNEL_PID  := $(RUN_DIR)/ngrok.pid
ISSUE_RE    := ^[A-Z][A-Z0-9_]{1,31}-[1-9][0-9]{0,9}$$

# Floci HTTP API id of the webhook (empty until `make lambda-deploy-local` has run).
API_ID = $(shell $(UV) run python -c "import boto3; c = boto3.client('apigatewayv2', endpoint_url='$(FLOCI_URL)', region_name='us-east-1', aws_access_key_id='test', aws_secret_access_key='test'); print(next((a['ApiId'] for a in c.get_apis()['Items'] if a['Name'] == '$(API_NAME)'), ''))" 2>/dev/null)

# ---- prerequisites: make doctor works with plain python3 (no uv); uv targets get a clear message ----

.PHONY: doctor uv-guard
doctor: ## read-only prerequisite check (uv, Python 3.12, Docker, arch, corporate CA); needs only python3
	@python3 scripts/doctor.py
uv-guard:
	@command -v $(UV) >/dev/null 2>&1 || { python3 scripts/doctor.py --uv-missing; exit 1; }
# order-only so the guard never forces a rebuild; recipes of these targets are unchanged
install lint typecheck test env-check github-verify acceptance infra-status lambda-build \
	lambda-deploy-local lambda-delete lambda-status webhook-synthetic jira-sim worker worker-start \
	queue-status run-issue issue-status tunnel-status local-up repo-list repo-add repo-update repo-disable \
	repo-enable env-sync costs reports report-show report-requeue jobs-dlq change-show change-retry \
	change-approve change-reject change-revoke sandbox-check: | uv-guard

.PHONY: help
help: ## list targets
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z_-]+:.*## / {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# ---- general ---------------------------------------------------------------------------------

.PHONY: install status check lint typecheck test env-check github-verify
install: ## install the locked Python dependencies (uv sync --locked)
	$(UV) sync --locked
status: local-status ## alias of local-status
check: lint typecheck test ## lint + typecheck + tests
lint: ## ruff lint + format check
	$(UV) run ruff check . && $(UV) run ruff format --check .
typecheck: ## mypy
	$(UV) run mypy
test: ## full test suite (needs Floci up and bootstrapped)
	$(UV) run pytest
env-check: ## compare .env key NAMES with the settings contract (values are never printed)
	$(UV) run python scripts/check_env_keys.py .env
github-verify: ## read-only check of the GitHub PAT and the repositories it can access (no writes)
	$(UV) run ai-code-change github verify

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

# ---- local stack (no ngrok) --------------------------------------------------------------------

.PHONY: local-prepare local-up local-down local-status up down
local-prepare: infra-up infra-bootstrap lambda-deploy-local lambda-status ## start Floci, bootstrap it, deploy the webhook Lambda (idempotent)
local-up: local-prepare ## local-prepare + background worker; refuses while the queue or the DynamoDB outbox holds pending work (FORCE=1) [LLM/GITHUB/JIRA via worker]
	@if [ -z "$(FORCE)" ] && ! $(UV) run python scripts/local_status.py idle; then \
		echo "not starting the worker: the job queue or the outbox holds pending work (it would run those jobs: model calls). See the counts above, inspect with 'make queue-status', or rerun with FORCE=1"; exit 1; fi
	@$(MAKE) --no-print-directory worker-start
local-down: worker-stop tunnel-stop ## stop the worker (and an optional tunnel); Floci keeps running
local-status: infra-status lambda-status queue-status worker-status ## Floci resources, Lambda/API, queue depth, worker (read-only)
up: local-up ## alias of local-up (no ngrok)
down: local-down ## alias of local-down

# ---- infrastructure: Floci (DynamoDB, SQS, S3, Lambda, API Gateway) ---------------------------

.PHONY: infra-up infra-bootstrap infra-down infra-logs infra-status floci-up floci-bootstrap floci-down
infra-up: ## start Floci and wait until it is healthy
	$(COMPOSE) up -d --wait
infra-bootstrap: ## create tables, queue + DLQ, buckets (idempotent)
	sh infra/floci/init/bootstrap.sh
infra-down: ## stop Floci (data stays in its volume)
	$(COMPOSE) stop
infra-logs: ## follow the Floci container log (Ctrl-C stops following)
	$(COMPOSE) logs -f --tail=200 floci
infra-status: ## Floci container + DynamoDB tables, SQS queues, S3 buckets (read-only)
	@docker ps --format '  {{.Names}}\t{{.Status}}' | grep -E 'acca-floci|floci-aws' || echo "  Floci is not running"
	@$(UV) run python scripts/local_status.py infra
floci-up: infra-up
floci-bootstrap: infra-bootstrap
floci-down: infra-down

# ---- webhook Lambda on Floci --------------------------------------------------------------------

.PHONY: lambda-build lambda-deploy-local lambda-deploy lambda-delete lambda-status
lambda-build: ## build the reproducible Lambda ZIP into dist/webhook-lambda.zip
	$(UV) run python scripts/build_lambda_package.py --output dist/webhook-lambda.zip
lambda-deploy-local: ## build and deploy (or update) the webhook Lambda + HTTP API on Floci (idempotent)
	$(UV) run python scripts/deploy_webhook_lambda_floci.py
lambda-deploy: lambda-deploy-local
lambda-delete: ## remove the webhook Lambda, HTTP API and role from Floci
	$(UV) run python scripts/deploy_webhook_lambda_floci.py --delete
lambda-status: ## webhook function state, HTTP API id, route, invoke URL (read-only)
	@$(UV) run python scripts/local_status.py lambda

# ---- webhook deliveries to the local Floci HTTP API (no ngrok) -----------------------------------

.PHONY: webhook-synthetic test-webhook jira-sim
webhook-synthetic: ## SENDS a signed SYNTHETIC delivery, no Jira call (ISSUE_KEY=KAN-999 optional; creates a job)
	$(UV) run python scripts/send_test_webhook.py $(if $(ISSUE_KEY),--issue-key $(ISSUE_KEY))
test-webhook: webhook-synthetic
jira-sim: ## SENDS a signed delivery for a REAL Jira issue (any type), ISSUE=KAN-123 (reads Jira; DRY_RUN=1: no send); prefer run-issue
	@if ! [[ "$(ISSUE)" =~ $(ISSUE_RE) ]]; then echo "usage: make jira-sim ISSUE=KAN-123 [DRY_RUN=1]"; exit 2; fi
	$(UV) run python -m scripts.jira_webhook_simulator.cli --issue $(ISSUE) --target local-api $(if $(DRY_RUN),--dry-run)

# ---- container images (built locally; nothing is ever pulled at run time) ------------------------
# Canonical tags: WORKSPACE_IMAGE (default ai-code-change-agent/execution-python:0.3.0, docker/execution)
# and BROWSER_IMAGE (default ai-code-change-agent/browser:0.2.0, docker/browser). Behind a TLS-inspecting
# proxy export ACCA_CORPORATE_CA_FILE=/path/to/your-ca.pem: it is passed as BuildKit secret
# "corporate_ca" to the dependency-install step only and never reaches an image layer.

.PHONY: image-build image-build-browser image-status image-check
image-build: ## build the execution image (skipped when the tag exists; FORCE=1 rebuilds; BuildKit; optional ACCA_CORPORATE_CA_FILE)
	@python3 scripts/check_execution_image.py build $(if $(FORCE),--force)
image-build-browser: ## build the browser image (same rules as image-build)
	@python3 scripts/check_execution_image.py build --target browser $(if $(FORCE),--force)
image-status: ## execution and browser image: present or missing, tag and short id (read-only)
	@python3 scripts/check_execution_image.py status; python3 scripts/check_execution_image.py status --target browser; true
image-check:
	@python3 scripts/check_execution_image.py check
worker worker-start run-issue: image-check

# ---- worker (runs agents, sandboxes, PRs, Jira reports; also the outbox relay) -------------------
# Runs under caffeinate on macOS so the Mac does not sleep mid-run (a sleeping Mac loses the job lease).

.PHONY: worker worker-start worker-stop worker-status queue-status logs
worker: ## worker in the FOREGROUND (Ctrl-C stops it) [LLM/GITHUB/JIRA for queued jobs]
	@if pgrep -f 'ai-code-change worker' >/dev/null; then echo "a worker is already running (make worker-stop first)"; exit 1; fi
	@if command -v caffeinate >/dev/null; then exec caffeinate -i $(UV) run ai-code-change worker; else exec $(UV) run ai-code-change worker; fi
worker-start: ## worker in the BACKGROUND (log var/log/worker.log; stop: worker-stop) [LLM/GITHUB/JIRA for queued jobs]
	@mkdir -p $(RUN_DIR) $(LOG_DIR)
	@if pgrep -f 'ai-code-change worker' >/dev/null; then echo "worker already running"; exit 0; fi; \
	if command -v caffeinate >/dev/null; then keep="caffeinate -i"; else keep=""; fi; \
	nohup $$keep $(UV) run ai-code-change worker > $(WORKER_LOG) 2>&1 & echo $$! > $(WORKER_PID); \
	echo "worker started (log: $(WORKER_LOG))"
worker-stop: ## stop the worker gracefully (SIGTERM; waits up to 60 s for the current step to release)
	@if pkill -TERM -f 'ai-code-change worker'; then \
		echo -n "worker stopping"; \
		for i in $$(seq 60); do pgrep -f 'ai-code-change worker' >/dev/null || break; echo -n "."; sleep 1; done; echo; \
		pgrep -f 'ai-code-change worker' >/dev/null && echo "worker still running after 60 s; check 'make logs'" || echo "worker stopped"; \
	else echo "worker was not running"; fi; rm -f $(WORKER_PID)
worker-status: ## is the worker running, and the last lines of its background log
	@pgrep -fl 'bin/ai-code-change worker' || echo "  worker stopped"
	@[ -f $(WORKER_LOG) ] && { echo "== last lines of $(WORKER_LOG)"; tail -n 5 $(WORKER_LOG); } || true
queue-status: ## job queue and DLQ depth, waiting and in flight (read-only)
	@$(UV) run python scripts/local_status.py queue
logs: ## follow the worker log (Ctrl-C stops following)
	tail -f $(WORKER_LOG)

# ---- repositories: which [keyword] in an issue's Summary means which repository -------------------
# KEY, REPO, ROLE and DESC reach the shell only as environment variables, taken verbatim with
# $(value ...): quotes, $ and ; in them are text and run nothing. unexport matters: make would
# otherwise expand them while building the recipe's environment.

unexport KEY REPO ROLE DESC
export ACCA_MAP_KEY  = $(value KEY)
export ACCA_MAP_REPO = $(value REPO)
export ACCA_MAP_ROLE = $(value ROLE)
export ACCA_MAP_DESC = $(value DESC)
MAPPINGS = $(UV) run ai-code-change mappings

.PHONY: repo-list repo-add repo-update repo-disable repo-enable
repo-list: ## list registered repositories: keyword, repository, enabled, role, description (read-only)
	@$(MAPPINGS) list
repo-add: ## WRITES the mapping table: register KEY=shop REPO=owner/name ROLE="Shop backend" DESC="what it does"
	@if [ -z "$$ACCA_MAP_KEY" ] || [ -z "$$ACCA_MAP_REPO" ] || [ -z "$$ACCA_MAP_ROLE" ] || [ -z "$$ACCA_MAP_DESC" ]; then \
		echo 'usage: make repo-add KEY=shop REPO=owner/shop-service ROLE="Shop backend" DESC="Orders API and checkout logic"'; exit 2; fi
	@$(MAPPINGS) add --repository="$$ACCA_MAP_REPO" --role="$$ACCA_MAP_ROLE" --description="$$ACCA_MAP_DESC" -- "$$ACCA_MAP_KEY"
repo-update: ## WRITES the mapping table: change KEY=shop, any of REPO=, ROLE=, DESC=
	@if [ -z "$$ACCA_MAP_KEY" ] || [ -z "$$ACCA_MAP_REPO$$ACCA_MAP_ROLE$$ACCA_MAP_DESC" ]; then \
		echo 'usage: make repo-update KEY=shop [REPO=owner/name] [ROLE="..."] [DESC="..."]  (at least one of the three)'; exit 2; fi
	@$(MAPPINGS) update $${ACCA_MAP_REPO:+"--repository=$$ACCA_MAP_REPO"} $${ACCA_MAP_ROLE:+"--role=$$ACCA_MAP_ROLE"} \
		$${ACCA_MAP_DESC:+"--description=$$ACCA_MAP_DESC"} -- "$$ACCA_MAP_KEY"
repo-disable: ## WRITES the mapping table: unregister KEY=shop (issues naming it are refused; repo-enable undoes it)
	@if [ -z "$$ACCA_MAP_KEY" ]; then echo "usage: make repo-disable KEY=shop"; exit 2; fi
	@$(MAPPINGS) disable -- "$$ACCA_MAP_KEY"
repo-enable: ## WRITES the mapping table: register a disabled KEY=shop again
	@if [ -z "$$ACCA_MAP_KEY" ]; then echo "usage: make repo-enable KEY=shop"; exit 2; fi
	@$(MAPPINGS) enable -- "$$ACCA_MAP_KEY"

# ---- operator commands -------------------------------------------------------------------------------
# Thin wrappers over `ai-code-change` and two scripts. Values are passed like the repository ones
# above: verbatim, as environment variables. Ids come from `make issue-status` and `make change-show`.

unexport ISSUE ID GATE SHA256 REASON APPROVAL STATE APPLY
export ACCA_ARG_ISSUE    = $(value ISSUE)
export ACCA_ARG_ID       = $(value ID)
export ACCA_ARG_GATE     = $(value GATE)
export ACCA_ARG_SHA256   = $(value SHA256)
export ACCA_ARG_REASON   = $(value REASON)
export ACCA_ARG_APPROVAL = $(value APPROVAL)
export ACCA_ARG_STATE    = $(value STATE)
export ACCA_ARG_APPLY    = $(value APPLY)
ACCA = $(UV) run ai-code-change

.PHONY: env-sync approval-key costs reports report-show report-requeue jobs-dlq
.PHONY: change-show change-retry change-approve change-reject change-revoke sandbox-check
env-sync: ## preview .env.example comments and key order for .env; APPLY=1 WRITES .env (backup .env.bak); no values printed
	@case "$$ACCA_ARG_APPLY" in "") flag= ;; 1) flag=--apply ;; *) echo "usage: make env-sync [APPLY=1]"; exit 2 ;; esac; \
	$(UV) run python scripts/sync_env_comments.py .env $$flag
approval-key: ## print a new random value for APPROVAL_SIGNING_KEY (writes nothing)
	@openssl rand -hex 32
costs: ## model cost of one Jira issue (any type): ISSUE=KAN-123 (read-only)
	@if [ -z "$$ACCA_ARG_ISSUE" ]; then echo "usage: make costs ISSUE=KAN-123"; exit 2; fi
	@$(ACCA) costs --issue="$$ACCA_ARG_ISSUE"
reports: ## newest Jira reports and their delivery state; STATE=PENDING|FAILED_PERMANENT|.. filters (read-only)
	@$(ACCA) reports list $${ACCA_ARG_STATE:+"--state=$$ACCA_ARG_STATE"}
report-show: ## one Jira report, never its text: ID=<report id> (read-only)
	@if [ -z "$$ACCA_ARG_ID" ]; then echo "usage: make report-show ID=<report id>"; exit 2; fi
	@$(ACCA) reports show -- "$$ACCA_ARG_ID"
report-requeue: ## WRITES: post a permanently failed report again [JIRA via worker]: ID=<report id>
	@if [ -z "$$ACCA_ARG_ID" ]; then echo "usage: make report-requeue ID=<report id>"; exit 2; fi
	@$(ACCA) reports requeue -- "$$ACCA_ARG_ID"
jobs-dlq: ## peek at dead-lettered jobs (WRITES only: each peek adds one to a message's receive count)
	@$(ACCA) jobs dlq
change-show: ## one attempt, its artifact hashes and approvals: ID=<attempt id> (read-only)
	@if [ -z "$$ACCA_ARG_ID" ]; then echo "usage: make change-show ID=<attempt id>"; exit 2; fi
	@$(ACCA) changes show -- "$$ACCA_ARG_ID"
change-retry: ## WRITES: re-run one failed repository of a multi-repository issue [LLM/GITHUB/JIRA]: ID=<child id>
	@if [ -z "$$ACCA_ARG_ID" ]; then echo "usage: make change-retry ID=<child id>"; exit 2; fi
	@$(ACCA) changes retry-child -- "$$ACCA_ARG_ID"
change-approve: ## WRITES an approval, the run continues [LLM/GITHUB/JIRA]: ID= GATE=PLAN|FINAL SHA256=
	@if [ -z "$$ACCA_ARG_ID" ] || [ -z "$$ACCA_ARG_GATE" ] || [ -z "$$ACCA_ARG_SHA256" ]; then \
		echo "usage: make change-approve ID=<attempt id> GATE=PLAN|FINAL SHA256=<hash from change-show>"; exit 2; fi
	@$(ACCA) changes approve --gate="$$ACCA_ARG_GATE" --sha256="$$ACCA_ARG_SHA256" -- "$$ACCA_ARG_ID"
change-reject: ## WRITES a rejection, the attempt ends [JIRA]: ID= GATE=PLAN|FINAL SHA256= [REASON="why"]
	@if [ -z "$$ACCA_ARG_ID" ] || [ -z "$$ACCA_ARG_GATE" ] || [ -z "$$ACCA_ARG_SHA256" ]; then \
		echo 'usage: make change-reject ID=<attempt id> GATE=PLAN|FINAL SHA256=<hash from change-show> [REASON="why"]'; exit 2; fi
	@$(ACCA) changes reject --gate="$$ACCA_ARG_GATE" --sha256="$$ACCA_ARG_SHA256" \
		$${ACCA_ARG_REASON:+"--reason=$$ACCA_ARG_REASON"} -- "$$ACCA_ARG_ID"
change-revoke: ## WRITES: revoke one approval so delivery cannot use it: ID=<attempt id> APPROVAL=<approval id>
	@if [ -z "$$ACCA_ARG_ID" ] || [ -z "$$ACCA_ARG_APPROVAL" ]; then \
		echo "usage: make change-revoke ID=<attempt id> APPROVAL=<approval id>"; exit 2; fi
	@$(ACCA) changes revoke -- "$$ACCA_ARG_ID" "$$ACCA_ARG_APPROVAL"
sandbox-check: ## sandbox acceptance on a real Linux Docker host (EC2); runs containers, WRITES var/linux-sandbox-evidence.json
	$(UV) run python scripts/linux_sandbox_acceptance.py --require-linux

# ---- end to end: one real issue, one command -----------------------------------------------------

.PHONY: run-issue issue-status
run-issue: ## E2E for one Jira issue (any type), ISSUE=KAN-123: checks, preflight, webhook, worker, progress (DRY_RUN=1: read-only; no key retyping) [LLM/GITHUB/JIRA per configured flags]
	@if ! [[ "$(ISSUE)" =~ $(ISSUE_RE) ]]; then echo "usage: make run-issue ISSUE=KAN-123 [DRY_RUN=1]"; exit 2; fi
	@$(MAKE) --no-print-directory infra-up infra-bootstrap >/dev/null
	@$(UV) run python scripts/local_status.py lambda >/dev/null || $(MAKE) --no-print-directory lambda-deploy-local
	@$(UV) run python scripts/run_issue.py --issue $(ISSUE) $(if $(DRY_RUN),--dry-run)
issue-status: ## request and attempt state of one Jira issue (any type), ISSUE=KAN-123 (read-only)
	@if ! [[ "$(ISSUE)" =~ $(ISSUE_RE) ]]; then echo "usage: make issue-status ISSUE=KAN-123"; exit 2; fi
	@$(UV) run python scripts/run_issue.py --issue $(ISSUE) --status

# ---- OPTIONAL: real Jira Cloud delivery (Level 3) through a pinned ngrok tunnel -------------------
# Not part of the local E2E. Needs the owner's authorisation to expose a public URL.
# The --host-header pins every request to the webhook API, so only POST /webhooks/jira is reachable.
# Never run a plain `ngrok http 4566`: it would publish every Floci service, including the
# Lambda configuration that holds the webhook secret.

.PHONY: tunnel-start tunnel-stop tunnel-status
tunnel-start: ## OPTIONAL Level 3 only: pinned ngrok tunnel to the webhook API for real Jira Cloud delivery
	@mkdir -p $(RUN_DIR) $(LOG_DIR)
	@if pgrep -f 'ngrok http 4566' >/dev/null; then echo "tunnel already running"; exit 0; fi; \
	api="$(API_ID)"; if [ -z "$$api" ]; then echo "no webhook API on Floci: run 'make lambda-deploy' first"; exit 1; fi; \
	nohup ngrok http 4566 --host-header=$$api.execute-api.localhost.floci.io:4566 --log stdout > $(TUNNEL_LOG) 2>&1 & echo $$! > $(TUNNEL_PID); \
	sleep 3; echo "tunnel started for API $$api"
tunnel-status: ## OPTIONAL Level 3 only: the public Jira webhook URL of the running tunnel
	@curl -s -m 3 localhost:4040/api/tunnels | $(UV) run python -c "import sys, json; t = json.load(sys.stdin)['tunnels']; print('  Jira webhook URL: ' + t[0]['public_url'] + '/webhooks/jira' if t else '  no tunnel')" 2>/dev/null || echo "  no tunnel (not needed for local runs)"
tunnel-stop: ## stop the ngrok tunnel started by tunnel-start
	@pkill -f 'ngrok http 4566 --host-header=' && echo "tunnel stopped" || echo "tunnel was not running"; rm -f $(TUNNEL_PID)

# ---- code graph (docs/GRAPHIFY.md) -------------------------------------------------------------------

.PHONY: graphify-setup graphify-refresh graphify-check
graphify-setup: ## once per clone: download the pinned Graphify and enable the pre-commit hook
	sh scripts/graphify.sh setup
graphify-refresh: ## rebuild graphify-out/ from the staged files and stage it
	sh scripts/graphify.sh refresh
graphify-check: ## fail if the staged graphify-out/ is stale (read-only)
	sh scripts/graphify.sh check

# ---- cleanup -----------------------------------------------------------------------------------------

.PHONY: clean clean-floci-data
clean: ## remove build output and tool caches only (never .env, .work/, var/, Docker volumes, backups)
	rm -rf dist build .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage coverage.xml
	find src tests scripts -type d -name __pycache__ -prune -exec rm -rf {} +
clean-floci-data: ## DESTRUCTIVE: delete Floci and its data volume (all local jobs, tables, artifacts); asks first
	@read -r -p "Delete the Floci container AND volume acca_floci_data (all local POC state)? type 'delete': " answer; \
	if [ "$$answer" = "delete" ]; then $(COMPOSE) down -v; else echo "aborted"; exit 1; fi
