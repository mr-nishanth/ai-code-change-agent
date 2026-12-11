# AGENTS.md

Rules for any coding agent working in this repository. Product: **AI Code Change Agent**: Jira issue (any type) to draft pull request for any authorised **Python** repository (execution and validation are Python-only). Current architecture: `docs/architecture/HLD.md` and `docs/architecture/LLD.md`.

## Architecture (fixed)
- **One parent LangGraph workflow** (`orchestration/langgraph`), **one Deep Agent** (`agents/coding`, Deep Agents SDK `create_deep_agent`) and **one independent Python validation engine** (`validation/`). Do not add agent roles (no separate analyzer or planner agents) or agent services.
- The Deep Agent runs in two phases:
  - **planning:** read-only sandbox, structured plan;
  - **implementation:** writable sandbox.

  Two gates bind to exact hashes (plan, then manifest). By default (`WORKFLOW_APPROVAL_MODE=automatic`) deterministic policy decides them (actor `policy:automatic`); `manual` restores operator approval. Changing an artifact invalidates its approval. When `APP_ENV` is `staging` or `production` and GitHub credentials are configured, the FINAL gate stays manual: `policy:automatic` cannot publish. The PLAN gate, and development and test, are unchanged. See docs/AUTOMATED-PIPELINE.md and docs/SECURITY.md.
- The validation engine decides PR eligibility. Tests are opt-in: without the Jira checkbox "Add tests", no test is written or run, changed Python files are only compiled, no dependency is prepared, and the draft PR says TESTS NOT RUN. With it, packages that cannot be obtained also end in a TESTS NOT RUN draft (explicit allow-list, docs/DYNAMIC-DEPENDENCY-PROVISIONING.md). The agent's report is never authoritative.
- Multi-repository issues: a deterministic coordinator (`application/multirepo`) runs one isolated child attempt per repository of the same workflow; no extra agents (ADR-013).
- Cost guards are mandatory for every model: model-call cap, phase USD budget, bounded structured-output retries. Do not remove them.
- One application, two runtimes:
  - **webhook ingress**: an API Gateway HTTP API (payload format 2.0) in front of a native Python Lambda (`ingress/lambda_handler.py`), webhook intake only. No web framework or HTTP adapter (no FastAPI, Mangum or uvicorn) and no second ingress (ADR-016);
  - **worker** (host process via `uv run ai-code-change worker`), the trusted control plane.

  The worker also runs the job dispatcher (outbox relay and lost-message sweep) as a loop, not a separate service.

  Persistence is AWS-native (ADR-015): DynamoDB is the only database (application table + checkpoint table), job state lives in DynamoDB and SQS (standard queue + DLQ) only delivers job ids, artifacts are write-once S3 objects, LangGraph checkpoints use `DynamoDBSaver` with S3 offload. The webhook Lambda never calls SQS or S3. Do not add another database, cache or queue service. Locally all of it runs on Floci (ADR-014, ADR-015).

## Security invariants
- The Jira payload never grants access. The issue only *names* its repositories with the keywords at the start of its Summary (`[billing] Title`; `domain/repositories/declaration.py`), looked up in the DynamoDB mapping table (`domain/repositories/mapping.py`, ADR-023; the description never selects one). A mapping grants nothing: the authority is what the one GitHub token (`APP_GITHUB_TOKEN`) may access, checked live, all or nothing. Use a fine-grained token for the team's organisation ("Only select repositories"); a classic token is needed for several owners, and for it the mapping table is the practical boundary:
  - at intake (`LiveRepositoryResolver`, one `GET /repos/{owner}/{repo}`), again at the start of every baseline read (`GET /repositories/{id}`), before the first push and immediately before the draft-PR POST;
  - the authorised target (provider, canonical owner/name, immutable provider repository id, default branch) is stored on the request and attempt and reused by every retry, which re-checks it live; the agent and its tools never receive a repository argument.

  There is no repository registry (removed, ADR-020): the mapping table only translates keywords into names and never authorises, and every issue (single- or multi-repository) is resolved by the same live check. The resolution snapshot is stored once on the request and reused by retries. Never hard-code a repository, project or owner in code. Jira project scope is only the webhook's `JIRA_PROJECT_KEYS` filter.
- **Sandbox hardening is fixed in code** (`execution/docker/sandbox.py`):
  - no network, non-root user, read-only root filesystem, all capabilities dropped, `no-new-privileges`, default seccomp;
  - resource limits; no Docker socket, host paths or credentials.

  Dependencies come only from a trusted, hash-locked wheel bundle prepared by the worker (only for "Add tests") and mounted read-only (ADR-010); anything else is never installed. Never enable networking in the sandbox. The agent's only custom tools are the harness-side `search_docs` and `fetch_reference` (exact trusted hosts from `config/reference_sources.yaml`, any path on them, no implied subdomains; run in the worker; ADR-011, docs/PYTHON-EXECUTION-AND-RESEARCH.md).
- **Credentials:**
  - The worker holds GitHub, Jira and LLM credentials. The webhook Lambda holds only the webhook secret (and access to the application table).
  - The agent and its sandboxes hold none.
  - Never log or persist tokens, keys or `.env` values.
- **GitHub writes:** only through `integrations/github/publisher.py`:
  - create-only refs and draft PRs;
  - never merge, force-push or write the default branch;
  - on whenever GitHub credentials are configured (`APP_GITHUB_TOKEN`); there is no separate switch. Tests and acceptance run without real credentials.
- **Jira writes:** only `integrations/jira/reporting.py` (one outcome comment), on whenever Jira REST is configured (`JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`).
- **SDK confinement:** `deepagents`, `langgraph`, `langchain_anthropic`, `langchain_aws`, `langgraph_checkpoint_aws`, `boto3`/`botocore` stay in their packages; `jwt` and `cryptography` are not used by the application. `tests/unit/test_architecture.py` guards this.

## Browser targets
- Targets come only from the Jira issue (any type): description, acceptance criteria and the Environment field. The agent can open only those origins.
- A job reaches a private address only for the host:port pairs its issue names; enforced by the policy proxy (`domain/browser/destinations.py`). Never add a hostname or CIDR allowlist, and never let a target override a hard deny.
- Details: `docs/S2138-DYNAMIC-BROWSER-ARCHITECTURE.md` section 20.

## Code graph
- `graphify-out/` (`graph.json`, `GRAPH_REPORT.md`, `graph.html`) is a committed knowledge graph of this repository. For architecture questions, query it first (`graphify query "..."`), then confirm in the source.
- It is generated: never edit it by hand. The pre-commit hook (`make graphify-setup`, once per clone) rebuilds it from the staged files into the same commit. Do not bypass the hook with `--no-verify`, and do not run `graphify hook install`.
- The hook does not run on a clean merge or rebase, and `graph.json` conflicts are never resolved by hand: resolve the source, run `make graphify-refresh`, then continue.
- The CI check is opt-in (repository variable `GRAPHIFY_CI_ENABLED=true`; off by default). Details: `docs/GRAPHIFY.md`.

## Engineering
- Python 3.12 and `uv` only (`uv sync`, `uv add`, `uv run`). Commit `uv.lock`.
- Pydantic v2, boto3 (DynamoDB, SQS and S3 clients only from `integrations/aws/clients.py`), `langgraph-checkpoint-aws==1.3.0` (exact pin), structlog. There are no migrations: table schemas live in `infra/floci/schema/` and every invariant is a condition expression or transaction.
- Configuration uses unprefixed names, except `APP_AWS_REGION` and `APP_AWS_ENDPOINT_URL`, so the shell's `AWS_*` variables never configure the application (see `docs/CONFIGURATION.md`). `.env` is never committed. `.env.example` has placeholders only.
- **AWS endpoints:** development and test always use the local Floci endpoint (`http://127.0.0.1:4566` from the host, `http://acca-floci:4566` from containers) with the dummy credentials `test`/`test`; never weaken the endpoint guard in `core/config.py`. Real AWS calls need explicit owner authorisation, like real model calls.
- **Local services:** `make floci-up` (`docker compose -f infra/docker-compose.yml up -d --wait`), then `make floci-bootstrap` (`sh infra/floci/init/bootstrap.sh`). `make help` lists every target of the local stack (`make local-prepare`, `make run-issue ISSUE=..`, `make local-status`, `make local-down`, ...); see `docs/LOCAL-POC.md`. Never pass `--remove-orphans` to `docker compose` on project `ai-code-change-agent` (it would remove containers an older checkout left in that project). Debugging: `docs/DOCKER-DEBUGGING.md`.
- **Quality gate before reporting done** (`make check` runs all four; `make lint`, `make typecheck` and `make test` run them separately):
  - `uv run ruff check .`
  - `uv run ruff format --check .`
  - `uv run mypy` (strict)
  - `uv run pytest` (coverage >= 90%; with Floci up and bootstrapped, so the DynamoDB, SQS and S3 tests run instead of skipping)

  Report exact results; never claim an unexecuted check.
- Tests first for new behaviour. Real external calls (Jira writes, GitHub writes, model calls, real AWS) need explicit owner authorisation. AWS tests use explicit local endpoints and dummy credentials only (`tests/support/floci.py` or `AwsClients` with test Settings).
