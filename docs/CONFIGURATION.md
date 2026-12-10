# Configuration (environment contract)

Settings are defined in `src/ai_code_change_agent/core/config.py` (Pydantic Settings) and read from the process environment or `.env`. Every field is read from one variable: its name in upper case, except the AWS settings, which carry `ACCA_` ([AWS services](#aws-services-dynamodb-sqs-s3)). Private attributes (`_reference_hosts`, `_reference_secondary_hosts`) are not settings.

[`.env.example`](../.env.example) and this page list exactly the same variables, grouped the same way. In `.env.example` every key has a comment saying what it does and one metadata line: who reads it, its default, whether it is a secret, and whether it is required. `tests/unit/test_settings_docs.py` fails when Settings, `.env.example` and the tables below disagree on the set of variables, on which are secrets, or on which are required.

- **Read by:** `worker` (`uv run ai-code-change worker`), `Lambda` (the Jira webhook intake handler, `ingress/lambda_handler.py`), `CLI` (the other `ai-code-change` commands), `all` (all three). Every process builds the whole `Settings` at start-up, so every process validates the value of every variable, even one it never uses. Process-specific staging and production requirements are checked by that process only (least privilege): the worker requires `LLM_PROVIDER=bedrock` (`composition.require_worker_environment`), the Lambda requires `JIRA_WEBHOOK_SECRET` and `JIRA_PROJECT_KEYS` (`WebhookHandler.from_settings`); neither needs the other's variables.
- **Required:** a bold **Required** in the Purpose column means the local worker refuses to start without it; other conditions are spelled out as `Required: <condition>`. `--deployed` (both scripts; for a staging or production worker env file) skips the keys whose marker is conditional (`Required: yes (development/test ...)`, that is `ACCA_AWS_ENDPOINT_URL`) and reports the keys marked `must be unset in staging/production` (`ACCA_AWS_ENDPOINT_URL`, `ACCA_BEDROCK_ENDPOINT_URL`) when they are set; `check_env_keys.py` then exits with status 1. The requirements are the worker's: a Lambda-only env file will list worker keys as missing; the Lambda needs only the keys marked "Read by: Lambda" (or `all`).
- **Secrets** are `SecretStr` and never logged. Validation errors never echo setting values (`hide_input_in_errors`).
- **GitHub** is reached with one personal access token per repository owner, `GITHUB_PAT_TOKENS` (a JSON object owner -> token; the legacy `GITHUB_PAT_TOKEN` is bound to exactly one owner), worker and CLI only. Fine-grained tokens are recommended; classic tokens also work ([SETUP-GITHUB-PAT.md](SETUP-GITHUB-PAT.md), [ADR-021](decisions/ADR-021-owner-scoped-credentials-and-jira-field-repository-selection.md)).
- **Repositories** come only from the keywords at the start of the Jira Summary (`[billing] Title`), looked up in the mapping table `ACCA_DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME` ([MULTI-REPOSITORY.md](MULTI-REPOSITORY.md#choosing-repositories-summary-keywords), [ADR-023](decisions/ADR-023-summary-keyword-repository-mapping.md)). The issue description never selects one.
- **Empty is unset** for optional strings and secrets.
- **Configured means on.** There is no delivery or reporting switch: with GitHub credentials the worker opens draft pull requests, with Jira REST it posts the outcome comment. `CODE_CHANGE_DELIVERY_ENABLED`, `GITHUB_PR_CREATE_ENABLED` and `JIRA_REPORTING_ENABLED` were removed on 2026-12-10; an old `.env` that still has them starts normally and they are ignored (`make env-check` lists them as obsolete).
- **Fail-fast rules:**
  - a `GITHUB_PAT_TOKEN` or `GITHUB_PAT_TOKENS` value that is neither a fine-grained token (`github_pat_...`) nor a classic one (`ghp_...`), a malformed `GITHUB_PAT_TOKENS` (not a JSON object, an invalid owner, a repeated key exactly or case-insensitively, more than 50 owners, one fine-grained token for two owners), `GITHUB_PAT_TOKEN` without `GITHUB_PAT_TOKEN_OWNER`, the same owner in `GITHUB_PAT_TOKENS` and `GITHUB_PAT_TOKEN_OWNER`, a `JIRA_OPTIONS_FIELD` that is not `customfield_<number>`, a malformed `GIT_COMMIT_IDENTITY_NAME` or `GIT_COMMIT_IDENTITY_EMAIL` and partial Jira REST configuration are refused (messages never contain a token);
  - the worker refuses to start without any GitHub token (`GITHUB_PAT_TOKENS` or `GITHUB_PAT_TOKEN`; there is no GitHub App fallback), without the repository mapping table (it must exist and be `ACTIVE`), without `GIT_COMMIT_IDENTITY_NAME` and `GIT_COMMIT_IDENTITY_EMAIL`, and without `APPROVAL_SIGNING_KEY`;
  - `JOB_HEARTBEAT_SECONDS` must be at most half of `JOB_LEASE_SECONDS`;
  - `JOB_SWEEP_SECONDS` must be at least `JOB_RELAY_SECONDS`;
  - staging and production refuse `ACCA_AWS_ENDPOINT_URL` and `ACCA_BEDROCK_ENDPOINT_URL` (every process);
  - in staging and production the worker refuses to start unless `LLM_PROVIDER=bedrock` (`ConfigurationError`); the webhook Lambda needs no provider;
  - in staging and production the webhook Lambda refuses to start without `JIRA_WEBHOOK_SECRET` and `JIRA_PROJECT_KEYS` and answers `503 webhook_not_configured` (a cold start with invalid Settings answers `500 internal_error`; both log `webhook_unavailable` and are retried on the next invocation); the worker and CLI do not need them;
  - development and test require `ACCA_AWS_ENDPOINT_URL` (the local Floci endpoint); both endpoint violations raise `ConfigurationError`.

Two scripts check a local dotenv file against this contract. Both read **key names only** and never print a value:

```bash
make env-check                # unknown/obsolete keys, missing required keys (scripts/check_env_keys.py .env)
make env-sync                 # dry run: key names and what would happen (scripts/sync_env_comments.py .env)
make env-sync APPLY=1         # writes .env.bak first, then rewrites .env (... --apply)
uv run python scripts/check_env_keys.py staging.env --deployed  # staging/production worker file
```

`sync_env_comments.py --apply` refuses to run when `.env.bak` exists (add `--overwrite-backup`). It rewrites the file in `.env.example` order with each key's comment block above it, copies every value and line ending byte for byte (lines are split on `\n` only, as python-dotenv does), drops keys Settings does not read (listing their names) and does not carry over the file's own comments (the backup keeps them). A quoted value that is never closed makes the following lines unreadable (reported by line number only) up to the next line that assigns a Settings key; both scripts then exit with status 2 and `--apply` writes nothing. A file that is not valid UTF-8 is reported as `<path>: not valid UTF-8` (no byte or position) with exit status 2. Like Settings, both scripts treat an empty or whitespace-only value (also `""` or `''`) of an empty-is-unset key as unset: such a required key is listed as missing, and such a must-be-unset key passes `--deployed`.


## Repository mapping and GitHub tokens: how to configure

Which repository an issue means is data in the mapping table, not an environment variable: see [Choosing repositories](MULTI-REPOSITORY.md#choosing-repositories-summary-keywords) and the [runbook](OPERATIONS-RUNBOOK.md#repository-mappings). The environment holds the credentials.

| Setting | What it is | Why it exists / when to use it | Format (placeholders only) | Required |
|---|---|---|---|---|
| `GITHUB_PAT_TOKENS` | JSON map owner -> token | **Preferred.** GitHub limits a fine-grained PAT to one resource owner, so every owner needs its own token. Use it for two or more owners, and also for one owner when you want to add owners later without changing the shape | One-line JSON object: `{"acme":"github_pat_<token-for-acme>","acme-labs":"github_pat_<token-for-acme-labs>"}` (owners case-insensitive, at most 50, one token per owner) | The worker needs this **or** `GITHUB_PAT_TOKEN` (+ owner) |
| `GITHUB_PAT_TOKEN` | Legacy single token | Kept for existing single-owner setups. Bound to exactly one owner and never used for another | `github_pat_<token-for-acme>` | No (alternative to `GITHUB_PAT_TOKENS`) |
| `GITHUB_PAT_TOKEN_OWNER` | The owner `GITHUB_PAT_TOKEN` belongs to | The owner is never guessed (`GET /user` names the token's user, not an organisation owner), so it must be stated | A user or organisation login, for example `acme` (no `_`; must not also be a `GITHUB_PAT_TOKENS` key) | **Yes** whenever `GITHUB_PAT_TOKEN` is set; startup error `GITHUB_PAT_TOKEN needs GITHUB_PAT_TOKEN_OWNER (the owner it was created for)` otherwise |

Which to use: **one owner** -> legacy `GITHUB_PAT_TOKEN` + `GITHUB_PAT_TOKEN_OWNER` (example A) or a one-entry `GITHUB_PAT_TOKENS`; **two or more owners** -> `GITHUB_PAT_TOKENS` (example B); **staging/production** -> the same JSON held in AWS Secrets Manager and injected into the worker environment (example C). A repository whose owner has no token is refused with `github_owner_not_configured` before any request; another owner's token is never tried. Tokens are read by the worker and the CLI only, never by the webhook Lambda or a sandbox. Never put a real token in a document, a ticket or a commit; `.env` is git-ignored.

**Classic tokens (`ghp_...`)** also work. They need the `repo` scope (`public_repo` is enough for a public repository), and one classic token may serve several owners. **Security trade-off:** a classic token reaches every repository its user can, so the mapping table, and who can write it, becomes the practical boundary. Fine-grained tokens remain recommended.

**Commit identity** (needed to open pull requests): the worker does not start without both. They are the author and committer of every commit ACCA creates.

```bash
GIT_COMMIT_IDENTITY_NAME=<name>
GIT_COMMIT_IDENTITY_EMAIL=<email-address>
```

Changing them while a delivery is being retried causes `branch_conflict`, so drain jobs first.

**Example A: one owner, legacy token** (`.env`)

```bash
GITHUB_PAT_TOKEN=github_pat_<token-for-acme>
GITHUB_PAT_TOKEN_OWNER=acme
```

Mappings must name `acme/<repo>` repositories only; a repository of any other owner fails with `github_owner_not_configured`.

**Example B: two owners** (`.env`; one line, valid JSON, no trailing comma)

```bash
GITHUB_PAT_TOKENS={"acme":"github_pat_<token-for-acme>","acme-labs":"github_pat_<token-for-acme-labs>"}
```

Leave `GITHUB_PAT_TOKEN` and `GITHUB_PAT_TOKEN_OWNER` empty (or, if you keep them, `GITHUB_PAT_TOKEN_OWNER` must be an owner that is **not** a key of `GITHUB_PAT_TOKENS`). An issue may now declare keywords for `acme/<repo-a>` and `acme-labs/<repo-b>` together; each is authorised with its owner's token, all or nothing.

**Example C: production through AWS Secrets Manager** (documentation only: no Secrets Manager integration or infrastructure exists in this repository yet; LIVE_ENVIRONMENT_UNVERIFIED)

```bash
# 1. the secret value is the same JSON object as example B (kept in a file outside the repository)
aws secretsmanager create-secret --name acca/<env>/github-pat-tokens --secret-string file://<owners.json>
# 2. the deployment injects the secret into the WORKER process environment at start, for example an
#    ECS task-definition secret: name GITHUB_PAT_TOKENS, valueFrom <secret-arn>
```

The worker role gets `secretsmanager:GetSecretValue` on that one secret ARN (plus `kms:Decrypt` for a customer-managed key); the webhook Lambda never receives it. Adding an owner means updating the secret and restarting the worker; rotating a token means replacing that owner's entry, restarting, then revoking the old token.

**Upgrade note:** an `.env` written before ADR-021 that holds only `GITHUB_PAT_TOKEN` now fails every Settings load (worker, `make run-issue`, `github verify`) with `GITHUB_PAT_TOKEN needs GITHUB_PAT_TOKEN_OWNER (the owner it was created for)` until `GITHUB_PAT_TOKEN_OWNER` is set. It is fail-closed on purpose; nothing is guessed.

Full per-variable reference: [Jira REST](#jira-rest) and [GitHub](#github) below. Declaring repositories in an issue: [MULTI-REPOSITORY.md](MULTI-REPOSITORY.md#choosing-repositories-summary-keywords). Token creation and rotation: [SETUP-GITHUB-PAT.md](SETUP-GITHUB-PAT.md).

## Common (all processes)

| Variable | Default | Secret | Read by | Purpose |
|---|---|---|---|---|
| `APP_ENV` | `development` |  | all | Deployment environment: development, test, staging, production. development/test need the local Floci endpoint; staging/production refuse every local endpoint override, the worker there needs LLM_PROVIDER=bedrock and the Lambda the webhook secret and project keys. |
| `APP_NAME` | `ai-code-change-agent` |  | worker | Application name; the LangSmith project when LANGSMITH_PROJECT and LANGSMITH_AGENT_ID are unset. |
| `LOG_LEVEL` | `INFO` |  | all | Log level: DEBUG, INFO, WARNING, ERROR. |
| `LOG_JSON` | `true` |  | all | true: JSON log lines (structlog); false: console format. |


## Lambda webhook intake

The Lambda builds its webhook service from these variables plus `APP_ENV`, `LOG_LEVEL`, `LOG_JSON`, `JOB_MAX_ATTEMPTS`, `ACCA_AWS_REGION`, `ACCA_AWS_ENDPOINT_URL` and `ACCA_DYNAMODB_TABLE_NAME`; it uses only the application table. Without `JIRA_WEBHOOK_SECRET` or `JIRA_PROJECT_KEYS` it answers `503 webhook_not_configured` (in staging and production it refuses to start and answers 503 until a cold start succeeds). It reads no `LLM_PROVIDER`. The Terraform root (`infra/terraform/webhook-ingress`) and `scripts/deploy_webhook_lambda_floci.py` pass every variable of this table.

| Variable | Default | Secret | Read by | Purpose |
|---|---|---|---|---|
| `JIRA_WEBHOOK_SECRET` | - | **yes** | Lambda | Required: for the Lambda (in staging/production it refuses to start without it); never by the worker or CLI. HMAC secret configured on the Jira webhook; without it (or JIRA_PROJECT_KEYS) the Lambda answers 503 webhook_not_configured. The Lambda holds only this secret. |
| `JIRA_PROJECT_KEYS` | (empty) |  | Lambda | Required: for the Lambda (in staging/production it refuses to start without it); never by the worker or CLI. Comma-separated Jira project keys the webhook accepts (the only Jira-side scope: there is no Jira-project guard on repositories; the PAT's selected repositories authorise them). |
| `JIRA_WEBHOOK_EVENT` | `jira:issue_created` |  | Lambda | The issue-created event that creates a change request, for **every issue type** (Story, Bug, Task, Epic, custom types such as Feature; only `JIRA_PROJECT_KEYS` scopes). Other events are ignored, except `comment_created`, which may carry `/acca revise` (ADR-022; fixed, not a setting). |
| `JIRA_WEBHOOK_MAX_BODY_BYTES` | `1048576` |  | Lambda | Largest webhook body (1024..10485760); larger is 413 payload_too_large. |
| `ACCA_JIRA_DELIVERY_RETENTION_DAYS` | `30` |  | Lambda | Days a Jira delivery dedupe record lives (DynamoDB TTL, 1..365); the issue guard is permanent. |


## Worker: jobs, workflow and approvals

| Variable | Default | Secret | Read by | Purpose |
|---|---|---|---|---|
| `MAX_CONCURRENT_JOBS` | `2` |  | worker | Jobs one worker runs at the same time (1..5; the architecture maximum). |
| `JOB_LEASE_SECONDS` | `300` |  | worker | Job lease and SQS visibility timeout (30..3600). |
| `JOB_HEARTBEAT_SECONDS` | `60` |  | worker | Lease renewal interval (5..1800); at most half of JOB_LEASE_SECONDS. |
| `JOB_MAX_ATTEMPTS` | `3` |  | worker, Lambda, CLI | Attempts per job before it is dead (1..10). |
| `JOB_RELAY_SECONDS` | `30` |  | worker | Outbox relay interval (fallback for unsent jobs; each tick is one DynamoDB GSI3 Query; 1..3600). See [DYNAMODB-DATA-MODEL.md](aws/DYNAMODB-DATA-MODEL.md) section 13. |
| `JOB_SWEEP_SECONDS` | `300` |  | worker | Lost-message sweep interval (10..86400); at least JOB_RELAY_SECONDS. |
| `AGENT_MAX_REPAIR_CYCLES` | `3` |  | worker, CLI | Validated implementation cycles per attempt, the first one included (1..5): `3` is the first run plus at most two repair runs. Only a `FAILED` validation with actionable feedback spends a cycle; a `BLOCKED` validation (infrastructure, workspace limits, a missing tool, runner, plugin or module, nothing collected) and provider, credential and approval failures never do. A repair that repeats the same failure with the same change stops early with `repair_no_progress`. See [Agent loop semantics](#agent-loop-semantics). |
| `MAX_REPAIR_ATTEMPTS` | (unset) |  | worker, CLI | **Deprecated**, replaced by `AGENT_MAX_REPAIR_CYCLES`. It counted repair runs only (0..4); when set it is read as `AGENT_MAX_REPAIR_CYCLES = MAX_REPAIR_ATTEMPTS + 1` (the old default `1` equals `AGENT_MAX_REPAIR_CYCLES=2`). Setting both to disagreeing values refuses to start. |
| `MULTI_REPO_MAX_REPOSITORIES` | `5` |  | worker, CLI | Repositories per issue (2..20). |
| `WORKFLOW_APPROVAL_MODE` | `automatic` |  | worker | automatic: policy decides the PLAN and FINAL gates; manual: an operator approves with the CLI. staging/production with GitHub credentials configured keep a manual FINAL gate either way. Not a bypass of the production FINAL gate: `manual_final_approval_required()` forces a person there, and there is no variable to override it. Start-up logs `manual_final_approval_required` when automatic mode cannot approve FINAL. See [architecture/HLD.md](architecture/HLD.md#61-approval-gates). |
| `APPROVAL_SIGNING_KEY` | - | **yes** | worker, CLI | Required: staging/production, and whenever GitHub credentials are configured. HMAC key (at least 32 bytes of random data) that seals and verifies approvals; never written to DynamoDB. The worker refuses to start without it in those cases. `actor_verified` is still only attribution. |
| `APPROVAL_TTL_SECONDS` | `86400` |  | worker, CLI | Lifetime of a sealed approval (60..604800). A later delivery of an expired seal fails closed. |
| `APPROVAL_AUTHORIZED_ACTORS` | (empty) |  | worker, CLI | Comma-separated extra approver names besides `cli:<name>` and `policy:automatic`. Any other actor is rejected when a signing key is configured. |
| `ALLOW_UNVALIDATED_DELIVERY` | `false` |  | worker | Second key of the "Skip validation" task option (`JIRA_OPTIONS_FIELD`). Off: such an issue is BLOCKED (`validation_opt_out_not_enabled`). On: no validation commands run, every static check still must pass, and delivery is a Draft PR marked NOT VALIDATED; checked again at every delivery step. Read at worker start: restart the workers to revoke. |

### What `APPROVAL_SIGNING_KEY` is for

It signs every "this change is approved" record that ACCA saves in DynamoDB. The signature is checked just before ACCA pushes to GitHub, so someone who can write to the database cannot fake an approval and get code pushed. The key itself is never stored in the database.

Example of the attack it stops: someone who can write to the table adds a record saying "`cli:alice` approved this change". Without the key they cannot compute a matching signature, so the worker ignores the record and pushes nothing.

Create it once with `make approval-key` (it runs `openssl rand -hex 32` and writes nothing; at least 32 bytes), keep it secret and never commit it. If you change it, approvals still waiting for delivery stop being accepted.


## Worker: execution sandbox, artifacts and dependencies

Sandbox network is `--network none` in code (there is no `WORKSPACE_NETWORK_POLICY`).

Workspace limits are enforced in two ways. Hard, by the kernel: `--ulimit fsize` (one file,
`WORKSPACE_MAX_FILE_MB`), the `/tmp` tmpfs size, memory, CPU and PIDs. Monitored, by the worker:
the total bytes (`WORKSPACE_DISK_LIMIT_MB`), the entry count (`WORKSPACE_MAX_ENTRIES`) and the free
space of the workspace filesystem (`WORKSPACE_MIN_FREE_MB`), measured every
`WORKSPACE_MONITOR_INTERVAL_SECONDS` and once more after every command. A breach kills the
workspace's containers and fails the attempt; a fast writer can overshoot by what it writes in the
interval plus the scan time plus the container kill time (not a bound under host overload; a scan
not finished in `WORKSPACE_MONITOR_STALL_SECONDS` fails closed). Low free space stops only the workspace that grew most. Docker has no quota for a bind-mounted directory (`--storage-opt size` covers only a
container's writable layer and needs overlay2 on xfs with `pquota`,
https://docs.docker.com/reference/cli/docker/container/run/), so there is no hard total bound
unless the host provides one (docs/OPERATIONS-RUNBOOK.md, optional xfs project quota).

| Variable | Default | Secret | Read by | Purpose |
|---|---|---|---|---|
| `WORKSPACE_ROOT` | - |  | worker | **Required**. Absolute path, `~/...` or `./...` (relative to the repository checkout, not the current directory; `.env.example` ships `./var/workspaces`) of the directory for per-attempt repository workspaces. |
| `ARTIFACT_ROOT` | - |  | worker | **Required**. Absolute path, `~/...` or `./...` (checkout-relative; example `./var/artifacts`; bare `var/x`, `..` and `~user` are refused; the checkout path must have no spaces or non-ASCII characters) of the directory for local files such as dependency bundles (artifacts themselves go to S3). |
| `WORKSPACE_IMAGE` | - |  | worker | **Required**. The Python execution image (the only toolchain). Must be 0.3.0 or later (`ai-code-change-agent/execution-python:0.3.0`): validation runs test commands through the image's result launcher; the worker refuses to start unless the image's `ai-code-change-agent.test-result-protocol` label is `v4` (`make image-build` rebuilds an outdated tag), and an older image that reaches validation ends BLOCKED (`execution_image_outdated`) (ADR-024). |
| `WORKSPACE_IMAGE_ID` | - |  | worker | Pin of the execution image: its full id (`sha256:<64 hex>`, from `docker image inspect --format '{{.Id}}' <image>`). The worker refuses to start when no local image has this id (nothing is pulled, no fallback) and every container runs by the id, so a moved tag cannot change what runs. Required in staging and production. A `name@sha256:<digest>` `WORKSPACE_IMAGE` is verified against the local repo digests instead (LLD 7.8.1). In staging and production `WORKSPACE_IMAGE` must be exactly the `repository@digest` in `release/execution-image.json` and `WORKSPACE_IMAGE_ID`, if set, its `image_id`; the worker refuses to start otherwise (no setting bypasses this). |
| `REQUIRE_PINNED_EXECUTION_IMAGE` | `false` |  | worker | Refuse to start unless the execution image is pinned (an id or a digest reference). Always on when `APP_ENV` is `staging` or `production`. |
| `WORKSPACE_CPU_LIMIT` | `1.0` |  | worker | CPUs per sandbox container, and per dependency resolver and installer container. |
| `WORKSPACE_MEMORY_LIMIT_MB` | `2048` |  | worker | Memory per sandbox container, MiB. |
| `WORKSPACE_PIDS_LIMIT` | `256` |  | worker | Processes per sandbox container. |
| `WORKSPACE_DISK_LIMIT_MB` | `1024` |  | worker | Total size of a workspace's writable tree, MiB of disk blocks (hard links once, symlinks not followed). Monitored while commands run (see below), not a filesystem quota. |
| `WORKSPACE_TIMEOUT_SECONDS` | `7200` |  | worker | Maximum life of one sandbox container. |
| `WORKSPACE_MONITOR_INTERVAL_SECONDS` | `1.0` |  | worker | Seconds between workspace measurements while a sandbox lives or a validation command runs (0.1-60; shorter than `DEEP_AGENT_EXECUTE_TIMEOUT_SECONDS`). |
| `WORKSPACE_MONITOR_STALL_SECONDS` | `30.0` |  | worker | A workspace measurement not finished within this long fails the run closed (`reason=monitor_stalled`); longer than the interval. A hung scan thread cannot be cancelled; it is a daemon thread (never blocks the worker's exit). |
| `WORKSPACE_MAX_ENTRIES` | `100000` |  | worker | Files plus directories allowed in a workspace's writable tree (`workspace_file_count_exceeded`); at least 5000 (the baseline file cap). **Release note:** a value below 5000 now fails at start-up. |
| `WORKSPACE_MIN_FREE_MB` | `1024` |  | worker | Free space, MiB, the workspace filesystem must keep (`workspace_disk_space_low`); at least 1, there is no "off" value. |
| `WORKSPACE_MAX_FILE_MB` | `256` |  | worker | Largest single file, MiB (`--ulimit fsize`, kernel-enforced); capped at `WORKSPACE_DISK_LIMIT_MB`, refused when set above it. |
| `WORKSPACE_REAPER_GRACE_SECONDS` | `900` |  | worker | How long a job's lease must have been expired (and the workspace untouched) before the reaper removes a workspace. |
| `WORKSPACE_QUARANTINE_RETENTION_SECONDS` | `604800` |  | worker | How long a quarantined workspace is kept; at least the reaper grace. |
| `ARTIFACT_MAX_BYTES` | `5242880` |  | worker, CLI | Largest single artifact (5 MiB). |
| `ARTIFACT_MAX_ATTEMPT_BYTES` | `104857600` |  | worker, CLI | All artifacts of one attempt (100 MiB). |
| `DEPENDENCY_INDEX_URL` | `https://pypi.org/simple` |  | worker | The only package index the dependency resolver may use (https, no credentials). |
| `DEPENDENCY_MAX_PACKAGES` | `60` |  | worker | Resolved wheels per dependency bundle. |
| `DEPENDENCY_MAX_BYTES` | `314572800` |  | worker | Size of one dependency bundle (300 MiB). |
| `DEPENDENCY_TIMEOUT_SECONDS` | `600` |  | worker | Time limit for preparing one bundle. |
| `DEPENDENCY_ALLOW_UNVERIFIED_INDEX` | `false` |  | worker | Accept wheels whose sha256 the index does not publish (recorded as unverified). A hash mismatch always fails. |
| `DEPENDENCY_RESOLVER_NETWORK` | `aica-dep-resolver` |  | worker | --internal Docker network of the resolver (created if missing); its only exit is the allow-list proxy. Refused if routable. |
| `ACCA_CORPORATE_CA_FILE` | (none) |  | worker | Absolute or ~/ path to your organisation's root CA PEM (TLS inspection, e.g. Netskope). Certificates only are added to the resolver container's default trust store for that run (private 0600 temp file, mounted read-only, PIP_CERT/SSL_CERT_FILE); verification stays on; never commit the PEM. `make image-build` also passes it as the BuildKit secret `corporate_ca` when it is a readable file. See [GETTING-STARTED.md](GETTING-STARTED.md#corporate-ca-and-tls-inspection-netskope-and-similar). |


## Worker: research tools

| Variable | Default | Secret | Read by | Purpose |
|---|---|---|---|---|
| `REFERENCE_SOURCES_FILE` | `config/reference_sources.yaml` |  | worker (loaded at start-up by every process) | A relative path resolves against the repository checkout; `~/` and absolute work. Version-controlled list of exact trusted documentation hosts; a missing file disables both tools, an invalid one fails start-up. Any path on a listed host is allowed; subdomains are not. Its optional `secondary_hosts` list (exact hosts, each also in `allowed_hosts`) only ranks those hosts' search hits after documentation. |
| `REFERENCE_SEARCH_ENABLED` | `true` |  | worker | `search_docs` through Anthropic web search (anthropic provider only). |
| `REFERENCE_MAX_SEARCHES` | `5` |  | worker | Searches per agent phase. |
| `REFERENCE_SEARCH_MAX_HITS` | `8` |  | worker | Hits returned per `search_docs` call (1..20). |
| `REFERENCE_MAX_FETCHES` | `20` |  | worker | `fetch_reference` calls per agent phase. |
| `REFERENCE_MAX_URL_CHARS` | `300` |  | worker | Longest URL the agent may request (50..2000); longer search hits are dropped. |
| `REFERENCE_MAX_REDIRECTS` | `3` |  | worker | Redirects `fetch_reference` follows (0..10), each hop re-checked. |
| `REFERENCE_MAX_BYTES` | `1048576` |  | worker | Largest `fetch_reference` response (1 MiB). |
| `REFERENCE_TIMEOUT_SECONDS` | `20` |  | worker | Time limit of one `fetch_reference` request. |
| `BROWSER_ENABLED` | `false` |  | worker | Browser tools for issues that name a website (S2138). Off: no browser is ever started. There is no list of permitted sites; the issue names the target. A Jira issue of any type names it in the description, acceptance criteria or Environment field. Private addresses are reachable only for the host:port pairs that issue names (a second internal host must be listed too); no CIDR or hostname setting exists. |
| `BROWSER_IMAGE` | (built-in image) |  | worker | Browser image, a plain image reference; empty uses the image built from `docker/browser` in development. In staging and production (with `BROWSER_ENABLED`) it must be exactly the `repository@digest` in `release/browser-image.json`; unset or any other value stops the worker (`browser_image_not_approved`), and sessions run by the manifest's image id. |
| `BROWSER_SESSION_TIMEOUT_SECONDS` | `1800` |  | worker | Longest life of one browser session (60..3600). |
| `BROWSER_NAVIGATION_TIMEOUT_MS` | `20000` |  | worker | Page navigation timeout in milliseconds (1000..60000). |
| `BROWSER_ACTION_TIMEOUT_MS` | `8000` |  | worker | Click, fill and select timeout in milliseconds (500..60000). |
| `BROWSER_MAX_ACTIONS` | `40` |  | worker | Browser tool calls per agent phase (1..200). |
| `BROWSER_IGNORE_HTTPS_ERRORS` | `false` |  | worker | Accept untrusted TLS certificates (internal sites with a private CA). |
| `BROWSER_DENY_HOSTS` | (none) |  | worker | Extra host names or IPs the browser may never reach, comma-separated; added to the built-in deny rules (metadata, loopback, link-local, Docker gateways, Floci, Docker daemon). |
| `BROWSER_DENY_PORTS` | (none) |  | worker | Extra destination ports the browser may never reach, comma-separated; added to the built-in ones. |
| `BROWSER_DENY_CIDRS` | (none) |  | worker | Extra IP networks (CIDR) the browser may never reach, comma-separated (for example a management subnet); added to the built-in rules. Names in `BROWSER_DENY_HOSTS` also deny their subdomains. |
| `BROWSER_CREDENTIALS_FILE` | (none) |  | worker | Local JSON file of host-bound website credentials: mode `0600`, a regular file (one hard link) owned by you in a directory only you can use, usernames and passwords of at least 3 characters (for example `.secrets/browser-credentials.json`, git-ignored; shape in `config/browser-credentials.example.json`). Each reference names a username, a password and the host names it may be used on; the agent only sees reference names for the issue's own hosts. Unset: no login. An untrustworthy file stops the worker at start-up. |
| `BROWSER_SCREENSHOT_ENABLED` | `true` |  | worker | `browser_screenshot` returns the page as an image the model can see and saves it as a `browser_screenshot` artifact with a `browser_evidence` record. |
| `BROWSER_SCREENSHOT_MAX_BYTES` | `3750000` |  | worker | Largest screenshot (10000..3750000, the model input limit of one image); larger or malformed ones are refused. |
| `BROWSER_MAX_SCREENSHOTS_PER_ATTEMPT` | `10` |  | worker | Distinct screenshots saved per attempt and shown to the model per agent phase run (1..50); an identical image is stored and sent once. |


## Jira REST

| Variable | Default | Secret | Read by | Purpose |
|---|---|---|---|---|
| `JIRA_BASE_URL` | - |  | worker, CLI | **Required**. Jira Cloud site origin (https, no path). |
| `JIRA_EMAIL` | - |  | worker, CLI | **Required**. Account email for the API token. |
| `JIRA_API_TOKEN` | - | **yes** | worker, CLI | **Required**. Atlassian API token: reads the issue and writes the one outcome comment. |
| `JIRA_OPTIONS_FIELD` | - |  | worker, CLI | Optional. Id of the Jira multi-checkbox field (`customfield_<number>`) of the issue's task options: "Skip validation", "No new tests", "No new test files", "No test file changes" (exact labels, case-insensitive). Unset, absent, null or empty = no options (unchanged behaviour). An unknown label or a value that is not a checkbox list BLOCKs the issue (`task_option_unrecognised`). The options are snapshotted on the attempt before the first agent run; later Jira edits do not change that attempt. The description is never read for an option. |
| `JIRA_CONNECT_TIMEOUT_SECONDS` | `5` |  | worker | REST connect timeout. |
| `JIRA_READ_TIMEOUT_SECONDS` | `20` |  | worker, CLI | REST read timeout (also the outcome-comment timeout). |
| `JIRA_MAX_RETRIES` | `3` |  | worker | REST retries (0..10). |
| `JIRA_MAX_RESPONSE_BYTES` | `5242880` |  | worker | Largest REST response. |
| `JIRA_COMMENT_PAGE_SIZE` | `100` |  | worker | Comments per page (1..100). |
| `JIRA_MAX_COMMENTS` | `500` |  | worker | Comments read per issue (1..5000). |
| `JIRA_ATTACHMENTS_ENABLED` | `true` |  | worker | Give the coding agent the issue's validated image and PDF attachments ([S2137-MULTIMODAL-ATTACHMENTS.md](S2137-MULTIMODAL-ATTACHMENTS.md)). Off: issue text only, as before. |
| `JIRA_ATTACHMENT_ALLOWED_TYPES` | `image/png,image/jpeg,image/gif,image/webp,application/pdf` |  | worker | Accepted MIME types (comma-separated subset of these five); content must also match the type's file signature. |
| `JIRA_ATTACHMENT_MAX_BYTES` | `5242880` |  | worker | Largest single attachment (1024..52428800); never above `ARTIFACT_MAX_BYTES`. The model input limits apply on top of it: images 3.75 MB and at most 8000 px per side, PDFs 4.5 MB. |
| `JIRA_ATTACHMENT_MAX_TOTAL_BYTES` | `13000000` |  | worker | Largest total of attachments per issue, in raw bytes (1024..25165824). They are base64-encoded in the request (4/3 larger); the default keeps the request under Bedrock's 20 MB limit with a 1 MiB reserve, and an attachment that would exceed the provider's request limit (Bedrock 20 MB, Anthropic 32 MB, base64 measured) is skipped as `request_too_large_for_provider`. Attachments also may use at most half of `LLM_CONTEXT_TOKENS` (`exceeds_model_context_budget`). At most 5 PDFs and 100 pages per PDF are used regardless. |
| `JIRA_ATTACHMENT_MAX_COUNT` | `5` |  | worker | Most attachments per issue (1..20); the rest are listed to the agent as skipped. |


## GitHub

| Variable | Default | Secret | Read by | Purpose |
|---|---|---|---|---|
| `GITHUB_PAT_TOKENS` | - | **yes** | worker, CLI | One personal access token per GitHub owner, as a JSON object `{"owner": "github_pat_..."}` (owner keys case-insensitive; at most 50). Recommended: fine-grained tokens, one per owner (Repository access "Only select repositories"; Contents read/write, Pull requests read/write, Metadata read-only). A repository whose owner has no token fails with `github_owner_not_configured` before any request; another owner's token is never used. Staging/production inject it from AWS Secrets Manager ([SETUP-GITHUB-PAT.md](SETUP-GITHUB-PAT.md)). Never given to the Lambda or a sandbox. |
| `GITHUB_PAT_TOKEN` | - | **yes** | worker, CLI | Legacy single token (`github_pat_...`; or classic `ghp_`), still supported but bound to exactly one owner: `GITHUB_PAT_TOKEN_OWNER`, which must be set with it (startup error without it; the owner is never guessed). The worker needs this or `GITHUB_PAT_TOKENS`. Check with `uv run ai-code-change github verify`. |
| `GITHUB_PAT_TOKEN_OWNER` | (none) |  | worker, CLI | Required with `GITHUB_PAT_TOKEN`: the owner the token was created for; must not also be a `GITHUB_PAT_TOKENS` key. Owners with `_` (Enterprise Managed Users) are refused. |
| `GIT_COMMIT_IDENTITY_NAME` | - |  | worker | Name of the author and committer of every commit (1-100 printable characters, no `<` or `>`). No default. The worker needs it to start. Changing it while a delivery is being retried causes `branch_conflict`; drain jobs first. |
| `GIT_COMMIT_IDENTITY_EMAIL` | - |  | worker | Email of the same commit identity. No default. The worker needs it to start. |
| `ACCA_GITHUB_RATE_LIMIT_INLINE_WAIT_SECONDS` | `30` |  | worker | A GitHub rate limit (primary or secondary) whose wait is at most this (0..120 s) is waited out inline, once; a longer wait reschedules the job through the queue's retry path (the worker slot is freed, the wait is GitHub's Retry-After or reset time plus jitter) within `JOB_MAX_ATTEMPTS`, after which the issue fails with `github_rate_limited` and a Jira note saying when the limit resets. |
| `ACCA_GITHUB_MAX_REQUESTS_PER_JOB` | `300` |  | worker | GitHub requests one job may send (10..5000), so a multi-repository fan-out or a loop cannot drain the token's hourly quota; exceeding it fails with `github_request_budget_exceeded` (terminal). |
| `ACCA_REPOSITORY_LANGUAGES` | `Python` |  | worker | Comma-separated primary languages (as GitHub reports them, e.g. `Python,Jupyter Notebook`) an issue's repository may have; any other is refused with `repository_profile_unsupported`, one that reports no language is accepted. The built-in validation profile runs Python. |


## Model provider and Deep Agent

Two providers only: `anthropic` (Claude API, local development and tests) and `bedrock` (AWS Bedrock; in staging and production the worker refuses `anthropic`). Bedrock credentials come from the worker's standard AWS chain (IAM role, profile or environment) and are never read from `.env` by Settings; the Lambda and the sandboxes receive none. The model is never hard-coded.

| Variable | Default | Secret | Read by | Purpose |
|---|---|---|---|---|
| `LLM_PROVIDER` | `anthropic` |  | worker (validated by all) | Required: bedrock for the worker in staging/production. anthropic (Claude API: local development and tests), bedrock (AWS Bedrock: the worker refuses to start in staging/production with any other provider; the Lambda needs no provider). |
| `LLM_MODEL` | - |  | worker | **Required**. Model id, e.g. claude-haiku-5-5 (anthropic) or a Bedrock model or inference-profile id. Never hard-coded. Haiku 5.5, Sonnet 5.5 and Opus 5.5 are priced; any other id is reported as unknown cost until `LLM_PRICING_FILE` prices it. |
| `LLM_FALLBACK_MODEL` | - |  | worker | Optional second model of the same provider, asked only when a call to `LLM_MODEL` fails after `LLM_MAX_RETRIES` (LangChain `ModelFallbackMiddleware`, [Deep Agents fault tolerance](https://docs.langchain.com/oss/python/deepagents/fault-tolerance)). Same endpoint, credentials, timeout and retries. Its cost counts against `LLM_MAX_COST_PER_PHASE_USD` and is recorded under its own model id; a fallback answer is one model call of `DEEP_AGENT_MAX_MODEL_CALLS`. It needs a price (built in for `claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5`; any other id, including a Bedrock id, needs an `LLM_PRICING_FILE` entry) or the worker does not start. Empty: no fallback. |
| `ANTHROPIC_API_KEY` | - | **yes** | worker | Required: when LLM_PROVIDER=anthropic. Claude API key. |
| `BEDROCK_REGION` | - |  | worker | Required: when LLM_PROVIDER=bedrock. AWS region of Bedrock, e.g. us-east-1. |
| `BEDROCK_CREDENTIALS_PROFILE` | - |  | worker | Optional AWS profile for Bedrock; credentials come from the worker's standard AWS chain, never from this file. Refused together with ACCA_BEDROCK_ENDPOINT_URL. |
| `ACCA_BEDROCK_ENDPOINT_URL` | - |  | worker | Must be unset in staging/production. development/test only: Bedrock through the local Floci proxy (e.g. http://127.0.0.1:4566), needs LLM_PROVIDER=bedrock; unset = real Bedrock. A proxied call is a real, paid model call. Floci's `proxy` backend forwards Converse to an OpenAI-compatible endpoint; the client uses the dummy credentials `test`/`test` and usage rows are recorded as provider `bedrock-floci`. Same guard as `ACCA_AWS_ENDPOINT_URL`. Owner authorisation needed. |
| `LLM_REQUEST_TIMEOUT_SECONDS` | `180` |  | worker | Time limit of one model request. |
| `LLM_MAX_RETRIES` | `2` |  | worker | Model request retries (0..10). |
| `LLM_MAX_OUTPUT_TOKENS` | `8192` |  | worker | Output tokens per model call. |
| `LLM_CONTEXT_TOKENS` | `128000` |  | worker | Model input window: drives summarisation (85%) and tool-output trimming (50%). Set as the model profile's `max_input_tokens`; Deep Agents keeps 10% after summarising, and the agent keeps the last five tool outputs. |
| `LLM_REQUESTS_PER_MINUTE` | (unlimited) |  | worker | Client-side pacing of model calls (empty = unlimited). `InMemoryRateLimiter` on the model spaces calls before the provider rate-limits. |
| `LLM_PRICING_FILE` | (built-in table) |  | worker, CLI | Optional JSON price list (absolute, `~/` or checkout-relative; empty = unset) that replaces the built-in table. Leave empty for `claude-haiku-5-5`, `claude-sonnet-5-5` and `claude-opus-5-5`. See [Price file](#price-file-llm_pricing_file). Built-in table: `application/costs/pricing.py`, version `anthropic-api-2026-11-25`. |
| `DEEP_AGENT_RECURSION_LIMIT` | `250` |  | worker | LangGraph recursion limit of one agent run. |

### Price file (`LLM_PRICING_FILE`)

Leave it empty for `claude-haiku-5-5`, `claude-sonnet-5-5` and `claude-opus-5-5`: their prices are built in. Their Bedrock ids (for example `us.anthropic.claude-sonnet-5-5-v1:0`) need no file for the cost cap, which uses the same list price, but reports show their cost as unknown, and such an id cannot be `LLM_FALLBACK_MODEL` until a file prices it. Set a file only for that, for another model, or when your prices differ.

The file **replaces** the built-in table; it is not merged with it. List every model you use. Rates are USD per million tokens; all five are required, `long_context` and `long_context_threshold` are optional. The numbers below are examples: put your own.

```json
{
  "version": "my-prices-2026-12",
  "models": {
    "claude-haiku-5-5": {
      "input": "0.10", "output": "0.50",
      "cache_write_5m": "0.125", "cache_write_1h": "0.20", "cache_read": "0.01",
      "long_context": {
        "input": "0.50", "output": "2.50",
        "cache_write_5m": "0.625", "cache_write_1h": "1.00", "cache_read": "0.05"
      },
      "long_context_threshold": 100000
    },
    "us.anthropic.claude-sonnet-5-5-v1:0": {
      "input": "2.00", "output": "10.00",
      "cache_write_5m": "2.50", "cache_write_1h": "4.00", "cache_read": "0.10"
    }
  }
}
```


## AWS services (DynamoDB, SQS, S3)

These variables carry the `ACCA_` prefix so the standard `AWS_*` variables of a shell (`AWS_PROFILE`, `AWS_REGION`, `AWS_ENDPOINT_URL*`) never configure the application. Clients are built only in `integrations/aws/clients.py` (`AwsClients`: one `boto3` session, clients `dynamodb`, `sqs`, `s3` and `sts` created on first use, `connect_timeout` 5 s, `read_timeout` 60 s, standard retry mode, `ignore_configured_endpoint_urls=True`). STS uses that same session, region and endpoint for `GetCallerIdentity` when the CLI records an approval. The Lambda uses only DynamoDB (the application table); the worker and the CLI use the others ([ADR-015](decisions/ADR-015-dynamodb-sqs-s3-persistence.md)). Create the local resources with `sh infra/floci/init/bootstrap.sh` (`make floci-bootstrap`). The bootstrap reads resource names from the shell environment only, never from `.env`: if you rename a table, queue or bucket in `.env`, export the same variable when you run it (for example `ACCA_DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME=my-mappings make infra-bootstrap`), or the worker will not find it. Without an endpoint (staging and production) the clients use the process's default AWS credential chain (for example an IAM role). `JOB_LEASE_SECONDS` is capped at 3,600 s, below the SQS visibility-timeout limit of 43,200 s.

| Variable | Default | Secret | Read by | Purpose |
|---|---|---|---|---|
| `ACCA_AWS_REGION` | `us-east-1` |  | all | AWS region of DynamoDB, SQS and S3. |
| `ACCA_AWS_ENDPOINT_URL` | - |  | all | **Required** (development/test; must be unset in staging/production). The local Floci endpoint: http on a loopback host or a single-label Docker host only; unset means real AWS. Host processes use `http://127.0.0.1:4566`, containers on the `acca-floci` network `http://acca-floci:4566`. Dotted names (for example `*.amazonaws.com`) are refused, so development and tests never fall through to real AWS. With it set, the clients use the static credentials `test`/`test` and never read the default credential chain, `AWS_PROFILE` or the AWS config files. Violations raise `ConfigurationError`. |
| `ACCA_DYNAMODB_TABLE_NAME` | `acca-local-app` |  | all | Application table. See [DYNAMODB-DATA-MODEL.md](aws/DYNAMODB-DATA-MODEL.md). |
| `ACCA_DYNAMODB_CHECKPOINT_TABLE_NAME` | `acca-local-checkpoints` |  | worker | LangGraph checkpoint table. Used through `DynamoDBSaver`. |
| `ACCA_DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME` | `acca-local-repository-mappings` |  | worker, CLI | Repository mapping table (partition key `keyword`). Worker IAM: `dynamodb:BatchGetItem`, `dynamodb:DescribeTable`. Operators (`ai-code-change mappings`): `PutItem`, `UpdateItem`, `Scan`, `BatchGetItem`. The webhook Lambda needs no access. |
| `ACCA_SQS_JOB_QUEUE_NAME` | `acca-local-jobs` |  | worker, CLI | Job queue (standard queue with a DLQ). Its URL is resolved once with `GetQueueUrl`. |
| `ACCA_S3_BUCKET_NAME` | `acca-local-artifacts` |  | worker, CLI | Artifact bucket (`artifacts/` and offloaded `checkpoints/`). `checkpoints/` holds checkpoint payloads over 358,400 bytes. |
| `ACCA_CHECKPOINT_TTL_DAYS` | `30` |  | worker | Workflow checkpoint retention (DynamoDB TTL and S3 lifecycle, 1..365); the coding agent itself is not checkpointed, so screenshots and attachment images never land here. An attempt left at an approval gate longer than this cannot resume: approving it fails the attempt with `checkpoint_expired` (job DEAD, active guard released, one Jira failure comment; a multi-repository child is reported in its parent's comment instead), so start a new attempt. |


## LangSmith tracing (worker only)

The worker exports exactly these variables at start-up (`core/tracing.py`), removes legacy `LANGCHAIN_PROJECT`/`LANGCHAIN_SESSION` destinations and flushes traces at shutdown. Agent runs are named `coding-agent-<phase>` and carry `thread_id` (`attempt:<id>:planning:<8 hex>` or `attempt:<id>:implementation:<repair count>:<8 hex>`), `phase` metadata and tags, which child runs inherit. The Lambda never traces.

| Variable | Default | Secret | Read by | Purpose |
|---|---|---|---|---|
| `LANGSMITH_TRACING` | `false` |  | worker | Trace Deep Agents, LangChain and LangGraph runs. Requires `LANGSMITH_API_KEY`. |
| `LANGSMITH_API_KEY` | - | **yes** | worker | Required: when LANGSMITH_TRACING=true. LangSmith API key. |
| `LANGSMITH_ENDPOINT` | (US cloud) |  | worker | Region or self-hosted API URL (https). |
| `LANGSMITH_WORKSPACE_ID` | - |  | worker | Workspace, when the key can reach several. |
| `LANGSMITH_AGENT_ID` | - |  | worker | Agent-based workspace destination (with LANGSMITH_AGENT_ENVIRONMENT). |
| `LANGSMITH_AGENT_ENVIRONMENT` | `local` |  | worker | local, development, staging, production. |
| `LANGSMITH_PROJECT` | (APP_NAME) |  | worker | Project-based workspace destination; never together with LANGSMITH_AGENT_ID. |
| `LANGSMITH_HIDE_INPUTS` | `false` |  | worker | Keep run inputs (issue and repository content) out of LangSmith. With `BROWSER_ENABLED` and `LANGSMITH_TRACING` in staging/production both hide flags are required (the worker refuses to start otherwise): browser snapshots, screenshots, typed text and URLs are tool outputs. |
| `LANGSMITH_HIDE_OUTPUTS` | `false` |  | worker | Keep run outputs out of LangSmith. |


## Budgets and limits

Cost guards apply to every model. Usage is always recorded to the usage ledger in the DynamoDB application table (append-only items with uniqueness guards); reports are printed by the worker and by `ai-code-change costs` ([LLM-COST-TRACKING.md](LLM-COST-TRACKING.md)). There is no automatic escalation to a stronger model; `LLM_FALLBACK_MODEL` is used only when a call fails.

| Variable | Default | Secret | Read by | Purpose |
|---|---|---|---|---|
| `DEEP_AGENT_MAX_MODEL_CALLS` | `80` |  | worker | Model calls per agent phase run. |
| `AGENT_MAX_TOOL_CALLS_PER_RUN` | `200` |  | worker | Tool calls per agent phase run (10..5000; LangChain `ToolCallLimitMiddleware`, exit behaviour `error`). A run past it ends with `agent_tool_call_limit`; never disabled. |
| `AGENT_MAX_REVIEW_REVISIONS` | `3` |  | worker | Same-PR review revisions per pull request (1..10, ADR-022), counted durably from revision slots (no comment wording resets it); a slot is consumed only when the agent starts. Reaching it refuses further `/acca revise` comments with `REVISION_LIMIT_REACHED`; the PR is left untouched. |
| `LLM_MAX_COST_PER_PHASE_USD` | `2.0` |  | worker | USD per agent phase run; Bedrock ids use the matching Claude list price. |
| `DEEP_AGENT_RUN_TIMEOUT_SECONDS` | `5400` |  | worker | Wall-clock budget per agent phase. |
| `DEEP_AGENT_EXECUTE_TIMEOUT_SECONDS` | `300` |  | worker | Time limit of one sandbox command. |

Agent harness (from the Deep Agents docs review):
- Deep Agents' own files (`/large_tool_results/`, `/conversation_history/`) are routed to graph state through a `CompositeBackend`; commands and repository files stay in the sandbox.
- There is no implicit general-purpose subagent: the `task` tool is disabled through a harness profile.
- `write_todos` is available in the implementation phase only.
- Every phase run gets a fresh agent thread, so a crash re-run never appends to stale history.


## Agent loop semantics

Five counters bound one issue; none of them resets another, and none is a substitute for another.

| Counter | Setting | Counts | When it is spent | At the limit |
|---|---|---|---|---|
| Model calls | `DEEP_AGENT_MAX_MODEL_CALLS` (80) | provider calls in one agent phase run (the Deep Agent's ReAct loop: model call, tool calls, model call ...) | every model call | the run ends `agent_model_call_limit` |
| Tool calls | `AGENT_MAX_TOOL_CALLS_PER_RUN` (200) | tool calls in one agent phase run | every tool call the model asks for | the run ends `agent_tool_call_limit` |
| Graph steps | `DEEP_AGENT_RECURSION_LIMIT` (250) | LangGraph super-steps in one agent phase run | every step | the run ends `agent_recursion_limit` |
| Repair cycles | `AGENT_MAX_REPAIR_CYCLES` (3) | validated implementation cycles of one attempt, the first included | a `FAILED` validation with actionable feedback starts the next cycle (a `BLOCKED` one never does) | `FAILED` `validation_failed` |
| Job attempts | `JOB_MAX_ATTEMPTS` (3) | runs of one job after a transient infrastructure or provider failure | a retryable failure (`TransientStepError`, unknown delivery outcome) | the job is `DEAD`; the attempt ends `job_attempts_exhausted` |

- A phase run also stops at `LLM_MAX_COST_PER_PHASE_USD` and `DEEP_AGENT_RUN_TIMEOUT_SECONDS`. Every per-run stop is terminal for the attempt (`FAILED`), never a job retry and never a repair cycle.
- A repair cycle is a fresh implementation run on a workspace rebuilt from the pinned baseline. Its prompt carries the issue's acceptance criteria and the repair feedback (budget left, failed checks, commands, failing test names, files changed, the agent's previous summary, trimmed and redacted output; at most 8,000 characters, inside an untrusted-data frame).
- Only a `FAILED` validation the agent can act on spends a cycle, and its feedback holds only `FAILED` checks and commands. Validation that could not prove anything ends the attempt `BLOCKED` without a cycle, with its reason code: infrastructure (`validation_infrastructure_unavailable`, including a missing execution image), a workspace limit breached by a validation command or met while the fresh workspace is created (`workspace_limit_exceeded`, `workspace_file_count_exceeded`, `workspace_disk_space_low`), a missing executable (`validation_command_not_found`), or any other `BLOCKED` report (for example `no_tests_found`, `missing_python_module`, `pytest_plugin_unavailable`; see [LLD 7.4.2](architecture/LLD.md#742-outcomes-and-aggregation)). One exception stays a repairable failure: a change whose own files exceed the workspace limit while it is applied (`rebuild_integrity` `FAILED` `workspace_limit_exceeded`). Provider, credential and approval failures keep the job's transient/permanent path.
- No blind loop: when a repair produces the same changeset and the same failure fingerprint (failed checks, failing test ids or normalised error head) as the cycle before, the attempt ends `repair_no_progress` before the budget is used up.
- Delivery still requires a passed validation report; an attempt never reaches the final gate on a `FAILED` or `BLOCKED` cycle, and publishing refuses a report that did not pass whatever approved it.
- The attempt record keeps `repair_count`, the summed `model_call_count` and `tool_call_count` of every phase run, and the last cycle's `repair_fingerprint`, `repair_changeset_sha256` and `repair_note` (why the cycle ran). `changes show` prints the repair count.
- A review revision (a reviewer asking for changes on a delivered pull request, `/acca revise`, ADR-022) is a new attempt with its own repair cycles, not a repair cycle of the delivered attempt. Revisions are counted separately (`AGENT_MAX_REVIEW_REVISIONS` per pull request, durable slots; a revision spends its slot only if its agent started). Counters stay separate: repair cycles (per attempt), model and tool calls (per phase run), job attempts (transient retries), review revisions (per pull request).

## Local only: not settings

Shell or Compose variables, never read by `Settings` (commented out at the end of `.env.example`). Never export `AWS_ENDPOINT_URL` in the shell that runs the worker (the real-Bedrock client follows it), and never put real AWS credentials or `AWS_ENDPOINT_URL` in `.env`.

| Variable | Default | Used by |
|---|---|---|
| ACCA_FLOCI_ENDPOINT_URL | http://127.0.0.1:4566 | `tests/support/floci.py` and `infra/floci/init/*.sh` (loopback `http` only) |
| ACCA_FLOCI_INIT_DIR, ACCA_FLOCI_HEALTHY | (set by the scripts) | internal to `infra/floci/init/` |
| ACCA_DYNAMODB_RECREATE_ON_DRIFT | unset | `infra/floci/init/60-dynamodb.sh`: `1` deletes and recreates a local table whose indexes drifted from `infra/floci/schema` (its items are lost) |
| WORKSPACE_IMAGE (shell) | ai-code-change-agent/execution-python:0.3.0 | the Docker integration and e2e tests read it from the process environment to pick the image |
| DOCKER_HOST, DOCKER_CONTEXT | unset | passed through from the process environment to the `docker` CLI, never settings |

The Floci container itself is configured only with documented `FLOCI_*` variables in `infra/docker-compose.yml`.

The local scripts read the same Settings and add no keys:
- `scripts/send_test_webhook.py` (`make webhook-synthetic`) needs `JIRA_WEBHOOK_SECRET` and `JIRA_PROJECT_KEYS`.
- `scripts/jira_webhook_simulator` (`make jira-sim ISSUE=..`) also needs `JIRA_BASE_URL`, `JIRA_EMAIL` and
  `JIRA_API_TOKEN` (read-only REST), and honours `JIRA_PROJECT_KEYS` (any issue type). It also reads the repository
  mapping table and sends nothing for a Summary the worker would refuse, so Floci must be up even with `DRY_RUN=1`.
- `scripts/local_status.py` (`make local-status`) reads `SQS_JOB_QUEUE_NAME` from Settings (fallback: shell `ACCA_SQS_JOB_QUEUE_NAME`, default `acca-local-jobs`).
- `scripts/run_issue.py` (`make run-issue ISSUE=..`) reads the same Settings. Its summary shows `LLM_PROVIDER`, `LLM_MODEL`, `DEEP_AGENT_MAX_MODEL_CALLS`, `LLM_MAX_COST_PER_PHASE_USD`, `WORKFLOW_APPROVAL_MODE`, and whether the configured credentials mean a draft PR (GitHub) and a Jira comment (Jira REST).

See [LOCAL-POC.md](LOCAL-POC.md).

Requested names that are **deliberately absent**, because nothing uses them:

- `GITHUB_API_BASE_URL`: the API host is fixed in code (`https://api.github.com`), so configuration cannot redirect tokens.
- `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID` and `GITHUB_APP_PRIVATE_KEY_PATH`: removed (2026-12-01) with the GitHub App; GitHub authenticates with owner-scoped PATs (`GITHUB_PAT_TOKENS`, legacy `GITHUB_PAT_TOKEN`) only and old values are ignored, never a fallback.
- `OPENAI_API_KEY`, `GOOGLE_API_KEY`, `OLLAMA_*` and `NVIDIA_*`: only Anthropic and Bedrock are supported (decision C5, amended 2026-11-26).
- `DEEP_AGENT_MAX_ITERATIONS`: the SDK's limit is the recursion limit.
- `LANGGRAPH_CHECKPOINT_CONFIGURATION`: checkpoints are configured by `ACCA_DYNAMODB_CHECKPOINT_TABLE_NAME`, `ACCA_S3_BUCKET_NAME` and `ACCA_CHECKPOINT_TTL_DAYS`.
