# Docker debugging

How to look inside the local stack without changing it. Everything here is read-only unless a section
says otherwise. The tools below are **optional host installs** (for example with Homebrew); they are never
added to `infra/docker-compose.yml`.

## What runs where

| Compose project | File | Containers | Network |
|---|---|---|---|
| `acca-floci` | `infra/docker-compose.yml` | `acca-floci` (DynamoDB, SQS, S3, Bedrock Runtime on `127.0.0.1:4566`) | `acca-floci` |
| none (started by Floci) | - | the web console sidecar (`127.0.0.1:4500`), the webhook Lambda deployed by `scripts/deploy_webhook_lambda_floci.py` (`floci-aws-<function>-<id>`, created on the first invocation, removed after 300 s idle); all labelled `floci=true` | `acca-floci` |
| none (started by the worker) | - | sandboxes `aica-sbx-*`, validation and command containers `aica-<attempt>-*`, dependency `aica-resolver-*` / `aica-installer-*`, the allow-list proxy `aica-egress-*`; all labelled `aica.managed=true` | `none`, or the `--internal` `aica-dep-resolver` network |
| none (started by the worker, only for issues that name a website) | - | the browser `aica-browser-*`, its proxy and a short-lived network helper; labelled `aica.managed=true` | a per-session `--internal` `aica-browser-net-*` network (the proxy also joins `bridge`) |

The worker itself is a host process (`uv run ai-code-change worker`; `make worker-start` runs it in the background and `make logs` follows `var/log/worker.log`), not a container. There is no application Compose project any more: the FastAPI API container (`acca-api`, `compose.yaml`) was removed in favour of the webhook Lambda (ADR-016).

## Compose: status and logs

`make local-status` gives a one-screen summary (Floci resources, webhook Lambda and API, queue depth, worker; `make tunnel-status` for the optional ngrok URL). For detail:

```bash
docker compose -f infra/docker-compose.yml ps              # project acca-floci
docker compose -f infra/docker-compose.yml logs -f --tail 200 floci
docker inspect --format '{{json .State.Health}}' acca-floci
docker ps --filter label=io.floci.service=lambda           # the webhook Lambda's runtime container, when warm
docker logs <floci-aws-...>                                 # its stdout (structured JSON logs of the handler)
```

Never pass `--remove-orphans` (or run `down`) on project `ai-code-change-agent` while containers that an
older checkout (for example its `acca-api`) left in this project must keep running: Compose counts them as orphans of this project.
`make floci-down` (`docker compose -f infra/docker-compose.yml stop`) stops Floci and keeps its data; `make floci-up` starts it again.
`docker compose -f infra/docker-compose.yml down -v` deletes all local DynamoDB, SQS and S3 data.

## Sandboxes and other worker containers: safe filters

Filter by label; never by a broad name pattern and never `docker rm -f $(docker ps -aq)`.

```bash
docker ps --filter label=aica.managed=true \
  --format 'table {{.Names}}\t{{.Label "aica.role"}}\t{{.Label "aica.attempt"}}\t{{.Status}}'
docker ps --filter label=aica.role=agent-sandbox            # live agent sandboxes
docker ps --filter label=aica.attempt=<attempt-id>          # everything of one attempt
docker ps --filter label=aica.role=egress                   # dependency allow-list proxy
docker ps -a --filter label=floci=true                      # containers Floci started
docker logs <aica-sbx-...>                                  # read only; sandboxes have no network
docker inspect <aica-sbx-...> --format '{{.HostConfig.NetworkMode}} {{.HostConfig.ReadonlyRootfs}} {{.HostConfig.CapDrop}}'
```

| Label | Set on | Meaning |
|---|---|---|
| `aica.managed=true` | every worker-started container | owned by the worker; it removes them itself |
| `aica.role` | sandboxes (`agent-sandbox`), dependency containers (`resolver`, `installer`), proxy (`egress`), browser containers (`browser`, `browser-proxy`, `browser-netfix`) | what the container does |
| `aica.attempt`, `aica.workspace` | sandboxes and command containers | the attempt and workspace ids |
| `aica.owner.host`, `aica.owner.pid` | dependency containers, the egress proxy and browser containers | the worker host and process that started them; a worker removes those on its host whose owner process is dead |
| `floci=true` | containers and volumes Floci started | owned by Floci |

Do not stop or exec into a live sandbox while an attempt runs: a stopped or changed sandbox can fail the
attempt.

**Orphan sandbox after a killed worker.** A worker killed with SIGKILL (or a host crash) cannot remove
its sandbox. The container runs `sleep WORKSPACE_TIMEOUT_SECONDS` (default 7200 s) and exits on its own
after that; it has no network. When a worker reclaims the job and resumes the attempt, crash recovery
kills the attempt's old containers, confirms they are gone and then removes its old workspaces
(`destroy_attempt_workspaces`). For a job that never resumes, the workspace reaper (worker start-up
and every maintenance round, docs/OPERATIONS-RUNBOOK.md) decides from the job item and the attempt:
once the attempt is terminal or the job's lease released or expired for `WORKSPACE_REAPER_GRACE_SECONDS`,
it kills the containers and deletes the workspace; a stopped sandbox whose workspace is gone is
removed too (only containers labelled `aica.root` with this worker's workspace root). To inspect by
hand, list sandboxes with `docker ps --filter label=aica.role=agent-sandbox` and compare the
`aica.attempt` label with attempts no worker is running (`changes show <attempt-id>`, job not
`RUNNING`); then remove only that container: `docker rm -f $(docker ps -q --filter
label=aica.attempt=<attempt-id>)`. Never remove a sandbox whose attempt is still running.

**Orphan dependency containers.** Resolver, installer and egress-proxy containers of a dead worker are removed automatically: at worker startup and before each dependency build, a worker removes those on its own host whose `aica.owner.pid` no longer exists. Containers of live workers and of other hosts are never touched.

A DEAD job no longer leaves its attempt running in DynamoDB: its on_dead hook marks the attempt
FAILED (`job_attempts_exhausted`), so such a sandbox belongs to a FAILED attempt.

Heavy Docker or Floci tests run only when `docker ps --filter label=aica.role=agent-sandbox` is empty.

## Stuck jobs, the DLQ and pending Jira reports

```bash
make jobs-dlq                                       # peek: job id, kind, status, attempts, last error
uv run ai-code-change reports list --state PENDING --limit 200  # among the newest 200 (make reports STATE=PENDING reads 20)
make reports STATE=FAILED_PERMANENT                 # reports Jira refused or retries ran out
make report-show ID=attempt-<attempt-id>            # one report (never its text)
make report-requeue ID=attempt-<attempt-id>         # post a FAILED_PERMANENT report again, after fixing its cause (e.g. an expired Jira token, http_401)
```

- `jobs dlq` never removes a message. A DLQ message of a job that is still QUEUED or RUNNING needs no
  action: the worker's sweep re-sends a message for that job once it is overdue, and the claim either
  runs it or records it DEAD. A DLQ message of a terminal job (SUCCEEDED or DEAD) can be redriven or
  purged safely; the claim deletes it and runs nothing.
- Worker log events: `job_claimed`, `job_succeeded`, `job_failed` (retry scheduled), `job_dead`
  (with `reason`), `job_dead_recovered` (a DEAD job found by the dispatcher, hook run now),
  `job_dead_hook_failed` / `job_dead_hook_abandoned`, `job_lease_released` and
  `job_shutdown_cancelled` (shutdown), `jira_report_retry_scheduled`, `jira_report_posted`,
  `jira_report_failed_permanent`. Identifiers and codes only, never payloads, issue or comment text.
- `jobs dlq` adds one to each peeked message's receive count on the DLQ (harmless: the DLQ has no
  redrive policy of its own).
- Also in the log: `job_maintenance_budget_exceeded` (a maintenance round of dead-job hooks and
  report retries ran out of its 60 s; the rest waits for the next round, the relay is not affected).
- A worker stops on SIGINT or SIGTERM within one SQS long poll (at most 20 s) plus a 30 s grace for a
  running job; a second signal cancels the job at once (its lease is released, so a restarted worker
  resumes it immediately); a third signal, or 90 s after the first, exits the process at once.
- Why a worker once ignored SIGINT for minutes (PID 37638): three things stacked. The SIGINT handler
  only set the stop event, and every further Ctrl-C did the same, so nothing could force an exit; the
  in-flight workflow job (model calls, sandbox validation) was, by design then, processed to the end;
  and after the worker returned, `asyncio.run` waits up to 300 s for executor threads still blocked
  in a Docker or AWS call. The grace, the second-signal cancel and the hard deadline now bound all
  three.

## lazydocker (terminal UI)

```bash
lazydocker                                                  # all containers, logs, stats, images, volumes
```

Use it to browse logs and stats. Its bulk actions (prune, remove, restart) act on the whole daemon,
including the live runtime and sandboxes: do not use them on a machine running the worker.

## ctop (live resource use)

```bash
ctop                                                        # CPU, memory, network, I/O per container
ctop -f aica                                                # only worker-started containers
```

Useful to watch a sandbox against its limits (`WORKSPACE_CPU_LIMIT`, `WORKSPACE_MEMORY_LIMIT_MB`,
`WORKSPACE_PIDS_LIMIT`).

## dive (image layers)

```bash
dive ai-code-change-agent/execution-python:0.3.0           # docker/execution/Dockerfile (the sandbox image)
CI=true dive ai-code-change-agent/execution-python:0.3.0   # non-interactive efficiency report
```

Check that no `.env`, key file, `var/` workspace or cache ended up in a layer, and what each layer adds.

## Floci web console

Open `http://127.0.0.1:4566/_floci/ui`. Floci starts its console sidecar on the first request (a short
"starting the console" page, then a redirect to `http://127.0.0.1:4500/`), with the image pinned in
`infra/docker-compose.yml` (`FLOCI_SERVICES_UI_IMAGE`, `floci/floci-ui:0.7.0` by digest) and published on
loopback only (`FLOCI_SERVICES_UI_BIND_ADDRESS=127.0.0.1`). Floci 2.5.0 `docs/ui/index.md`.

- It shows the local tables, items, queues, messages and buckets: handy to inspect a job item, the DLQ or an
  artifact object.
- It is **unauthenticated and can change every emulated resource**. Treat it as read-only; deleting a table,
  queue or object there loses local application state.
- Its logs: `docker logs <console container>` (find it with `docker ps --filter publish=4500`).
- It holds no real credentials and never reaches real AWS.

## AWS CLI against Floci (read-only checks)

```bash
export AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_DEFAULT_REGION=us-east-1   # dummy, this shell only
aws --endpoint-url http://127.0.0.1:4566 dynamodb describe-table --table-name acca-local-app
aws --endpoint-url http://127.0.0.1:4566 sqs get-queue-attributes --attribute-names All \
  --queue-url "$(aws --endpoint-url http://127.0.0.1:4566 sqs get-queue-url --queue-name acca-local-jobs-dlq --query QueueUrl --output text)"
aws --endpoint-url http://127.0.0.1:4566 s3 ls s3://acca-local-artifacts/artifacts/ --recursive | head
```

Always pass `--endpoint-url`; never export `AWS_ENDPOINT_URL` or real credentials in a shell that also runs
the worker. Close that shell when done.
