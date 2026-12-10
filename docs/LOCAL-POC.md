# Local end-to-end run: one real Jira issue, one command

Every Jira issue type works: Story, Bug, Task, Epic, Sub-task and custom types. Below, "issue" means a Jira issue (any type).

Everything runs on this machine without real AWS or ngrok. First time on a new machine: follow the [fresh-clone checklist](GETTING-STARTED.md#fresh-clone-checklist). Floci (127.0.0.1:4566) emulates DynamoDB,
SQS, S3, Lambda and API Gateway. Run every command from the repository root. `make help` lists every
target.

## Register repositories and make a real run

### Register, list, update, unregister

An issue names its repositories with keywords at the start of its Jira Summary. Register each keyword once
(Floci must be up and bootstrapped: `make infra-up infra-bootstrap`):

```bash
make repo-add KEY=shop REPO=owner/shop-service ROLE="Shop backend" DESC="Orders API and checkout logic"
make repo-add KEY=web  REPO=owner/shop-web     ROLE="Web app"      DESC="Server-rendered storefront"
make repo-list                                    # keyword, repository, enabled, role, description
make repo-update KEY=shop DESC="Orders API, checkout and refunds"   # any of REPO=, ROLE=, DESC=
make repo-disable KEY=shop                        # unregister: issues naming it are refused
make repo-enable KEY=shop                         # register it again
```

There is no delete. `repo-add` never overwrites a keyword; use `repo-update`. These are wrappers around
`ai-code-change mappings` ([MULTI-REPOSITORY.md](MULTI-REPOSITORY.md#mappings)). Values are taken literally;
your own shell still expands `$` inside double quotes, so use single quotes for it. Registering grants no
access: the repository owner's GitHub token must allow the repository (`make github-verify` checks it,
read-only).

### `.env` settings for a real run

Names only; [CONFIGURATION.md](CONFIGURATION.md) describes each one. `make env-check` lists missing and
obsolete names without printing values.

| Setting | For |
|---|---|
| `ACCA_AWS_ENDPOINT_URL`, `WORKSPACE_ROOT`, `ARTIFACT_ROOT`, `WORKSPACE_IMAGE` | the local stack (the values in `.env.example` work; build the image with `make image-build`) |
| `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` | Jira REST: reading the issue, commenting on it |
| `JIRA_WEBHOOK_SECRET`, `JIRA_PROJECT_KEYS` | webhook signature and accepted projects. The Lambda gets them at deploy: after a change run `make lambda-deploy-local` |
| `GITHUB_PAT_TOKENS` | one token per repository owner (or `GITHUB_PAT_TOKEN` with `GITHUB_PAT_TOKEN_OWNER`) |
| `GIT_COMMIT_IDENTITY_NAME`, `GIT_COMMIT_IDENTITY_EMAIL` | author of the commits |
| `APPROVAL_SIGNING_KEY` | signs approvals, see below |
| `LLM_PROVIDER`, `LLM_MODEL` | the model |
| `LLM_FALLBACK_MODEL` (optional) | a second model of the same provider, used when a call fails |
| `ANTHROPIC_API_KEY` (`anthropic`) or `BEDROCK_REGION` (`bedrock`) | model access |

`APPROVAL_SIGNING_KEY` signs every "this change is approved" record that ACCA saves in DynamoDB. The
signature is checked just before ACCA pushes to GitHub, so someone who can write to the database cannot
fake an approval and get code pushed. For example, a record added by hand that says "`cli:alice` approved
this change" has no valid signature, so the worker ignores it and pushes nothing. The key itself is never
stored in the database. Create it once with `openssl rand -hex 32`, keep it secret and never commit it. If
you change it, approvals still waiting for delivery stop being accepted.

### Issue Summary

```text
[shop] Reject orders with a negative quantity          Story, one repository
[shop, web] Show the order total including tax         Task, two repositories
[shop] Checkout fails with a 500 on an empty cart      Bug, one repository
```

The issue type never matters; only the `[keyword]` declaration and the project (`JIRA_PROJECT_KEYS`) do.

### Dry run, then the real run

```bash
make local-prepare                       # Floci, tables, queue, webhook Lambda
make local-status                        # check for queued jobs: a worker runs whatever is waiting
make run-issue ISSUE=KAN-123 DRY_RUN=1   # checks and read-only preflight; sends nothing
make run-issue ISSUE=KAN-123             # the real run
```

**The real run makes paid model calls, opens real draft pull requests on GitHub and comments on the Jira
issue.** Model spend is capped per agent phase (`LLM_MAX_COST_PER_PHASE_USD`), not per issue. Before you
start a worker (`make worker-start`, `make worker`), check `make local-status`: queued jobs from earlier
runs start at once and cost money too.

## The normal workflow

1. **Prepare the local stack:** `make local-prepare`. It starts Floci, creates the tables, the queue and
   its DLQ and the buckets, deploys the webhook Lambda and HTTP API, and shows their status. It is
   idempotent.
2. **Create an issue in Jira yourself:** use project KAN (any key in `JIRA_PROJECT_KEYS`) and any issue
   type (Story, Bug, Task, ...).
3. **Name the repository:** map a keyword to it once
   ([`make repo-add`](#register-list-update-unregister)),
   then start the issue's Summary with it: `[keyword] Title`. A description line never selects a
   repository. The repository must be granted to its owner's GitHub token (`GITHUB_PAT_TOKENS`, or the
   legacy `GITHUB_PAT_TOKEN` with `GITHUB_PAT_TOKEN_OWNER`; see
   [CONFIGURATION.md](CONFIGURATION.md#repository-mapping-and-github-tokens-how-to-configure)). To open a draft PR, also set
   `GIT_COMMIT_IDENTITY_NAME` and `GIT_COMMIT_IDENTITY_EMAIL`. Keep the change small and about code that
   already exists, and write explicit acceptance criteria. You may attach screenshots or PDFs; the dry run
   lists which ones would be sent and which would be skipped, with the reason. A Summary may declare
   several keywords (see [MULTI-REPOSITORY.md](MULTI-REPOSITORY.md)); the preflight then resolves every
   repository live (all or nothing) and prints `Repositories: a (main), b (master)`.
4. **Check it read-only:** `make run-issue ISSUE=KAN-123 DRY_RUN=1`. This runs the environment checks and
   the preflight. It needs the execution image (`make image-build`; `make image-status` shows it).
5. **Run it:** `make run-issue ISSUE=KAN-123`. It needs no terminal and no retyped key: `ISSUE=` is the
   target. The summary is printed first. The worker makes
   **real** external writes (draft PR, Jira comment).
6. **Watch the run:** progress lines appear as the request and attempt change state. Ctrl-C stops only the
   watching; `make issue-status ISSUE=KAN-123` checks again later.
7. **Review the results:** the draft PR and the Jira comment. The result is also written to
   `var/run-issue/KAN-123.md`.

### What `make run-issue` does

1. **Checks the issue key format.**
2. **Makes sure Floci and its resources exist:** `infra-up`, `infra-bootstrap`. It deploys the Lambda only
   when `lambda-status` fails. It never starts ngrok.
3. **Environment checks.** It never reads or prints any value.
   - `.env` is present, and Jira REST, the webhook secret and project keys, and the model are configured.
   - Docker is up, the execution image exists (`make image-check`), and the webhook Lambda and its route are Active.
   - The job queue is idle: nothing waiting or in flight in SQS **and** no actionable job in the DynamoDB
     outbox (not yet relayed, dispatched but unfinished, or dead with its hook still to run), so no older job
     could start. `make local-up` and `make run-issue` refuse while outbox work is pending and print the
     counts per state; completed, permanently failed (hook run) and cancelled jobs do not block. The
     outbox read uses index GSI3, which is eventually consistent, so a job written a moment ago can still
     be missed. `FORCE=1` overrides `make local-up`.
4. **Read-only preflight.**
   - Fetches the real issue through the Jira REST API and checks its project and issue type.
   - **Refuses an issue that was already accepted.** The per-issue guard exists, so a new delivery would be
     a duplicate.
   - Resolves the repository with the worker's resolver and shows its base branch.
5. **Summary.** It shows:
   - the issue, the repository and its base branch;
   - the model, with its per-phase call and USD caps;
   - the workflow approval mode;
   - the issue's attachments: which would be sent to the agent and which skipped, and why
     (metadata only; the worker checks the content);
   - whether the worker will open a **draft PR** (GitHub credentials configured) and post a **Jira
     comment** (Jira REST configured).

   `DRY_RUN=1` stops here.
6. **No prompt.** There is no typed confirmation: use `DRY_RUN=1` to inspect first. When GitHub or Jira
   is configured, it prints "External writes enabled by configuration: the worker
   may open a draft PR on ... and post a Jira report" before sending. The workflow's own approval gates
   and the per-phase caps still apply.
7. **Signed delivery.** It builds the real issue's `jira:issue_created` event, signs the exact bytes and
   posts them to the local Floci HTTP API, the simulator's code path. Only `accepted` passes.
8. **Worker.** It starts the background worker when none is running (`worker-start`). The worker:
   1. relays the outbox to SQS and takes the job;
   2. **re-reads the issue from Jira itself**;
   3. runs the Deep Agent, the Docker sandbox and validation;
   4. opens the draft PR and posts the Jira report, as configured.
9. **Progress and result.** It follows the request and attempt states until a terminal state, or until
   `--timeout-minutes` (90 by default) runs out. Then it prints:
   - the status and failure code;
   - the draft PR, looked up read-only with `gh` by its title;
   - the Jira report state, from `reports list`;
   - the attempt's model cost, from `costs --issue`.

   Exit code 0 means the attempt is COMPLETED.

`make run-issue` never inserts jobs or touches SQS, never calls the agent directly, and never writes to
GitHub or Jira itself. The worker does those things through the normal pipeline.

## Test levels

| Level | Command | Proves | Does not prove |
|---|---|---|---|
| 1 Synthetic | `make webhook-synthetic [ISSUE_KEY=KAN-999]` | Lambda invocation, HMAC verification, project check (every issue type is accepted), duplicate handling, DynamoDB intake | that a real issue exists (random id, synthetic summary; the job later fails at the worker) |
| 2 Local E2E | `make run-issue ISSUE=KAN-123`, or the lower-level `make jira-sim ISSUE=..` | Jira authentication, real issue data, signing the exact bytes, API Gateway to Lambda, durable intake, outbox and SQS, worker, Deep Agent, sandbox, validation, draft PR, Jira report | that **Jira Cloud itself** delivers the webhook |
| 3 Jira Cloud (optional) | `make tunnel-start`, then a Jira Cloud webhook pointing at the tunnel URL | real delivery from Jira Cloud | (needs the owner's authorisation to expose a public URL) |

Levels 1 and 2 need no ngrok and no public URL: the request goes straight to `http://127.0.0.1:4566`.
Level 3 is a separate integration test. Use only the pinned tunnel that `make tunnel-start` and
`make lambda-status` print: `ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566`.
**Never run a plain `ngrok http 4566`**, because it publishes every Floci service, including the Lambda
configuration that holds the webhook secret.

### Duplicates

The webhook records one request per issue: a permanent guard on the real Jira issue id. A second delivery
for the same issue answers `duplicate` and creates no job, even with a new delivery id. That is why every
end-to-end run needs a new issue, and why `run-issue` refuses one that was already accepted.

## Targets

Columns: **Infra** starts or changes local infrastructure; **Sends** posts a webhook to the local API;
**LLM / GitHub / Jira** says whether a model call or an external write can follow (always through the
worker, as configured, within the budget); **Confirm** says whether it asks first.

| Target | Purpose | Infra | Sends | LLM / GitHub / Jira | Confirm | Stop |
|---|---|---|---|---|---|---|
| `help` | list targets | | | | | |
| `local-prepare` | Floci up, bootstrap, deploy Lambda, show status (idempotent) | yes | | | | |
| `local-status` (= `status`) | Floci resources, Lambda and API, queue depth, worker (read-only) | | | | | |
| `local-up` (= `up`) | local-prepare + background worker; refuses unless the queue is provably empty (`FORCE=1`) | yes | | yes, for queued jobs | | `local-down` |
| `local-down` (= `down`) | stop the worker (and an optional tunnel); Floci keeps running | | | | | |
| `run-issue ISSUE=..` | the whole local E2E for one issue (see above) | ensures | yes | yes, if delivery and reporting are enabled (real writes) | none; use `DRY_RUN=1` first | Ctrl-C stops watching; `worker-stop` |
| `run-issue ISSUE=.. DRY_RUN=1` | checks + read-only preflight | ensures | | | | |
| `issue-status ISSUE=..` | request and attempt state (read-only) | | | | | |
| `repo-list` | registered repositories (read-only) | | | | | |
| `repo-add`, `repo-update`, `repo-disable`, `repo-enable` | change the keyword to repository table (see above) | local table | | | | `repo-enable` undoes `repo-disable` |
| `infra-up` / `infra-down` | start (wait for healthy) / stop Floci; data stays in volume `acca_floci_data` | yes | | | | |
| `infra-bootstrap` | tables, queue + DLQ, buckets (idempotent) | yes | | | | |
| `infra-status`, `infra-logs` | resources / follow the Floci log | | | | | Ctrl-C |
| `lambda-build` | reproducible `dist/webhook-lambda.zip` | | | | | |
| `lambda-deploy-local` (= `lambda-deploy`) | create or update role, function and HTTP API on Floci | yes | | | | `lambda-delete` |
| `lambda-status` | function state, API id, route, invoke URL, pinned ngrok command | | | | | |
| `webhook-synthetic` (= `test-webhook`) | level 1 synthetic delivery | | yes | job fails at the worker (no such issue) | | |
| `jira-sim ISSUE=.. [DRY_RUN=1]` | signed delivery for a real issue; checks only its project and Summary declaration, no monitoring (prefer `run-issue`) | | yes | yes, if a worker runs | | |
| `image-build` / `image-build-browser` | build the execution / browser image; skipped when the tag exists, `FORCE=1` rebuilds; optional `ACCA_CORPORATE_CA_FILE` as BuildKit secret | Docker image | | | | |
| `image-status` | execution and browser image present or missing, tag, short id (read-only) | | | | | |
| `doctor` | read-only prerequisite check (uv, Python 3.12, Docker, architecture, CA variables); needs only python3 | | | | | |
| `worker` | worker in the foreground; it also runs the outbox relay | | | yes, for queued jobs | | Ctrl-C |
| `worker-start` / `worker-stop` | background worker (`var/log/worker.log`) / graceful stop | | | yes, for queued jobs | | `worker-stop` |
| `worker-status`, `queue-status`, `logs` | worker state, queue depth, follow the log | | | | | Ctrl-C (`logs`) |
| `github-verify` | read-only PAT check (owner, expiry, accessible repositories) | | | GitHub reads only | | |
| `env-check` | `.env` key names against the contract (values never printed) | | | | | |
| `check`, `lint`, `typecheck`, `test` | ruff, mypy, pytest (needs Floci bootstrapped) | | | | | |
| `acceptance` | `ai-code-change acceptance local` on the committed HEAD in a temporary worktree and branch, removed afterwards (gate G01 refuses the primary checkout); ~8 min; refuses while a worker runs | | | | | Ctrl-C |
| `tunnel-start` / `tunnel-stop` | **optional level 3 only**: pinned ngrok tunnel to the webhook API | public URL | | | | `tunnel-stop` |
| `clean` | delete `dist/`, `build/` and tool caches only | | | | | |
| `clean-floci-data` | **destructive**: `docker compose down -v`, all local jobs, tables and artifacts | yes | | | types `delete` | |

`clean` never touches `.env`, `.env.bak`, `.work/`, `var/`, Docker volumes or backups.

## Operations runbook

Command table, clean-slate steps and the reasons behind known failures: [OPERATIONS-RUNBOOK.md](OPERATIONS-RUNBOOK.md).

## Review revisions locally

With a delivered issue (draft PR recorded) and the worker running, an `/acca revise <feedback>` comment by the issue's reporter or assignee revises the same PR (any issue type) ([SETUP-JIRA-WEBHOOK.md](SETUP-JIRA-WEBHOOK.md#review-revisions-acca-revise)). It needs the tunnel and **Comment: created** on the Jira webhook, no extra setting. Without Jira: `uv run python scripts/send_test_webhook.py --revise "<feedback>" --author <accountId> --issue-key KAN-n --issue-id <id>`; the worker still re-reads the comment from Jira, so a synthetic comment id that does not exist is refused (`revision_comment_unavailable`). Floci-backed tests: `uv run pytest -m floci tests/integration/floci/test_revision_dynamo.py -rs`.

## Known limitations

- **The idle check reads the outbox from an eventually consistent index.** A job committed in the last
  moments may not show yet; a stale-looking "idle" right after a webhook is possible.
- **IAM is not tested locally.** Floci stores but does not enforce IAM, so the Lambda's least-privilege
  policy is not proven here.
- **The draft PR line comes from stored state.** `run-issue` prints the PR the worker recorded (delivery
  result, or the child rows of a multi-repository issue) with "created by this run", "already existed" or
  "recorded", or `none recorded (attempt ended without a PR: <failure code or stage>)`. The `gh` check is
  optional and only adds the draft flag and head branch, or "could not verify on GitHub (...)"; it never
  replaces the recorded value.
