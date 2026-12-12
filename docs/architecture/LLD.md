# AI Code Change Agent: Low-Level Design

Last re-checked against commit `cf07578`. Code is the source of truth. **UNVERIFIED** marks statements the repository cannot prove. Sections 5.4, 6.2, 6.3, 7.4, 7.6, the sandbox settings table, and findings F1 and F4–F6 were checked against that tree by symbol. Older `path:line` citations elsewhere in this document were not all re-walked and may have drifted. The webhook ingress (sections 1, 2.1, 3.1, 12.1, 14 and findings F8, F9, F11) was updated for the native Lambda handler on branch `feature/native-lambda-webhook-ingress` (FastAPI removed in `bafddb6`; ADR-016) and is cited by symbol.

**Citation convention:** `path:line` references without a top-level directory are relative to `src/ai_code_change_agent/` (for example `composition.py` is `src/ai_code_change_agent/composition.py`). References starting with `infra/`, `docker/`, `config/`, `scripts/` or `pyproject.toml` are relative to the repository root. Prefer the symbol named in the sentence when a line number and the file disagree.

Companion documents: [HLD.md](HLD.md) (conceptual view), [../ARCHITECTURE.md](../ARCHITECTURE.md), [../aws/DYNAMODB-DATA-MODEL.md](../aws/DYNAMODB-DATA-MODEL.md), [../CONFIGURATION.md](../CONFIGURATION.md), [../SECURITY.md](../SECURITY.md).

## Contents

1. [Repository and module architecture](#1-repository-and-module-architecture)
2. [Composition](#2-composition)
3. [Jira intake](#3-jira-intake)
4. [Persistence](#4-persistence)
5. [Queue and worker](#5-queue-and-worker)
6. [Agent orchestration](#6-agent-orchestration)
7. [Docker execution](#7-docker-execution)
8. [GitHub integration](#8-github-integration)
9. [Durable Jira reporting](#9-durable-jira-reporting)
10. [Artifact storage](#10-artifact-storage)
11. [State machines](#11-state-machines)
12. [Configuration reference](#12-configuration-reference)
13. [CLI reference](#13-cli-reference)
14. [Observability](#14-observability)
15. [Known code findings](#15-known-code-findings)
16. [Deferred items](#16-deferred-items)

## 1. Repository and module architecture

### 1.1 Package tree

```
src/ai_code_change_agent/
  composition.py          composition root: wires adapters to ports for the worker and CLI
  ingress/
    lambda_handler.py     Lambda entry point: HTTP API payload 2.0 event -> ReceiveJiraWebhook -> response
    http.py               the webhook's HTTP contract (rejection code -> status and error code, JSON bodies)
    intake.py             intake-only wiring (app table, build_webhook_service), re-used by composition
  core/                   config.py (Settings), logging.py, reference_hosts.py, errors.py
  domain/
    changes/              request, attempt, approval models; attempt state machine; multi-repo declarations
    repositories/         selection (extractor), target, profile, command policy, resolution outcomes, templates
    webhooks/             webhook value objects, scope policy, ports
    browser/              website targets and destination policy
    attachments.py        Jira attachment rules
    dependencies/         Python dependency policy, manifest selection and repository inventory
  application/
    webhooks/             ReceiveJiraWebhook use case, strict payload parsing
    jobs/                 JobQueue port and JobStatus (queue.py), Worker (worker.py)
    changes/              CodeChangeService (transitions, approvals, projections)
    repositories/         live resolver, built-in profile reader, operator guidance
    multirepo/            Coordinator and parent/child models
    jira/                 durable reporter, issue extraction, comment lines
    artifacts/            ArtifactService, hashing, kinds, redaction
    costs/                usage capture, pricing, budget guard, reports
    delivery/             manifest, branch/commit naming, PR text
    git_providers/        baseline readers and publishers by provider key, delivery ports, RepositoryAccess port
    workspaces/           workspace ports, protected path rules, target baseline provider
    dependencies/, references/  ports
    attachments/, browser/, revisions/  attachment collector; browser ports, credentials, evidence; revision ports
    retry.py, errors.py
  orchestration/
    langgraph/            graph.py, nodes.py, routing.py, state.py, runner.py, checkpointer.py, ports.py
    steps.py              CodeChangeSteps: the logic of every workflow node
    intake.py             job handlers: intake, resume, child, parent_report
    dead_jobs.py          AttemptRecovery (dead-job hooks)
    revision.py, repair.py, transient.py, browser.py  review revisions, repair feedback, transient errors, browser sessions
  agents/coding/          the one Deep Agent: agent.py, configuration.py, prompts.py, schemas.py, tools.py, untrusted.py
  providers/llm/factory.py  ChatAnthropic / ChatBedrockConverse
  execution/
    docker/               sandbox.py, runtime.py, process.py, dependencies.py, dependency_mount.py,
                          egress_proxy.py, resolver_network.py, metadata_verifier.py
    browser/              the disposable browser container
    s3_artifacts.py       S3ArtifactStore
    artifacts.py          shared artifact codec and root check (S3 is the production store)
    fs.py
  validation/             engine.py, rules.py, decision.py, git_inspector.py, security_scanner.py, test_runner.py, schemas.py
  integrations/
    aws/                  AwsClients (DynamoDB, SQS, S3, STS), identity.py (GetCallerIdentity), S3 helpers
    github/               PAT auth, HTTP policy, live repository check, baseline reader, publisher, verify, gitobj
    jira/                 REST client, issues, mapper, ADF, pagination, webhook signature, reporting
    web/                  reference fetcher, Anthropic documentation search
  persistence/dynamodb/   keys, codec, table, transactions, clock, errors and the stores:
                          change_store, job_queue, job_items, webhook_repository,
                          multirepo_store, jira_report_store, usage_store
  acceptance/             local technical acceptance gates (CLI `acceptance local`)
  cli/                    main.py (argparse), github.py (verify), operations.py (worker, reports, jobs, costs, changes), mappings.py, acceptance.py, stores.py
```

Main package responsibilities:

| Package | Responsibility | Evidence |
|---|---|---|
| `ingress/` | Native Lambda handler for `POST /webhooks/jira` and its intake-only wiring; no web framework (ADR-016) | `ingress/lambda_handler.py` `lambda_handler`, `WebhookHandler`; `ingress/http.py`; `ingress/intake.py` |
| `composition.py` | The only place that wires adapters to ports | `composition.py:1-6` |
| `domain/changes` | Attempt state machine and invariants | `domain/changes/states.py:21-55`, `domain/changes/models.py:121-165` |
| `application/jobs` | Job port, worker loop, heartbeat, dispatcher, maintenance, shutdown | `application/jobs/queue.py:1-112`, `application/jobs/worker.py` |
| `orchestration/langgraph` | Parent StateGraph and DynamoDB checkpointer | `orchestration/langgraph/graph.py:1-45`, `orchestration/langgraph/checkpointer.py` |
| `orchestration/steps.py` | Node logic | `orchestration/steps.py:381-1158` |
| `agents/coding` | One Deep Agent (`create_deep_agent`) | `agents/coding/agent.py:1-28` |
| `execution/docker` | Sandbox, runtime, dependency provisioning, egress proxy | `execution/docker/sandbox.py:1-18`, `execution/docker/dependencies.py:1-25` |
| `validation/` | Independent, non-AI validation | `validation/engine.py:1-8` |
| `persistence/dynamodb` | The only application database | `persistence/dynamodb/__init__.py:1-4` |

### 1.2 Entry points

| Entry point | Process | Evidence |
|---|---|---|
| `ai_code_change_agent.ingress.lambda_handler.lambda_handler` | Webhook Lambda (behind the API Gateway HTTP API) | `ingress/lambda_handler.py`; `infra/terraform/webhook-ingress/main.tf` (`handler`) |
| `scripts/build_lambda_package.py` | Builds the reproducible Lambda ZIP (dependency group `webhook-lambda` plus the handler's module closure); `make lambda-build` | `scripts/build_lambda_package.py`; `pyproject.toml` `[dependency-groups] webhook-lambda` |
| `ai-code-change` console script (`cli.main:main`) | CLI; subcommand `worker` runs the worker (`make worker-start` runs it in the background) | `pyproject.toml:25-26`; `cli/operations.py:41-42, 104-126` |
| `scripts/verify_research_agent.py` | Manual live check; makes real model calls | `scripts/verify_research_agent.py:1-13` |

## 2. Composition

### 2.1 Webhook Lambda (`ingress`)

- `lambda_handler(event, context)` builds one `WebhookHandler` per execution environment on the first invocation (`WebhookHandler.from_settings`): `get_settings()`, `configure_logging`, `AwsClients`, the webhook service and one asyncio event loop. Warm invocations reuse them (`run_until_complete` on that loop). No background threads, processes or servers (`ingress/lambda_handler.py`).
- The webhook service is built only when `settings.jira_webhook_configured` (secret set and project keys non-empty) (`core/config.py` `jira_webhook_configured`). Otherwise, in development and test, every request answers 503 `webhook_not_configured`; in staging and production the cold start fails closed (`WebhookNotConfiguredError`).
- A failed cold start never escapes to API Gateway: `lambda_handler` logs `webhook_unavailable` (reason `not_configured` -> 503 `webhook_not_configured`; otherwise reason `config_invalid` with the error class only -> 500 `internal_error`), keeps no handler and builds again on the next invocation.
- `build_webhook_service` = `JiraCloudSignatureVerifier(secret)` + `DynamoWebhookRepository(app table, job_max_attempts, delivery_retention_days)` + `ScopePolicy` (`ingress/intake.py`; `composition.py` re-exports it).
- The handler imports only intake code (no agents, orchestration, execution, providers or HTTP clients), builds no SQS or S3 client and checks no table at startup. There is no health or readiness endpoint.
- Only the HTTP API **payload format 2.0** event is supported. The response is `{"statusCode", "headers": {"content-type": "application/json", "x-request-id"}, "body", "isBase64Encoded": false}`.

### 2.2 Worker (`worker_app`, `composition.py:517-664`)

Startup order:

1. `require_worker_environment`: in staging/production `LLM_PROVIDER` must be `bedrock` (`ConfigurationError`; a worker-only rule, not in Settings). Then `AwsClients` (`:522`).
2. Fail fast: Jira REST configured (`:523-526`); a GitHub token configured (`APP_GITHUB_TOKEN`, `build_github_auth`); `WORKSPACE_ROOT` and `WORKSPACE_IMAGE` (`:292-297`, `:533`); `ARTIFACT_ROOT` for the dependency preparer (`:316-320`, `:603`); a commit identity (`commit_identity`); the approval signing key (`open_change_service`); app, checkpoint and repository-mapping tables `ACTIVE` (`require_tables`). The model factory raises when `LLM_MODEL` and the provider's key or region are missing (`providers/llm/factory.py:47-81`).
3. Build: `CodeChangeService(max_repairs)` (`:489-493`), `DockerWorkspaceRuntime` (`:299-313`), `DynamoUsageStore`, `DynamoSqsJobQueue` with separate heartbeat clients (`:137-149`), `CostReporter`, `PriceTable`, `UsageTracker` with the phase budget (`:545-552`), `DynamoDBSaver` (`:555`), `ArtifactService` on S3 (`:279-289`, `:556`), `DurableJiraReporter` (`:558-561`), `LiveRepositoryResolver` (`:562`), multi-repo `Coordinator` (`:563-572`), the dependency preparer plus a best-effort cleanup of dependency containers and build directories a dead worker left behind (`_reap_dependency_orphans`, `:323-333`, `:573-574`), `StepDependencies` including `CodingAgent` (`:575-609`), `ValidationEngine` (`:709-712`), delivery publishers (the GitHub publisher for the configured credentials, `build_delivery_publishers`).
4. Graph: `WorkflowRunner(build_graph(CodeChangeSteps(deps), saver))` (`:610-611`); `AttemptRecovery` (`:613-619`).
5. Handlers per job kind (`:630-643`), dead hooks (`:652-657`), periodic tasks `jira_report_retry` (`reporter.retry_due`) and `workspace_reaper`, `Worker(...)` (`:644-659`).
6. Shutdown (`finally`): close the Jira client.

Execution images: `{"python": WORKSPACE_IMAGE}` only (`composition.py:421-424`).

### 2.3 Configuration loading

- `Settings` is a pydantic-settings `BaseSettings` reading the environment and `.env` (`extra="ignore"`, case-insensitive) (`core/config.py:63-66`). The environment name is the field name upper-cased unless a `validation_alias` is set (`APP_AWS_REGION`, `APP_AWS_ENDPOINT_URL`).
- Empty strings count as unset for a listed set of fields (`core/config.py:31-54`, `:239-242`).
- `get_settings()` is `lru_cache`d (`core/config.py:515-517`).
- Cross-field rules are in section 12.2.

## 3. Jira intake

### 3.1 Webhook verification (Lambda)

Order (`WebhookHandler.__call__` and `_handle` in `ingress/lambda_handler.py`, then `ReceiveJiraWebhook.handle`, `application/webhooks/receive.py:49-85`):

1. In this order: event or its headers not an object: 400 `event_invalid`; a method other than `POST`: 405 `method_not_allowed` (API Gateway already routes only `POST /webhooks/jira`); a non-string body: 400 `event_invalid`; webhook service not configured: 503 `webhook_not_configured`.
2. Raw body: with `isBase64Encoded: true` the body is base64-decoded strictly (invalid: 400 `body_encoding_invalid`); otherwise the UTF-8 encoding of the body string, which gives back the exact bytes Jira signed. The JSON is never parsed and re-serialised before the signature check. Body cap `JIRA_WEBHOOK_MAX_BODY_BYTES` (413 `payload_too_large`), with oversized encoded text refused before decoding, before any other check.
3. Content type `application/json` (else 415).
4. HMAC-SHA256 of the raw bytes, header `X-Hub-Signature: sha256=<hex>`, only `sha256`, constant-time compare, secret of at least 16 characters (`integrations/jira/webhook.py:1-49`). Any signature failure is 401.
5. Non-empty body; delivery id header `x-atlassian-webhook-identifier` matching `[!-~]{1,255}` (400).
6. JSON parse and strict model: `issue.id` `^[0-9]{1,20}$`, `issue.key` `^[A-Z][A-Z0-9_]{0,63}-[0-9]{1,10}$`, project key, issue type name (`application/webhooks/payload.py:11-72`).
7. Scope policy (`ScopePolicy.classify`): the issue-created event (`JIRA_WEBHOOK_EVENT`) needs the project in `JIRA_PROJECT_KEYS`; **every issue type is accepted** (no type filter; `issuetype` is only recorded). Otherwise `IGNORED` with `event_not_supported` or `project_out_of_scope` (`domain/webhooks/policy.py`). `comment_created` (fixed `REVISION_EVENT`, ADR-022) is parsed by `payload.comment_event` (`issue.id`/`key`, optional `fields.project`/`issuetype`, `comment.id` digits, `comment.author.accountId` `[A-Za-z0-9:_-]{1,128}`, body ADF or string, plain text cut at 32,000 characters, content hash of id/author/text) and then, in order: project (from the payload, else the key) in scope; the platform report marker `Report ID: aica-report-` (`comment_from_bot`); text begins with `/revise` (else `comment_not_a_command`); feedback of 1 to 4000 characters (else `comment_command_invalid`). No author check in the Lambda (ruling R13): the worker authorises. `comment_updated` and `comment_deleted` are `comment_event_not_executed`.
8. Record (section 3.2).

Also recorded: `x-atlassian-webhook-retry`, `x-atlassian-webhook-flow`, and `payload_sha256`; the payload itself is never stored (`domain/webhooks/models.py:55-57`).

Responses: 200 `{"status": "accepted" | "ignored" | "duplicate", "deliveryId", "reason"?}`; errors `{"error": {"code", "request_id"}}`; `PersistenceError` and any unexpected exception are 500 `internal_error`. Rejection codes map to statuses in `ingress/http.py` `REJECTIONS`: 415 `unsupported_media_type`, 400 `body_missing`, 401 `unauthorized` (signature missing, malformed, unsupported method or mismatch), 400 `delivery_id_invalid`, 400 `payload_invalid`, 422 `delivery_id_conflict` (a recorded delivery id with a different body hash).

### 3.2 Dedupe and enqueue (one transaction)

`DynamoWebhookRepository.record` (`persistence/dynamodb/webhook_repository.py:90-146`):

- **Ignored:** one conditional `PutItem` of `DELIVERY#<id>/DELIVERY`.
- **Accepted:** one `TransactWriteItems`, every item `attribute_not_exists(PK)`:
  1. `DELIVERY#<id>` / `DELIVERY` (TTL `expires_at`),
  2. `JIRAISSUE#<jira_issue_id>` / `GUARD` (permanent, points at the request),
  3. `REQ#<rid>` / `REQUEST` (status `RECEIVED`),
  4. `JOBKEY#code_change.intake:<rid>` / `GUARD` (permanent),
  5. `JOB#<jid>` / `JOB` (`QUEUED`, GSI3 `DISPATCH`), payload `{code_change_request_id, jira_issue_id, jira_issue_key}`.
- Delivery already exists: `DUPLICATE` when its stored `payload_sha256` equals this body's, else `DeliveryIdReused` (the failed condition returns the old image, no extra read; nothing is written; `receive.py` logs `webhook_delivery_id_reused` and answers 422 `delivery_id_conflict`). Issue guard exists: the delivery is written alone as `DUPLICATE_ISSUE` linked to the existing request: `DUPLICATE`.
- **Revision comment (ADR-022, `_record_revision`):** one consistent `GetItem` of `JIRAISSUE#<issue_id>/GUARD` (none: delivery recorded `IGNORED` `revision_request_unknown`), then one `TransactWriteItems`: the delivery (`ACCEPTED_REVISION`, `jira_comment_id`), `JIRACOMMENT#<comment_id>/GUARD` (request id, revision id, author, `content_sha256`), `REQ#<rid>/REV#<revision_id>` (status `REVIEW_FEEDBACK_RECEIVED`, `job_id`; revision id = uuid5 of issue id and comment id), `JOBKEY#code_change.revise:<revision_id>/GUARD` and `JOB#<jid>` (payload `{code_change_request_id, revision_id, jira_issue_key, jira_comment_id}`). Comment guard exists: the delivery is written alone, `DUPLICATE_COMMENT` (`duplicate`) when the stored hash matches, else `COMMENT_CONFLICT` (`conflict`, never re-run). The issue guard is never written for a comment.
- The webhook Lambda never sends to SQS; the worker relay does (section 5.2).

### 3.3 Intake job (`code_change.intake`)

`IntakeHandler.__call__` (`orchestration/intake.py:80-135`):

1. Re-read the issue from Jira REST (`:87`). Not found: refuse `jira_issue_not_found`. Transient (`unexpected_content_type`, `malformed_json`, 408, 425): `JobRetryableError`. Other non-retryable errors: refuse with their code. Retryable errors re-raise for backoff (`:45-55`, `:86-98`).
2. Project changed: refuse `jira_project_changed` (`:99-100`).
3. No stored target: use the request's stored resolution snapshot, else `resolve_summary(issue.summary, mappings)` (section 3.4; a `RepositorySelectionError` refuses with its code and a Jira text; a storage failure retries the job). More than one repository: `declarations_of(resolution, story_text)` (`DeclarationError` refuses) then `Coordinator.start(..., on_authorised=record_resolution)` (without a coordinator: refused `repository_selection_ambiguous`).
4. Single repository, no stored target: `LiveRepositoryResolver.authorise(reference)` (section 3.4; the verification record is logged as `repository_preflight`). Stored target and no attempt (a retry after `assign_repository`): no re-extraction; `recheck(stored)` live and the provider id must equal the stored id, else `repository_identity_changed`. Unresolved: a retryable result (`github_rate_limited`, `github_unavailable`) raises `JobRetryableError(code, retry_after_seconds)`; any other refuses once with its fixed code and a Jira text `Reason / Fix / Retryable: no`.
5. Resolved: `assign_repository(..., target=, resolution=)` (each stored once, never replaced), `start_attempt` (copies the target), start the workflow.

Refusal (`_refused`, `:199-226`): set the request `BLOCKED` and raise `JobFailedError(code)` so the job ends `DEAD`. A Jira comment is sent only when the refusal carries a text and Jira REST is configured: then the report `intake-<rid>` is stored before `BLOCKED` is written and posted after it. Refusals with a text: a Summary selection error, `repository_selection_ambiguous`, invalid declarations, a blocked multi-repository start, an unresolved repository and `repository_identity_changed`. Refusals without a text, so no comment: `jira_issue_not_found`, a non-retryable Jira error, `jira_project_changed` and `repository_target_missing`; the dead hook does not comment either, because the request is no longer `RECEIVED` (`:165-166`).

Dead hook (`:137-181`): an attempt exists: `AttemptRecovery.end_attempt` (`FAILED`, `job_attempts_exhausted`); a multi-repo parent exists: advance it; still `RECEIVED`: one "could not start" report and request `BLOCKED`.

### 3.4 Repository resolution (live, PAT-authorised; no model)

- Selection (ADR-023): ONLY the Summary's leading bracket group (`domain/repositories/declaration.py` `parse_declaration`: comma-separated keywords, trimmed, lowercased, ASCII `[a-z0-9_-]`, 1-64 characters, deduplicated, at most 20; codes `repository_declaration_{missing,malformed,ambiguous}`, `repository_keyword_{empty,invalid,limit}`). `application/repositories/summary_selection.py` `resolve_summary` reads the items through `DynamoRepositoryMappingStore.get_many` (consistent `BatchGetItem`, 100 per request, `UnprocessedKeys` retried with bounded jittered backoff) and `domain/repositories/mapping.py` `map_keywords` applies them, all or nothing (`repository_keyword_unknown`, `repository_mapping_invalid`, `repository_mapping_disabled`); keywords naming one repository (case-insensitive) merge, keeping the first keyword's role and description. The `RepositoryResolution` snapshot (summary, keywords, repositories, resolved_at) is written once as `repository_resolution` on the REQUEST item after live authorisation. One repository: single path (`authorise`), and the prompt gets its role and description; several: `declarations_of` (description blocks and the Dependencies section only annotate declared repositories, the mapping fills a missing role or responsibility; blocks for others are ignored, but a Dependencies edge whose source is not declared refuses with `dependency_unknown_repository`, a bare name shared by two declared repositories with `dependency_ambiguous_repository` (`plan_dependencies`), and dependency text is sanitised before it reaches Jira) -> `Coordinator.start`; each child's prompt also gets the other repositories' role and responsibility as untrusted context.
- `LiveRepositoryResolver` (`application/repositories/live_resolver.py`) reads the repository through the `RepositoryAccess` port (`GitHubRepositoryClient.read_repository`, `GET /repos/{owner}/{repo}` with the configured token): 401 `github_credential_invalid`, 403 `github_access_denied` (SSO/approval advice on `X-GitHub-SSO` or approval/SAML wording: heuristic), `permissions.pull` false `github_access_denied`, `permissions.push` false `github_push_permission_missing`, 429 or rate-limited 403 `github_rate_limited` (retryable, `Retry-After`/`x-ratelimit-reset`, cap 900 s), 404 and other refusals `repository_not_accessible`, 5xx/timeout/transport `github_unavailable` (retryable). A repository that is not private must also be in the token's `GET /user/repos` list (all pages, cached per owner in the job's request budget): absent `repository_not_accessible`, unreadable `github_grant_unverifiable` (rate limit/5xx retryable); LIVE_ENVIRONMENT_UNVERIFIED for fine-grained grant semantics. Archived, or a primary language without an execution adapter (`ADAPTER_LANGUAGES`: Python): `repository_profile_unsupported`. Every result carries a `RepositoryVerification` (repository, owner, owner_access, visible, pull, push, `pull_requests: not_observable_before_write`, code; never a secret). Result: `RepositoryTarget(provider, owner, name, provider_repository_id, default_branch, resolved_at)`; `repository_id = uuid5(provider:id)`; profile = built-in default Python profile.
- The target is stored as the `repository_target` map on the REQUEST and ATTEMPT items; baseline (`TargetBaselineProvider`; no stored target fails closed with `repository_target_missing`), publisher and prompts use it. Every baseline read re-reads by id; the publisher re-checks before the first write and before `POST pulls`. Transient mapping: `github_rate_limited`/`github_unavailable` retry; the rest is terminal.
- Multi-repository issues: `application/multirepo/preflight.py` `preflight_repositories` (shared by `Coordinator.start` and `scripts/run_issue.py`) resolves every repository with the same resolver, stops at the first retryable failure (nothing stored), checks the cap, duplicate provider ids and the dependency plan, and returns every problem (repository, owner, code, fix) and the verification records; any problem blocks the parent before a child exists; the records are stored in the parent's `declaration.verification` and logged (`repository_preflight`). Each child stores its own target (ADR-020: there is no registry).

## 4. Persistence

![DynamoDB data model](diagrams/dynamodb-data-model.png)

Source: [diagrams/dynamodb-data-model.html](diagrams/dynamodb-data-model.html). Full model: [../aws/DYNAMODB-DATA-MODEL.md](../aws/DYNAMODB-DATA-MODEL.md).

### 4.1 Tables

| Table | Default name (env) | Keys | Indexes | TTL attribute | Evidence |
|---|---|---|---|---|---|
| Application | `acca-local-app` (`DYNAMODB_TABLE_NAME`) | `PK` (S), `SK` (S) | GSI1 (`GSI1PK`/`GSI1SK`, KEYS_ONLY), GSI2 (`GSI2PK`/`GSI2SK`, INCLUDE `entity_type`, `entity_id`), GSI3 (`GSI3PK`/`GSI3SK`, KEYS_ONLY) | `expires_at` | `infra/floci/schema/acca-app.json:36-101`; `infra/floci/init/60-dynamodb.sh:82` |
| Checkpoints | `acca-local-checkpoints` (`DYNAMODB_CHECKPOINT_TABLE_NAME`) | `PK`, `SK` | none | `ttl` | `infra/floci/schema/acca-checkpoints.json:1-24`; `infra/floci/init/60-dynamodb.sh:83` |
| Repository mappings | `acca-local-repository-mappings` (`DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME`) | `keyword` | none | none | `infra/floci/schema/acca-repository-mappings.json`; `persistence/dynamodb/repository_mapping_store.py` |

All three are PAY_PER_REQUEST in the local schema. Production table settings are UNVERIFIED.

### 4.2 Index usage

| Index | Partitions | Purpose | Evidence |
|---|---|---|---|
| GSI1 | `ISSUEKEY#<key>` | requests by Jira key | `persistence/dynamodb/keys.py` `request_gsi1` |
| GSI2 | `LIST#ATTEMPT`, `LIST#JIRAREPORT` | listings for the CLI | `keys.py:35-39` |
| GSI3 | `DISPATCH` | outbox: job written, message never sent | `keys.py:40-43` |
| GSI3 | `SWEEP` | message sent, job not terminal (lost-message sweep) | `keys.py:40-43` |
| GSI3 | `DEADHOOK` | DEAD job whose dead hook has not run | `keys.py:40-43` |
| GSI3 | `REPORTDUE` | Jira report not yet settled | `keys.py:40-43` |

GSI3 sort keys are `<due timestamp>#<id>`, so a range query `GSI3SK <= now` returns due work.

### 4.3 Entities and key patterns

Paths in this table are under `persistence/dynamodb/`.

| Entity | PK | SK | Index keys / notes | Evidence |
|---|---|---|---|---|
| jira_delivery | `DELIVERY#<delivery_id>` | `DELIVERY` | TTL `expires_at` | `keys.py:91-92` |
| jira_issue_guard | `JIRAISSUE#<jira_issue_id>` | `GUARD` | permanent | `keys.py:95-96` |
| code_change_request | `REQ#<rid>` | `REQUEST` | GSI1 `ISSUEKEY#<key>` / `REQ#<ts>#<rid>` | `keys.py:102-118` |
| attempt | `REQ#<rid>` | `ATT#<aid>` | GSI2 `LIST#ATTEMPT` / `<ts>#<aid>` | `keys.py:121-126` |
| attempt_pointer | `ATTEMPT#<aid>` | `PTR` | | `keys.py:129-134` |
| agent_thread | `ATTEMPT#<aid>` | `THREAD#<thread_id>` | | `keys.py:137-138` |
| active_attempt guard | `REQ#<rid>` | `ACTIVE#<repo_id>` | deleted when the attempt is terminal | `keys.py:141-142` |
| approval (append-only) | `REQ#<rid>` | `APR#<aid>#<decided_at>#<approval_id>` | | `keys.py:145-151` |
| multi_repo_parent | `REQ#<rid>` | `PARENT` | | `keys.py:154-155` |
| parent_pointer | `PARENT#<pid>` | `PTR` | | `keys.py:158-159` |
| multi_repo_child | `REQ#<rid>` | `CHILD#<cid>` | | `keys.py:162-163` |
| child_pointer | `CHILD#<cid>` | `PTR` | | `keys.py:166-167` |
| child_attempt_link | `CHILDATT#<aid>` | `PTR` | | `keys.py:170-171` |
| llm_usage (attempt copy) | `USAGE#ATT#<aid>` | `<ts>#<call_id>` | | `keys.py:255-264` |
| llm_usage (session copy) | `USAGE#SES#<session_id>` | `<ts>#<call_id>` | | `keys.py:259-268` |
| llm_call_guard | `LLMCALL#<call_id>` | `GUARD` | | `keys.py:271-272` |
| provider_message_guard | `LLMMSG#<provider_message_id>` | `GUARD` | | `keys.py:275-276` |
| job | `JOB#<jid>` | `JOB` | GSI3 `DISPATCH`, `SWEEP` or `DEADHOOK` / `<due_ts>#<jid>` | `keys.py:282-295`; `job_items.py:71-86` |
| job_dedupe_guard | `JOBKEY#<dedupe_key>` | `GUARD` | permanent | `keys.py:290-291` |
| jira report state | `JIRAREPORT#<report_id>` | `REPORT` | GSI3 `REPORTDUE`; GSI2 `LIST#JIRAREPORT` | `keys.py:301-314` |
| jira report text (write-once) | `JIRAREPORT#<report_id>` | `TEXT` | | `keys.py:305-306` |
| jira_comment_guard (ADR-022) | `JIRACOMMENT#<comment_id>` | `GUARD` | permanent; `content_sha256` | `keys.comment_guard` |
| revision (ADR-022) | `REQ#<rid>` | `REV#<revision_id>` | status, number, feedback (worker, bounded 8000), attempt_id, parent_attempt_id, reason, `agent_started_at`, `slot_released_at` (absent = None) | `keys.revision`, `revision_store.py` |
| revision_slot (ADR-022) | `REQ#<rid>` | `REVSLOT#<nnnn>` | one per revision number, owner revision id, `state` `reserved`/`started` (absent = consumed, never released) | `keys.revision_slot` |

Attempt items carry the ADR-022 fields (absent = None): `parent_attempt_id`, `revision_id`, `revision_number` (revision link, set at creation) and `pr_number`, `pr_url`, `pr_branch`, `pr_head_sha` (the delivered pull request pointer, written by `record_delivery` in DELIVERING/REPORTING; a revision attempt starts with the parent's number, URL and branch and records its own new head).

### 4.4 Conditional writes, `row_version` and transactions

- `TxBuilder`: at most 100 `TransactWriteItems` entries with a `ClientRequestToken`; a cancelled transaction is retried with a fresh token; `ConditionalCheckFailed` is mapped per item to an `on_failed` handler (`persistence/dynamodb/transactions.py:1-11`, `:60`).
- `DynamoUnitOfWork`: strongly consistent reads are remembered with their `row_version`; commit is one transaction plus a `ConditionCheck` for every read the decision depended on; a conflict raises `ConcurrentModificationError`, which the service retries (`transactions.py:12-38`).
- `row_version` is the optimistic-lock attribute of every mutable entity (`transactions.py:37`, `:61`; `job_queue.py:24`, `:70`).
- Transaction users: webhook intake (5 items), job enqueue (guard + job, `job_queue.py:211-226`), usage ledger add (up to 4 items, `usage_store.py:5-11`), change units of work, multi-repo create (up to 42 items, `multirepo_store.py:15-17`), Jira report create (TEXT + REPORT).

### 4.5 Idempotency guards

| Guard | Prevents |
|---|---|
| `DELIVERY#<id>` | processing the same webhook delivery twice |
| `JIRAISSUE#<id>/GUARD` | two requests for one issue (permanent) |
| `JOBKEY#<dedupe_key>/GUARD` | two jobs for one logical step: `code_change.intake:<rid>`, `code_change.resume:<aid>:<approval_id>`, `code_change.child:<cid>:<runs>`, `code_change.parent_report:<pid>:<round>` |
| `REQ#<rid>/ACTIVE#<repo_id>` | two live attempts for one request and repository |
| `JIRACOMMENT#<comment_id>/GUARD` | one revision per Jira comment, ever; a redelivered body that differs is a recorded conflict (an edited comment is refused by the worker: `revision_comment_edited`) |
| `REQ#<rid>/REVSLOT#<n>` | two revisions with one number; the slots are the durable revision count (`AGENT_MAX_REVIEW_REVISIONS`); start and release are transactions over slot and record, so exactly one wins |
| `LLMCALL#`, `LLMMSG#` | double-counting a model call in the cost ledger |
| `JIRAREPORT#<id>` (create with `attribute_not_exists`) | two reports with one id |

### 4.6 Transactional outbox

- A new job is a `JOBKEY#` guard plus a `JOB#` item (`payload_json`, GSI3PK `DISPATCH`) in the same transaction as the domain write (`persistence/dynamodb/job_items.py:1-13`, `:41-87`).
- Intake jobs written by the webhook Lambda always start in `DISPATCH` (`job_queue.py:7-8`).
- Worker-side `enqueue`: commit, send `{"job_id"}` at once, then move `DISPATCH` to `SWEEP` with `dispatched_at` (`job_queue.py:211-244`).
- Relay `dispatch_pending`: query GSI3 `DISPATCH` with `GSI3SK <= now` (batch 100), re-read with a consistent `BatchGetItem`, send, mark `SWEEP` (`job_queue.py:492-509`, `:668-673`).
- Sweep: query GSI3 `SWEEP`; re-send when a job is `QUEUED` and due, or `RUNNING` with an expired lease, overdue by more than the 300 s grace and not sent within it (`job_queue.py:511-526`, `:675-686`, `:131`).
- Terminal jobs drop GSI3 keys (`SUCCEEDED`) or move to `DEADHOOK` until the dead hook has run (`job_queue.py:72-75`).

### 4.7 Checkpoints and S3 offload

- `DynamoDBSaver` from `langgraph-checkpoint-aws==1.3.0` (`pyproject.toml:22`) on the checkpoint table, `consistent_read=True`, TTL `CHECKPOINT_TTL_DAYS * 86400` in attribute `ttl` (`orchestration/langgraph/checkpointer.py:55-83`).
- Payloads over the library's 358,400-byte threshold are offloaded to the artifact bucket under `checkpoints/`; the saver installs a matching S3 lifecycle rule (`checkpointer.py:1-13`, `:33`, `:61`).
- Serializer allow-list: `ImplementationPlan`, `ImplementationReport`, `PlannedChange` (`checkpointer.py:35-52`).
- Thread ids: workflow `attempt:<aid>` (`orchestration/langgraph/runner.py:18-19`); agent runs `attempt:<aid>:planning:<8 hex>` and `attempt:<aid>:implementation:<repair_count>:<8 hex>` (`orchestration/steps.py:547-549`, `:710-713`); under 200 characters (`orchestration/langgraph/ports.py:9-19`).

### 4.8 TTL and retention

| Item | Attribute | Retention | Evidence |
|---|---|---|---|
| Webhook delivery | `expires_at` | `JIRA_DELIVERY_RETENTION_DAYS` (30) | `webhook_repository.py:170` |
| Terminal job | `expires_at` | 90 days | `job_queue.py:60`, `:71`, `:382` |
| Settled Jira report | `expires_at` | 90 days | `jira_report_store.py:31`, `:166-200` |
| Checkpoint | `ttl` | `CHECKPOINT_TTL_DAYS` (30) | `checkpointer.py:74`, `:82-83` |
| Issue and job dedupe guards | none | permanent | `webhook_repository.py:17-21` |

In the change store only `ACTIVE#` guards are deleted (`change_store.py:27`); in the multi-repo store only superseded `CHILDATT` links (`multirepo_store.py:20-21`).

## 5. Queue and worker

![Data and messaging flow](diagrams/data-messaging-flow.png)

Source: [diagrams/data-messaging-flow.html](diagrams/data-messaging-flow.html)

### 5.1 Queue and message format

- SQS standard queue plus DLQ `<name>-dlq`; VisibilityTimeout 300, ReceiveMessageWaitTimeSeconds 20, RedrivePolicy `maxReceiveCount` 20 (`infra/floci/init/10-sqs.sh:1-58`).
- Message body is exactly `{"job_id": "<uuid>"}`. DynamoDB is authoritative; SQS says only "look at job <id>" (`persistence/dynamodb/job_queue.py:3-4`, `:98-110`).

### 5.2 Relay

See 4.6. Worker dispatcher task: relay every `JOB_RELAY_SECONDS` (30), sweep every `JOB_SWEEP_SECONDS` (300) (`application/jobs/worker.py:157-165`).

### 5.3 Claim, lease and heartbeat

- Receive: `MaxNumberOfMessages=1`, `WaitTimeSeconds=20`, `VisibilityTimeout` = lease (`job_queue.py:248-264`).
- Claim: conditional `UpdateItem` `attempts < max_attempts AND ((QUEUED AND available_at <= now) OR (RUNNING AND lease_expires_at < now))` sets `RUNNING`, `lease_owner`, `lease_expires_at`, `attempts + 1` (`job_queue.py:266-302`).
- Not claimable (`job_queue.py:304-357`): terminal job: delete message; `QUEUED` but not due: visibility until `available_at`; leased elsewhere: visibility = remaining lease; attempts exhausted and lease expired: `DEAD` `lease_expired_attempts_exhausted` and delete; invalid body or unknown job: left for the DLQ.
- Heartbeat: conditional on `RUNNING` + owner + lease not expired; extends the lease and SQS visibility; separate bounded clients, one attempt (`job_queue.py:388-412`; `composition.py:137-149`). The worker heartbeats every `JOB_HEARTBEAT_SECONDS` (60) with a margin of at most 5 s (a tenth of shorter leases); a lost lease cancels the handler (`worker.py:50-53`, `:353-404`).
- Concurrency: `MAX_CONCURRENT_JOBS` claim slots (`worker.py:120-130`).

### 5.4 Retries and failure

- `JobFailedError`: `DEAD` at once. Any other exception: retry with backoff `min(30 * 2^(attempts-1), 900)` seconds, raised to a handler's `retry_after_seconds` hint (`application/jobs/queue.py:29-46`; `worker.py:292-320`).
- Retry sets `QUEUED`, `available_at = now + delay`, removes the lease and reuses the same SQS message by setting its visibility to the delay (`job_queue.py:435-466`). With no attempts left the job becomes `DEAD`, goes to GSI3 `DEADHOOK` and its message is deleted (`job_queue.py:467-488`).
- Unknown kind: `DEAD` `no_handler` (`worker.py:222-228`).
- This budget is the job's. It is not `AGENT_MAX_REPAIR_CYCLES`, not `LLM_MAX_RETRIES`, and not the structured-output retry limit. Workflow steps opt into it by raising `JobRetryableError` (`TransientStepError`, `DeliveryOutcomeUnknownError`, `FailureReportError`). A `JobFailedError` is `DEAD` at once. Which exceptions count as transient is `orchestration/transient.py`. The dead-hook outcomes are in 5.7 and [HLD.md section 6.2](HLD.md#62-refusal-retry-and-failure-paths).

### 5.5 DLQ

Messages reach the DLQ only through `maxReceiveCount` (malformed body, unknown job, or a valid job's message received 20 times). Attempt counting is in DynamoDB (`JOB_MAX_ATTEMPTS`, default 3), not the receive count. A non-terminal job whose message went to the DLQ stays in GSI3 `SWEEP` and is re-sent by the sweep. There is no automatic redrive; `ai-code-change jobs dlq` only peeks (`cli/operations.py:56-61`, `:256-271`).

### 5.6 Job kinds

| Kind | Producer | Dedupe key | Handler | Dead hook |
|---|---|---|---|---|
| `code_change.intake` | webhook Lambda transaction | `code_change.intake:<rid>` | `IntakeHandler` (`orchestration/intake.py:58-135`) | `IntakeHandler.on_dead` (`intake.py:137-181`) |
| `code_change.resume` | CLI `changes approve` / `reject` | `code_change.resume:<aid>:<approval_id>` (`cli/operations.py:216-220`) | `ResumeHandler` (`intake.py:305-382`) | `AttemptRecovery.resume_dead` (`orchestration/dead_jobs.py:111`) |
| `code_change.child` | `Coordinator.advance` | `code_change.child:<cid>:<runs>` (`application/multirepo/coordinator.py:313-316`) | `ChildHandler` (`intake.py:243-284`) | `AttemptRecovery.child_dead` (`composition.py:655`) |
| `code_change.revise` (ADR-022) | webhook Lambda transaction | `code_change.revise:<revision_id>` | `ReviseHandler` (`orchestration/revision.py`) | `ReviseHandler.on_dead`: ends a started attempt through `AttemptRecovery`, else `REVISION_REJECTED` `revision_job_failed` with a reply |
| `code_change.parent_report` | `Coordinator.report` | `code_change.parent_report:<pid>:<round>` (`coordinator.py:384-387`) | `ParentReportHandler` (`intake.py:287-302`) | `parent_report_dead` -> `settle_report` (`composition.py:667-677`) |

### 5.7 Dead hooks and maintenance

- Maintenance runs on the sweep cadence with a 60 s budget (`worker.py:167-180`, `:204-211`):
  - **Dead hooks:** `dead_pending` from GSI3 `DEADHOOK`, claim window 300 s, at most 5 hook failures per job, then abandoned (`job_queue.py:63-67`, `:580-663`).
  - **Periodic `jira_report_retry`:** `DurableJiraReporter.retry_due` (`composition.py`).
  - **Periodic `workspace_reaper`:** removes stale workspaces (7.7).
- An attempt that died in `DELIVERING` is reported as delivered when its latest delivery result says the pull request was created; otherwise it becomes `FAILED` `delivery_outcome_unknown` (see [../aws/DYNAMODB-DATA-MODEL.md](../aws/DYNAMODB-DATA-MODEL.md)).

### 5.8 Graceful shutdown

`worker.py:21-26`, `:100`, `:132-151`, `:257-272`, `:334-339`; `cli/operations.py:104-164`; `job_queue.py:528-576`:

1. First SIGINT/SIGTERM: stop claiming; a running handler gets `shutdown_grace_seconds=30`, then is cancelled; its lease is released with the attempt refunded (at most `MAX_SHUTDOWN_REFUNDS=3` per job, counted in `shutdown_refunds`). A release keeps the job `RUNNING` with an expired lease, so the next claim takes it. Jobs claimed during the stop are given back refunded.
2. Second signal: force cancel.
3. Third signal or `SHUTDOWN_DEADLINE_SECONDS=90`: `os._exit(130)`.
4. On exit the CLI prints the session cost summary (`cli/operations.py:125-126`).

## 6. Agent orchestration

![Agent orchestration](diagrams/agent-orchestration.png)

Source: [diagrams/agent-orchestration.html](diagrams/agent-orchestration.html)

### 6.1 LangGraph workflow graph

One `StateGraph(WorkflowState)`, compiled with the checkpointer, name `code-change-workflow` (`orchestration/langgraph/graph.py:18-45`).

State: `{attempt_id: str, status?: str, feedback?: str | None, failure_code?: str | None}`. Only ids and codes; DynamoDB and artifacts are the source of truth (`orchestration/langgraph/state.py:1-11`).

| Edge | Condition | Evidence |
|---|---|---|
| `START -> prepare` | always | `graph.py:33` |
| `prepare -> plan` | status `PLANNING`, else `cleanup` | `graph.py:34` |
| `plan -> plan_gate` | status `AWAITING_PLAN_APPROVAL`, else `cleanup` | `graph.py:35-37` |
| `plan_gate -> implement` | `PLAN_APPROVED`, else `cleanup` | `graph.py:38` |
| `implement -> validate` | `VALIDATING`, else `cleanup` | `graph.py:39` |
| `validate -> implement` | `IMPLEMENTING` (repair) | `graph.py:40`; `routing.py:17-23` |
| `validate -> final_gate` | `AWAITING_FINAL_APPROVAL` | same |
| `validate -> cleanup` | otherwise | same |
| `final_gate -> deliver` | `FINAL_APPROVED`, else `cleanup` | `graph.py:41` |
| `deliver -> report` | `REPORTING`, else `cleanup` | `graph.py:42` |
| `report -> cleanup` | always | `graph.py:43` |
| `cleanup -> END` | always | `graph.py:44` |

Nodes are thin adapters over `WorkflowSteps` (`orchestration/langgraph/nodes.py:1-65`). Gate nodes call `steps.gate`: approved returns `<GATE>_APPROVED`, rejected returns `REJECTED`, pending calls `interrupt({"attempt_id", "awaiting": gate})`. The resume value is only a wake-up; the decision is re-read from DynamoDB (`nodes.py:34-55`).

Runner (`orchestration/langgraph/runner.py:11-42`): thread `attempt:<aid>`; `start` resumes an existing thread instead of running twice; `resume` sends `Command(resume=True)` and raises `CheckpointExpiredError` (`checkpoint_expired`) on an empty thread.

### 6.2 Steps (`orchestration/steps.py`)

| Step | Behaviour | Evidence |
|---|---|---|
| prepare | `PENDING -> PREPARING`; the profile toolchain needs an image and no network/INSTALL commands, else `BLOCKED` (`no_execution_image_for_toolchain`, `dependency_preparation_requires_network`); pin the baseline commit; `-> PLANNING` | `:289-296`, `:502-522` |
| plan | read-only workspace and sandbox; with "Add tests" only (`needs_packages`), discover dependencies and inventory the repository (7.5; log `repository_dependencies_discovered`, or `repository_dependencies_refused` with the inventory counts and codes, and `BLOCKED`; packages that cannot be obtained do not block: `dependency_unavailable` is stored and no test runs, 7.4.7); `agent.plan` (fresh thread); complete plan scope; store `repository_dependencies` (when discovered) and `implementation_plan`; clarification needed: `FAILED` `story_needs_clarification`; record plan hash; `-> AWAITING_PLAN_APPROVAL` | `CodeChangeSteps.plan` |
| gate | valid approval for the current hash: approved, unless it is a `policy:automatic` FINAL approval while `manual_final_approval` is set; rejected or terminal: rejected; automatic mode calls `_decide_automatically` except for FINAL when that flag is set; otherwise pending | `CodeChangeSteps.gate` |
| implement | `-> IMPLEMENTING` (domain re-checks approval); with "Add tests", the dependency bundle and `dependency_lock`; if the packages cannot be obtained, a `dependency_unavailable` artifact instead and the run continues without tests (7.4.7); writable workspace; `agent.implement`; disk check; changeset extracted from baseline vs work manifests; store `implementation_report`, `changeset`; `-> VALIDATING` | `:669-741` |
| validate | `ValidationEngine` with a fresh baseline (Git host retries 2 s, 8 s); store `validation_report`; a report that did not pass is routed by `_not_passed` (section 7.4.3): infrastructure (`BLOCKED` `validation_infrastructure_unavailable`), a workspace limit (`BLOCKED` with the limit code), `command_not_found` (`BLOCKED` `validation_command_not_found`), any other `BLOCKED` decision (`BLOCKED` with its first blocking reason code), all without a repair cycle; a `FAILED` decision goes to `_repair_or_fail`: an actionable failure with cycles left (`AGENT_MAX_REPAIR_CYCLES`, first cycle included): `-> IMPLEMENTING` with repair feedback and `RepairEvidence` (`orchestration/repair.py`); the same failure fingerprint and the same changeset as the previous cycle: `FAILED` `repair_no_progress`; no cycle left or nothing actionable: `FAILED` `validation_failed`; pass: `delivery_manifest`, record its hash, `-> AWAITING_FINAL_APPROVAL`. A `dependency_*` policy failure in any step ends the attempt `BLOCKED` (`_fail`) | `CodeChangeSteps.validate`, `_not_passed`, `_repair_or_fail` |
| deliver | while `AWAITING_FINAL_APPROVAL`, `_final_publish_blocked` returns before `DELIVERING` and before `_publish` when the override is on and the latest FINAL approval is missing or `policy:automatic`; if already `DELIVERING` and that check fails: `FAILED` `manual_final_approval_required` and `_publish` does not run; else publish and store `delivery_result`; `PULL_REQUEST_CREATED -> REPORTING`; `DELIVERY_OUTCOME_UNKNOWN` raises `DeliveryOutcomeUnknownError` (attempt stays `DELIVERING`, job retried); GitHub transient read codes raise `TransientStepError`; any other receipt fails the attempt | `CodeChangeSteps.deliver`, `_publish` |
| report | Jira text with branch, draft PR URL, each validation command's outcome; `-> COMPLETED` | `:972-1007` |
| cleanup | a terminal, non-`COMPLETED` attempt is reported once | `:1009-1019` |

Automatic gate policy reasons (`steps.py:606-655`):

- PLAN: dependency policy error, `plan_exceeds_changed_file_limit`, `plan_path_invalid`, `plan_touches_protected_path`, `profile_defines_no_test_command` (only with "Add tests"), `plan_violates_task_option` (only without it).
- FINAL: `independent_validation_not_passed`, `manifest_plan_mismatch`, `tests_not_executed_and_passed` (no test command, or a test command whose outcome is not `PASSED`; a run that exited 0 without executing a test is `BLOCKED`), and the delivery eligibility refusals. A `NOT_VALIDATED` report (no tests asked for, 7.4.7) skips the first and third and is judged by eligibility alone.
- Publishing (`_publish`) refuses a manifest whose validation report is not eligible, that is did not pass and is not an eligible `NOT_VALIDATED` report (`FAILED` `validation_not_passed`, no GitHub write), for a revision too; a manual FINAL approval cannot override it, and a report that did not pass never gets a manifest to approve.

An automatic decision stores an `automatic_decision` artifact and an approval with actor `policy:automatic` (`steps.py:572-604`).

### 6.2.1 Review revision job (`code_change.revise`, ADR-022)

`ReviseHandler` (`orchestration/revision.py`): load the revision record (terminal: return; an attempt carrying this `revision_id` that the record does not name yet is adopted; `attempt_id` set: resume that attempt and mirror its outcome) -> request (no repository: `revision_multirepo_unsupported`) -> `get_comment` REST re-read (404/403: `revision_comment_unavailable`; retryable Jira errors retry the job; others fail it) -> author is the platform account (`get_current_account_id`) or the text carries the report marker: `revision_comment_from_bot` (silent) -> author not the webhook's author, or neither the issue's current reporter nor assignee (`get_issue` over REST, ruling R13): `revision_not_authorized` (a reply naming no account) -> `restricted` visibility: `revision_comment_restricted` -> `created` or `updated` missing: job fails `jira_response_invalid` -> `updated` != `created`: `revision_comment_edited` -> `parse_revise` (`revision_command_invalid`) -> any other active attempt: `revision_already_running` -> newest COMPLETED attempt with a full PR pointer (none: `revision_pr_missing`) -> live PR state (transient codes retry; others `revision_github_access_failed`; closed/merged `revision_pr_closed`; branch, repository, base or head differs from the pointer: `pr_head_changed`, AWAITING_HUMAN_INTERVENTION) -> own existing reservation, else (after releasing reservations of finished revisions that never started) lowest free slot 1..`AGENT_MAX_REVIEW_REVISIONS` (held by an unfinished revision: `revision_already_running`; all used: REVISION_LIMIT_REACHED) -> REVISION_QUEUED (number, feedback, parent) -> `start_attempt(revision=RevisionLink)` (base_commit_sha = PR head, so `prepare` does not pin; an active attempt raises; under the request lock the parent must still be the newest delivered attempt with that head, else `revision_parent_stale` before any model run) -> REVISION_RUNNING (attempt id) -> `WorkflowRunner.start`. Steps for a revision attempt: `_story` adds `review_feedback`/`revision_number` (`prompts._review_block`, untrusted frame), implement/validate mirror REVISION_RUNNING/VALIDATING, `_manifest` uses `pr_branch` and a commit message naming the revision, immediately before `agent.plan` and every `agent.implement` `_revision_agent_start` calls `revision_check` and then `RevisionStore.start_slot` (false: `revision_reservation_lost`), `_publish` calls `revision_check` again (`ReviseHandler.precheck`: comment author/reporter-or-assignee/edited/restricted/command, feedback equal to the stored text, and PR open/branch/head = the attempt's baseline; a refusal fails the attempt with that code; transient errors retry the job; no check wired: `revision_check_unavailable`), then `update_existing_branch` (never `publish`), `report`/`cleanup` post `revision-<id>-result` (a failure text that says the feedback was NOT applied) and set REVISION_DELIVERED, REVISION_FAILED or AWAITING_HUMAN_INTERVENTION (`pr_head_changed`); an undelivered one first calls `release_slot` (a no-op once started) and only then ends the record, and the report adds "No revision slot was used." when `slot_released_at` is set. Refusals release any reservation before the terminal transition and post `revision-<id>-rejected` (except the bot's own comment, silent).

### 6.3 Approvals

- `CodeChangeService.decide` binds a decision to the exact artifact hash; a rejection makes the attempt `REJECTED` at once; a `code_change.resume` job is enqueued (`application/changes/service.py:246-273`; `cli/operations.py:210-223`).
- Domain invariants: `IMPLEMENTING` from the plan gate requires a valid PLAN approval for the current plan hash; `DELIVERING` requires a valid FINAL approval; repair budget enforced (`repair_budget_exhausted`), and the repair transition records the cycle's `RepairEvidence` (`repair_fingerprint`, `repair_changeset_sha256`, `repair_note`); `record_usage` adds a phase run's `model_call_count` / `tool_call_count` (refused on a terminal attempt); `FAILED`/`BLOCKED` require a `failure_code` (`domain/changes/models.py:121-165`).
- Actor pattern `[a-z]{2,16}:...`. CLI actor stays `cli:<os user>` (`cli/operations.py` `_actor`). `caller_identity` is a separate optional field: the STS Arn, or `unverified:<os user>` in development and test when STS fails. `actor_verified` is true only when `caller_identity` starts with `arn:`. Staging and production raise `ApproverIdentityError` and write nothing when STS fails (`_approver`). `AwsClients.sts` uses the same session, region and `endpoint_url` as the other clients (`integrations/aws/clients.py`, `integrations/aws/identity.py` `caller_arn`). Delivery does not require `actor_verified`. When `APPROVAL_SIGNING_KEY` is configured, a DynamoDB writer without that key cannot forge a seal `authorize_delivery` accepts (F1).

### 6.4 The Deep Agent

- One agent built with `create_deep_agent` (`deepagents>=0.7.41`, `pyproject.toml:18`; `agents/coding/agent.py:160-171`). The implicit general-purpose subagent (`task`) is disabled through a `HarnessProfile` (`agent.py:66-72`).
- Phases (`agent.py:3-8`, `:137-170`):

| Phase | Sandbox | Output schema | Notes |
|---|---|---|---|
| PLANNING | read-only | `ImplementationPlan` | `PLANNING_SYSTEM` prompt |
| IMPLEMENTATION | writable | `ImplementationReport` | `TodoListMiddleware`; a repair run is an implementation run with validation feedback (`steps.py:705-715`) |

- Backend: `CompositeBackend(default=DockerSandbox)` with `/large_tool_results/` and `/conversation_history/` routed to `StateBackend` (`agent.py:60-63`, `:141-143`).
- Tools: SDK built-ins (`ls`, `read_file`, `write_file`, `edit_file`, `delete`, `glob`, `grep`, `execute`, and `write_todos` in the implementation phase; no `task`) on the sandbox backend (`agent.py:10-14`); harness tools `fetch_reference` (when the allow-list is non-empty) and `search_docs` (when `REFERENCE_SEARCH_ENABLED` and the provider is `anthropic` with a key; Anthropic server tool `web_search_20250305` restricted to allow-listed hosts) (`composition.py:359-418`; `agents/coding/tools.py:94`, `:146`; `integrations/web/search.py:1-37`). No Git, GitHub or Jira tools. An issue that names a website also gets the browser tools in the same agent (`agents/coding/browser_tools.py`; `BROWSER_ENABLED`).
- Issue attachments (ADR-017): `CodeChangeSteps._story` calls `AttachmentCollector.collect` (`application/attachments/collector.py`) when `JIRA_ATTACHMENTS_ENABLED`. Here is what the collector does:
  - It takes `JiraIssue.attachments` (from the `attachment` field, mapped by `integrations/jira/mapper.py:map_attachments`) and applies the `domain/attachments.py` rules. The rules cover the allowlist, extension, size, total and count before download, and the size, signature and structure after it.
  - It downloads with `JiraCloudIssueReader.get_attachment_content` (`/rest/api/3/attachment/content/{id}?redirect=false` through `JiraHttpClient.get_bytes`).
  - It stores `jira_attachment` (verbatim) and `jira_attachments` (manifest) artifacts. A later phase of the same attempt reuses the manifest and checks each file's SHA-256 and size; a missing or mismatching blob is fetched again once and a new manifest supersedes the old one.
  - Budgets (count, raw total, 5 PDFs, the provider's serialized request size `Limits.request_bytes`, and half of `LLM_CONTEXT_TOKENS` as estimated tokens `Limits.context_tokens`) are spent on unique files only: duplicates (same SHA-256) are skipped with `also_attached_as` provenance on the kept record, and downloads are capped at twice the count limit. Encrypted or truncated PDFs are skipped (`encrypted_pdf`, `corrupt`).
  - It fills `StoryContext.attachments` and `unavailable_attachments`.
  - `CodingAgent._run` sends `task_message(task, attachments)`: the text, then standard `image` and `file` blocks. Without attachments the message is the plain text, as before. Before the first call (and the retry after a drop) the message's JSON size is checked against `PROVIDER_REQUEST_LIMITS[CodingAgentConfig.provider]` (`attachments_exceed_request_limit`, terminal); a provider 413/too-large error maps to the same code and is never probed or dropped. A dropped (provider-refused) attachment is reported through `StoryContext.on_attachments_rejected` -> `AttachmentCollector.record_rejected`, which moves it to the manifest's skipped notes (`rejected_by_model_provider`), so the Jira report names it.
  - `CodingAgent.build` gives the Deep Agents summarisation (built with `create_summarization_middleware`, replacing the SDK default by name) the attachment-aware counter `agents/coding/token_estimate.py` (PDF = pages x 4,600 tokens, pages counted also inside FlateDecode object streams with capped inflation; images by header dimensions; memo keyed by digest), and `ContextEditingMiddleware` the same counter without the issue's attachments. `AttachmentGuard` (inner middleware) checks every outgoing request's size against the provider limit (`attachments_exceed_request_limit`, largest block logged) and records when summarisation evicts the attachment message (risk/note line). After a probe-and-drop the retry prompt is rebuilt without the dropped files, which are recorded before the retry. Manifests carry an increasing `revision`; an unreadable manifest takes the refetch path.
  - Transient download or storage errors fail the phase for a job retry. Permanent per-file problems become notes that the prompt lists. A model other than Claude gets the note `model_lacks_multimodal_input`.
- `fetch_reference`: HTTPS only, exact allow-listed hosts from `config/reference_sources.yaml`, public IPs only, redirects re-checked, GET only, size cap (`integrations/web/fetcher.py:1-21`).
- Middleware: `ContextEditingMiddleware` (`ClearToolUsesEdit`, trigger `LLM_CONTEXT_TOKENS // 2`, keep 5), `BoundStructuredOutputRetries` (limit 3), `ModelCallLimitMiddleware` (run limit `DEEP_AGENT_MAX_MODEL_CALLS`, exit `error`) (`agent.py:144-157`).
- Limits per phase: `DEEP_AGENT_RECURSION_LIMIT` (250), wall clock `DEEP_AGENT_RUN_TIMEOUT_SECONDS` (5400) through `asyncio.timeout` (`agent.py:175-201`). Tool calls per run: `ToolCallLimitMiddleware(run_limit=AGENT_MAX_TOOL_CALLS_PER_RUN, exit_behavior="error")`; `RunUsageCounter` counts the model calls that reach the provider and the tool calls that execute, read by the step through `CodingAgent.run_usage(thread_id)` and added to the attempt (`record_agent_usage`, best effort, also after a failed run). Error codes: `agent_cost_budget_exceeded`, `agent_model_call_limit`, `agent_tool_call_limit`, `agent_recursion_limit` (`GraphRecursionError`), `agent_run_timeout`, `agent_output_invalid` (`agent.py`). All are terminal for the attempt: no job retry, no repair cycle.

### 6.5 Model providers

| `LLM_PROVIDER` | Class | Where | Requires |
|---|---|---|---|
| `anthropic` (default) | `ChatAnthropic` | development and test only | `LLM_MODEL`, `ANTHROPIC_API_KEY` |
| `bedrock` | `ChatBedrockConverse` | required in staging and production; locally optionally through the Floci Bedrock proxy (`BEDROCK_ENDPOINT_URL`, dummy credentials, development/test only) | `LLM_MODEL`, `BEDROCK_REGION` |

Evidence: `providers/llm/factory.py:47-99`; `core/config.py:133`, `:384-387`, `:429-453`. Optional client-side pacing with `InMemoryRateLimiter` (`LLM_REQUESTS_PER_MINUTE`) (`factory.py:39-43`).

Optional fallback (`LLM_FALLBACK_MODEL`, same provider): `composition.build_fallback_model` builds it with the same factory and refuses an unpriced id at start; `CodingAgent.build` adds LangChain's `ModelFallbackMiddleware` after the two call limits and before `RunUsageCounter`. A failed call to `LLM_MODEL` is retried once on the fallback within the same model step, so `DEEP_AGENT_MAX_MODEL_CALLS` bounds the fallback calls too, and `BudgetGuard` and the ledger see every attempt. Summarisation is outside it and uses `LLM_MODEL` only. It is the same agent with the same tools.

### 6.6 Cost ledger and budget

- `UsageCallbackHandler` captures every model call (`on_llm_end`/`on_llm_error`) and persists it to DynamoDB as an attempt copy and a session copy, guarded by `LLMCALL#` and `LLMMSG#` (`application/costs/usage.py:136-216`; `persistence/dynamodb/usage_store.py:1-22`).
- Built-in prices for `claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5` (`PRICING_VERSION` `anthropic-api-2026-11-25`); Bedrock ids map to the base model; `LLM_PRICING_FILE` overrides (`application/costs/pricing.py:29-30`, `:101-127`). The ledger provider is `bedrock-floci` for the local proxy (`core/config.py:482-488`). An unpriced model logs a warning and costs are "unknown" (`composition.py:538-544`).
- `BudgetGuard` raises `BudgetExceededError` (`agent_cost_budget_exceeded`) before the next model call once priced spend reaches `LLM_MAX_COST_PER_PHASE_USD` (2.0); web searches count against the budget and are refused when it is spent (`usage.py:226-249`, `:288-314`, `:345-346`).
- `CostReporter` wraps `runner.start`/`resume` and prints per-attempt reports and a session summary recomputed from the ledger (`composition.py:460-486`, `:624`, `:637-640`). See [../LLM-COST-TRACKING.md](../LLM-COST-TRACKING.md).

### 6.7 Tracing

ACCA sets up no tracing. Observability will use AWS services; none is built yet.

## 7. Docker execution

![Docker execution security](diagrams/docker-execution-security.png)

Source: [diagrams/docker-execution-security.html](diagrams/docker-execution-security.html)

### 7.1 Image

One execution image for toolchain `python` = `WORKSPACE_IMAGE` (`composition.py:421-424`). `docker/execution/Dockerfile`: `python:3.12-slim` pinned by digest; `pip install --require-hashes` of pytest, ruff, mypy, fastapi, uvicorn, pydantic, httpx; network only at build time (`docker/execution/Dockerfile:1-26`). Containers run with `--pull never` (`execution/docker/sandbox.py:96-97`; `execution/docker/runtime.py:534-535`).

### 7.2 Agent sandbox (one per phase)

`docker run --detach ... sleep <lifetime>` (`execution/docker/sandbox.py:85-137`):

| Flag | Value |
|---|---|
| `--network` | `none` |
| `--read-only` | root filesystem read-only |
| `--cap-drop` | `ALL` |
| `--security-opt` | `no-new-privileges` |
| `--pids-limit` | `WORKSPACE_PIDS_LIMIT` (256) |
| `--memory` / `--memory-swap` | `WORKSPACE_MEMORY_LIMIT_MB` (2048m) |
| `--cpus` | `WORKSPACE_CPU_LIMIT` (1.0) |
| `--ulimit` | `nofile=1024:1024`, `fsize=WORKSPACE_MAX_FILE_MB` |
| `--user` | worker uid:gid (uid 0 refused) |
| `--tmpfs` | `/tmp:rw,nosuid,nodev,size=256m` |
| mounts | workspace copy at `/workspace` (`readonly` in planning); optional dependency bundle read-only at `/opt/deps` |
| env / labels | fixed environment only; labels `aica.*` |

Default seccomp, no Docker socket, no host paths, no credentials (`sandbox.py:7-13`). Labels also include `aica.root=<hash of WORKSPACE_ROOT>` (orphan reaping). `--ulimit fsize` is `WORKSPACE_MAX_FILE_MB` (capped at `WORKSPACE_DISK_LIMIT_MB`). Commands run through `docker exec` under `timeout -s KILL`. After each command, when no other command is in flight, every process of the container except init and the keeper (`sleep`, whose pid is read once at start) is killed. The workspace is measured by `execution/docker/workspace_monitor.py` (7.7) for the sandbox's whole life and once more after each command.

### 7.3 Workspace baseline (no git clone)

`integrations/github/baseline.py:1-22`, `:357-445`:

1. Re-read `GET /repositories/<id>` (identity, access); pin `git/ref/heads/<default_branch>`; verify `git/commits`; read `git/trees?recursive=1`.
2. `tarball/<sha>` redirects to `codeload.github.com`, fetched without the token and parsed in memory.
3. Every member is verified against the tree; limits 5,000 files, 1 MiB per file, 50 MiB total; symlinks and submodules refused.
4. The runtime copies files into `baseline` and `work` directories under `WORKSPACE_ROOT` (mode 0700) (`execution/docker/runtime.py:171-250`). Earlier workspaces of the same attempt are destroyed first (`orchestration/steps.py:459`).

### 7.4 Validation

Tests are opt-in (7.4.7): unless the issue ticked "Add tests", no profile command runs and the changed `.py` files are only compiled. What this section says about running tests applies to attempts that asked for them.

`ValidationEngine` (`validation/engine.py`) rebuilds a fresh workspace from the baseline, applies the changeset, proves tree = baseline + changes, runs the profile commands in new containers (`docker run --rm`, same hardening, `--tmpfs /tmp:rw,noexec,nosuid,size=64m`), checks protected paths, test-harness control files and secrets (`validation/rules.py`; `validation/security_scanner.py`) and decides. Static checks run before any command. A static failure skips command execution.

`is_test_harness_control` matches the file name, lowercased, at any depth: `conftest.py`, `pytest.ini`, `pytest.toml`, `tox.ini`, `setup.cfg`, `pyproject.toml`, `noxfile.py`. These names are not in `is_protected`, so a plan may list them. `test_harness_controls` fails when a changed path is one of those names and that exact path is not in `plan.changes` or `plan.tests`. The check detail is `test_harness_control_unapproved: <paths>`. `CheckKind.TEST_HARNESS` is `test_harness`. Listing `tests/conftest.py` does not approve `tests/unit/conftest.py`. `plan_scope` allows a test file when its path equals a `plan.tests` entry or the entry's leading path (`tests/test_x.py: what it covers`, from `plan_test_path`; never for delete, traversal, absolute, protected or negated entries), and `complete_plan_scope` adds such a leading test-module path to `changes`. `complete_plan_scope` can add a path that the plan text says changes when the path is not `is_protected`. A harness file is not protected, so a plan that names one can pick it up before approval; the approved plan then lists it and this check allows it.

Commands come only from the platform `CommandPolicy` (python toolchain; kinds test, build, lint, format_check, install; allowed env `CI`, `PYTHONHASHSEED`, `TZ`, `LANG`) (`domain/repositories/command_policy.py`).

#### 7.4.1 Pytest plugins

One function, `execution/docker/pytest_env.py::pytest_env`, builds the pytest environment of both the agent sandbox (`sandbox.py`) and validation containers (`runtime.py::_container_env`, for `pytest`, `py.test` and `python* -m pytest`), applied after the profile environment so a profile cannot change it:

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`: an installed wheel never registers a plugin by itself.
- `PYTEST_ADDOPTS=-p no:cacheprovider --color=no --tb=short` (colour codes would hide the summary, and a repository's `--tb=no` or `--tb=line` the failure reports, from classification; classification also strips ANSI sequences), plus `-p <entry>` in this fixed order for each platform allow-listed plugin: `pytest-asyncio` (`-p asyncio`), `anyio` (`-p anyio`), `pytest-cov` (`-p pytest_cov`). pytest-asyncio comes first: anyio's plugin imports the standard library `asyncio`, and a later `-p asyncio` warns "Module already imported so cannot be rewritten", which `filterwarnings = error` turns into a failed run. A plugin is loaded only when the verified dependency bundle contains that distribution's `dist-info` declaring exactly that `pytest11` entry for the allow-listed module (once in the whole bundle). No bundle: no plugin flag. Unreadable bundle metadata: no plugin at all.
- A plugin is skipped when the repository already loads it by module name: the module string appears in the workspace root `pytest.toml`, `.pytest.toml`, `pytest.ini`, `.pytest.ini`, `pyproject.toml`, `tox.ini`, `setup.cfg`, `conftest.py` or `tests/conftest.py` (bounded reads, no symlinks; an unreadable file counts as not mentioned).
- `-o asyncio_default_fixture_loop_scope=function` only when the platform loads pytest-asyncio >= 0.24 and none of the files above mentions `asyncio_default_fixture_loop_scope` (a repository setting is never overridden). Without it pytest-asyncio warns at start-up, which `filterwarnings = error` turns into exit 3.
- `COVERAGE_FILE=/tmp/.coverage` when pytest-cov is in the bundle.
- Other commands get `PYTEST_ADDOPTS=-p no:cacheprovider --color=no --tb=short` only. A profile cannot pass `-p`: the command policy refuses the flag, and `PYTEST_ADDOPTS` is not an allowed profile variable. This repository's own `uv run pytest` is not a sandbox command.

Limits: the sandbox environment is fixed when the sandbox starts, so a module-form load the agent adds during that implementation run (for example `pytest_plugins = ["pytest_asyncio.plugin"]` in `conftest.py`) can make pytest in that sandbox abort while validation, computed from the final tree, skips the flag. Detection reads only the files listed above: a module-form load elsewhere (a nested `conftest.py`, `pytest_plugins` in a test module, a subdirectory configuration) still registers the plugin twice and ends `BLOCKED` `pytest_plugin_conflict`. A plugin present only in the image, not in the bundle, is not loaded. pytest-cov is exercised against real metadata in a subprocess but not in the real execution image (its native extension); pytest-asyncio is exercised in the image (`tests/integration/test_pytest_plugins_docker.py`).

#### 7.4.2 Outcomes and aggregation

Classification is deterministic code (`validation/classification.py::classify`), never a model; command output is untrusted, and every pattern can only move a result toward `BLOCKED` or `FAILED`. Exit 0 is necessary but not sufficient: a pytest test command is `PASSED` only with verified platform-captured evidence (7.4.5); its printed summary is never evidence of a pass. ANSI sequences are stripped first. Every pattern is linear in its input: the summary line and usage errors are read from the last 64 KiB, the failure and error reports are walked line by line (output is at most 256 KiB per stream).

pytest evidence: the summary is pytest's last summary line (`N passed, M failed ... in Xs`, `N tests collected`, `no tests ran`). A failure or error report is one `____ title ____` block under `FAILURES` or `ERRORS`, read up to its first `Captured ...` block (printed text is never evidence). A failing run is `BLOCKED` only when the number of reports equals the summary's failed + error count and each report is explained by the same blocking cause: the body line "async def functions are not natively supported." or "'<mark>' not found in `markers` configuration option" for a plugin mark (`django_db`, `asyncio`, `anyio`, `trio`, `timeout`, `flaky`) with no `E` line (`pytest_plugin_unavailable`); or every `E` line `fixture '<name>' not found` for a plugin fixture (`mocker`, `httpx_mock`, `requests_mock`, `benchmark`, `freezer`) that no changed file defines (`def <name>(`) (`pytest_plugin_unavailable`); or every `E` line `ModuleNotFoundError: No module named '<m>'` for a third-party `<m>` (`missing_python_module`). Anything else, a count that does not match, or no summary is `FAILED`. A module is first-party when its top-level name is a `<name>.py` or `<name>/` at the repository root, in `src/` or `lib/`, or in a directory holding a changed file or a test file; a directory of that name deeper in the tree does not count. A traceback "names a changed file" when it has a frame `File ".../<path>", line N` or `<path>:N:` for a `.py` file the change created or modified.

| Outcome | Meaning | Repair |
|---|---|---|
| `PASSED` | ran and proved the check | none needed |
| `FAILED` | ran and found a defect the change can fix | eligible (the only outcome with `repair_eligible=true`) |
| `BLOCKED` | could not run to a verdict (environment, runtime, policy, missing runner, plugin or third-party module, configuration the change did not touch, nothing collected); never a verdict on the change; needs `reason_code` | never |
| `SKIPPED` | did not run; needs a reason code or detail; never a pass | never |

`CommandRecord` keeps `status` (execution: `PASSED`, `FAILED`, `TIMED_OUT`, `BLOCKED`, `ERROR`) and `reason` (runtime code) and adds `outcome`, `reason_code`, `repair_eligible` and `required` (default true; every profile command is required today). Every record carries its `outcome`. `CheckRecord` adds `reason_code`; `mandatory` checks decide, the non-mandatory `acceptance_evidence` is `INFO` only.

Aggregation (`validation/decision.py`): `required_tests` and `commands` are `FAILED` if any required command `FAILED`, else `BLOCKED` (first blocking reason code) if any did not pass, else `PASSED`; no test command is `BLOCKED` `profile_defines_no_test_command`, and test commands that are all optional are `BLOCKED` `no_required_test_command` (an optional command never passes vacuously). The decision is `FAILED` if any mandatory check `FAILED`, else `BLOCKED` if any mandatory check is `BLOCKED` or `SKIPPED` (a mandatory check is never silently skipped), else `PASSED`; no checks at all is `BLOCKED` `no_checks_recorded`. There is no overall `SKIPPED`. Only `PASSED` makes `report.passed` true.

| Reason code | Outcome | When |
|---|---|---|
| `tests_failed` | FAILED | pytest exit 1 with any failure or error not explained by a blocking cause (see above) |
| `command_failed` | FAILED | a non-pytest command (ruff, mypy) exited non-zero |
| `command_timeout` | FAILED | the profile's per-command timeout (deliberately repairable: the change is the usual cause) |
| `tests_collection_error` | FAILED | exit 2 with any collection error other than a missing third-party module or plugin mark (syntax error, first-party import); exit 4 `ImportError while loading conftest` not explained by a missing third-party module |
| `tests_internal_error` | FAILED | exit 3, or an exit 4 crash, whose traceback names a file the change created or modified |
| `test_configuration_invalid` | FAILED | exit 4 (other than a missing plugin) when the change touched a test-harness control file |
| `changeset_tests_not_collected` | FAILED | exit 5 when the change added, modified or deleted a test file or touched harness configuration |
| `no_tests_executed` | BLOCKED | exit 0 and the platform evidence shows no passed test: only skipped, xfailed, xpassed or deselected, a collect-only or setup-only session, or tests without a call phase |
| `test_result_missing` | BLOCKED | exit 0 without a platform result frame (the process ended early, e.g. `os._exit(0)`, `--help`, or the plugin was disabled) |
| `test_result_invalid` | BLOCKED | exit 0 with a frame that is not exactly one well-formed frame of this execution (another nonce, duplicate, wrong digest, length or protocol, strict schema violation, oversized) |
| `test_result_inconsistent` | BLOCKED | exit 0 but the frame disagrees: its exit code or exit status is not 0, failures or errors are counted, or collected tests lack a final outcome |
| `tests_interrupted` | BLOCKED | exit 0 but the session was interrupted, stopped early or never finished (`pytest.exit(returncode=0)`) |
| `changeset_tests_not_executed` | BLOCKED | exit 0 but none of the change's own tests passed in any required test command (skipped, xfailed, deselected, outside `testpaths`, not collected); judged once over all of them |
| `test_selection_changed` | BLOCKED | exit 0, the change can alter pytest's selection (a configuration file pytest reads, a `conftest.py`, `setup.py`, a `pytest_plugins` module, an added hook) or the run forces the check, and an existing test is hidden or that cannot be checked (detail `test_files_dropped`, `test_ids_dropped`, `deselection_increased`, `collection_error_dropped`, `selection_unverifiable`; 7.4.5) |
| `baseline_collection_failed` | BLOCKED | check `rebuild_integrity`: the baseline collect-only run timed out or could not run (detail: the runtime code) |
| `test_result_unsupported_runner` | BLOCKED | the test command is not pytest, or a plugin whose results cannot be attributed (pytest-xdist, pytest-rerunfailures, flaky) is active |
| `test_evidence_tamper_risk` | BLOCKED | check `test_evidence_integrity`: a line the change adds to a `.py` file can manipulate results (7.4.5) |
| `no_required_test_command` | BLOCKED | every test command of the profile is optional |
| `source_change_unvalidated` | BLOCKED | check `source_coverage`: the required tests passed, but no test file with a PASSED test imports a changed Python source file, or a deleted module is still imported (7.4.6) |
| `unsupported_source_technology` | BLOCKED | check `source_coverage`: the change touches a file that is not Python, a test, docs or data (JavaScript, TypeScript, Java, a Node build manifest, an unknown extension), whatever the tests did (7.4.6) |
| `task_option_unrecognised` | BLOCKED | the issue's task-options field holds an unknown label or a non-option value; ended in `plan` before any agent run (7.4.7) |
| `syntax_error` | FAILED (repairable) | check `syntax`: a created or modified `.py` file does not compile; only without "Add tests" (7.4.7) |
| `task_option_violated` | FAILED (repairable) | check `task_options`: a test file was created, modified or deleted without "Add tests" (7.4.7) |
| `tests_present_not_collected` | BLOCKED | exit 5, the baseline has `test_*.py`/`*_test.py` files, the change touched none |
| `no_tests_found` | BLOCKED | exit 5, no test files at all |
| `test_runner_missing` | BLOCKED | `No module named pytest` from the interpreter, no test summary |
| `pytest_plugin_unavailable` | BLOCKED | exit 1 or 2 where every failure and error is a missing plugin (async not supported, plugin fixture, plugin mark under `--strict-markers`); exit 4 `Missing required plugins` or unrecognised `--cov`/`--asyncio` arguments, whoever edited the configuration (a missing plugin never triggers a repair) |
| `pytest_plugin_conflict` | BLOCKED | "Plugin already registered under a different name" at exit 3, or at exit 1 without a summary line (never over a completed run's failures) |
| `missing_python_module` | BLOCKED | exit 1 or 2 where every failure and error report is a third-party `ModuleNotFoundError` (`E` lines only), or exit 4 `ImportError while loading conftest` of one; even if the change added the import (a typo of a first-party name the change never created is also third-party) |
| `pytest_internal_error` / `invalid_test_path` / `test_configuration_invalid` | BLOCKED | exit 3 or an exit 4 crash whose traceback names no changed file; a missing test path or invalid configuration the change did not touch |
| `command_killed` | BLOCKED | a signal (exit >= 128) or no exit code |
| `command_error` / `command_blocked` / runtime codes | BLOCKED | the runtime's own codes are passed through: `command_not_found` (127), `container_start_failed` (125/126), `execution_image_missing`, `execution_image_outdated`, `command_rejected_by_policy`, workspace limit codes |
| `profile_defines_no_test_command`, `no_checks_recorded` | BLOCKED | profile or engine |
| `static_checks_failed` | SKIPPED | commands not run because a static check failed (that check is `FAILED`) |
| `rebuilt_tree_differs` | FAILED | the rebuilt tree does not equal baseline + changes |
| `unsupported_toolchain` | BLOCKED | validation is required but the profile does not name exactly one toolchain with a registered execution adapter (7.8): the `commands` check is `BLOCKED`, the other execution checks `SKIPPED` with this code; no workspace is created and nothing executes, never `PASSED` |
| `validation_evidence_missing` | BLOCKED | `required_tests` would pass, but a `PASSED` required test command has no verified platform evidence bound to this attempt and changeset (the eligibility rule `evidence_unverified`/`evidence_unbound`), whichever adapter ran it |
| `coverage_record_invalid` | BLOCKED | an adapter returned a source-coverage record of another kind or not mandatory; the engine records a mandatory `BLOCKED` `source_coverage` check in its place |
| any `WorkspaceError` code during the fresh run | BLOCKED | for example `docker_unavailable`, `workspace_disk_space_low`, a Git host refusal such as `repository_archived`; only `unsafe_path`, `protected_path`, `invalid_change`, `workspace_limit_exceeded` and `unsupported_file_entry` raised while applying the change stay `FAILED` |

Exit 5 is never `PASSED` or `SKIPPED`: there is no approved policy to skip tests.

Known limits (accepted): code running inside pytest can still forge a pass (7.4.5, "What stays open"). An unmarked async test in strict mode with pytest-asyncio loaded is `BLOCKED` `pytest_plugin_unavailable`. A plugin the repository loads indirectly (a nested `conftest.py`, a module named by `pytest_plugins`) is `BLOCKED` `pytest_plugin_conflict`. A change that deletes the test path the profile names is `BLOCKED` `invalid_test_path`. A changed top-level module whose name equals a file deep inside a third-party traceback (`.../site-packages/x/app.py`) can make an internal error `FAILED` (the safe direction).

#### 7.4.3 Repair eligibility and routing

`CodeChangeSteps._not_passed`: first a `BLOCKED` `test_evidence_integrity` check (`test_evidence_tamper_risk`: a person must review it, even when a test also failed: no repair cycle first); then a `BLOCKED` `source_coverage` check (`source_change_unvalidated` or `unsupported_source_technology`, with its own code, even when lint or another check `FAILED` in the same run: no repair cycle); then `execution_image_outdated` in a check's detail or a command's reason (`BLOCKED` `execution_image_outdated`, fix-first advice, never "temporary"); then infrastructure (`docker_unavailable`, `container_start_failed`, `execution_image_missing`, `workspace_runtime_failed`, `sandbox_start_failed`, Git host `INFRA_CODES`, in a mandatory check's detail or reason code or a command's reason) wins over a command that failed in the same run: `BLOCKED` `validation_infrastructure_unavailable`. Then a workspace limit code (a command's reason, or a `BLOCKED` check such as low host disk at workspace creation): `BLOCKED` with that code. Then `command_not_found`: `BLOCKED` `validation_command_not_found`. Then a `BLOCKED` decision: `BLOCKED` with `blocking_reason` (the first mandatory `BLOCKED` check's code, else the first `SKIPPED` one's). Before the engine runs, `validate` destroys any workspace this attempt left behind (`destroy_attempt_workspaces`, as the implement phase does), so a validation run that died does not end the retry `BLOCKED` `workspace_exists`. None of these spends a cycle, changes `repair_count` or the repair evidence, or writes a manifest; `BLOCKED` is terminal like `FAILED`. Only a `FAILED` decision reaches `_repair_or_fail` (budget, no-progress guard, actionability unchanged). Repair feedback, the note, the fingerprint and `is_actionable` use only `FAILED` checks and commands whose outcome is `FAILED`: `BLOCKED` and `SKIPPED` output never reaches the agent. A `FAILED` `required_tests` or `commands` check is rendered as `did not pass: <FAILED command ids>`, not its stored detail, which also names blocked commands. A transient exception raised before a report exists is still a job retry.

#### 7.4.4 Jira wording

A `BLOCKED` attempt that validation ended is reported as `Outcome: BLOCKED at the validation stage`, its reason code, then the fixed line "Validation could not be completed (BLOCKED). This is not a verdict on the generated code." and `Hint (<code>): <fixed hint>` (`application/jira/comment_lines.py::BLOCKED_HINTS`). Dependency blocks are reported at the dependency preparation stage, `no_execution_image_for_toolchain` at preparation. The validation detail lists at most 8 lines, then `[... N more results omitted]`: `FAILED` checks as `<kind>: <detail>`, then `blocked check <kind> (<code>): <detail>`, `skipped check <kind> (not run, not a pass): <code>`, `command <id>: <status>` for a failed command, `blocked command <id> (exit N): <code>` and `skipped command <id> (not run, not a pass)`. Never command output; each line is scanned and withheld when it looks like a secret. A test command with platform evidence adds its counts (`verified in-process: N passed, N failed, N errors, N skipped, N xfailed, N xpassed, N deselected of N collected; change tests: N of N passed`, from `comment_lines.evidence_summary`; never node ids). The success comment lists each command's outcome, not its exit status, with those counts; the draft PR body shows the same counts and states the `in_process` attestation. A multi-repository parent shows the same notice and detail for a child that validation blocked (the child is `FAILED` there; `ChildStatus.BLOCKED` still means an upstream failed) and for `repair_no_progress`.

#### 7.4.5 Platform test result capture

ADR-024. Code: `docker/execution/acca_pytest_launcher.py` (image side), `execution/docker/{runtime,process}.py`, `validation/{test_evidence,test_runner,eligibility}.py`.

**Trust boundary.** Facts the platform trusts come from outside the pytest process: the container ended, how (exit code or signal, through Docker), within the profile timeout and the workspace limits, and which files the changeset created, modified or deleted. Everything about which tests ran and how they ended is reported from inside the process by the platform plugin; it is evidence of an honest run (attestation `in_process`), never proof against code in that process.

**Launcher.** Only validation test commands (and the baseline collect-only run) are captured; lint and format commands and the agent sandbox run as before. `run_command(handle, command, capture=ResultCapture(nonce, focus, collect_only))` re-checks the policy on the approved argv, then runs `/usr/local/bin/python3 -P -s /opt/acca/acca_pytest_launcher.py <the approved pytest arguments>` with `--interactive` and the same hardening, mounts and environment (computed from the approved argv: autoload off, the allow-list). stdin carries one JSON line `{"nonce": 32 hex, "focus": [test files], "collect_only": bool, "workspace": "/workspace", "module": bool}` and is closed. The launcher reads it before importing anything else, keeps a close-on-exec duplicate of stdout at descriptor 64 or above, replaces stdin with `/dev/null`, drops every `sys.path` entry inside the workspace, imports pytest and its plugin (so repository files named `pytest.py`, `json.py`, `sitecustomize.py` or `acca_*.py` cannot replace them; `-P` adds no script or working directory, `-s` no user site; `PYTHONPATH` is only the platform's `/opt/deps`), inserts the working directory first only for `python -m pytest` (`module` true; the console script `pytest` keeps the workspace off `sys.path`, as it does in the agent sandbox), calls `pytest.main(args, plugins=[plugin])` (appending `--collect-only` for a baseline run), flushes, writes the frame (a descriptor a test closed or broke means no frame: the worker fails closed as `test_result_missing`) and leaves through `os._exit(code)` (no `atexit` handler of the tests runs after it). The platform command policy admits only the prefixes `pytest` and `python -m pytest`, so interpreter options (`python -W error -m pytest`, `-X dev`, `-O`) are refused as `command_rejected_by_policy` before capture; they are not supported. A request that is missing or malformed exits 3 without a frame. The runtime returns `execution_id` (the container name) and `stdout_tail`.

**Frame.** `\nACCA-PYTEST-RESULT v4 <nonce> <length> <sha256>\n<json>\n`, at most 2 MiB, written last (the image label `ai-code-change-agent.test-result-protocol` is `v4`; the worker refuses to start on another value). JSON (strict, unknown or missing fields invalid): `protocol` (4), `exit_code`, `exitstatus`, `session_complete`, `interrupted`, `stopped_early`, `mode` (`run`/`collect`/`setup`), `collected`, `finished`, `deselected`, `outcomes` (passed, failed, error, skipped, xfailed, xpassed, not_run: one final outcome per collected test from its setup, call and teardown reports; any failed call report, a subtest's included, makes the call failed), `ids_consistent` (collected node ids equal finished ones), `unsupported` (xdist, rerunfailures, flaky), `files` (`[file, collected, passed, deselected, digest]` for every file in the workspace with a collected or deselected item, the digest being `sha256` of the file's sorted selected id hashes cut to 32 hex; at most 10,000 files and 384 KiB of paths, else empty with `files_complete` false), `ids` and `ids_complete` (fix wave 3: one string per `files` entry, in the same order, concatenating the 16-hex hashes `sha256(<workspace path>::<node id after the file part>)[:16]` of that file's selected items, so the rootdir does not change them; sent only when all of them fit the 2 MiB frame with 4 KiB to spare, about 75,000 ids next to a full files list, else empty with `ids_complete` false and the frame stays valid; ids that do not match the files, are not 16-hex hashes or are listed while incomplete make the frame invalid), `focus_files` and `focus` (`[sha256(node id)[:32], file index, outcome]` for every collected or deselected test of the change's created and modified test files, outcome `deselected` for the latter, at most 20,000, else empty with `focus_complete` false: never an invalid frame, whatever the number or length of ids), `samples` (at most 20 `[hash, node id cut to 200]` of those tests that did not pass), `config_file` (the config file pytest chose, workspace-relative, `<outside>` outside the workspace, null for none) and `rootdir` (likewise), `plugin_files` (workspace files registered as plugins: every loaded `conftest.py` and `pytest_plugins` module; at most 2,000 and 256 KiB, else empty with `plugin_files_complete` false) and `collection_errors` (the files or directories whose collector failed, at most 200, else empty with `collection_errors_complete` false).

**Extraction.** The runner keeps the head (256 KiB per stream) and, for captured commands, a ring of the last 2 MiB + 64 KiB of stdout, so output volume never pushes the frame away. Frame headers count only at a line start. None: `missing`. More than one (including a forged one): `invalid` `duplicate_frame`. One: header format, protocol `v4`, nonce of this execution (a frame of another job, attempt or an earlier run carries another nonce), length within the cap, body present, SHA-256 match, strict schema, else `invalid` with a fixed detail. The frame is removed from the stored output, and an invalid one with the body its header declares. Stdout truncation is tracked apart from stderr (`stdout_truncated`, `stdout_bytes`): when only stderr was cut, stdout is used whole; when head and tail of stdout overlap or meet, the stream is rebuilt exactly; only a real gap is stored as head + `[output truncated]` + the last 64 KiB of the tail, so nothing is repeated (a repeated failure section would defeat the classifier's section count and turn `missing_python_module` into a repairable `tests_failed`). For classification and storage stderr comes before stdout, so pytest's final summary stays at the end however long stderr is.

**Verification (exit 0 only).** In order: missing or invalid; `unsupported`; frame exit code or exit status not 0: `test_result_inconsistent`; interrupted, stopped early or incomplete: `tests_interrupted`; mode not `run`: `no_tests_executed`; `collected != finished`, the outcome total not equal to `finished` or ids not consistent: `test_result_inconsistent`; failed or errors: `test_result_inconsistent`; `not_run` or no passed test: `no_tests_executed`; the change can alter pytest's selection, or the run forces the check, and the selection check (below) fails: `test_selection_changed`; else `PASSED` `verified`, with this command's share of the change's tests attributed. After every command ran, the change's-tests rule (below) is judged once; when it is not met, every verified required test command becomes `BLOCKED` `changeset_tests_not_executed`. All BLOCKED, none repair eligible. **Exit-code interpretation** is otherwise unchanged: a non-zero exit, a timeout, a signal or a runtime error keeps the classifier of 7.4.2 (the frame's counts are stored, verification `not_evaluated`); the frame can never move a result toward `PASSED`. An execution image without the launcher (the interpreter cannot open it, exit 2) is `ERROR` `execution_image_outdated`; the attempt ends `BLOCKED` `execution_image_outdated` (fix-first advice: rebuild the image), and the worker's start check (`require_execution_image`) already refuses an image whose protocol label is not `v4`.

**The change's own tests (R4).** Test files are `test_*.py`/`*_test.py` (`classification.is_test_file`); a created one counts only when its content defines a test function or `Test` class at a line start (a helper or settings module named `test_*.py` is not a created test file). When the change modifies or deletes existing test files, or touches pytest configuration, the engine runs EVERY test command of the profile with `collect_only` (same argv and cwd) on the BASELINE tree after creating the workspace and before applying the change, then rebuilds the work tree (`reset_work`). Per command, introduced ids are that command's work ids under modified files that its own baseline did not have (a file its baseline did not collect contributes all its ids), plus every id under a created file (renames, parametrize and colliding names are told apart by the full node id hash; a node is attributed only when its workspace-relative file equals a changed path exactly). Without the id list (more than 20,000) the per-file counts are used, every id counted as new. The rule is judged once over every required test command: when any of them reports a created test file, an introduced id, or a modified test file without a usable baseline, at least one introduced id must have `PASSED` in some required test command. A baseline collection that pytest interrupted only because of collection errors (exit 2, every failed collector listed inside the workspace, not stopped early) is usable: the files that did collect keep their counts and ids and the failed collectors are kept as `errored` (see below). A baseline collection that completed but gave no other usable frame (another exit, an interrupt without listed collection errors) is the documented fallback: at least one test in a created or modified test file must pass (attribution `unavailable`). A baseline collection that could not complete (timeout, Docker or container failure, a workspace limit, a stale image) ends validation `BLOCKED` `baseline_collection_failed` (detail: the runtime code; infrastructure codes route as in 7.4.3), never a silent fallback. No test file changed: no requirement (attribution `not_required`). Removed ids are counted (`removed`), never blocking.

**Configuration-driven hiding (F5, fix wave 2).** The selection check runs when the change can alter what pytest selects (`touches_test_config`, judged by the engine before the baseline collection): it creates, modifies or deletes a file named like a configuration file pytest 9.2 discovers (`PYTEST_CONFIG_NAMES`: `pytest.toml`, `.pytest.toml`, `pytest.ini`, `.pytest.ini`, `pyproject.toml`, `tox.ini`, `setup.cfg`, in any directory; a unit test keeps the list equal to `_pytest.config.findpaths.CONFIG_LOADERS_BY_NAME`), any `conftest.py`, `setup.py` (pytest roots a run without a config file at the nearest `setup.py`), or a module that a baseline `conftest.py` names in `pytest_plugins` (read from the syntax tree, at most 200 conftests; a dynamic or unreadable list makes any `.py` change count), or it adds to any `.py` file a line that defines a pytest hook (`def pytest_*`) or a `pytest_plugins` list. It also runs when the verified run forces it (`selection_forced`): the frame's config file has a name pytest is not known to discover (or lies outside the workspace), its plugin list is incomplete or contains a file the change touched, or its config file or rootdir differs from the baseline collection's. Without a baseline collection a forced check is `selection_unverifiable`. Environment variables (`PYTEST_ADDOPTS`, `PYTEST_PLUGINS`), `-c`, `--rootdir`, `-p` and the plugin allow-list come from the platform and the published profile, never from the change. Compared with each test command's baseline collection, the check BLOCKS `test_selection_changed`, never repaired, with detail: `test_files_dropped` (a file the baseline collected and the change neither modifies nor deletes collects fewer items, or a test file the change modifies still defines tests but collects and deselects none), `test_ids_dropped` (fix wave 3, review 7 H1: such a file no longer selects every id the baseline selected there; ids are compared, not only counts, so `python_functions` dropping a failing test while an autouse parametrized fixture doubles a passing one is caught; more ids are fine, new parametrized cases are not hiding; when either frame's ids did not fit, the file's digest of selected ids must be unchanged, else `selection_unverifiable`), `collection_error_dropped` (a file or directory whose collection failed at baseline and that the change leaves alone collects nothing after the change, or has deselected items the baseline could not count: a repair must make it collect, never hide it), `deselection_increased` (a file the change neither creates nor changes has more deselected items, including a file whose collection partly failed at baseline, such as a class-level parametrize error, for the items that did collect (review 7 M1; only a file the baseline did not count at all is left to `collection_error_dropped`), or a node id the baseline selected in a file the change modifies is now deselected, by hashed id where the frame lists them, else per-file counts; the change's own new tests never count here) or `selection_unverifiable` (no usable baseline collection, per-file counts dropped). The change's-tests rule adds: a created test file that some required command deselected must have a test that passed in some required command, so a new file whose every test is deselected ends `changeset_tests_not_executed`. False BLOCK risk (accepted, only when the check runs): node ids that are not stable between the baseline collection and the run, such as parametrize ids computed from code or data the change edits (`ids=` functions, ids built from values), an autouse parametrized fixture the change adds (every id in its scope gains a suffix) or a class or function renamed through configuration, end `test_ids_dropped` although no test was hidden; a person reviews them. Still open: a test replaced under its own node id from inside the process (a conftest that imports a test module and rebinds the function; pinned as a known limitation; the collection hooks `pytest_pycollect_makeitem` and `pytest_itemcollected` and `callobj` are tamper patterns); a skip or xfail marker added to an existing test in a modified test file; a skip from a fixture; collected items a modified test file loses while still collecting some; a file that failed to collect at baseline collecting only part of its tests once repaired (no baseline count); a configuration change that does not change collection (`filterwarnings`, `xfail_strict`, `-p no:...` of a non-collecting plugin, `--import-mode`); fewer parametrized cases because data the change edited shrank (only checked when the check runs, then a false `test_files_dropped`); a hook added without a `def pytest_*` line in the changed module; more than 10,000 collected files (or 384 KiB of paths), where every check that runs is `selection_unverifiable`; more ids than fit the frame, where an unchanged file whose ids changed at all (even only grew) is `selection_unverifiable`.

**Tamper-risk check (R5).** `rules.test_evidence_tamper`: lines added to `.py` files (a multiset difference against the baseline content; a modified file whose baseline cannot be read counts every line) containing `os._exit`, `pytest.exit(`, `.pluginmanager.register`/`.unregister`/`.set_blocked`, `pytest_runtest_makereport`, `pytest_runtest_logreport`, `pytest_runtest_call`, `pytest_runtest_setup`, `pytest_runtest_protocol`, `pytest_pyfunc_call`, `pytest_collection_modifyitems`, `pytest_ignore_collect`, `pytest_pycollect_makeitem`, `pytest_itemcollected`, `callobj`, `pytest_sessionfinish`, `force_result`, `force_exception`, `collect_ignore`, `.runtest =`, `setattr(<x>, "runtest"` (a regular expression), `_getframe`, `f_locals`, `gc.get_objects`, `acca_pytest` or `ACCA-PYTEST` make the mandatory `test_evidence_integrity` check `BLOCKED` `test_evidence_tamper_risk` (SKIPPED with the other checks after a static failure). Bypassable (`getattr`, string building) and a legitimate line can match; it removes the one-line attacks. Queries such as `config.pluginmanager.hasplugin` no longer match. Only added lines count, so an existing conftest is unaffected unless the change adds such a line or moves the file; over 11 conftest files found locally, 5 would trip if added whole (3 with `pytest_collection_modifyitems`, a common marker hook), against 2 with the earlier list. A tamper risk wins over a failing test in the same run: the attempt ends `BLOCKED` before any repair cycle.

**Persistence.** `CommandRecord.evidence` (`ResultEvidence`, `schema_version` 1) inside the existing `validation_report` artifact: `exit_code`, `process_status`, `timed_out`, `output_truncated`; `runner` (`RunnerCounts`: exitstatus, collected, passed, failed, errors, skipped, xfailed, xpassed, not_run, deselected, session_complete, interrupted, stopped_early); `verification` (`verified`, `rejected`, `missing`, `invalid`, `not_evaluated`, `unsupported`), `reason_code`, `detail`, `attestation`, `frame_sha256`; `binding` (job id from the current claim, attempt id, command id, execution id, SHA-256 of the argv, changeset SHA-256, start and end); `changeset_tests` (attribution, created/modified/deleted test file counts, introduced, introduced_passed, removed, at most 5 redacted node ids that did not pass). No raw node-id lists, no output, no nonce. `CommandRecord.output_truncated` and `ValidationReport.evidence_version` (1) are new. All optional with defaults.

**Delivery eligibility (R6).** `validation/eligibility.py::delivery_refusals` is the one rule used by `validate` (before any manifest: `BLOCKED` with the first refusal), the automatic FINAL policy and `_publish` (before any GitHub write, whoever approved: `FAILED` with the first refusal); revisions and multi-repository children run the same steps. Refusals: `validation_not_passed`; `validation_report_inconsistent` (the decision is not what the checks decide, a mandatory check is missing or not passed, a required command not `PASSED` with exit 0, any command whose outcome claims `PASSED` without exit 0, no required test command, or verified evidence that contradicts itself: a reason or detail, a timeout, a process status other than `PASSED`, an exit code other than the record's, an exit status other than 0, an incomplete, interrupted or stopped session, failures, errors or tests not run, no passed test, counts that do not add up to `collected`); `validation_evidence_missing` (`evidence_version` < 1, or a required test command without verified evidence; for a legacy report this is always the first refusal); `validation_evidence_mismatch` (base commit or recomputed changeset hash differ; evidence bound to another attempt, changeset or command, or without an execution id; test commands bound to different jobs, or, in `validate`, to a job other than the running one; the required test commands are not exactly the profile's test commands or their argv hash differs from the profile's). Optional commands only need a self-consistent outcome. The job id is checked where the validating job is current; FINAL and publish run in later jobs and check consistency only.

**Retry and interruption.** A timeout removes the container and stays `FAILED` `command_timeout`; a killed run is `BLOCKED` `command_killed`; a cancelled worker removes the container by name and records nothing (the job is retried and validation reruns from a fresh workspace with fresh nonces). Evidence is never reused across executions.

A stored report without platform evidence is never deliverable: an attempt that reaches publish with one fails with `validation_evidence_missing` (DELIVERING cannot end `BLOCKED`), and the comment carries the code's hint, operator advice and, because delivery had started, the manifest's branch name so a branch or draft pull request is never silently orphaned (file the issue again). An image without the current protocol is BLOCKED, never PASSED. Reason codes are stored values.

**What stays open.** Code inside the pytest process can read the nonce and the private descriptor and write a valid frame, rewrite reports with hooks (in the baseline, or added in a way the tamper scan misses), monkeypatch the plugin or `_pytest`, or assert nothing. Both forgeries are pinned by tests (`tests/integration/test_result_capture_docker.py`, `tests/unit/validation/test_launcher_runs.py`). The controls for deliberate forgery stay the static rules, the hash-bound FINAL gate (manual for staging/production delivery) and draft-PR review. The nonce is a local of the launcher's `main` and is readable with a frame walk (`sys._getframe`, `f_locals`): that is the accepted in-process limit; the tamper scan only raises the bar for a change that adds it. A process a test leaves running can flood stdout and push the frame out of the tail ring, and a passing test that prints a line starting with the frame label under `-s`/`-rP` makes a duplicate frame: both fail closed (`test_result_missing` / `test_result_invalid`).

#### 7.4.6 Source coverage

`validation/source_coverage.py`, one mandatory check `source_coverage`, recorded after `required_tests` and `commands` (`SKIPPED` `static_checks_failed` with the other checks after a static failure, which keeps its own routing; after a rebuild that did not pass, recorded only if it is `BLOCKED`). It stops a source change from passing on unrelated passing tests. Each changed path (created, modified, deleted; a rename is a delete and a create) is classified: `conftest.py`, or a `test_*.py`/`*_test.py` file under a `test`/`tests` directory (any letter case) or collected by a test command of the run, is left to the existing test rules (any other test-named file is Python source); docs and data (`.md`, `.markdown`, `.rst`, `.txt`, `.adoc`, images, `.pdf`, `.csv`, `.tsv`, `.json`, `.yaml`, `.yml`, `.toml`, `.ini`, `.cfg`, `.lock`, `.po`, `.pyi`, the names `LICENSE`, `NOTICE`, `AUTHORS`, `CHANGELOG`, `README`, `CODEOWNERS`, `COPYING`, `CONTRIBUTING`, `.gitignore`, `.gitattributes`, `.editorconfig`, `.flake8`, `.python-version`, `py.typed`, `MANIFEST.in`, `.coveragerc`, `requirements*.in`) need nothing more; build, CI and container definitions are not exempt whatever their extension (anything under `.github/`, `.circleci/` or `.gitlab/`, `azure-pipelines.yml`/`.yaml`, `angular.json`, `.babelrc*`, `bun.lock`, `package.json`, `package-lock.json`, `npm-shrinkwrap.json`, `pnpm-lock.yaml`, `pnpm-workspace.yaml`, `yarn.lock`, `.yarnrc.yml`, `tsconfig*.json`, `jsconfig*.json`, `deno.json`, `deno.jsonc`, `composer.json`, `Cargo.toml`, `.gitlab-ci.yml`, `docker-compose*.yml`/`.yaml`, `compose.yml`/`.yaml`); `.py`/`.pyw` (case-sensitive, as the interpreter imports them; the tree reader uses the same test, and `.PY` is unsupported) is Python source; everything else (JavaScript, TypeScript, Java, Kotlin, Gradle, `pom.xml`, Go, Rust, Ruby, shell, SQL, HTML, templates, `Makefile`, `Dockerfile`, an unknown extension) is `BLOCKED` `unsupported_source_technology` (at most 5 paths in the detail), whatever the tests did: this platform validates Python only and never runs Node or Java.

Python source: the engine reads the work tree's `.py` files after the change is applied and before any command runs (at most 5000 files of 256 KiB and 64 MiB in total; a file that cannot be read or is past a limit is not followed), and `run_commands` reports the test files with a passed test in the per-file counts of each required test command whose final outcome is a verified pass. A created or modified source file must be reachable from one of those test files through static imports (`ast`, imports anywhere in a module except the body of `if TYPE_CHECKING:`/`if typing.TYPE_CHECKING:`; absolute imports resolved against the importing file's directory and each of its ancestors up to the repository root, and `src/` and `lib/` under each of them (nested layouts), as pytest's rootdir-style `sys.path` insertion does; relative imports from the importing file's package; every package `__init__.py` on the way; `from a import b` also follows the submodule `a/b`); a `conftest.py` in the directory of a passing test file or in any ancestor of it, and an `__init__.py` there that is itself under a `test`/`tests` directory, count as imported by it (pytest imports them implicitly; a production package's `__init__.py` counts only through a real import). In a test file, `conftest.py` or implicitly imported `__init__.py` the change creates or modifies, an import counts only when the name it binds is read elsewhere in that file (an unused `import app.x` added to a passing test does not link; a star import never counts there); unchanged files keep every edge. The walk is bounded (10,000 files); an unparsable file (including one too deep or large for the parser) is not followed. The walk runs in a worker thread, so job heartbeats continue. A deleted source file is covered only when no remaining `.py` file of the work tree imports it (an incomplete read covers none). Otherwise `BLOCKED` `source_change_unvalidated`. When the required tests did not pass (`FAILED` or `BLOCKED`), the linkage is `SKIPPED` (not evaluated), so a failing run stays `FAILED` and repairable and a blocked run keeps its own code; the technology part still applies. A docs- or data-only change is `PASSED`. No new test is required: an existing passing test that imports the changed module is enough.

Literal references (`validation/execution_references.py`) count like imports. In any file: `importlib.import_module("a.b")` and `__import__("a.b")` (so an application registry with literal names, and a migration test, link). In test-side files only (a passed test file, `conftest.py`, any file under a `test`/`tests` directory): `runpy.run_module`/`run_path`, `spec_from_file_location` of a literal path when the file also calls `exec_module`, and `subprocess.run`/`call`/`check_call`/`check_output` of `sys.executable` or `python` with `-m module` or a literal `.py` path (a path only without `cwd=`), only when a failure fails the test (`check=True`, `check_call`, `check_output`, `check_returncode()` or `assert ... == 0` on the return code in the same function). `pytest.importorskip` never counts (its skip hides a module that does not load). Relative names (`import_module(".x", "pkg")`) are not followed. A dotted name of more than 64 parts is not followed. Nor does a call whose failure is expected or swallowed (inside `pytest.raises`, `assertRaises`, `suppress`, or a `try` with an `except`). Calls under `skip`, `skipif`, `xfail`, `skipIf`, `skipUnless` or `expectedFailure` decorators do not count; the standard library function must be imported by name (a project's own `import_module` is not followed); `mock.patch` targets never count. In a test file the change writes, what is loaded or run must also be used (a bare `check_call` or `run_path` does not count). Like static imports this is file-level: a launch in a helper no passing test calls still counts. A BLOCKED detail adds a short hint (migration, `setup.py`, computed name); it changes no decision.

The check is in `eligibility.MANDATORY_KINDS`: a report without it is refused as `validation_report_inconsistent` by the manifest step, the FINAL policy and the publisher (fail closed). Limits (accepted): static linkage is not proof of execution (a test that imports a module need not exercise the changed lines); a module reached only through a computed name, a project's own loader, a framework's string setting (Django `ROOT_URLCONF`, `INSTALLED_APPS`, `MigrationExecutor` targets), an entry point, a shell wrapper, a pytest `pythonpath` setting or a `sys.path` change is not seen and gives a false `BLOCKED`; so do migrations, scripts, `manage.py`, `docs/conf.py` or `setup.py` changes that no test imports or runs, and `.pyw` files (never resolved by an import); candidate resolution over several roots can over-match: a same-named module in another root is linked (a false pass in a rare layout); in a repository with more than 5000 `.py` files (or 64 MiB of them) the tree is incomplete and fails closed: files past the limit (in path order) are not followed, so a change that depends on one is `BLOCKED`, and so is every deletion of a Python source file. When no test runs (7.4.7) this check is `SKIPPED`, so unsupported technologies are not blocked either.

#### 7.4.7 Tests are opt-in

With "Add tests" but packages that cannot be obtained (`unobtainable`, `domain/dependencies/policy.py`; see 7.5), the engine takes the no-tests path below with skip reason `test_dependencies_unobtainable`, test files may change, and the report carries `unobtainable`; delivery eligibility accepts a `NOT_VALIDATED` report of an attempt that asked for tests only with it. A revision in this state is `BLOCKED` `revision_tests_not_runnable` when the pull request's first attempt passed its tests.

Everything in 7.4 about running tests applies only to an attempt whose issue ticked "Add tests". `application/jira/task_options.py` parses the optional checkbox field (`JIRA_OPTIONS_FIELD`); "Add tests" (exact label, case-insensitive) is its only option. Unset, absent, null or empty is no option; an unknown label or a value that is not a select-option list ends the attempt `BLOCKED` `task_option_unrecognised` in `CodeChangeSteps.plan`, before any workspace or agent run. The description is never read for an option. The option is recorded once on the attempt (`CodeChangeAttempt.task_options`, immutable) at the first agent run; every later job uses `TaskOptions.of_snapshot(attempt.task_options)` and never reads Jira again. A revision, retry-child or multi-repository child attempt is new and snapshots anew.

Without the option (the default):

- **Dependencies.** `needs_packages` (`orchestration/steps.py`) is false: no discovery, merge with manifests, bundle, `dependency_lock` or bundle consistency check; the sandboxes get no `/opt/deps` and the prompts say the packages are not installed. The plan's requirement strings are still validated by the PLAN policy.
- **Agent.** `planning_system`/`implementation_system` ask for no tests, forbid touching test files and running the suite, and ask the agent to compile what it changes. Scope completion never adds a test file to a plan.
- **Test files.** `validation/task_options_rules.py`: no create, modify or delete of `test_*.py`, `*_test.py`, `conftest.py`, `*.test.*`/`*.spec.*` (js, jsx, ts, tsx, mjs, cjs, mts, cts) or any file under a `tests/`, `test/` or `__tests__/` directory (any letter case). The PLAN policy refuses a violating plan (`plan_violates_task_option:<path>`); the engine records the mandatory check `task_options` (`FAILED` `task_option_violated`, repairable; nothing executes).
- **Engine.** Static rules, a fresh workspace, the rebuild proof and the tamper scan; no baseline collection and no profile command. The toolchain's `syntax_check` compiles every created or modified `.py` file with the platform command `python -I -m py_compile` (allowed by `CommandPolicy`; `-I` keeps the repository off `sys.path`). Mandatory check `syntax`: a compile error is `FAILED` `syntax_error` (repaired within `AGENT_MAX_REPAIR_CYCLES`), a run without a verdict is `BLOCKED`. `required_tests`, `commands` and `source_coverage` are `SKIPPED` `tests_not_requested`, and `decide` returns `NOT_VALIDATED` (only when every open mandatory check is such a skip). `ValidationReport.passed` stays False.
- **Delivery.** `eligibility.delivery_refusals` has one explicit branch for a `NOT_VALIDATED` report, used by `validate` (manifest), the automatic FINAL policy and `_publish`: the attempt's snapshot did not ask for tests (else `tests_requested_not_run`), the report is consistent (decision recomputed, every static mandatory check including `task_options` and `syntax` PASSED, exactly the three test checks skipped, no command claiming PASSED, current evidence version; else `validation_report_inconsistent`) and is bound to this attempt, base commit, changeset and options (else `validation_evidence_mismatch`). A PASSED report is deliverable only for an attempt that asked for tests.
- **Reporting.** The PR body starts with "TESTS NOT RUN: Jira issue <KEY> did not ask for tests", shows static checks as `ok` and never says PASSED; the commit message carries `Tests: not run` (a revision cannot rewrite its pull request's body); the Jira comment states the same; the multi-repository parent report derives each completed child's outcome from its delivered report, and an upstream contract from a run without tests is marked in the dependent's prompt.

### 7.5 Dependency provisioning and egress proxy

`execution/docker/dependencies.py:1-25`, `:346-427`; `execution/docker/dependency_mount.py:1-19`; `execution/docker/resolver_network.py:1-169`; `execution/docker/egress_proxy.py:7-99`. See also [../DYNAMIC-DEPENDENCY-PROVISIONING.md](../DYNAMIC-DEPENDENCY-PROVISIONING.md).

| Container | Network | Hardening | Job |
|---|---|---|---|
| Resolver | Docker `--internal` network `DEPENDENCY_RESOLVER_NETWORK` (`aica-dep-resolver`) only | read-only, cap-drop ALL, no-new-privileges, pids 256, memory 1024m, non-root, tmpfs `/tmp` 512m | `pip download --only-binary=:all:` from `DEPENDENCY_INDEX_URL` |
| Egress proxy | the internal network and the default bridge | read-only, cap-drop ALL, pids 64, memory 128m, user 65534 | allows only `CONNECT host:443` to index hosts resolving to global IPs |
| Installer | `none` | as above | `pip install --no-index --require-hashes --no-deps --target /site` |

The worker hashes the wheels, cross-checks index metadata (unverified hashes refused unless `DEPENDENCY_ALLOW_UNVERIFIED_INDEX`) and writes a lock. Bundles are cached under `<ARTIFACT_ROOT>/dependency-bundles` by a content key that includes the image id, and mounted read-only at `/opt/deps`. Repositories whose preparation needs network inside the sandbox are `BLOCKED` (`orchestration/steps.py::dependency_preparation`). Preparation runs only with "Add tests" (`needs_packages`). When pip finds no distribution, the preparer asks the index for that project (`MetadataVerifier.project_status`): only 200 or 404 make it `unobtainable`.

Manifest discovery (`domain/dependencies/`, run by `CodeChangeSteps.plan` on the baseline tree, off the event loop): `manifests.py` selects what is provisioned from root files (`uv.lock`, else a `pyproject.toml`, which yields to requirements files only when its `[project].dependencies` is missing or empty and a runtime requirements file exists (its test/dev groups are then merged; a `uv.lock` that locks no runtime dependency, outside a uv workspace, yields the same way when those files declare some); `dependency_manifest_conflict` for `uv.lock` + `poetry.lock` + `[tool.poetry]`); `inventory.py` walks the tree within fixed limits and records manifests, lockfiles, project roots, Python version declarations and test configuration, which never affect provisioning or validation. Both are stored in `repository_dependencies` (`RepositoryDependenciesDoc`: selection, `warnings`, bounded `inventory`); implement and validate read that artifact and do not rediscover. Rules: [ADR-010, amendment on manifest discovery](../decisions/ADR-010-dynamic-dependency-provisioning.md#amendment-manifest-discovery-2026-12-04).

Recovery (`execution/docker/dependencies.py:165-198`, `:262-334`, `:364-392`):

- Resolver and installer containers carry `aica.owner.host` and `aica.owner.pid` labels, as the egress proxy already does (`:336-362`; `execution/docker/resolver_network.py:117-140`).
- `reap_orphans` removes `aica-resolver-*` / `aica-installer-*` containers on this host whose owner process is dead. It runs before every build and once at worker startup, which also reaps dead workers' egress proxies and removes `.tmp-*` build directories older than twice the container timeout (`composition.py:323-333`).
- A container that times out or whose job is cancelled is removed by name.
- A host `OSError` during preparation becomes `dependency_preparation_failed`. An unreadable cached bundle becomes `dependency_bundle_corrupted` and is quarantined, then rebuilt.

### 7.6 Cleanup

The sandbox is removed (`docker rm -f`) and the workspace destroyed in the `finally` of every step's workspace context. `destroy` removes containers by label `aica.workspace` and lists them again: only when none is left does it delete the directory (directories without owner rwx unlocked by a file-descriptor walk that never follows a symlink) and verify it is gone; when Docker cannot be asked or a container survives, nothing is deleted or unlocked and the result is not clean (`runtime_available=False`), left for the next destroy, the attempt's next run or the reaper; a directory that cannot be deleted is moved to `<WORKSPACE_ROOT>/.quarantine/<ws id>` and `CleanupResult` reports `directory_removed=False, quarantined=True`. A second call is a no-op. At the start of `_workspace`, `destroy_attempt_workspaces` kills and confirms the containers of every `ws_*` directory of that same attempt (with or without a readable meta.json) before deleting it; when Docker cannot confirm, nothing is deleted and the step fails (`docker_unavailable`). Dependency `reap_orphans` (7.5) does not cover workspaces.

### 7.7 Workspace limits, meta.json and the reaper

- **Layout.** `<WORKSPACE_ROOT>/<attempt-uuid>/ws_<32 hex>/{meta.json, baseline/, work/}`; `<WORKSPACE_ROOT>/.reaping/<ws id>.<epoch>` (a deletion claimed by one reaper) and `<WORKSPACE_ROOT>/.quarantine/<ws id>` plus `<ws id>.json` (reason file: workspace, attempt and job ids, reason code, time; no paths).
- **meta.json** (schema_version 2) is written FIRST with `fs.write_atomic` (temp file in the same directory, write, flush, fsync, `os.replace`, directory fsync best effort) with status `CREATING`, the workspace, request, attempt and job ids, the lease owner (`Worker.owner`, from the job claim context), owner host and pid, created_at; it is replaced with status `ACTIVE` and the baseline tree hash after the copy. A crash leaves nothing, a directory without meta.json (recovered by its attempt directory's name), or a readable meta.json.
- **Measurement** (`fs.measure_tree`, used by the monitor and every post-command check): bytes = `st_blocks * 512` per distinct (st_dev, st_ino) (apparent size only where blocks are not reported), directories included; entries = every name below the root. The walk uses directory file descriptors (`O_NOFOLLOW | O_DIRECTORY`, `os.scandir(fd)`, the opened inode compared with the listed one), so a directory swapped for a symlink mid-scan is skipped, never followed; no descent into another device; nesting is limited to 128 levels; an entry removed or replaced mid-scan is skipped; the scan stops at `WORKSPACE_MAX_ENTRIES`; an unreadable tree is a breach (`measurement_failed`). Free space = statvfs `f_bavail * f_frsize` of the workspace filesystem.
- **Monitor** (`WorkspaceMonitor`): scans run on dedicated daemon threads (at most 12 at a time per process, never the event loop's default executor that runs sandbox commands); a scan not finished within `WORKSPACE_MONITOR_STALL_SECONDS` (30) is a breach; a hung scan thread cannot be cancelled, keeps its slot until the call returns and never blocks the worker's exit; any other unexpected error in a scan is also a breach (`measurement_failed`) (`reason=monitor_stalled`, log `workspace_monitor_stalled`). Every `WORKSPACE_MONITOR_INTERVAL_SECONDS` while the sandbox lives (`runtime.watch`) and while each validation container runs (`_execute`). First breach: structured log `workspace_limit_exceeded` (ids, code, limit, measured bytes and entries, free bytes), containers killed by label (validation: by name), sticky flag; `monitor.guard` cancels the running agent phase and raises the breach's error; the sandbox refuses every later command. Validation reports the code as the command reason and the step fails the attempt with it (no repair run). Codes are `WorkspaceLimitError` subclasses, permanent in `orchestration/transient.py`, with plain-language hints (`WORKSPACE_LIMIT_HINTS`) in the Jira report and in run-issue output. `create` refuses a workspace below `WORKSPACE_MIN_FREE_MB`. While running, low free space stops only the workspace on that filesystem that grew most since its monitor started (`_SpaceArbiter`); that stop stays in progress, per process, until that workspace is destroyed or a scan sees free space back above the floor, and only then may another be chosen. The sandbox's post-command check never applies the floor itself; when none grew, none is stopped (`workspace_disk_space_low_unattributed`). Overshoot: overshoot up to interval + scan time + container kill time; not a bound under host overload.
- **Reaper** (`reap_stale_workspaces`, `application/workspaces/reaper.py`; start-up and the worker's maintenance loop as periodic step `workspace_reaper`, bounded at 30 s): per `ws_*` directory directly in a canonical attempt directory (symlinks and other names ignored): meta.json (missing, corrupt, partial or forged = unknown job), running containers by label, authoritative state = `DynamoSqsJobQueue.job_lease` (strongly consistent GetItem on the job item; `lease_expires_at` compared by the reaper) and `CodeChangeService.get_attempt`, age (newest mtime) as supporting evidence. Decisions KEEP / REMOVE / QUARANTINE / SKIP with reason codes (`lease_active`, `attempt_terminal`, `lease_released`, `lease_expired`, `lease_expired_within_grace`, `within_grace`, `owner_unknown`, `owner_unknown_recent`, `owner_unknown_container_running`, `state_unavailable`, `runtime_unavailable`), logged as `workspace_reaper_decision`. REMOVE kills the containers, confirms none is left, decides again with fresh state, claims the directory by rename into `.reaping` and deletes it (failure: quarantine). Interrupted claims older than the grace are finished later. A quarantined workspace is deleted after `WORKSPACE_QUARANTINE_RETENTION_SECONDS` only when its attempt is terminal or its job's lease released. Stopped containers labelled with this root whose workspace is gone are removed. No new DynamoDB attribute or state machine.

The worker is a host process that controls the Docker daemon; it is not a container.

### 7.8 Execution adapters

One record per toolchain family, `ExecutionAdapter(toolchain, image, container, dependencies, checks)` (`execution_adapters.py`); `python_adapter(...)` is the only one. Composition builds one mapping `{"python": ...}` (`composition.execution_adapters`) and derives every part from it: the runtime's and sandbox manager's image and container-toolchain maps, the steps' `dependency_toolchains` and `toolchains` set, and the engine's `toolchains`. No registry, factory or plugin loader. Three narrow protocols, each next to its consumer:

| Protocol | Consumer | Python implementation |
|---|---|---|
| `ContainerToolchain` (`execution/docker/toolchain.py`): `sandbox_env`, `command_env`, `capture_argv` | `DockerWorkspaceRuntime`, `SandboxManager`/`sandbox_run_argv` | `execution/docker/python_toolchain.py`: fixed env, `PYTEST_ADDOPTS`, `pytest_env`, the launcher argv |
| `DependencyToolchain` (`application/dependencies/toolchain.py`): `discover`, `merge`, `bundle` | `orchestration/steps.py` (plan, plan policy, implement, validate) | `application/dependencies/python.py`: `discover_repository_dependencies` (and the `repository_dependencies_refused` inventory log), `merge_dependency_requests`, the `DependencyPreparer` |
| `ValidationToolchain` (`validation/adapter.py`): `before_change` (may raise `ChecksBlocked`), `run_checks` -> `ChecksRun(commands, evidence)`, `coverage` | `ValidationEngine` | `validation/python_checks.py`: pytest-config touch, baseline collect-only, the Python tree, `run_commands`, source coverage |

Ownership. The engine and steps keep workspace create/destroy, the static and security rules, the tamper scan, the test-file check, the choice between running tests and only compiling, applying the changeset and the rebuild proof, `required_tests`/`commands`, `decide`, the report, delivery eligibility, repair routing and Jira wording. One rule selects the toolchain, `domain/repositories/toolchains.single_toolchain` (exactly one toolchain, and registered): `prepare` (`dependency_preparation`, else `BLOCKED` `no_execution_image_for_toolchain`), the sandbox start and the dependency toolchain in the steps, and the engine (else, validation required, `BLOCKED` `unsupported_toolchain` before any workspace). Without "Add tests" the only adapter method called is `syntax_check`. An adapter's records are judged by the engine: no test command is `BLOCKED` `profile_defines_no_test_command`; a `PASSED` required test command without verified evidence bound to this attempt and changeset makes `required_tests` `BLOCKED` `validation_evidence_missing` (the same helpers `delivery_refusals` uses, which still refuses such a report); a coverage record of another kind or not mandatory becomes `BLOCKED` `coverage_record_invalid` (both call sites). An unknown family never runs: the runtime returns `BLOCKED` `no_image_for_toolchain` (no image or no container toolchain) and `SandboxManager.start` raises `no_image_for_toolchain`; there is no default-image or host fallback.

Still Python-shaped (outside the adapters): `CommandPolicy` knows only the `python` family; the profile templates and the built-in profile are Python; the live resolver's language gate (`BUILTIN_PROFILE_LANGUAGE`) accepts Python repositories; the engine's `test_harness_controls`, tamper scan and baseline text (`.py` files) read pytest/Python files; the launcher, result frames, evidence schemas and outcome classification are pytest's; the runtime's capture request carries pytest's `module` flag; `ManifestDiscoveryResult`, `DependencyBundle` and the lock document are Python package types; the sandbox starts with `profile.toolchains[0]`; prompts are Python.

Prerequisites for a second adapter (not implemented): the runtime's capture request (pytest's `module` flag) and stale-image detection (`_stale_image`, the launcher path) are pytest-shaped; verified evidence is built inside the Python adapter (`validation/test_runner.py`), so a new adapter must obtain results through platform-owned capture and never construct verification itself; the engine's baseline text and tamper rules read only `.py` files; `orchestration/repair.py`'s failing-test regexes are pytest-only; there is one workspace image setting (`WORKSPACE_IMAGE`).

A new language must add: an adapter (container toolchain, dependency toolchain, validation checks) and its entry in `composition.execution_adapters`; a command-policy family (`ToolchainPolicy` in `domain/repositories/command_policy.py`); a profile (template and test command; the built-in profile id must not change); the language gate at intake; an execution image (with its own result launcher if tests are captured); prompt hints. Until then such a repository is `BLOCKED` before any work (`no_execution_image_for_toolchain` in `prepare`, `unsupported_toolchain` in the engine).

### 7.8.1 Sandbox acceptance and execution image identity

**Image identity** (`execution/docker/image_identity.py`, `composition.require_execution_image`). A tag is a movable name. `WORKSPACE_IMAGE_ID=sha256:<64 hex>` pins the image; a `name@sha256:<digest>` `WORKSPACE_IMAGE` is a pin too. Before the worker takes a job the local image is inspected (never pulled): no image with that id, a different id, a digest not among the image's repo digests, or an unreachable Docker refuses the start (`ConfigurationError`; no fallback image). With an id set, every container (sandbox, validation, capture, resolver, installer, egress proxy) runs by that id, so a tag that moves later changes nothing; the tag itself is then not compared. With only a digest reference the containers run by that digest reference (immutable too). An unpinned tag logs `execution_image_unpinned` in development and is **refused** when `REQUIRE_PINNED_EXECUTION_IMAGE=true` or `APP_ENV` is `staging`/`production`. Without a pin the dependency preparer still runs its containers by the image id it read for the bundle key. The check runs in the `worker` command's start (`cli/operations.py`; other entry points that build the runtime do not run it, but still run by the pinned id); every docker client call of the start check gets only `PATH`, `HOME` and `DOCKER_*`. The browser image is not covered; image signatures are not verified; a compromised Docker daemon is out of scope.

**Release identity (staging and production).** `release/execution-image.json` (schema in `execution/docker/release_manifest.py`) is the one reviewed identity of the Python execution image: `schema_version` 1, `profile` `python`, `repository` (a registry path, no tag), `digest` (the registry manifest digest: what `repository@digest` pulls; publish a single-platform manifest, not an index), `platform` (`linux/amd64` or `linux/arm64`), `image_id` (the local Docker image id of that artifact on that platform), `source_commit`, `build_run`. The three identifiers are never compared with one another: the digest must be among the local image's RepoDigests, the id must equal the inspected id, the platform must equal the image's `os/architecture`. In `staging`/`production` the worker's start (`composition.require_execution_image`, after the pin rule above) loads the manifest (missing or invalid, duplicate keys and unknown fields included: refused with `manifest_missing`/`manifest_invalid`), requires `WORKSPACE_IMAGE` to be exactly `repository@digest` and `WORKSPACE_IMAGE_ID`, when set, to be the manifest id (`execution_image_not_approved` otherwise: a tag, another digest, another registry), and inspects the local image (`execution_image_mismatch`, `execution_image_platform_mismatch`, `execution_image_missing`, `execution_image_unverifiable`). Nothing is pulled and no other image is tried. Every container then runs by the manifest's image id (`composition._image`), so a moved reference cannot change what runs; a manifest that becomes unreadable later fails adapter construction. Development and test never read the manifest: they keep the explicit local image and the optional pin. The manifest is read once per process (a new manifest needs a worker restart) and is found relative to the source checkout (`release/` at its root), so it is a checkout deployment rule; an install without that file fails closed with `manifest_missing`. `image_id` is Docker's `.Id` on the classic (overlay2) image store, the store of the release runners; a host using the containerd image store reports another value for `.Id` and is refused as a mismatch (fail closed), not silently accepted. The workflow sets `BUILDX_NO_DEFAULT_ATTESTATIONS` so the push is a single-platform manifest. `workflow_dispatch` can run on any branch: the candidate records its `source_commit`, and only a reviewed commit of the manifest approves it. A digest says which bytes, not who built them or whether the source was reviewed: **no signature or provenance attestation is verified.** The manifest is changed only by a reviewed commit. `.github/workflows/execution-image-release.yml` (manual) builds once (`docker/execution`), pushes to GHCR with `packages: write` in that job only, resolves exactly one registry digest, then a second job on a fresh runner pulls **that digest**, logs out of the registry, runs `check_execution_image.py check` and `linux_sandbox_acceptance.py --require-linux` on it, and uploads `scripts/execution_release_candidate.py`'s candidate manifest with the evidence. It approves nothing and deploys nothing. **Rollback:** point `release/execution-image.json` back to a previously approved entry through review (its digest must still exist in the registry), load it by digest on the host, restart the worker.

**Limits by container.** Execution containers (sandbox, validation, capture): cpus, memory (= swap), pids, `nofile`, `fsize`, tmpfs size. Resolver, installer and default-CA reader (`DockerDependencyPreparer._container`): memory (= swap), pids, `--cpus` (`WORKSPACE_CPU_LIMIT`), `nofile=1024`, `core=0`, and `fsize`: the bundle cap `DEPENDENCY_MAX_BYTES` for the resolver and CA reader, and 4x that for the installer (the installed tree may be 4x the wheels). Resolver egress proxy: memory (= swap) 128 MiB, `--cpus 0.5`, `nofile=1024`, pids 64. Not set: `ulimit nproc` (it counts every process of the worker's uid on the host; the pids limit is the bound), AppArmor (Docker's default profile applies where the host has one), `noexec` on every tmpfs (validation only). The dependency containers' fixed 512 MiB `/tmp` and 1 GiB memory are an existing ceiling on bundle size.

**Acceptance.** `tests/integration/test_linux_sandbox_acceptance.py` (marker `docker`) checks the kernel-enforced behaviour of the production sandbox container (no capabilities, no extra groups, `NoNewPrivs`, an active seccomp filter, read-only root, no Docker socket or host path, bounded tmpfs, no route or network, `fsize`, pids, cpu quota, timeout and background kill, no worker secret in the environment), of a validation container (memory limit) and of the resolver and installer containers (limits, hardening flags, no secrets), plus image pinning. The validation container's hardening is asserted by `test_workspace_limits_docker.py`; the egress proxy by unit argv tests and `test_resolver_network.py` only. `scripts/linux_sandbox_acceptance.py` runs these files, records the engine, kernel, security modules and image id, and **only a run on a genuine Linux Docker Engine (not Docker Desktop or another VM: the engine's kernel must be the host's; not rootless; a local socket) in which every selected test passed and none was skipped counts as Linux acceptance.** A second execution image needs that run, a pinned image, and the pin enforced for the deployment. The harness also requires `WORKSPACE_IMAGE_ID` to be set and equal to the id the image tag resolves to (`image_identity` `verified`); with `--require-linux` a missing, malformed or mismatching pin, or a non-genuine engine, is refused before any test runs, and the evidence file still records why. **CI:** `.github/workflows/linux-sandbox-acceptance.yml` (manual `workflow_dispatch`, `contents: read`, no secrets) pulls both approved images by the digests in `release/execution-image.json` and `release/browser-image.json` (the packages are public; nothing is built), requires each pulled image id to equal the manifest's, runs the harness with `--require-linux` once for the Python profile and once for the browser profile, then `tests/integration/test_cross_runtime_docker.py` (no shared mount or network, no Docker socket, no route from repository code to the browser proxy) on a GitHub-hosted Ubuntu runner, and uploads both evidence files and the three logs as one artifact. The tested application code, including the mounted browser policy proxy, is the dispatched commit. The evidence records the pin source (`pulled-by-digest`) and the run (commit, run id, runner image), and every selected test file must have produced a result. The harness also records (does not require) the engine's default runtime, runtimes, storage driver and whether daemon user-namespace remapping is active, starts pytest without `PYTEST_ADDOPTS`/`PYTEST_PLUGINS` from the environment, and sums every JUnit testsuite. AppArmor, SELinux, userns-remap and an alternative runtime are an opt-in tier that needs its own acceptance run; the required controls are those the code sets itself (no capabilities, seccomp filter, `no-new-privileges`, read-only root, no network, cgroup limits). A green workflow is evidence only if the uploaded `counts_as_linux_acceptance` is `true`. On a Linux host (EC2), `make sandbox-check` runs the same harness with `--require-linux`.

**Acceptance status and scope (2026-12-12).** *Linux verified* (genuine Linux Docker Engine 28 on Ubuntu 24.04, kernel 7.0.0-1020-azure, both approved images by digest): [GitHub run 48950123356](https://github.com/mr-nishanth/ai-code-change-agent/actions/runs/48950123356) on commit `e27a761` (2026-12-12): Python profile 106 tests, browser profile 47 tests, cross-runtime boundary 4 tests, none skipped, `counts_as_linux_acceptance: true` for both profiles, nothing left running. It covers a browser failure, a Python failure, concurrent browser sessions, repeated runs, no PID/IPC/user-namespace sharing, a UDP probe and the sandbox open-file limit. *Locally verified only* (Docker Desktop, never Linux acceptance): the same tests on a Mac. *Not verified:* real AWS, a live Jira webhook, and any Linux host other than the GitHub-hosted runner. The workflow's boundary step writes `var/cross-runtime-junit.xml`, a following step fails on any skip, failure or empty run, and a last step fails when any `aica.managed` container or per-job browser network is left behind (the resolver's internal network is created once and kept by design). The Python profile selects eight files, including `test_dependency_bundle_docker.py`, `test_pytest_plugins_docker.py`, `test_resolver_tls_docker.py` and `test_result_capture_docker.py`, which exercise the dependency installer, the resolver TLS path, the pytest plugins and result capture on real containers (they need the public package index; the Linux workflow has it). No old image is tested: the project is in development and keeps no compatibility with superseded images; the `execution_image_outdated` fail-closed path stays covered by the unit test `test_result_capture_runtime.py`. The browser proxy listens on the default bridge as well as the job's private network (its way out); it still cannot reach any denied destination, and the browser containers never join the bridge.

**Deep Agents documentation check (2026-12-12).** Compared with the current Deep Agents docs (sandboxes, backends, permissions, browser use). `DockerSandbox` subclasses `BaseSandbox`, the documented contract behind the `execute` tool, and the docs' requirement that a sandbox keep the agent away from credentials, host files and the network is met by Docker flags (no network, no secrets, read-only root, writes only in the workspace), not by prompts. ACCA does not use `FilesystemBackend`, `LocalShellBackend` (the docs say it has no isolation) or `FilesystemPermission` rules (the docs say a call with no matching rule is allowed); those limits are enforced one layer lower, by the container. The docs run a browser inside the sandbox or use a remote provider; ACCA runs a separate browser container behind a policy proxy so a Story-named target cannot be used for SSRF, a risk the docs name but give no control for. No defect found and no migration is warranted. Checked against the docs only; the Deep Agents SDK source was not re-read.

## 8. GitHub integration

- **Authentication** (`integrations/github/authentication.py`): one personal access token, `APP_GITHUB_TOKEN` (`SecretStr`), fine-grained (`github_pat_[A-Za-z0-9_]{20,250}`, `core/config.py` `GITHUB_PAT_RE`) or classic (`GITHUB_CLASSIC_TOKEN_RE`; the live check requires the `repo` scope, `public_repo` for a public repository, from `X-OAuth-Scopes`). Commits use the configured `CommitIdentity` as author and committer. `GitHubTokenAuth` is built once per process (`composition.build_github_auth`), None without a token; the worker refuses to start without it. `GitHubTokenAuth.headers()` gives `Authorization: Bearer <token>`, `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2022-11-28`; it hides the token from `repr` and refuses pickling. The live check, `GitHubBaselineReader` and `GitHubPublisher` take `auth=`. Required fine-grained permissions: Metadata read, Contents read/write, Pull requests read/write. A 401 is `github_token_invalid` (not retried, not transient); 403/404 on a repository re-check after authorisation is `repository_operation_not_authorized` (the publisher re-checks before its first write and again immediately before the draft PR POST); a 403 on a write is `github_required_permission_missing` with the operation (`contents` or `pull_requests`) recorded on the delivery result; every request goes through the shared `GitHubRequestPolicy` (`integrations/github/http.py`): rate limits (primary, secondary, Retry-After seconds or HTTP date, reset measured against GitHub's `Date`, jitter, a gate per credential keyed by a SHA-256 digest of the Authorization header) wait inline up to `GITHUB_RATE_LIMIT_INLINE_WAIT_SECONDS`, else reschedule the job with the delay; idempotent reads retry 5xx and transport errors with jittered backoff; writes are never re-sent (the publisher reconciles); each job has a request budget (`GITHUB_MAX_REQUESTS_PER_JOB`). Status mapping: docs/SETUP-GITHUB-PAT.md "Rate limits and edge cases". No git CLI: every Git operation is REST.
- **Publishing** (`integrations/github/publisher.py`): Git Database REST API only: `git/blobs`, `git/trees`, `git/commits`, `git/refs` (create only), `pulls`. No force, merge, delete or default-branch write. Remote state is re-read before writes for reconciliation.
- **Same-PR revision** (ADR-022, `update_existing_branch(request, pr_number=)`): `request.base_commit_sha` is the head the revision started from and `request.branch` the PR's branch (`pull_request` None). Order: local preflight (branch never the default branch); owner PAT; `GET /repos` re-check; `GET /pulls/{n}` (open and not merged else `revision_pr_closed`; head ref, head repository id and base must match else `pr_head_changed`); `_verify_base` at the expected head; expected commit computed (parent = expected head); `GET git/ref/heads/<branch>`: already the expected commit = reconciled retry, not the expected head (or the PR head moved) = `pr_head_changed` with no write; else blobs/tree/commit and `PATCH git/refs/heads/<branch>` `{"sha", "force": false}` (422 = not a fast-forward: `pr_head_changed` unless the ref already holds the commit); a final `GET /pulls/{n}` must show the new head. Outcome `PULL_REQUEST_UPDATED`. `_Api.call` refuses any PATCH other than that path and exact body. `pull_request(target, number)` is the read-only live PR state used by the revision handler.
- **Naming** (`domain/repositories/branch.py`): branch `aica/<issue-key lower>-a<n>-<changeset sha[:12]>`, or `GIT_BRANCH_FORMAT` exactly as written (placeholders `{key}` required, `{key_lower}`, `{attempt}`, `{id}`; `{id}` = sha256 of attempt id and changeset sha, 12 hex). The publisher writes only `is_delivery_branch(branch, request.issue_key)` names (the default name of that key, or a safe ref of at most 120 characters holding the key) and never the default branch; the one ref update is bound to the exact branch of the revision. An existing branch at any commit but the delivery's own is `branch_conflict`, and the Jira comment says to rename or delete it. A closed pull request of another commit (the name was used by a branch since deleted) is ignored; the delivery's own closed or merged pull request, or any other open one, is `pull_request_conflict`. The commit message (`application/delivery/naming.py`) contains identifiers and hashes only.
- **Pull request**: `PullRequestSpec(draft=True)`; the body states it is never merged automatically (`application/delivery/pull_request.py:28-59`).
- **No switch**: the publisher is registered whenever GitHub credentials are configured (`composition.py` `build_delivery_publishers`) and then requires the commit identity.
- **Protected paths** (`application/workspaces/paths.py:14-61`: dot-file or dot-directory components, `Jenkinsfile`, SSH key and host files, Dockerfiles and compose files, key and certificate stores, `*-ci.yml`, `pipelines.yml`) are checked at plan scope (`steps.py:349`), the automatic PLAN policy (`steps.py:628-629`), runtime `apply_changes` (`runtime.py:382-383`), validation (`validation/rules.py:42-48`) and the publisher (`publisher.py:181-182`).

## 9. Durable Jira reporting

- On whenever Jira REST (the base URL, email and token) is configured (`composition.py` `build_jira_reporter`). The issue re-read uses the same read-only REST client and is always required by the worker.
- `DurableJiraReporter` = `JiraOutcomeReporter` + `DynamoJiraReportStore` (`composition.py:558-561`).
- Report ids: `attempt-<aid>`, `intake-<rid>`, `parent-<pid>-r<n>` (`application/jira/reports.py:137-140`; `orchestration/intake.py:229-231`).
- Store (`persistence/dynamodb/jira_report_store.py:1-31`): `TEXT` (write-once text + SHA-256) and `REPORT` (state, attempts, `next_retry_at`, `last_error`, `comment_id`, claim token, `row_version`); unsettled reports in GSI3 `REPORTDUE`; settled ones get `expires_at` (90 days).
- A report is stored before what it reports is written; a stored report whose premise no longer holds is cancelled (`FAILED_PERMANENT` `report_cancelled`) (`reports.py:232-239`).
- Delivery (`reports.py:9-57`, `:297-310`): a claim moves a due `PENDING` or a stale (300 s) `IN_PROGRESS` report to `IN_PROGRESS` and counts one round. Up to `TRIES_PER_ROUND=3` POSTs per round with pauses up to 10 s (`Retry-After` honoured); between rounds 30 s doubling to 900 s with jitter; after `MAX_ROUNDS=6`, `FAILED_PERMANENT` `retries_exhausted:<code>`. The maintenance round handles at most 10 reports within 45 s.
- Dedupe marker: the comment ends with `Report ID: aica-report-<id>`; before any repeat POST the newest comments written by the reporting account (`/myself`) are searched for the marker; a match is recorded as `POSTED` (`reports.py:14-16`; `integrations/jira/reporting.py:121-123`, `:180-221`). Residual duplicate windows are documented at `reports.py:24-33`.
- Classification: permanent for HTTP 400, 401, 403, 404, 405, 410, 413, 422 and an invalid issue key; retryable for 429, 5xx, timeout and transport errors (`integrations/jira/reporting.py:24-80`, `:159-170`). Body is ADF, at most 8000 characters.
- Reporting never changes the execution outcome (`reports.py:21-22`; `steps.py:1017`).

## 10. Artifact storage

- `S3ArtifactStore` on `S3_BUCKET_NAME` (`composition.py:279-289`).
- Keys: `artifacts/<request-uuid>/<attempt-uuid>/<artifact-id>.blob` and `.meta.json`; the same bucket holds checkpoint offload under `checkpoints/` (`execution/s3_artifacts.py:4-5`, `:55-57`).
- Write-once: `PutObject` with `IfNoneMatch="*"`; never updated or deleted (`s3_artifacts.py:8-10`).
- Integrity: every read re-hashes the bytes and compares size and SHA-256 with the metadata; callers compare with the hash recorded in DynamoDB (`load_verified`) (`s3_artifacts.py:11-19`; `application/artifacts/hashing.py`).
- Id `art_<32 hex>`. Kinds: `repository_snapshot`, `repository_dependencies`, `implementation_plan`, `changeset`, `implementation_report`, `validation_report`, `validation_evidence`, `delivery_manifest`, `delivery_result`, `delivery_progress`, `dependency_lock`, `dependency_unavailable`, `automatic_decision`, `jira_report`, `cross_repo_contract`, `jira_attachment`, `jira_attachments`, `browser_screenshot`, `browser_evidence` (`application/artifacts/models.py`).
- Redaction: refuse-on-secret for snapshot, dependencies, plan, changeset, manifest and cross-repo contract; redact for reports, evidence, delivery results, dependency lock and unavailability records, and the attachment manifest; store verbatim (never decoded) only for `jira_attachment` (untrusted attachment bytes) and `browser_screenshot` (`application/artifacts/service.py`, `STORE_VERBATIM`).
- Limits: `ARTIFACT_MAX_BYTES` (5 MiB) per artifact, `ARTIFACT_MAX_ATTEMPT_BYTES` (100 MiB) per attempt; changed-file read cap 1 MiB (`steps.py:280`).
- Lifecycle: no lifecycle or retention rule for `artifacts/` in the repository (UNVERIFIED for production).

## 11. State machines

All diagrams use the enum values in the code. A transition not drawn is not allowed.

### 11.1 Request lifecycle

The request status is a string projection (`domain/changes/models.py:72-81`; `domain/changes/states.py:11-15`; `application/changes/service.py:119-130`): `RECEIVED` before any attempt; `BLOCKED` when no attempt will start from the intake (refusal, or the intake job ended `DEAD` by any path); otherwise the status of the current attempt. For a multi-repository issue the coordinator sets the request status itself (`set_request_status`): `BLOCKED` when the start is refused, `PENDING` when the parent starts or a child is retried, and the parent's final status (`COMPLETED`, `PARTIALLY_COMPLETED`, `FAILED`) when it finishes (`application/multirepo/coordinator.py:248`, `:271`, `:335`, `:704`).

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: webhook accepted (one transaction)
    RECEIVED --> BLOCKED: intake refused, or intake job DEAD before any attempt
    RECEIVED --> AttemptProjection: single repository, attempt started
    state AttemptProjection {
        [*] --> mirrors_current_attempt_status
    }
    RECEIVED --> ParentProjection: multi-repository start
    state ParentProjection {
        [*] --> PENDING: parent started or child retried
        PENDING --> COMPLETED: parent finished
        PENDING --> PARTIALLY_COMPLETED: parent finished
        PENDING --> FAILED: parent finished
        COMPLETED --> PENDING: retry-child
        PARTIALLY_COMPLETED --> PENDING: retry-child
        FAILED --> PENDING: retry-child
    }
    RECEIVED --> BLOCKED_MR: multi-repository start refused
    state "BLOCKED" as BLOCKED_MR
    BLOCKED --> [*]
```

### 11.2 Job lifecycle (`JobStatus`)

`application/jobs/queue.py:12-16`; `persistence/dynamodb/job_queue.py:266-488`, `:528-576`.

```mermaid
stateDiagram-v2
    [*] --> QUEUED: enqueue (GSI3 DISPATCH)
    QUEUED --> RUNNING: claim (due, attempts left)
    RUNNING --> RUNNING: heartbeat, or re-claim after lease expiry (attempts left)
    RUNNING --> QUEUED: retryable failure (backoff, same SQS message)
    RUNNING --> SUCCEEDED: handler returned
    RUNNING --> DEAD: JobFailedError, no_handler, or last attempt failed
    RUNNING --> DEAD: lease expired with attempts exhausted (lease_expired_attempts_exhausted)
    SUCCEEDED --> [*]: GSI3 keys removed, TTL 90 days
    DEAD --> [*]: GSI3 DEADHOOK until the dead hook ran, TTL 90 days
```

A shutdown release keeps the job `RUNNING` with an expired lease (attempt refunded), so the next claim takes it.

### 11.3 Attempt lifecycle (`AttemptStatus`)

`domain/changes/states.py:21-55`. Every non-terminal state except `REPORTING` may also go to `FAILED` or `CANCELLED`; those edges are drawn once for readability.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PREPARING
    PREPARING --> PLANNING
    PREPARING --> BLOCKED
    PLANNING --> AWAITING_PLAN_APPROVAL
    PLANNING --> BLOCKED: dependency policy
    AWAITING_PLAN_APPROVAL --> IMPLEMENTING: valid PLAN approval for plan hash
    AWAITING_PLAN_APPROVAL --> REJECTED
    IMPLEMENTING --> VALIDATING
    IMPLEMENTING --> BLOCKED: dependency policy
    VALIDATING --> IMPLEMENTING: repair after FAILED (AGENT_MAX_REPAIR_CYCLES not used up, progress made)
    VALIDATING --> BLOCKED: validation could not prove anything (no cycle)
    VALIDATING --> AWAITING_FINAL_APPROVAL
    AWAITING_FINAL_APPROVAL --> DELIVERING: valid FINAL approval for manifest hash
    AWAITING_FINAL_APPROVAL --> REJECTED
    DELIVERING --> REPORTING
    REPORTING --> COMPLETED
    state "any of PENDING, PREPARING, PLANNING, AWAITING_PLAN_APPROVAL, IMPLEMENTING, VALIDATING, AWAITING_FINAL_APPROVAL, DELIVERING" as NonTerminal
    NonTerminal --> FAILED
    NonTerminal --> CANCELLED
    COMPLETED --> [*]
    BLOCKED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
```

`FAILED` from a gate state happens with `checkpoint_expired` (`states.py:47`).

### 11.4 Durable Jira report lifecycle (`ReportState`)

`application/jira/reports.py:5-19`, `:68-72`, `:232-239`, `:262-343`; `persistence/dynamodb/jira_report_store.py:186-208` (cancel is PENDING-only). A missing text item (`report_text_missing`) and `reporting_disabled` settle inside a claimed round.

```mermaid
stateDiagram-v2
    [*] --> PENDING: stored (TEXT + REPORT), due now
    PENDING --> IN_PROGRESS: claim (due), one round counted
    IN_PROGRESS --> IN_PROGRESS: stale claim (300 s) taken over
    IN_PROGRESS --> POSTED: Jira confirmed, or marker found
    IN_PROGRESS --> PENDING: retryable failure (next_retry_at)
    IN_PROGRESS --> FAILED_PERMANENT: permanent error, MAX_ROUNDS reached, text missing, or Jira not configured
    PENDING --> FAILED_PERMANENT: cancelled (report_cancelled)
    FAILED_PERMANENT --> PENDING: reports requeue (not for cancelled or text missing)
    POSTED --> [*]: TTL 90 days
    FAILED_PERMANENT --> [*]: TTL 90 days
```

### 11.5 Multi-repository parent and child

Implemented in `application/multirepo/coordinator.py` and `orchestration/intake.py`, `orchestration/dead_jobs.py`; enums in `application/multirepo/models.py:12-44`.

Parent (`ParentStatus`):

```mermaid
stateDiagram-v2
    [*] --> RUNNING: start (all repositories resolved, graph valid)
    [*] --> BLOCKED: start refused (any repository or dependency problem)
    RUNNING --> COMPLETED: all children COMPLETED
    RUNNING --> PARTIALLY_COMPLETED: some children COMPLETED
    RUNNING --> FAILED: no child COMPLETED
    COMPLETED --> RUNNING: retry-child (reopen)
    PARTIALLY_COMPLETED --> RUNNING: retry-child (reopen)
    FAILED --> RUNNING: retry-child (reopen)
```

Child (`ChildStatus`):

```mermaid
stateDiagram-v2
    [*] --> WAITING: created with the parent
    WAITING --> QUEUED: dependencies COMPLETED with contract (code_change.child job)
    WAITING --> BLOCKED: upstream failed or published no contract
    QUEUED --> RUNNING: ChildHandler starts its attempt
    RUNNING --> RUNNING: handler re-run after a crash
    RUNNING --> COMPLETED: child_finished, attempt COMPLETED
    RUNNING --> REJECTED: child_finished, attempt REJECTED
    RUNNING --> FAILED: attempt ended otherwise, or child job DEAD
    QUEUED --> FAILED: child job DEAD, or child_finished with attempt not COMPLETED
    FAILED --> WAITING: retry-child (runs + 1, new attempt)
    REJECTED --> WAITING: retry-child
    BLOCKED --> WAITING: retry-child, or upstream retried (upstream_*)
```

`child_finished` updates from `{QUEUED, RUNNING}` (`coordinator.py:572-573`); retry from `{FAILED, REJECTED, BLOCKED}` (`coordinator.py:672-702`).

Parent report round (`ReportState` in `application/multirepo/models.py:34-44`): `PENDING` (stored as null) -> `IN_PROGRESS` -> `SUCCEEDED`, `RETRYABLE_FAILURE` or `PERMANENT_FAILURE`; `RETRYABLE_FAILURE` can be claimed again; `DISABLED` when Jira REST is not configured. When the parent's durable report settles, `settle_report` maps `POSTED` to `SUCCEEDED`, `FAILED_PERMANENT` to `PERMANENT_FAILURE`, and an unsettled report to `RETRYABLE_FAILURE` (`report_delivery_pending`).

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_PROGRESS: claim_report
    RETRYABLE_FAILURE --> IN_PROGRESS: claim_report
    IN_PROGRESS --> IN_PROGRESS: stale claim taken over
    IN_PROGRESS --> SUCCEEDED
    IN_PROGRESS --> RETRYABLE_FAILURE
    IN_PROGRESS --> PERMANENT_FAILURE
    [*] --> DISABLED: Jira REST not configured
```

## 12. Configuration reference

Env names are case-insensitive. No values of secrets are shown; secrets are `SecretStr` (or, for the GitHub key, a file path). "Process": L (webhook Lambda), W (worker), CLI. Line numbers refer to `core/config.py`. Settings are read from the environment and `.env`; see [../CONFIGURATION.md](../CONFIGURATION.md).

### 12.1 Fields

The tables below are not complete. Jira attachment, browser, approval (`APPROVAL_*`), `CORPORATE_CA_FILE` and other settings are in [../CONFIGURATION.md](../CONFIGURATION.md) and `core/config.py`.

**Application**

| Env var | Default | Required | Secret | Process | Purpose |
|---|---|---|---|---|---|
| `APP_ENV` | `development` | no | no | all | `development`, `test`, `staging` or `production`; drives the guards in 12.2 (:69) |
| `LOG_LEVEL` | `INFO` | no | no | all | log level (:73) |
| `LOG_JSON` | `true` | no | no | all | JSON logs (:74) |

**AWS**

| Env var | Default | Required | Secret | Process | Purpose |
|---|---|---|---|---|---|
| `APP_AWS_REGION` | `us-east-1` | no | no | all | AWS region (:81) |
| `APP_AWS_ENDPOINT_URL` | none | yes in development/test; forbidden in staging/production | no | all | Floci endpoint (:82, :403-427) |
| `DYNAMODB_TABLE_NAME` | `acca-local-app` | no | no | all | application table (:83-85) |
| `DYNAMODB_CHECKPOINT_TABLE_NAME` | `acca-local-checkpoints` | no | no | W | checkpoint table (:86-88) |
| `DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME` | `acca-local-repository-mappings` | no | no | W, CLI | keyword to repository mapping table (ADR-023) |
| `SQS_JOB_QUEUE_NAME` | `acca-local-jobs` | no | no | W, CLI | job queue (:89-91) |
| `S3_BUCKET_NAME` | `acca-local-artifacts` | no | no | W | artifacts and checkpoint offload (:92-94) |
| `CHECKPOINT_TTL_DAYS` | `30` | no | no | W | checkpoint TTL (:98-100) |
| `JIRA_DELIVERY_RETENTION_DAYS` | `30` | no | no | L | delivery record TTL (:101-103) |

**Jira**

| Env var | Default | Required | Secret | Process | Purpose |
|---|---|---|---|---|---|
| `JIRA_BASE_URL` | none | yes for the worker | no | W | Jira Cloud https origin (:106, :258-266) |
| `JIRA_EMAIL` | none | yes for the worker | no | W | REST basic auth user (:107) |
| `JIRA_API_TOKEN` | none | yes for the worker | yes | W | REST basic auth token (:108) |
| `JIRA_WEBHOOK_SECRET` | none | to enable the webhook; the Lambda refuses to start without it in staging/production | yes | L | HMAC secret, at least 16 characters (:109) |
| `JIRA_PROJECT_KEYS` | empty | to enable the webhook; the Lambda refuses to start without it in staging/production | no | L | comma-separated project allow-list (:110, :244-256) |
| `JIRA_WEBHOOK_EVENT` | `jira:issue_created` | no | no | L | accepted issue event (:112) |
| `JIRA_WEBHOOK_MAX_BODY_BYTES` | `1048576` | no | no | L | body cap, 1 KiB to 10 MiB (:113) |
| `JIRA_CONNECT_TIMEOUT_SECONDS` | `5.0` | no | no | W | REST connect timeout (:115) |
| `JIRA_READ_TIMEOUT_SECONDS` | `20.0` | no | no | W | REST read timeout (:116) |
| `JIRA_MAX_RETRIES` | `3` | no | no | W | REST retries (:117) |
| `JIRA_MAX_RESPONSE_BYTES` | `5242880` | no | no | W | response cap (:118) |
| `JIRA_COMMENT_PAGE_SIZE` | `100` | no | no | W | comment page size (:119) |
| `JIRA_MAX_COMMENTS` | `500` | no | no | W | comments read at most (:120) |

**GitHub**

| Env var | Default | Required | Secret | Process | Purpose |
|---|---|---|---|---|---|
| `APP_GITHUB_TOKEN` | none | yes for the worker | **yes** | W, CLI | the one GitHub token (fine-grained recommended; classic accepted); staging/production: from AWS Secrets Manager |
| `GIT_COMMIT_IDENTITY_NAME`, `GIT_COMMIT_IDENTITY_EMAIL` | none | yes, for the worker | no | W | author and committer of every commit |
| `GIT_BRANCH_FORMAT` | none | no | no | W | delivery branch names, e.g. `feature/{key}` ([CONFIGURATION.md](../CONFIGURATION.md#branch-names)); unset: `aica/...` |

**LLM and Deep Agent**

| Env var | Default | Required | Secret | Process | Purpose |
|---|---|---|---|---|---|
| `LLM_PROVIDER` | `anthropic` | `bedrock` in staging/production | no | W | `anthropic` or `bedrock` (:133) |
| `LLM_MODEL` | none | yes for the worker | no | W | model id (:134) |
| `ANTHROPIC_API_KEY` | none | with `anthropic` | yes | W | Anthropic key; also enables `search_docs` (:135) |
| `BEDROCK_REGION` | none | with `bedrock` | no | W | Bedrock region (:138) |
| `BEDROCK_CREDENTIALS_PROFILE` | none | no | no (profile name) | W | named AWS profile (:139) |
| `BEDROCK_ENDPOINT_URL` | none | no; development/test only | no | W | Floci Bedrock proxy (:144-146, :429-453) |
| `LLM_REQUEST_TIMEOUT_SECONDS` | `180.0` | no | no | W | model request timeout (:147) |
| `LLM_MAX_RETRIES` | `2` | no | no | W | model retries (:148) |
| `LLM_MAX_OUTPUT_TOKENS` | `8192` | no | no | W | max output tokens (:149) |
| `LLM_CONTEXT_TOKENS` | `128000` | no | no | W | usable context; drives context editing (:152) |
| `LLM_REQUESTS_PER_MINUTE` | none (unlimited) | no | no | W | client-side pacing (:154) |
| `LLM_PRICING_FILE` | none | no | no | W | JSON price override (:156) |
| `DEEP_AGENT_RECURSION_LIMIT` | `250` | no | no | W | graph recursion limit per phase (:157) |
| `DEEP_AGENT_MAX_MODEL_CALLS` | `80` | no | no | W | model calls per phase (:160) |
| `LLM_MAX_COST_PER_PHASE_USD` | `2.0` | no | no | W | USD budget per phase (:161) |
| `DEEP_AGENT_EXECUTE_TIMEOUT_SECONDS` | `300` | no | no | W | timeout of one `execute` command (:162) |
| `DEEP_AGENT_RUN_TIMEOUT_SECONDS` | `5400` | no | no | W | wall clock per phase (:163) |

**Sandbox and artifacts**

| Env var | Default | Required | Secret | Process | Purpose |
|---|---|---|---|---|---|
| `WORKSPACE_ROOT` | none | yes for the worker | no | W | absolute workspace directory (:166) |
| `ARTIFACT_ROOT` | none | yes for the worker (dependency bundles) | no | W | absolute directory for `dependency-bundles` (:167) |
| `WORKSPACE_IMAGE` | none | yes for the worker | no | W | Python execution image (:168) |
| `WORKSPACE_CPU_LIMIT` | `1.0` | no | no | W | `--cpus` (:169) |
| `WORKSPACE_MEMORY_LIMIT_MB` | `2048` | no | no | W | `--memory` (:170) |
| `WORKSPACE_PIDS_LIMIT` | `256` | no | no | W | `--pids-limit` (:171) |
| `WORKSPACE_DISK_LIMIT_MB` | `1024` | no | no | W | workspace total bytes, monitored |
| `WORKSPACE_TIMEOUT_SECONDS` | `7200` | no | no | W | sandbox lifetime (:173) |
| `WORKSPACE_MONITOR_INTERVAL_SECONDS` | `1.0` | no | no | W | workspace measurement interval (7.7) |
| `WORKSPACE_MONITOR_STALL_SECONDS` | `30.0` | no | no | W | scan time limit (fail closed) |
| `WORKSPACE_MAX_ENTRIES` | `100000` | no | no | W | files + directories in the work tree (>= 5000) |
| `WORKSPACE_MIN_FREE_MB` | `1024` | no | no | W | free-space floor of the workspace filesystem |
| `WORKSPACE_MAX_FILE_MB` | `256` | no | no | W | `--ulimit fsize` (one file) |
| `WORKSPACE_REAPER_GRACE_SECONDS` | `900` | no | no | W | reaper grace after a lease expired |
| `WORKSPACE_QUARANTINE_RETENTION_SECONDS` | `604800` | no | no | W | quarantine retention |
| `ARTIFACT_MAX_BYTES` | 5 MiB | no | no | W | per artifact (:174) |
| `ARTIFACT_MAX_ATTEMPT_BYTES` | 100 MiB | no | no | W | per attempt (:175) |

**Dependency preparation**

| Env var | Default | Required | Secret | Process | Purpose |
|---|---|---|---|---|---|
| `DEPENDENCY_INDEX_URL` | `https://pypi.org/simple` | no | no | W | the only index (:179) |
| `DEPENDENCY_MAX_PACKAGES` | `60` | no | no | W | wheels per bundle (:180) |
| `DEPENDENCY_MAX_BYTES` | 300 MiB | no | no | W | bundle size cap (:181) |
| `DEPENDENCY_TIMEOUT_SECONDS` | `600.0` | no | no | W | preparation timeout (:182) |
| `DEPENDENCY_ALLOW_UNVERIFIED_INDEX` | `false` | no | no | W | accept wheels without index hashes (:184) |
| `DEPENDENCY_RESOLVER_NETWORK` | `aica-dep-resolver` | no | no | W | internal Docker network (:186-188) |

**Reference fetching and search**

| Env var | Default | Required | Secret | Process | Purpose |
|---|---|---|---|---|---|
| `REFERENCE_SOURCES_FILE` | `config/reference_sources.yaml` | no | no | all (loaded in validation) | exact allowed hosts (:193, :345-347) |
| `REFERENCE_MAX_FETCHES` | `20` | no | no | W | fetches per phase (:196) |
| `REFERENCE_MAX_URL_CHARS` | `300` | no | no | W | URL length cap (:198) |
| `REFERENCE_MAX_REDIRECTS` | `3` | no | no | W | redirects, each re-checked (:199) |
| `REFERENCE_SEARCH_MAX_HITS` | `8` | no | no | W | hits per search (:200) |
| `REFERENCE_SEARCH_ENABLED` | `true` | no | no | W | offer `search_docs` (:202) |
| `REFERENCE_MAX_SEARCHES` | `5` | no | no | W | searches per phase (:203) |
| `REFERENCE_MAX_BYTES` | 1 MiB | no | no | W | response cap (:204) |
| `REFERENCE_TIMEOUT_SECONDS` | `20.0` | no | no | W | fetch timeout (:205) |

**Jobs and workflow**

| Env var | Default | Required | Secret | Process | Purpose |
|---|---|---|---|---|---|
| `WORKFLOW_APPROVAL_MODE` | `automatic` | no | no | W | `automatic` or `manual` gates (:224) |
| `MAX_CONCURRENT_JOBS` | `2` | no | no | W | claim slots per worker (:225) |
| `JOB_LEASE_SECONDS` | `300` | no | no | W | lease and SQS visibility (:227) |
| `JOB_HEARTBEAT_SECONDS` | `60` | no | no | W | heartbeat interval, at most lease / 2 (:228) |
| `JOB_MAX_ATTEMPTS` | `3` | no | no | L, W | attempts per job (:229) |
| `JOB_RELAY_SECONDS` | `30.0` | no | no | W | outbox relay interval (:233) |
| `JOB_SWEEP_SECONDS` | `300.0` | no | no | W | sweep and maintenance interval, at least the relay interval (:234) |
| `MULTI_REPO_MAX_REPOSITORIES` | `5` | no | no | W | repositories per issue (:235) |
| `AGENT_MAX_REPAIR_CYCLES` | `3` | no | no | W | validated implementation cycles per attempt incl. the first, 1 to 5; `max_repair_attempts` = cycles - 1 is derived |
| `AGENT_MAX_TOOL_CALLS_PER_RUN` | `200` | no | no | W | tool calls per agent phase run, 10 to 5000 (`ToolCallLimitMiddleware`, `agent_tool_call_limit`) |
| `AGENT_MAX_REVIEW_REVISIONS` | `3` | no | no | W | same-PR review revisions per pull request, 1 to 10, durable slots (ADR-022) |

### 12.2 Cross-field rules (`core/config.py:343-453`)

- `APP_GITHUB_TOKEN` must be a fine-grained or classic personal access token; `JIRA_OPTIONS_FIELD` must match `customfield_<number>`; the commit identity values are validated. Settings errors hide input values (`hide_input_in_errors`).
- Jira base URL, email and token: all or none.
- `JOB_HEARTBEAT_SECONDS * 2 <= JOB_LEASE_SECONDS`; `JOB_SWEEP_SECONDS >= JOB_RELAY_SECONDS`.
- `staging`/`production`: process-specific, not in Settings. The worker requires `LLM_PROVIDER=bedrock` (`composition.require_worker_environment`, `ConfigurationError`); the webhook Lambda requires `JIRA_WEBHOOK_SECRET` and `JIRA_PROJECT_KEYS` (`WebhookHandler.from_settings`, `WebhookNotConfiguredError`, answered 503 `webhook_not_configured`).
- `development`/`test` require `APP_AWS_ENDPOINT_URL` (http, loopback or single-label Docker host, no path or credentials); `staging`/`production` forbid it (`:403-427`, `:497-512`). Ambient AWS profile and config files are disabled locally and `AWS_ENDPOINT_URL*` is ignored (`integrations/aws/clients.py:38-53`).
- `BEDROCK_ENDPOINT_URL`: development/test only, `bedrock` provider only, no named profile (`:429-453`).

## 13. CLI reference

Program `ai-code-change`, global `--json` (`cli/main.py:65-73`). There is no HTTP admin API (`cli/main.py:68`).

| Command | Purpose | Evidence |
|---|---|---|
| `worker [--once]` | run the job worker | `cli/operations.py:41-42`, `:104-164` |
| `reports list [--state S] [--limit N]` | newest durable Jira reports and their state | `cli/operations.py:43-51`, `:226-250` |
| `reports show <report_id>` | one report (never its text) | `cli/operations.py:52-53` |
| `reports requeue <report_id>` | post a permanently failed report again | `cli/operations.py` |
| `jobs dlq [--max 1..10]` | peek at DLQ messages (no redrive) | `cli/operations.py:54-61`, `:256-271` |
| `costs [--issue K] [--attempt U] [--session U]` | LLM cost reports from the ledger | `cli/operations.py:62-65`, `:167-183` |
| `changes show <attempt>` | an attempt and its approvals | `cli/operations.py:73-74` |
| `changes approve <attempt> --gate PLAN or FINAL --sha256 H` | record a hash-bound approval and enqueue a resume job | `cli/operations.py:75-85`, `:210-223` |
| `changes reject <attempt> --gate PLAN or FINAL --sha256 H [--reason R]` | record a rejection; the reason is refused if it looks like a secret | `cli/operations.py:75-96` |
| `changes retry-child <child>` | re-run a failed, rejected or blocked child | `cli/operations.py:68-72`, `:189-192` |
| `changes revoke <attempt> <approval>` | revoke one sealed approval so delivery cannot use it | `cli/operations.py` |
| `github verify` | read-only PAT check: owner, expiry, accessible repositories | `cli/github.py` |
| `mappings list`, `add`, `update`, `enable`, `disable` | maintain the keyword to repository mappings | `cli/mappings.py` |
| `acceptance local [--root P]` | local technical acceptance gates; never grants owner authorization | `cli/acceptance.py` |

## 14. Observability

- **Logging:** structlog, JSON by default, ISO UTC timestamps, context variables (`request_id`), a redaction processor for keys matching `secret`, `token`, `password`, `authorization`, `signature`, `api_key`, `credential`; output to stdout (`core/logging.py:10-42`). Configured by the webhook Lambda (`WebhookHandler.from_settings`) and the worker (`cli/operations.py:107`). Issue text is never logged (`application/jobs/worker.py:214`).
- **Event names** include `webhook_processed`, `job_claimed`, `job_succeeded`, `job_dead`, `job_lease_lost`, `automatic_decision`, `workflow_finished`, `jira_report_cancelled`.
- **Request ids:** the webhook Lambda takes the first value matching `^[A-Za-z0-9._-]{1,128}$` from the `X-Request-ID` header, the API Gateway `requestContext.requestId` or the Lambda `aws_request_id`, else generates one; it binds it to the log context and returns it in the `x-request-id` response header and in error bodies (`ingress/lambda_handler.py` `_request_id`).
- **Health:** none. FastAPI, its `/health/live` and `/health/ready` routes and the API container were removed (ADR-016).
- **Tracing:** none (6.7).
- **Costs:** per-attempt and session reports (6.6), `ai-code-change costs`.
- **Metrics and alarms:** none in code. No log shipping in code (UNVERIFIED for production).

## 15. Known code findings

**Documented, not fixed in this change.** Each item was observed in code at `cfb5d1d` and re-checked at `1a6e4a9`.

| # | Finding | Evidence |
|---|---|---|
| F1 | STS `caller_identity` is attribution, not authentication. `actor_verified` does not authorise delivery. With `APPROVAL_SIGNING_KEY`, `authorize_delivery` rejects a forged, expired, revoked, or replayed seal immediately before the GitHub write. A `PutItem` without the key is not an approval. Staging and production, and any process with GitHub credentials configured, refuse to start without the key. Development and test without GitHub credentials still accept unsigned rows. Worker `DeleteItem` is denied on `APRX#` and `APRU#` by `access_policy.py`. Floci does not enforce that policy. An identity with `dynamodb:*` can still delete those rows. A stolen key can still sign. Attaching the policy in real AWS is UNVERIFIED | `domain/changes/approval_seal.py`; `application/changes/service.py` `authorize_delivery`; `orchestration/steps.py` `_publish` |
| F2 | No per-issue and no cross-job spend cap. Each agent phase run is bounded by the phase cost cap, the model-call cap, the tool-call cap and the run timeout; the shared campaign counter was removed (2026-12-10), and old `CAMP#` items are never read | `core/config.py`; `application/costs/usage.py` `BudgetGuard` |
| F4 | Corrected: workspaces of other attempts are decided by the workspace reaper from the job lease and attempt status (7.7). Total workspace size is monitored, not a filesystem quota (overshoot up to interval + scan time + container kill time; not a bound under host overload); a hard bound needs a host quota (not implemented) | `execution/docker/runtime.py` `reap_stale_workspaces`; `execution/docker/workspace_monitor.py` |
| F5 | Corrected: `LocalFilesystemArtifactStore` and `DirectoryBaseline` moved to `tests/support/`. Production artifacts are `S3ArtifactStore`. `ARTIFACT_ROOT` still hosts dependency bundles | `execution/s3_artifacts.py`; `execution/artifacts.py` |
| F6 | Corrected: `WORKSPACE_NETWORK_POLICY` was removed. Sandbox network is hard-coded `--network none`. Do not document the setting as live | `execution/docker/sandbox.py`; `core/config.py` |
| F7 | SQS `maxReceiveCount` 20 vs `JOB_MAX_ATTEMPTS` 3: a valid job's message can be dead-lettered after 20 receives (for example repeated not-due visibility changes); recovery relies on the sweep; no DLQ redrive in code | `infra/floci/init/10-sqs.sh:15`; `persistence/dynamodb/job_queue.py:9-11`, `:511-526` |
| F8 | Corrected: FastAPI (and with it `/docs` and `/openapi.json`) was removed; the webhook is a native Lambda behind an HTTP API route for `POST /webhooks/jira` only | ADR-016 |
| F9 | Corrected: the API readiness probe was removed; only the worker fails fast on both tables | `composition.py` `require_tables` |
| F10 | Corrected: the Floci bootstrap no longer creates ECR, Secrets Manager, CloudWatch Logs or a scratch bucket; it creates only what the application uses | `infra/floci/init/` |
| F11 | No IaC applied to real AWS. `infra/terraform/aws` (tables, queue, bucket, webhook ingress, secrets, alarm, EC2 worker, IAM) is applied to Floci only (`make aws-local-test`); IAM enforcement, network rules and Bedrock are UNVERIFIED. `infra/terraform/local` stays validate-only | `infra/terraform/aws`, `scripts/aws_local_test.py` |
| F12 | No S3 lifecycle rule for `artifacts/` (only the checkpoint saver's rule) | `orchestration/langgraph/checkpointer.py:61` |
| F13 | Fixed 2026-12-11: the `application/jira/reports.py` docstring now says `retry_due` runs in the maintenance task on the sweep cadence | `application/jira/reports.py`; `application/jobs/worker.py` |

**History (corrected in `cf07578`; comment-only edits, no behaviour change):** stale docstrings or headers in `execution/s3_artifacts.py` (S3 store is wired), `infra/docker-compose.yml` (Floci is the local AWS endpoint of the Lambda and worker), `agents/coding/agent.py` (both harness tools, `fetch_reference` and `search_docs`), `integrations/github/credentials.py` (env name `GITHUB_APP_PRIVATE_KEY_PATH`; that module was later removed by the fine-grained PAT migration) and `domain/changes/states.py` (gates decided automatically by default or by an operator). `StepDependencies` still defaults to `manual` (`orchestration/steps.py:282`), but composition always passes `WORKFLOW_APPROVAL_MODE`.

## 16. Deferred items

Not implemented in `main`.

| Item | Current behaviour | Evidence |
|---|---|---|
| O2: crash-resume of model calls | A phase interrupted by a crash re-runs from the last workflow checkpoint with a fresh agent thread (new 8-hex suffix); its model calls are repeated and billed; in-flight calls are not resumed | `orchestration/steps.py:547-549`, `:710-713`; [../LLM-COST-TRACKING.md](../LLM-COST-TRACKING.md) |
| Jira issue snapshot semantics | The issue is read from Jira at intake and again at planning and at implementation (`_story`); there is no snapshot, so an edit after the PLAN approval changes the implementation input while the approved plan hash is unchanged | `orchestration/intake.py:87`; `orchestration/steps.py:411-439`, `:529`, `:681` |
| Reconciliation of old `RECEIVED` requests | DEAD job items without GSI3 keys are never listed by the maintenance round, so their requests can remain `RECEIVED` and attempts non-terminal; no automatic backfill in code; setting `GSI3PK = DEADHOOK` and `GSI3SK = <now>#<job id>` on such items lets the next maintenance round run their idempotent hooks | `persistence/dynamodb/job_queue.py:580-663` |

Last verified commit: `1a6e4a9`.
