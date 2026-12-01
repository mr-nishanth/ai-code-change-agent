# Local POC: Makefile reference and test levels

Everything runs on this machine with no real AWS: Floci (127.0.0.1:4566) emulates DynamoDB, SQS, S3,
Lambda and API Gateway. Run every command from the repository root. `make help` lists every target.

## Normal demonstration

```bash
make help
make poc-prepare               # = infra-up, infra-bootstrap, lambda-deploy-local, lambda-status
make poc-status                # Floci resources, Lambda/API, queue depth, worker
make worker                    # foreground worker in a second terminal (Ctrl-C stops it)
make jira-sim ISSUE=KAN-35     # fetch the real Story, sign, post to the local API Gateway
```

The flow is: Story → signed `jira:issue_created` → Floci HTTP API (payload 2.0) → webhook Lambda (signature,
project and issue-type checks) → DynamoDB request, Story guard, job and outbox entry in one transaction →
worker outbox relay → SQS → worker → it re-reads the Story from Jira by key → Deep Agent → Docker sandbox →
validation → draft PR → Jira report. SQS carries only the job id. The webhook never calls Jira, GitHub, SQS or
a model.

## Test levels

| Level | Command | Proves | Does not prove |
|---|---|---|---|
| 1 Synthetic | `make webhook-synthetic [ISSUE_KEY=KAN-999]` | Lambda invocation, HMAC verification, project/issue-type checks, duplicate handling, DynamoDB intake | that a real Story exists or was fetched (random id, synthetic summary) |
| 2 Real Story | `make jira-sim ISSUE=KAN-35 [DRY_RUN=1]` | Jira authentication, real issue id/key/fields, payload construction, signing the exact bytes sent, API Gateway → Lambda, durable intake; downstream processing when a worker runs | that Jira Cloud itself delivers the webhook |
| 3 Jira Cloud | `make up`, then a Jira webhook pointing at the ngrok URL from `make status` | real delivery from Jira Cloud through the pinned tunnel | (needs the owner's authorisation to expose a public URL) |

No ngrok is needed for levels 1 and 2. For level 3, use only the pinned tunnel that `make tunnel-start` and
`make lambda-status` print: `ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566`.
**Never run a plain `ngrok http 4566`**, because it publishes every Floci service, including the Lambda
configuration that holds the webhook secret.

### The real-Story simulator

`make jira-sim ISSUE=KAN-35` runs `uv run python -m scripts.jira_webhook_simulator.cli --issue KAN-35 --target local-api`.
It reads the existing Story with the worker's read-only Jira REST client (`JIRA_BASE_URL`, `JIRA_EMAIL`,
`JIRA_API_TOKEN`), so it never creates or edits an issue.

- **Checks before sending:** the Story must belong to a project in `JIRA_PROJECT_KEYS` and have an issue type in
  `JIRA_STORY_ISSUE_TYPES`, as the webhook requires.
- **Event and signature:** it builds a Jira Cloud-shaped event with the real id, key, project, type, summary and
  description. It serializes the event once, signs those bytes with `JIRA_WEBHOOK_SECRET`
  (`X-Hub-Signature: sha256=...`) and posts them.
- **Output:** the Story key, id, type and summary, the body hash, the delivery id and a one-line outcome. It
  never prints credentials, the secret or the description.
- **No synthetic fallback:** when Jira cannot be read, nothing is sent.

Options:
- `DRY_RUN=1` fetches, checks and signs the Story, but does not send it.
- `--delivery-id ID` repeats a delivery id.
- `--url` overrides the target, and accepts loopback URLs only.

Exit codes: 0 accepted, duplicate or dry run; 1 failure; 2 refused before sending.

Duplicates: the webhook records one request per Story (a permanent guard on the real Jira issue id). A second
delivery for the same Story answers `duplicate` and creates no job, even with a new delivery id.

## Targets

| Target | Purpose | Changes state | Runs | Stop |
|---|---|---|---|---|
| `help` | list targets | no | foreground | |
| `status` / `poc-status` | containers, worker, tunnel, queue / Floci resources, Lambda, queue, worker | no | foreground | |
| `check`, `lint`, `typecheck`, `test` | ruff + mypy + pytest (needs Floci bootstrapped) | no | foreground | |
| `acceptance` | `ai-code-change acceptance local` on the committed HEAD, in a temporary worktree and branch that are removed afterwards (gate G01 refuses the primary checkout); ~10 min; refuses while a worker runs | local test resources only | foreground | Ctrl-C |
| `infra-up` (= `floci-up`) | start Floci and wait until healthy | local containers | background container | `infra-down` |
| `infra-bootstrap` (= `floci-bootstrap`) | tables, queue + DLQ, buckets; idempotent | local Floci | foreground | |
| `infra-down` (= `floci-down`) | stop Floci; data stays in volume `acca_floci_data` | local containers | foreground | |
| `infra-logs` | follow the Floci log | no | foreground | Ctrl-C |
| `infra-status` | Floci container, tables, queues, buckets | no | foreground | |
| `lambda-build` | reproducible `dist/webhook-lambda.zip` | local file | foreground | |
| `lambda-deploy-local` (= `lambda-deploy`) | build and create/update role, function and HTTP API on Floci; idempotent | local Floci | foreground | `lambda-delete` removes |
| `lambda-status` | function state, API id, route, invoke URL, pinned ngrok command | no | foreground | |
| `webhook-synthetic` (= `test-webhook`) | level 1 synthetic delivery | local job (fails at the worker: no such Story) | foreground | |
| `jira-sim ISSUE=..` (= `poc-jira`) | level 2 real Story delivery | reads Jira; local job | foreground | |
| `worker` | worker in the foreground under caffeinate; it also runs the outbox relay | **runs jobs: model calls, GitHub draft PRs, Jira comments** | foreground | Ctrl-C |
| `worker-start` / `worker-stop` | the same worker in the background (`var/log/worker.log`) / graceful stop | as `worker` | background | `worker-stop` |
| `worker-status`, `logs` | is it running, last log lines / follow the log | no | foreground | Ctrl-C (`logs`) |
| `queue-status` | job queue and DLQ depth (waiting, in flight) | no | foreground | |
| `github-verify` | read-only PAT and registry check | no (GitHub reads) | foreground | |
| `env-check` | `.env` key names against the settings contract (values never printed) | no | foreground | |
| `poc-prepare` | infra-up, infra-bootstrap, lambda-deploy-local, lambda-status | local Floci | foreground | |
| `poc-up` | poc-prepare + background worker; refuses unless the job queue is verifiably empty (nothing waiting or in flight; Floci reachable) (`FORCE=1` overrides) | as `worker` | background worker | `poc-down` |
| `poc-down` (= `down`) | stop worker and tunnel; Floci keeps running | local processes | foreground | |
| `up` | level 3 demo: Floci, bootstrap, Lambda, ngrok tunnel, worker | **public tunnel** + as `worker` | background | `down` |
| `tunnel-start` / `tunnel-stop` | pinned ngrok tunnel for the webhook API only | public URL | background | `tunnel-stop` |
| `clean` | delete `dist/`, `build/` and tool caches only | local files | foreground | |
| `clean-floci-data` | **destructive**: `docker compose down -v`, all local jobs, tables and artifacts; asks for `delete` | local data | foreground | |

`clean` never touches `.env`, `.env.bak`, `.work/`, `var/`, Docker volumes or backups. No target sends a
webhook, writes to GitHub or Jira or calls a model unless its name says so (`webhook-synthetic`, `jira-sim`)
or it starts the worker (`worker`, `worker-start`, `poc-up`, `up`).

Known limitations:
- `poc-up` checks only SQS. A job still in the DynamoDB outbox, not yet relayed, starts as soon as the worker
  starts.
- Floci stores but does not enforce IAM, so the Lambda's least-privilege policy is not proven locally.
