# Local end-to-end run: one real Jira Story, one command

Everything runs on this machine without real AWS or ngrok. First time on a new machine: follow the [fresh-clone checklist](GETTING-STARTED.md#fresh-clone-checklist). Floci (127.0.0.1:4566) emulates DynamoDB,
SQS, S3, Lambda and API Gateway. Run every command from the repository root. `make help` lists every
target.

## The normal workflow

1. **Prepare the local stack:** `make local-prepare`. It starts Floci, creates the tables, the queue and
   its DLQ and the buckets, deploys the webhook Lambda and HTTP API, and shows their status. It is
   idempotent.
2. **Create a Story in Jira yourself:** use project KAN (any key in `JIRA_PROJECT_KEYS`) and issue type
   Story.
3. **Select the repository:** choose it in the Story's "Target Repositories" field
   (`JIRA_REPOSITORY_FIELD`, one `owner/repo` option, for example `mr-nishanth/automate_connector`; a
   description line is never read). The repository must be selected in its owner's GitHub PAT
   ("Only select repositories", `GITHUB_PAT_TOKENS`); no registration is needed. Keep the change small and
   about code that already exists, and write explicit acceptance criteria. You may attach screenshots
   or PDFs; the dry run lists which ones would be sent and which would be skipped, with the reason.
   Configure `JIRA_REPOSITORY_FIELD`, `GITHUB_PAT_TOKENS` (or the legacy `GITHUB_PAT_TOKEN` with `GITHUB_PAT_TOKEN_OWNER`) as in [CONFIGURATION.md](CONFIGURATION.md#repository-field-and-github-tokens-how-to-configure); the field's setup is in [SETUP-JIRA-WEBHOOK.md](SETUP-JIRA-WEBHOOK.md#target-repositories-field). A Story may select several repositories in the field (see MULTI-REPOSITORY.md), also of different owners (one token per owner); the preflight then resolves every one live with its owner's token (all or nothing) and prints `Repositories: a (main), b (master)`.
4. **Check it read-only:** `make run-story ISSUE=KAN-123 DRY_RUN=1`. This runs the environment checks and
   the preflight. It needs the execution image (`make image-build`; `make image-status` shows it).
5. **Run it:** `make run-story ISSUE=KAN-123`. It needs no terminal and no retyped key: `ISSUE=` is the
   target. The summary is printed first. If the delivery and Jira-report flags are on, the worker makes
   **real** external writes (draft PR, Jira comment).
6. **Watch the run:** progress lines appear as the request and attempt change state. Ctrl-C stops only the
   watching; `make story-status ISSUE=KAN-123` checks again later.
7. **Review the results:** the draft PR and the Jira comment. The result is also written to
   `var/run-story/KAN-123.md`.

### What `make run-story` does

1. **Checks the issue key format.**
2. **Makes sure Floci and its resources exist:** `infra-up`, `infra-bootstrap`. It deploys the Lambda only
   when `lambda-status` fails. It never starts ngrok.
3. **Environment checks.** It never reads or prints any value.
   - `.env` is present, and Jira REST, the webhook secret and project keys, and the model are configured.
   - Docker is up, the execution image exists (`make image-check`), and the webhook Lambda and its route are Active.
   - The job queue is idle: nothing waiting or in flight in SQS **and** no actionable job in the DynamoDB
     outbox (not yet relayed, dispatched but unfinished, or dead with its hook still to run), so no older job
     could start. `make local-up` and `make run-story` refuse while outbox work is pending and print the
     counts per state; completed, permanently failed (hook run) and cancelled jobs do not block. The
     outbox read uses index GSI3, which is eventually consistent, so a job written a moment ago can still
     be missed. `FORCE=1` overrides `make local-up`.
4. **Read-only preflight.**
   - Fetches the real Story through the Jira REST API and checks its project and issue type.
   - **Refuses a Story that was already accepted.** The per-Story guard exists, so a new delivery would be
     a duplicate.
   - Resolves the repository with the worker's resolver and shows its base branch.
   - Reads the campaign spend from its ledger, and refuses when the budget is exhausted.
5. **Summary.** It shows:
   - the Story, the repository and its base branch;
   - the model, with its per-phase call and USD caps;
   - the campaign spent and remaining;
   - the workflow approval mode;
   - the Story's attachments: which would be sent to the agent and which skipped, and why
     (metadata only; the worker checks the content);
   - whether the configuration lets the worker open a **draft PR** (`CODE_CHANGE_DELIVERY_ENABLED` and
     `GITHUB_PR_CREATE_ENABLED`) and post a **Jira comment** (`JIRA_REPORTING_ENABLED`).

   `DRY_RUN=1` stops here.
6. **No prompt.** There is no typed confirmation: use `DRY_RUN=1` to inspect first. When configuration
   enables delivery or the Jira report, it prints "External writes enabled by configuration: the worker
   may open a draft PR on ... and post a Jira report" before sending. The workflow's own approval gates
   and the budget still apply.
7. **Signed delivery.** It builds the real Story's `jira:issue_created` event, signs the exact bytes and
   posts them to the local Floci HTTP API, the simulator's code path. Only `accepted` passes.
8. **Worker.** It starts the background worker when none is running (`worker-start`). The worker:
   1. relays the outbox to SQS and takes the job;
   2. **re-reads the Story from Jira itself**;
   3. runs the Deep Agent, the Docker sandbox and validation;
   4. opens the draft PR and posts the Jira report, as configured.
9. **Progress and result.** It follows the request and attempt states until a terminal state, or until
   `--timeout-minutes` (90 by default) runs out. Then it prints:
   - the status and failure code;
   - the draft PR, looked up read-only with `gh` by its title;
   - the Jira report state, from `reports list`;
   - the attempt's model cost, from `costs --issue`.

   Exit code 0 means the attempt is COMPLETED.

`make run-story` never inserts jobs or touches SQS, never calls the agent directly, and never writes to
GitHub or Jira itself. The worker does those things through the normal pipeline.

## Test levels

| Level | Command | Proves | Does not prove |
|---|---|---|---|
| 1 Synthetic | `make webhook-synthetic [ISSUE_KEY=KAN-999]` | Lambda invocation, HMAC verification, project and issue-type checks, duplicate handling, DynamoDB intake | that a real Story exists (random id, synthetic summary; the job later fails at the worker) |
| 2 Local E2E | `make run-story ISSUE=KAN-123`, or the lower-level `make jira-sim ISSUE=..` | Jira authentication, real Story data, signing the exact bytes, API Gateway to Lambda, durable intake, outbox and SQS, worker, Deep Agent, sandbox, validation, draft PR, Jira report | that **Jira Cloud itself** delivers the webhook |
| 3 Jira Cloud (optional) | `make tunnel-start`, then a Jira Cloud webhook pointing at the tunnel URL | real delivery from Jira Cloud | (needs the owner's authorisation to expose a public URL) |

Levels 1 and 2 need no ngrok and no public URL: the request goes straight to `http://127.0.0.1:4566`.
Level 3 is a separate integration test. Use only the pinned tunnel that `make tunnel-start` and
`make lambda-status` print: `ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566`.
**Never run a plain `ngrok http 4566`**, because it publishes every Floci service, including the Lambda
configuration that holds the webhook secret.

### Duplicates

The webhook records one request per Story: a permanent guard on the real Jira issue id. A second delivery
for the same Story answers `duplicate` and creates no job, even with a new delivery id. That is why every
end-to-end run needs a new Story, and why `run-story` refuses one that was already accepted.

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
| `run-story ISSUE=..` | the whole local E2E for one Story (see above) | ensures | yes | yes, if delivery and reporting are enabled (real writes) | none; use `DRY_RUN=1` first | Ctrl-C stops watching; `worker-stop` |
| `run-story ISSUE=.. DRY_RUN=1` | checks + read-only preflight | ensures | | | | |
| `story-status ISSUE=..` | request and attempt state (read-only) | | | | | |
| `infra-up` / `infra-down` | start (wait for healthy) / stop Floci; data stays in volume `acca_floci_data` | yes | | | | |
| `infra-bootstrap` | tables, queue + DLQ, buckets (idempotent) | yes | | | | |
| `infra-status`, `infra-logs` | resources / follow the Floci log | | | | | Ctrl-C |
| `lambda-build` | reproducible `dist/webhook-lambda.zip` | | | | | |
| `lambda-deploy-local` (= `lambda-deploy`) | create or update role, function and HTTP API on Floci | yes | | | | `lambda-delete` |
| `lambda-status` | function state, API id, route, invoke URL, pinned ngrok command | | | | | |
| `webhook-synthetic` (= `test-webhook`) | level 1 synthetic delivery | | yes | job fails at the worker (no such Story) | | |
| `jira-sim ISSUE=.. [DRY_RUN=1]` | signed delivery for a real Story, no checks or monitoring (prefer `run-story`) | | yes | yes, if a worker runs | | |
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

With a delivered Story (draft PR recorded) and the worker running, an authorised `/acca revise <feedback>` comment on that Story revises the same PR ([SETUP-JIRA-WEBHOOK.md](SETUP-JIRA-WEBHOOK.md#review-revisions-acca-revise)). It needs the tunnel and **Comment: created** on the Jira webhook, `JIRA_REVISION_ALLOWED_ACCOUNT_IDS` set (Lambda: redeploy with `make lambda-deploy`; worker: restart). Without Jira: `uv run python scripts/send_test_webhook.py --revise "<feedback>" --author <accountId> --issue-key KAN-n --issue-id <id>`; the worker still re-reads the comment from Jira, so a synthetic comment id that does not exist is refused (`revision_comment_unavailable`). Floci-backed tests: `uv run pytest -m floci tests/integration/floci/test_revision_dynamo.py -rs`.

## Known limitations

- **The idle check reads the outbox from an eventually consistent index.** A job committed in the last
  moments may not show yet; a stale-looking "idle" right after a webhook is possible.
- **IAM is not tested locally.** Floci stores but does not enforce IAM, so the Lambda's least-privilege
  policy is not proven here.
- **The draft PR line comes from stored state.** `run-story` prints the PR the worker recorded (delivery
  result, or the child rows of a multi-repository Story) with "created by this run", "already existed" or
  "recorded", or `none recorded (attempt ended without a PR: <failure code or stage>)`. The `gh` check is
  optional and only adds the draft flag and head branch, or "could not verify on GitHub (...)"; it never
  replaces the recorded value.
