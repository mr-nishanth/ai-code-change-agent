# AI Code Change Agent: High-Level Design

Last verified against commit `1a6e4a9` (main). Code is the source of truth; where this document and the code disagree, the code wins. Statements that cannot be proven from the repository are marked **UNVERIFIED**.

Related: [../ARCHITECTURE.md](../ARCHITECTURE.md) (short architecture summary), [../SECURITY.md](../SECURITY.md), [../ARCHITECTURE-DECISIONS.md](../ARCHITECTURE-DECISIONS.md), and the implementation-level companion [LLD.md](LLD.md).

## 1. Purpose

The system turns a Jira issue into a draft GitHub pull request for one Python repository named in the issue and authorised by the GitHub token's repository selection (or several, for a multi-repository issue). One coding agent plans and implements the change inside an offline Docker sandbox; an independent, non-AI validation engine checks the result; approval gates bind each step to the exact plan and change hashes; and the outcome is reported back to Jira as one comment.

## 2. Scope

In scope (implemented on `main`):

- Jira Cloud webhook intake for newly created issues of every type (Story, Bug, Task, Epic, custom types such as Feature) in configured projects; there is no issue-type filter.
- Deterministic repository selection from the keywords at the start of the Jira Summary only, mapped to repositories in a DynamoDB table (one repository single, several fan-out; the description is never a selection), and live, all-or-nothing authorisation with the one GitHub token (fine-grained recommended); no repository registry and no static allowlist (ADR-020, ADR-021, ADR-023).
- One LangGraph workflow per attempt, with one Deep Agent used in two phases (planning, implementation) and a bounded repair loop.
- Independent validation in fresh, network-less containers. Tests are opt-in: by default none is written or run (static checks and a compile check only); the Jira checkbox "Add tests" turns them on ([LLD 7.4.7](LLD.md#747-tests-are-opt-in)).
- Delivery as a draft pull request through the GitHub REST API with a personal access token (create-only branch, never merge).
- Durable Jira outcome comments (posted whenever Jira REST is configured).
- Same-PR review revisions (ADR-022): an authorised `/revise <feedback>` Jira comment on a delivered single-repository issue runs a new attempt from the draft PR's head and fast-forwards the same branch (no second PR, never a force push), bounded by `AGENT_MAX_REVIEW_REVISIONS`.
- Multi-repository issues (up to `MULTI_REPO_MAX_REPOSITORIES`, default 5) as a parent with one child attempt per repository.
- Python repositories only: one execution image and a `python`-only command policy.

Out of scope: non-Python toolchains, automatic merging, Jira transitions or field edits, any HTTP admin API (operations are a CLI), and applied production infrastructure as code (`infra/terraform/aws` has been applied to Floci only, never to AWS).

## 3. System overview

| Aspect | Description |
|---|---|
| Trigger | Jira webhook `POST /webhooks/jira`, event `jira:issue_created` (configurable), signed with HMAC-SHA256; optionally `comment_created` carrying `/revise` (ADR-022); every Jira issue type |
| Inputs | The issue (re-read from Jira REST by the worker; the webhook payload is not trusted), the repository named in the issue (checked live against the PAT) with the built-in default Python profile, the repository's default-branch commit read through the GitHub API |
| Processing | Intake job, then the LangGraph workflow: prepare, plan, plan gate, implement, validate (with repair), final gate, deliver, report, cleanup |
| Outputs | A draft pull request on a new branch (`aica/...`, or named by `GIT_BRANCH_FORMAT`); write-once artifacts in S3 (plan, changeset, reports, manifest); one Jira comment per outcome; an LLM cost ledger in DynamoDB |
| External dependencies | Jira Cloud (webhook + REST), GitHub (REST API with a PAT, codeload tarball), the model provider (Anthropic API locally or AWS Bedrock), the Python package index (dependency resolution only), allow-listed documentation hosts (reference fetch/search) |
| Managed services | AWS DynamoDB (two tables), SQS (job queue + DLQ), S3 (artifacts and checkpoint offload) |

## 4. System context

![System context](diagrams/system-context.png)

Source: [diagrams/system-context.html](diagrams/system-context.html)

Actors and systems around the agent:

- **Jira Cloud** sends the webhook, is read through REST (read-only) and optionally receives one comment per outcome.
- **GitHub** is reached only with one personal access token held by the worker (`APP_GITHUB_TOKEN`; fine-grained recommended, resource owner = the team's organisation, with Metadata read, Contents read/write, Pull requests read/write; a classic token when repositories sit under several owners). What the token may access is the external access boundary; every operation re-reads the repository first. Writes exist only in the publisher, at delivery.
- **Model provider**: Anthropic (`ChatAnthropic`) for local development and tests, AWS Bedrock (`ChatBedrockConverse`) required in staging and production. An optional `LLM_FALLBACK_MODEL` of the same provider is asked when a call fails.
- **Operator** uses the `ai-code-change` CLI to approve or reject in manual mode, inspect reports, jobs and costs.
- **AWS** DynamoDB, SQS and S3 hold all state. Locally these are emulated by Floci.

## 5. Container and runtime architecture

![High-level architecture](diagrams/high-level-architecture.png)

Source: [diagrams/high-level-architecture.html](diagrams/high-level-architecture.html)

| Runtime unit | What it is | Holds credentials for | Notes |
|---|---|---|---|
| Webhook Lambda | API Gateway HTTP API (payload format 2.0, route `POST /webhooks/jira` only) in front of a native Python Lambda, handler `ai_code_change_agent.ingress.lambda_handler.lambda_handler` (python3.12, arm64, ZIP from `scripts/build_lambda_package.py`). No web framework ([ADR-016](../decisions/ADR-016-native-lambda-webhook-ingress.md)) | Jira webhook secret, AWS (application table items only) | Verifies, deduplicates and records webhooks in one DynamoDB transaction. Never calls SQS, S3, Jira REST, GitHub or a model. No health endpoint |
| Worker process | `ai-code-change worker`, a trusted host process (not containerised) that controls the local Docker daemon | Jira REST, GitHub PAT, model provider, AWS | Relays the outbox, claims jobs, runs the workflow, the agent, validation, delivery, Jira reporting and maintenance |
| Sandbox containers | Per-phase agent sandbox and per-command validation containers from `WORKSPACE_IMAGE` | none | `--network none`, read-only root, all capabilities dropped |
| Dependency containers | Resolver (internal network only) and installer (`--network none`), plus an allow-list egress proxy | none | Only with "Add tests", for the repository's declared and the plan's Python packages |
| Managed services | DynamoDB app + checkpoint tables, SQS queue + DLQ, S3 bucket | n/a | Locally: Floci emulator |
| External services | Jira Cloud, GitHub, Anthropic or Bedrock, package index, documentation hosts | n/a | |

Development-only tools that are not part of the API or worker runtime: `scripts/verify_research_agent.py` (manual live check that makes real model calls).

## 6. End-to-end workflow

![End-to-end workflow](diagrams/end-to-end-workflow.png)

Source: [diagrams/end-to-end-workflow.html](diagrams/end-to-end-workflow.html)

1. **Webhook.** Jira posts the event to the HTTP API, which invokes the webhook Lambda with the raw body. The Lambda checks content type, HMAC signature, body size, delivery id and strict payload shape, then applies scope policy (event, project key; every issue type is accepted). Out-of-scope deliveries are recorded as ignored.
2. **Record.** In one DynamoDB transaction the Lambda writes the delivery record, a permanent per-issue guard, the request (`RECEIVED`), a job dedupe guard and an intake job in the outbox. It answers 200 at once. Duplicate deliveries and duplicate issues are detected by the conditional writes.
3. **Relay.** The worker queries the outbox and sends `{"job_id": ...}` to SQS. DynamoDB holds the job's state; SQS only delivers the id.
4. **Claim.** A worker receives the message and claims the job with a conditional update (lease, attempt count). A heartbeat extends the lease.
5. **Intake.** The worker re-reads the issue from Jira, takes its repositories only from the Summary keywords through the mapping table and preflights every one, all or nothing, with the GitHub token (visibility, pull/push; stored on the request and attempt with a one-time resolution snapshot; retries keep them). One repository starts one attempt; several start a multi-repository parent with child jobs (declared order for ties).
6. **Prepare.** Checks that the profile's toolchain has an execution image and needs no network; pins the default-branch commit.
7. **Plan.** The Deep Agent runs in a read-only sandbox and returns a structured implementation plan. The plan is stored as an artifact and its hash recorded.
8. **Plan gate.** Automatic mode (default) decides by deterministic policy; manual mode pauses the workflow until an operator approves the exact plan hash.
9. **Implement.** The same Deep Agent, in a new thread, edits a writable copy of the workspace in an offline sandbox. The platform, not the agent, extracts the changeset.
10. **Validate.** By default (no "Add tests") the engine rebuilds a fresh workspace, applies the static checks, proves the result and only compiles the changed `.py` files; the decision is `NOT_VALIDATED` (or `FAILED`/`BLOCKED`) and the draft PR says TESTS NOT RUN. No dependency is prepared for it. The rest of this step describes an issue that asked for tests. The validation engine rebuilds a fresh workspace from the pinned baseline, applies the changeset, proves the result, runs the profile's commands in network-less containers and checks protected paths, test-harness control files and secrets. Pytest in those containers (and in the agent's sandbox, from the same function) runs with plugin autoload disabled; only a short platform allow-list (pytest-asyncio, pytest-cov, anyio) is loaded explicitly, and only when the verified dependency bundle declares it (LLD 7.4.1). Each check and command is `PASSED`, `FAILED`, `BLOCKED` (could not run to a verdict: environment, missing runner, plugin or module, nothing collected) or `SKIPPED`, classified by deterministic code; the report is `PASSED`, `FAILED` or `BLOCKED` (LLD 7.4.2). Test commands run through a root-owned launcher in the execution image that writes one nonce-bound, digested result frame; a test command passes only on exit 0 with verified, complete, consistent evidence of a passed test; when the change added tests, at least one of them must pass in some required test command, and when it touches pytest configuration no existing test may disappear from collection compared with a baseline collect-only run (ADR-024, LLD 7.4.5). Missing, invalid, interrupted or empty evidence is `BLOCKED`; a frame never upgrades a failed run. The evidence is attested `in_process`: it rules out accidental false passes and the configuration routes that drop or deselect collected tests, not deliberate forgery by code inside pytest nor every configuration effect (LLD 7.4.5, "Configuration-driven hiding"). A `BLOCKED` report ends the attempt `BLOCKED` with its reason code and no repair cycle; it is never a verdict on the change. A `FAILED` report with actionable feedback starts another implementation cycle, up to `AGENT_MAX_REPAIR_CYCLES` cycles in total, the first included (default 3: at most two repairs). The repair prompt carries the issue's acceptance criteria and capped, redacted, untrusted-framed feedback built only from `FAILED` results (budget left, failed checks, failed commands, failing test names, files changed, the previous summary, trimmed output). A repair that repeats the same failure with the same changeset ends the attempt `repair_no_progress`. That repair budget is not a job retry.
11. **Final gate.** Bound to the delivery manifest hash. In development and test, `WORKFLOW_APPROVAL_MODE` decides it. In staging and production, when GitHub credentials are configured, a person must approve. See 6.1.
12. **Deliver.** When the delivery step's own check allows it: the worker re-checks the token's access to the stored repository (before the first write and again before the PR), creates blobs, tree, commit, a new branch and a draft pull request through the GitHub REST API. The FINAL check runs again here, before any GitHub write.
13. **Report.** One Jira comment per attempt outcome, through a durable, deduplicated report (whenever Jira REST is configured).
14. **Cleanup.** Sandboxes and workspaces are removed; a failed or rejected attempt is reported once.

**Review revision (ADR-022).** After step 13, the issue's reporter or assignee may comment `/revise <feedback>` on the issue (any type). For a valid command on an issue ACCA has a request for, the Lambda records a `JIRACOMMENT#` guard, a revision record and a `code_change.revise` job in one transaction (ordinary comments, edits and deletions are recorded, never executed). The worker re-reads the comment and the issue from Jira and allows the author only if they are the issue's reporter or assignee (else one reply, `revision_not_authorized`; no list to configure), finds the newest delivered attempt's PR pointer, verifies the PR live (open, same branch, head unchanged), reserves a revision slot (consumed only when the agent starts; the comment and PR are re-checked before every agent run and before the push) and starts a NEW attempt linked to the delivered one whose baseline is the PR head. Steps 6-14 run unchanged (the feedback is framed untrusted input; gates as configured); delivery adds one commit to the PR branch by a fast-forward ref update (`force: false`), or stops with `pr_head_changed` when the branch moved. One result comment per revision.

### 6.1 Approval gates

| Mode | Setting | Behaviour |
|---|---|---|
| Automatic (default) | `WORKFLOW_APPROVAL_MODE=automatic` | A deterministic policy decides each gate and records an approval with actor `policy:automatic` and an `automatic_decision` artifact. PLAN is refused when, for example, the plan exceeds the changed-file limit, touches a protected path, has an invalid path, violates dependency policy, plans a test file without "Add tests", or, with it, the profile defines no test command. FINAL is refused when independent validation did not pass, the manifest does not match the plan, tests that were asked for were not executed and passed (each test command's outcome `PASSED`), or the shared delivery eligibility rule refuses the report (no verified evidence bound to this attempt and changeset, an inconsistent report). A `NOT_VALIDATED` report (no tests ran) is not refused for the missing tests; the eligibility rule's no-tests branch judges it. A report that is not eligible never gets a delivery manifest, and publishing refuses one anyway, so no approval (manual included) can deliver it |
| Manual | `WORKFLOW_APPROVAL_MODE=manual` | The workflow interrupts at the gate. An operator runs `make change-approve ID=<attempt> GATE=PLAN SHA256=<hash>` (or `change-reject`; `GATE=FINAL` for the final gate), which calls `ai-code-change changes approve`; this records a hash-bound approval and enqueues a resume job |
| FINAL override | `APP_ENV` is `staging` or `production`, and GitHub credentials are configured | `Settings.manual_final_approval_required` is true. The PLAN gate is unchanged and can still auto-approve. The FINAL gate does not. `policy:automatic` is not enough to publish. There is no `local` environment value; development and test keep the mode in the rows above |

The override is enforced in the worker, at the gate and again in `deliver` before any GitHub write. It is not a planning-UI rule and not an earlier workflow stage. While the attempt is `AWAITING_FINAL_APPROVAL` and the latest hash-matched FINAL approval is missing or is `policy:automatic`, `deliver` returns without transitioning to `DELIVERING` and without publishing. If the attempt is already `DELIVERING` and that check fails, the attempt fails with `manual_final_approval_required` and the publisher is not called. The check reads approvals from DynamoDB on each call, so a restarted worker or a duplicate queue delivery sees the same row. A later `cli:` approval for the same manifest hash supersedes an earlier `policy:automatic` record. The domain transition into `DELIVERING` still accepts any valid FINAL approval; the manual check lives in `deliver`, which is the only caller of that transition.

When the mode is `automatic` and the override is on, worker startup logs `manual_final_approval_required`. The warning means FINAL will wait for a person. It does not itself block delivery.

In every mode the approval is bound to the exact artifact hash; any change to the artifact invalidates it. A rejection ends the attempt as `REJECTED`.

Operator approvals also store `caller_identity` from STS `GetCallerIdentity` on the same boto3 session and endpoint as DynamoDB, SQS and S3. That field is attribution. It does not authenticate the operator, and delivery does not require `actor_verified`. When `APPROVAL_SIGNING_KEY` is set, the accepted approval is an HMAC over the attempt, repository, gate, actor, artifact hash, and expiry. Delivery checks that seal again immediately before the GitHub write. See [../SECURITY.md](../SECURITY.md). Old approval items without the attribute still load.

### 6.2 Refusal, retry and failure paths

| Situation | Result |
|---|---|
| Webhook invalid (signature, size, schema) or webhook not configured | HTTP 401, 400, 413, 415, or 503 `webhook_not_configured`; nothing stored. A storage failure returns 500 `internal_error` |
| Out-of-scope event or project | Recorded as ignored (200) |
| Repository missing, unknown, ambiguous, disabled, not authorised for the project, or profile missing/invalid; invalid repository declarations; blocked multi-repository start | Intake refuses: the request becomes `BLOCKED`, the job ends `DEAD`, and one Jira comment explains why (when Jira REST is configured) |
| Issue not found, project changed, multi-repository disabled, or a non-retryable Jira read error | Intake refuses silently: the request becomes `BLOCKED` and the job ends `DEAD`; no Jira comment |
| Transient infrastructure or provider error inside a workflow step | The attempt keeps its status. The step raises `TransientStepError` (a `JobRetryableError`). The job is retried with exponential backoff (30 s doubling, capped at 900 s, raised to a `Retry-After` hint), up to `JOB_MAX_ATTEMPTS` (default 3). Classification is by exception type and fixed code (`orchestration/transient.py`): DynamoDB and S3 transient errors, Jira 429/5xx/timeouts, transient model errors, and GitHub read codes `provider_unavailable`, `provider_timeout`, `provider_rate_limited`. Any other exception fails the attempt. A definite provider refusal, such as an unexpected GitHub status, is terminal for the attempt and is not a job retry |
| Delivery outcome unknown | The attempt stays `DELIVERING`. `DeliveryOutcomeUnknownError` retries the job. The publisher re-reads the branch and pull request before any write. A write timeout, transport error or 5xx on a write is this case. A definite failed publish fails the attempt and is not retried. Create-only refs prevent a second branch. This budget is `JOB_MAX_ATTEMPTS`, not `AGENT_MAX_REPAIR_CYCLES` |
| Failure report could not be stored | `FailureReportError` retries the job or the dead-job hook. The report id is `attempt-<id>`; the first stored text wins, so a repeat does not post twice. The attempt outcome does not change |
| Worker crash | Lease expires; another claim calls `WorkflowRunner.start` on thread `attempt:<id>`. If a checkpoint exists, that call resumes with `Command(resume=True)`. A gate interrupt re-reads the approval from DynamoDB. A step that raised before it finished is entered again from the last checkpoint. When that attempt next opens a workspace, `destroy_attempt_workspaces` kills the previous workspaces' containers, confirms they are gone and removes those workspaces. Workspaces of attempts that never resume are decided by the workspace reaper (start-up and every maintenance round) from the job lease and attempt status. Agent phase threads are separate and are not resumed (section 11) |
| Job attempts exhausted | Job `DEAD`. The kind's dead hook ends a non-terminal attempt as `FAILED` with `job_attempts_exhausted`, or `delivery_outcome_unknown` when it died in `DELIVERING` without a stored pull-request-created result. An attempt already in `REPORTING` completes through the report step. The failure comment says automatic retries were exhausted on a temporary cause. The same Jira issue does not start another attempt; its webhook guard is permanent |
| Review revision refused (comment invalid, deleted or restricted; PR closed, missing or moved; another attempt running; limit reached; multi-repository issue) | Revision record `REVISION_REJECTED` / `REVISION_LIMIT_REACHED` / `AWAITING_HUMAN_INTERVENTION` with a fixed reason, one short Jira reply (none for the bot's own comments), no attempt, no GitHub write and no slot used (ADR-022). A refusal or failure of a revision attempt before its agent runs also gives the slot back |
| Dependencies need network, or a `dependency_*` policy failure at any phase | Attempt `BLOCKED` with the code; no repair cycle (a temporary cause is still a job retry first) |
| "Add tests", but the packages cannot be obtained (allow-list) | Draft PR marked TESTS NOT RUN; a revision of a pull request whose tests passed is `BLOCKED` `revision_tests_not_runnable` |
| Issue unclear | Attempt `FAILED` (`story_needs_clarification`) |
| Agent cost, call, step or time budget exceeded | Phase fails with `agent_cost_budget_exceeded`, `agent_model_call_limit`, `agent_tool_call_limit` (`AGENT_MAX_TOOL_CALLS_PER_RUN`), `agent_recursion_limit` or `agent_run_timeout`; terminal, never a repair cycle or job retry |
| Validation could not prove anything (`BLOCKED` report: no test collected or executed, platform test evidence missing, invalid, inconsistent or interrupted, the change's own tests not executed, a pytest configuration change that hid existing tests, a baseline collection that could not run, a tamper-risk line added (it wins over a failing test: no repair first), an outdated execution image (`execution_image_outdated`, rebuild it), missing pytest, plugin or third-party module, a pytest conflict or internal error, invalid test configuration the change did not touch, a killed command, a Git host refusal or workspace error while rebuilding) | Attempt `BLOCKED` with the first blocking reason code; no repair cycle, repair count and evidence unchanged, nothing delivered; the Jira comment says "Validation could not be completed (BLOCKED). This is not a verdict on the generated code." with a fixed hint |
| Validation code failure (`FAILED` report) | Up to `AGENT_MAX_REPAIR_CYCLES` (default 3, the first cycle included) implementation cycles, then `FAILED` `validation_failed`; the same failure and changeset twice in a row is `FAILED` `repair_no_progress` earlier. A command timeout spends a cycle. It is not a job retry |
| Validation infrastructure failure returned in the report (Docker, container start, missing execution image, runtime), a workspace limit, or a missing executable | `BLOCKED` `validation_infrastructure_unavailable`, the limit code, or `validation_command_not_found`; no repair; infrastructure wins over a command that failed in the same run. A transient exception raised while validating, before that report, is a job retry (row above). Git host `INFRA_CODES` during the validation baseline fetch are retried inside the step (2 s, then 8 s) and do not spend a repair or a job attempt |
| Jira comment fails | The durable reporter retries a stored report on its own schedule. A failure report that was never stored is the `FailureReportError` row. Reporting never changes the execution outcome |
| Agent structured-output or provider retries | `BoundStructuredOutputRetries` (limit 3) and `LLM_MAX_RETRIES` (default 2) are inside one phase. They do not consume `JOB_MAX_ATTEMPTS` |

## 7. Infrastructure

![Infrastructure](diagrams/infrastructure.png)

Source: [diagrams/infrastructure.html](diagrams/infrastructure.html)

### 7.1 Local (development and test)

- **Floci** (`infra/docker-compose.yml`, image `floci/floci:2.5.0` pinned by digest) emulates DynamoDB, SQS and S3 on `127.0.0.1:4566`. It is local emulation only and is never a production component.
- `infra/floci/init/bootstrap.sh` creates the two tables (from `infra/floci/schema/*.json`), the queue and its DLQ, and the bucket.
- There is no application container. The webhook Lambda runs on Floci for local end-to-end runs: `scripts/deploy_webhook_lambda_floci.py` creates the function (Floci runs it as a sibling container on the `acca-floci` network, endpoint `http://acca-floci:4566`), the HTTP API and its `$default` stage; the local invoke URL for `scripts/send_test_webhook.py` is `http://127.0.0.1:4566/execute-api/<apiId>/$default/webhooks/jira`. Jira reaches it through `ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566` at `https://<ngrok-host>/webhooks/jira`; the host header pins the tunnel to this API. A plain `ngrok http 4566` would publish every Floci service, unauthenticated, and must not be used. Floci does not enforce IAM. The worker runs on the host (`uv run ai-code-change worker`). The `Makefile` wraps these steps (`make up`, `make status`, `make down`, `make help`; `make tunnel-start` uses the host-header form); `make up` does not configure Jira, whose webhook URL is copied from `make status`.
- Settings require `APP_AWS_ENDPOINT_URL` (a loopback or single-label Docker host) in `development`/`test` and use dummy credentials.
- `infra/terraform/local` is a validate-only mirror of the Floci bootstrap, pinned to the loopback endpoint; it is never applied to real AWS.

### 7.2 Staging and production

What the code enforces for `APP_ENV=staging|production`:

- The worker requires `LLM_PROVIDER=bedrock` (Anthropic API is refused; `composition.require_worker_environment`).
- The webhook Lambda requires `JIRA_WEBHOOK_SECRET` and `JIRA_PROJECT_KEYS`: it refuses to start without them and answers 503 `webhook_not_configured` (`WebhookHandler.from_settings`). Settings itself requires neither, so the worker and CLI do not hold the webhook secret and the Lambda holds no provider setting.
- `APP_AWS_ENDPOINT_URL` must not be set; AWS clients use the default credential chain of the process.

Webhook ingress target: `infra/terraform/webhook-ingress` defines the HTTP API (`POST /webhooks/jira` only, `$default` stage with throttling), the Lambda (python3.12, arm64, 256 MB, 10 s, environment from Settings names) and a least-privilege role (`dynamodb:PutItem` and `dynamodb:GetItem` on the application table with a `dynamodb:LeadingKeys` condition, which also authorises the `TransactWriteItems` Put items; logs on its own log group). The webhook secret is read from Secrets Manager by a Lambda wrapper script. It is a module of `infra/terraform/aws`, which also defines the tables, queue, bucket, secrets, alarm and the EC2 worker ([../aws/DEPLOY.md](../aws/DEPLOY.md)); applied to Floci only.

What is **UNVERIFIED**: how all of this behaves on real AWS (IAM enforcement, network rules, Bedrock, the real EC2 instance). `infra/terraform/aws` is the only production infrastructure as code (no CloudFormation, CDK or Helm), and it has no metrics beyond its logs and the DLQ alarm ([../aws/AWS-DEPLOYMENT-READINESS.md](../aws/AWS-DEPLOYMENT-READINESS.md)). [../ARCHITECTURE.md](../ARCHITECTURE.md#future-worker-deployment-proposed-not-implemented) lists other options for hosting the worker; none is implemented.

## 8. Security architecture

![Docker execution security](diagrams/docker-execution-security.png)

Source: [diagrams/docker-execution-security.html](diagrams/docker-execution-security.html)

| Control | Design |
|---|---|
| Webhook authentication | HMAC-SHA256 over the exact raw body (`X-Hub-Signature: sha256=...`), constant-time compare, secret of at least 16 characters, body size cap, strict payload schema. The payload is never stored (only its SHA-256) and the issue is re-read from Jira |
| Process separation | The webhook Lambda holds only the webhook secret and item access to the application table. All other credentials live in the worker |
| GitHub token | One personal access token (`SecretStr`, fine-grained recommended; classic also accepted), sent only as `Authorization: Bearer` to `api.github.com`; never in URLs, subprocesses, logs, artifacts or containers; staging/production load it from AWS Secrets Manager into the worker environment. It cannot be down-scoped per call, so the live check, the reader and `github verify` are GET-only by construction and tests |
| Secrets | `SecretStr` settings, a redacting log processor, error messages expose codes or class names only |
| Sandbox isolation | `--network none`, read-only root filesystem, `--cap-drop ALL`, `no-new-privileges`, non-root user, CPU/memory/PID/disk/time limits, no Docker socket, no host paths, no credentials; the planning phase mounts the workspace read-only |
| Dependency egress | Resolver container only on an internal Docker network whose single exit is an allow-list proxy permitting `CONNECT host:443` to the package index; installation runs offline with `--require-hashes`; the bundle is mounted read-only |
| Issue attachments | Images and PDFs only, downloaded by numeric id through the authenticated read-only Jira client (no redirects, size-capped), checked by allowlist, extension, file signature, structure and limits, stored verbatim under opaque S3 keys, sent to the model as content blocks framed as untrusted evidence; never in the sandbox, never logged as bytes ([ADR-017](../decisions/ADR-017-multimodal-jira-attachments.md)) |
| Agent web access | Only harness-side tools (`fetch_reference`, `search_docs`) on exact allow-listed hosts, HTTPS, public IPs, redirects re-checked |
| Model access | Worker only; Bedrock required in staging/production |
| Artifact integrity | Write-once S3 objects (`IfNoneMatch="*"`), re-hashed on every read and compared with the hash recorded in DynamoDB; secret-bearing artifacts refused or redacted |
| Approval gates | Hash-bound approvals. PLAN follows `WORKFLOW_APPROVAL_MODE`. FINAL follows that mode in development and test, and stays manual in staging and production when GitHub is configured (6.1). STS `caller_identity` attributes a CLI approval. It does not authorise delivery (see Known limitations) |
| Delivery | Draft pull requests only, create-only refs, no default-branch write, no merge; protected paths (CI files, Dockerfiles, keys, dot-files) are refused at five checkpoints |
| Failure containment | Conditional writes and transactions, leases with fencing by owner, bounded retries, dead hooks that settle every request, per-phase cost and call caps |

## 9. Operational considerations

- **Processes:** the webhook Lambda (built with `scripts/build_lambda_package.py`, deployed behind the HTTP API) and one or more workers. `MAX_CONCURRENT_JOBS` (default 2) bounds jobs per worker. The worker needs a local Docker daemon and the execution image built in advance (`--pull never`).
- **Startup checks:** the worker fails fast without Jira REST, a GitHub token (`APP_GITHUB_TOKEN`), workspace configuration, a commit identity when pull requests are enabled, or ACTIVE DynamoDB tables (application, checkpoint, repository mappings). The webhook Lambda has no health or readiness endpoint; it builds its Settings, clients and service on the first invocation of an execution environment. When automatic mode cannot approve FINAL, startup logs `manual_final_approval_required` (6.1).
- **Shutdown:** the first SIGINT/SIGTERM stops claiming and gives a running job 30 s before releasing its lease (attempt refunded); a second signal cancels; a third or a 90 s deadline exits.
- **Background work in the worker:** outbox relay every 30 s, lost-message sweep every 300 s, maintenance (dead hooks and Jira report retries) on the sweep cadence.
- **Observability:** structured JSON logs to stdout with request ids; per-attempt and per-session LLM cost reports. No metrics or alarms are defined in code.
- **Retention:** webhook delivery records 30 days, terminal jobs and settled reports 90 days, checkpoints 30 days (DynamoDB TTL). Artifacts under `artifacts/` have no lifecycle rule in the repository.

## 10. Known limitations

- CLI approvals record the OS user in `actor` and, when STS succeeds, the Arn in `caller_identity` with `actor_verified=true`. That is attribution, not authentication. Delivery does not read `actor_verified`. It rejects a missing FINAL approval and, under the 6.1 override, `policy:automatic`. When the signing key is configured, it also rejects a seal that does not match, an expired or revoked approval, and a second delivery of a different manifest. A table writer without the key cannot forge an accepted approval. Revocation and consumption rows live on `APRX#` and `APRU#`. `access_policy.py` denies `DeleteItem` on those prefixes for the worker role. That policy is not applied by Floci, and an identity with `dynamodb:*` (including the local root credentials) can still delete the rows. A stolen signing key can still sign. Real AWS attachment of the policy is UNVERIFIED.
- In development and test, STS failure stores `caller_identity` as `unverified:<os user>` and `actor_verified` stays false. In staging and production, STS failure refuses the CLI decision and writes nothing. Floci on this workstation answered `GetCallerIdentity` on 2026-11-30 (`arn:aws:iam::000000000000:root`). That local Arn is not a production identity.
- Cost is capped per agent phase run (`LLM_MAX_COST_PER_PHASE_USD`, default 2.0 USD; model calls, tool calls and wall-clock time have their own caps). There is no per-issue and no cross-job spend ceiling: set one in the model provider's console if you need it.
- No automatic DLQ redrive; `jobs dlq` only peeks. Non-terminal jobs are recovered by the sweep.
- Workspace size is monitored (Layer 1), not a filesystem quota: the worker measures each workspace's work tree while its sandbox lives and during validation commands and kills its containers on a breach (`workspace_limit_exceeded`, `workspace_file_count_exceeded`, `workspace_disk_space_low`). Overshoot: overshoot up to interval + scan time + container kill time; not a bound under host overload; one file is kernel-bounded (`--ulimit fsize`). Low free space stops only the workspace that grew most. See SECURITY.md residual risk 2.
- `destroy_attempt_workspaces` removes workspaces and containers of the attempt that is starting a workspace (containers confirmed gone first). Workspaces of other attempts are decided by the workspace reaper (start-up and every maintenance round) from the job item's lease (strongly consistent base-table read, `lease_expires_at` compared by the reaper, never TTL) and the attempt's status: keep, remove, quarantine under `<WORKSPACE_ROOT>/.quarantine`, or skip when the state is unreadable. Dependency resolver and installer containers have a separate orphan reap (`reap_orphans`).
- Python repositories only.
- Review revisions (ADR-022) cover single-repository issues only; the real Jira `comment_created` payload and GitHub's PATCH-ref behaviour with a fine-grained PAT are LIVE_ENVIRONMENT_UNVERIFIED. Drain old workers before deploying the slot lifecycle (ADR-022).
- `infra/terraform/aws` defines the production topology (one EC2 worker) and has been applied to Floci only. Behaviour on real AWS is UNVERIFIED.

The full list with code references is in [LLD.md section 15](LLD.md#15-known-code-findings).

## 11. Deferred decisions (not implemented)

| Item | Current behaviour | Status |
|---|---|---|
| O2: crash-resume of model calls | A phase interrupted by a crash re-runs with a fresh agent thread; its model calls are made again and billed again. In-flight model calls are not resumed | Deferred |
| Jira issue snapshot semantics | The issue is re-read from Jira at intake, at planning and at implementation; it is not snapshotted. An edit after plan approval reaches the implementation phase while the approved plan hash stays the same | Deferred |
| Reconciliation of old `RECEIVED` requests | DEAD job items written without work-index (GSI3) keys are never listed, so their requests can stay `RECEIVED`. There is no automatic backfill in code; an operator would have to set `GSI3PK = DEADHOOK` on such items so the next maintenance round runs their (idempotent) hooks | Deferred |

## 12. Last verified

The webhook ingress (sections 2, 5, 6, 7, 8, 9 and 10) was updated for the native Lambda handler on branch `feature/native-lambda-webhook-ingress` (FastAPI, the API container and the health endpoints removed in `bafddb6`; Deep Agent Studio in `fba7c3a`). The system-context, high-level-architecture, end-to-end-workflow, infrastructure, data-messaging-flow and docker-execution-security PNGs were re-rendered from their HTML sources on that branch.

Commit `cf07578` on `chore/end-to-end-reliability-and-codebase-cleanup` ("refactor: remove proven dead code without changing runtime behaviour"). Sections 6.1, 6.2 and 10 were re-checked against that tree. Older diagram PNGs may still show an earlier caption; the HTML source of the end-to-end workflow was updated in the same change, and this document is the wording to follow until the PNG is re-rendered.
