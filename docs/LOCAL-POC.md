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
unknown names without printing values.

| Setting | For |
|---|---|
| `APP_AWS_ENDPOINT_URL`, `WORKSPACE_ROOT`, `ARTIFACT_ROOT`, `WORKSPACE_IMAGE` | the local stack (the values in `.env.example` work; build the image with `make image-build`) |
| `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` | Jira REST: reading the issue, commenting on it |
| `JIRA_WEBHOOK_SECRET`, `JIRA_PROJECT_KEYS` | webhook signature and accepted projects. The Lambda gets them at deploy: after a change run `make lambda-deploy-local` |
| `APP_GITHUB_TOKEN` | the GitHub token (fine-grained for your organisation, or classic) |
| `GIT_COMMIT_IDENTITY_NAME`, `GIT_COMMIT_IDENTITY_EMAIL` | author of the commits |
| `APPROVAL_SIGNING_KEY` | signs approvals, see below |
| `LLM_PROVIDER`, `LLM_MODEL` | the model |
| `LLM_FALLBACK_MODEL` (optional) | a second model of the same provider, used when a call fails |
| `ANTHROPIC_API_KEY` (`anthropic`) or `BEDROCK_REGION` (`bedrock`) | model access |

### Which model: testing and production

| Setting | Testing (current) | Production example |
|---|---|---|
| `LLM_MODEL` | `claude-haiku-5-5` | `claude-sonnet-5-5` |
| `LLM_FALLBACK_MODEL` | `claude-haiku-5-5` | `claude-haiku-5-5` |

`.env.example` has the testing values. The fallback is asked only
when the main model fails; when both are the same model it only retries that model. Sonnet costs more per
token than Haiku, so a phase reaches `LLM_MAX_COST_PER_PHASE_USD` sooner. Staging and production require
`LLM_PROVIDER=bedrock`: use your Bedrock model ids there, with a
[price file](CONFIGURATION.md#price-file-llm_pricing_file) if you set a fallback. No price file is needed
for the three Claude 5.5 ids above.

### Approval signing key

`APPROVAL_SIGNING_KEY` signs every "this change is approved" record that ACCA saves in DynamoDB. The
signature is checked just before ACCA pushes to GitHub, so someone who can write to the database cannot
fake an approval and get code pushed. For example, a record added by hand that says "`cli:alice` approved
this change" has no valid signature, so the worker ignores it and pushes nothing. The key itself is never
stored in the database. Create it once with `make approval-key`, keep it secret and never commit it. If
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
   repository. The GitHub token (`APP_GITHUB_TOKEN`) must have access to the repository; see
   [CONFIGURATION.md](CONFIGURATION.md#repository-mapping-and-the-github-token). To open a draft PR, also set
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
   - Fetches the real issue through the Jira REST API and checks its project (any issue type is accepted).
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
   - the draft PR the worker recorded, cross-checked read-only with `gh` when available;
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

## Command reference

Every operator make target, with one example each (`make help` lists them in the terminal). **Writes**
says what the command changes: "no" is read-only. "Paid run" means model calls, GitHub draft pull
requests and Jira comments can follow, always through the worker, as configured, within its per-phase
caps. Ids come from `make issue-status` (request, attempt) and `make change-show` (hashes, approvals).
Values are passed to the command as text: quotes, `$` and `;` in them run nothing.

### Jira issues, runs and results

| Example | What it does | Writes |
|---|---|---|
| `make run-issue ISSUE=KAN-123 DRY_RUN=1` | environment checks and read-only preflight of one Jira issue (any type); sends nothing | starts local services only |
| `make run-issue ISSUE=KAN-123` | the whole local run for one issue (see above); no prompt. Ctrl-C stops watching, not the worker | **paid run** |
| `make issue-status ISSUE=KAN-123` | request and attempt state of one issue | no |
| `make costs ISSUE=KAN-123` | model cost per stage, attempt and repository | no |
| `make jira-sim ISSUE=KAN-123 DRY_RUN=1` | signed delivery for a real issue without monitoring (prefer `run-issue`); `DRY_RUN=1` does not send | without `DRY_RUN`: a job, then a paid run if a worker runs |
| `make webhook-synthetic ISSUE_KEY=KAN-999` | synthetic delivery, no Jira call; the job later fails at the worker | a job in the local tables |

### Approvals, reports and failed jobs

| Example | What it does | Writes |
|---|---|---|
| `make change-show ID=<attempt-id>` | one attempt, its artifact hashes and approvals | no |
| `make change-approve ID=<attempt-id> GATE=PLAN SHA256=<hash>` | approve the plan or final artifact with that exact hash (`GATE=PLAN` or `FINAL`) | **an approval; the paid run continues** |
| `make change-reject ID=<attempt-id> GATE=FINAL SHA256=<hash> REASON="wrong file"` | reject it; `REASON` is optional and shown in Jira | **a rejection; the attempt ends; Jira comment** |
| `make change-revoke ID=<attempt-id> APPROVAL=<approval-id>` | revoke one approval so delivery cannot use it | a revocation |
| `make change-retry ID=<child-id>` | re-run one failed repository of a multi-repository issue, and those it blocked | **paid run** |
| `make reports STATE=FAILED_PERMANENT` | newest Jira reports and their delivery state; `STATE` is optional | no |
| `make report-show ID=attempt-<attempt-id>` | one report, never its text | no |
| `make report-requeue ID=attempt-<attempt-id>` | post a permanently failed report again, after fixing the cause | **the report; the worker comments on Jira** |
| `make jobs-dlq` | peek at dead-lettered jobs | only each message's receive count |

### Repositories, settings and keys

| Example | What it does | Writes |
|---|---|---|
| `make repo-list` | registered repositories | no |
| `make repo-add KEY=shop REPO=owner/shop-service ROLE="Shop backend" DESC="Orders API"` | register a keyword | the mapping table |
| `make repo-update KEY=shop DESC="Orders API and refunds"` | change `REPO`, `ROLE` or `DESC` | the mapping table |
| `make repo-disable KEY=shop` | unregister: issues naming it are refused | the mapping table |
| `make repo-enable KEY=shop` | register it again | the mapping table |
| `make github-verify` | check the GitHub token and the repositories it can access | no |
| `make env-check` | `.env` key names against the contract; values never printed | no |
| `make env-sync` | preview `.env` rewritten with the comments and order of `.env.example`; key names only | no |
| `make env-sync APPLY=1` | do it; values are copied unchanged | `.env` (backup `.env.bak`) |
| `make approval-key` | print a new value for `APPROVAL_SIGNING_KEY` | no |

### Local stack and worker

| Example | What it does | Writes |
|---|---|---|
| `make local-prepare` | Floci up, tables and queue, deploy the webhook Lambda, show status (idempotent) | local services |
| `make local-status` (= `make status`) | Floci resources, Lambda and API, queue depth, worker | no |
| `make local-up` (= `make up`) | local-prepare and a background worker; refuses while jobs are pending (`FORCE=1` overrides) | local services; **paid run** for queued jobs |
| `make local-down` (= `make down`) | stop the worker and an optional tunnel; Floci keeps running | stops processes |
| `make worker` | worker in the foreground (Ctrl-C stops it); also runs the outbox relay | **paid run** for queued jobs |
| `make worker-start` | worker in the background (`var/log/worker.log`) | **paid run** for queued jobs |
| `make worker-stop` | graceful stop | stops the worker |
| `make worker-status` | is the worker running; last log lines | no |
| `make queue-status` | job queue and DLQ depth | no |
| `make logs` | follow the worker log | no |
| `make infra-up` | start Floci and wait until healthy | starts a container |
| `make infra-bootstrap` | tables, queue and DLQ, buckets (idempotent) | local resources |
| `make infra-down` | stop Floci; data stays in volume `acca_floci_data` | stops a container |
| `make infra-status` | Floci container, tables, queues, buckets | no |
| `make infra-logs` | follow the Floci log | no |
| `make lambda-build` | reproducible `dist/webhook-lambda.zip` | `dist/` |
| `make lambda-deploy-local` (= `make lambda-deploy`) | create or update the webhook Lambda and HTTP API on Floci | local resources |
| `make lambda-status` | function state, API id, route, invoke URL | no |
| `make lambda-delete` | remove the Lambda, API and role from Floci | local resources |
| `make aws-local-test` | apply the AWS Terraform stack to Floci with the worker on a Floci EC2 instance, test it end to end, destroy it ([aws/DEPLOY.md](aws/DEPLOY.md)) | restarts Floci; temporary local resources, one privileged container |
| `make tunnel-start` | **optional level 3 only**: pinned ngrok tunnel to the webhook API | **a public URL** |
| `make tunnel-status` | the public webhook URL of that tunnel | no |
| `make tunnel-stop` | stop the tunnel | stops a process |

### Setup, images, checks and cleanup

| Example | What it does | Writes |
|---|---|---|
| `make help` | list targets | no |
| `make doctor` | prerequisite check (uv, Python 3.12, Docker, architecture, CA); needs only python3 | no |
| `make install` | install the locked dependencies | `.venv` |
| `make image-build FORCE=1` | build the execution image; without `FORCE=1` skipped when the tag exists; optional `CORPORATE_CA_FILE` | a Docker image |
| `make image-build-browser` | the same for the browser image | a Docker image |
| `make image-status` | both images: present or missing, tag, short id | no |
| `make check` | lint, type check and tests | local test data |
| `make lint` | ruff lint and format check | no |
| `make typecheck` | mypy | no |
| `make test` | full test suite (needs Floci bootstrapped) | local test data |
| `make acceptance` | acceptance gates on the committed HEAD in a temporary worktree (about 10 min; stop the worker first) | temporary worktree and branch, removed |
| `make sandbox-check` | sandbox acceptance; only a real Linux Docker host (the EC2 host) counts | runs containers; `var/linux-sandbox-evidence.json` |
| `make graphify-setup` | once per clone: pre-commit hook for the code graph | git hook config |
| `make graphify-refresh` | rebuild `graphify-out/` from the staged files | `graphify-out/`, staged |
| `make graphify-check` | fail if the staged graph is stale | no |
| `make clean` | delete `dist/`, `build/` and tool caches; never `.env`, `.env.bak`, `.work/`, `var/`, Docker volumes or backups | deletes build output |
| `make clean-floci-data` | delete Floci and its data volume (all local jobs, tables, artifacts); asks you to type `delete` | **destructive** |

## Operations runbook

Command table, clean-slate steps and the reasons behind known failures: [OPERATIONS-RUNBOOK.md](OPERATIONS-RUNBOOK.md).

## Review revisions locally

With a delivered issue (draft PR recorded) and the worker running, a `/revise <feedback>` comment by the issue's reporter or assignee revises the same PR (any issue type) ([SETUP-JIRA-WEBHOOK.md](SETUP-JIRA-WEBHOOK.md#review-revisions-revise)). It needs the tunnel and **Comment: created** on the Jira webhook, no extra setting. Without Jira: `uv run python scripts/send_test_webhook.py --revise "<feedback>" --author <accountId> --issue-key KAN-n --issue-id <id>`; the worker still re-reads the comment from Jira, so a synthetic comment id that does not exist is refused (`revision_comment_unavailable`). Floci-backed tests: `uv run pytest -m floci tests/integration/floci/test_revision_dynamo.py -rs`.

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
