# Architecture

Summary. The authoritative current architecture is [architecture/HLD.md](architecture/HLD.md) and [architecture/LLD.md](architecture/LLD.md) ([index](architecture/README.md)).

**1 LangGraph workflow + 1 Deep Agent + 1 independent Python validation engine**, in one Python application with two runtimes:

- **Webhook ingress**: an API Gateway HTTP API (payload format 2.0) in front of a native Python Lambda (`ingress/lambda_handler.py`). Jira webhook intake only; it never runs agents. No web framework, no API container, no health endpoints ([ADR-016](decisions/ADR-016-native-lambda-webhook-ingress.md)).
- **Worker**: a trusted host process that runs jobs, the workflow and the sandboxes, and the job dispatcher (outbox relay and lost-message sweep) as a loop of its own.

Persistence is AWS-native ([ADR-015](decisions/ADR-015-dynamodb-sqs-s3-persistence.md)): DynamoDB, SQS and S3; locally the Floci emulator on the `acca-floci` network ([ADR-014](decisions/ADR-014-floci-local-aws-emulator.md)).

### Components

| Component | Technology | Role |
|---|---|---|
| Webhook ingress | API Gateway HTTP API → native Python Lambda | Jira webhook intake only; never runs agents |
| Workflow | Python / LangGraph | One workflow per attempt, gates, retries |
| Coding agent | Python / Deep Agents | Plans and implements inside the sandbox |
| Execution sandbox | Python Docker image (`execution-python:0.3.0`) | Offline, hardened; runs **Python repositories only** |
| Validation | Python, independent of the agent | Fresh offline container. Default: static checks and a compile check of the changed Python files, no tests. With the "Add tests" checkbox: runs the profile's Python commands, and a test command passes only on verified platform-captured evidence (ADR-024) |
| Persistence | AWS DynamoDB, SQS, S3 (locally Floci) | DynamoDB: domain state (with the authorised repository targets), job state and outbox, cost ledger, checkpoints; SQS (+ DLQ): job delivery; S3: artifacts and large checkpoint payloads |

**Scope:** multi-repository means several **Python** repositories per issue, each authorised by the same live check, (for example a backend API and a Python client, SDK or worker). Node.js, React/Next.js, Android, Kotlin/Java, Flutter and iOS/Swift repositories are out of scope.

## Flow

```mermaid
sequenceDiagram
    participant J as Jira
    participant API as Webhook Lambda (HTTP API)
    participant DB as DynamoDB
    participant Q as SQS
    participant W as Worker (host)
    participant G as LangGraph workflow
    participant A as Deep Agent (sandbox)
    participant V as Validation engine
    participant GH as GitHub (PAT)
    J->>API: POST /webhooks/jira (HMAC)
    API->>DB: receipt + request + intake job + outbox entry (one TransactWriteItems), 200 at once
    W->>DB: relay - query outbox (GSI3), then send
    W->>Q: SendMessage (job id only)
    Q-->>W: ReceiveMessage (long poll, visibility = lease)
    W->>DB: conditional claim (lease, heartbeat), DynamoDB decides ownership
    W->>J: read issue (REST, read-only) and, per phase, its image/PDF attachments by id (validated, stored once in S3, ADR-017)
    W->>GH: Summary keywords -> mapping table; check every repository live with the GitHub token (read-only GET; ADR-023)
    W->>G: start(attempt)
    G->>GH: re-read repository (token access check) + pin default branch to one commit
    G->>A: planning phase (read-only sandbox) -> plan
    G-->>G: PLAN gate on the plan hash (default automatic policy; manual: interrupt, operator approves via CLI)
    G->>A: implementation phase (writable sandbox, no network)
    G->>V: changeset -> fresh workspace -> compile check (or profile commands with Add tests) -> decision
    V-->>G: PASSED or NOT_VALIDATED (manifest) / FAILED (bounded repair or fail) / BLOCKED (could not prove anything: BLOCKED, no repair)
    G-->>G: FINAL gate on the manifest hash (automatic in development/test; manual in staging/production when GitHub is configured)
    G->>GH: re-verify repository access (live, PAT), create-only branch/commit, draft PR, re-read
    G->>J: one outcome comment per attempt, success or failure (when Jira REST is configured)
```

## Components

| Package | Responsibility |
|---|---|
| `ingress/` | Lambda handler for `POST /webhooks/jira` (HTTP API payload 2.0 event to `ReceiveJiraWebhook`, exact raw body, request ids, the HTTP contract) and its intake-only wiring |
| `application/webhooks`, `domain/webhooks` | HMAC verification, scope policy, durable receipt, duplicate suppression |
| `application/jobs`, `persistence/dynamodb/job_queue.py` | Durable job queue and worker: DynamoDB job state and outbox, SQS delivery, relay and sweep (leases, heartbeat, retries, dead jobs) |
| `persistence/dynamodb` | DynamoDB adapters for every store (conditions and transactions instead of constraints and triggers) |
| `integrations/aws` | `AwsClients` (the only DynamoDB/SQS/S3 client factory, local endpoint guard), S3 error mapping |
| `application/changes`, `domain/changes` | Requests, attempts, state machine, hash-bound approvals |
| `application/repositories`, `domain/repositories`, `cli/` | Live PAT repository resolution (authority, ADR-019), built-in Python profile, command policy, operator CLI; no repository registry (ADR-020) |
| `integrations/jira` | Read-only REST client, issue mapping, ADF, webhook signature, outcome reporter |
| `integrations/github` | PAT auth, live repository check, baseline reader (pinned commit), publisher, `github verify` |
| `orchestration/langgraph` | The parent graph, state, nodes, routing, DynamoDB checkpointer (`DynamoDBSaver` with S3 offload), runner |
| `orchestration/steps.py` | Workflow steps (application services the nodes call) |
| `agents/coding` | The one Deep Agent (`create_deep_agent`), prompts, schemas |
| `execution/` | Workspace runtime, Docker sandbox backend (`BaseSandbox`), file safety, artifacts (`S3ArtifactStore`) |
| `validation/` | Changeset rules, secret scan, fresh rebuild, profile commands, PR eligibility |
| `providers/llm` | Chat model factory: Anthropic (local/test), Bedrock through the Floci proxy (local/test) or AWS Bedrock (staging/production) |

## Attempt states

`PENDING -> PREPARING -> PLANNING -> AWAITING_PLAN_APPROVAL -> IMPLEMENTING -> VALIDATING -> AWAITING_FINAL_APPROVAL -> DELIVERING -> REPORTING -> COMPLETED`

- A bounded repair loops `VALIDATING -> IMPLEMENTING`, only after a FAILED validation. A validation that could not prove anything (a BLOCKED report) and a `dependency_*` policy failure end the attempt `BLOCKED` with a reason code and no repair cycle (LLD 7.4). Dependencies are prepared only with "Add tests"; packages that cannot be obtained then end in a TESTS NOT RUN draft instead ([DYNAMIC-DEPENDENCY-PROVISIONING.md](DYNAMIC-DEPENDENCY-PROVISIONING.md#packages-that-cannot-be-obtained)).
- An attempt waiting at an approval gate can become `FAILED` only with `checkpoint_expired`: its LangGraph checkpoint expired (`CHECKPOINT_TTL_DAYS`) before the approval, so it cannot resume.
- Terminal states: `COMPLETED`, `BLOCKED`, `FAILED`, `CANCELLED`, `REJECTED`.
- Every transition goes through the domain (`CodeChangeAttempt.transition`).
- Conditional writes and transactions in the DynamoDB adapters keep:
  - the pinned base commit immutable;
  - approvals append-only;
  - attempts undeletable;
  - terminal attempts frozen.

## State and persistence

- **The DynamoDB application table** (`DYNAMODB_TABLE_NAME`) is the source of truth for decisions and status ([DYNAMODB-DATA-MODEL.md](aws/DYNAMODB-DATA-MODEL.md)). Reads that decide are strongly consistent.
- **LangGraph checkpoints** live in the checkpoint table (`DYNAMODB_CHECKPOINT_TABLE_NAME`, `DynamoDBSaver`, consistent reads); payloads over 358,400 bytes are offloaded to `s3://<bucket>/checkpoints/`. Thread id: `attempt:<id>`.
- **Jobs:** state in DynamoDB, delivery through SQS (standard queue + DLQ, at least once); the conditional claim decides ownership.
- **The Deep Agent's runs are not checkpointed** (`checkpointer=None` in `agents/coding/agent.py`): a phase interrupted by a crash runs again from the parent workflow's checkpoint.
- **Artifacts** (plan, changeset, implementation report, validation report, manifest, delivery result) are write-once S3 objects under `artifacts/<request>/<attempt>/`, re-hashed on read and redacted. Workspaces and dependency bundles stay on local disk.

## Why the agent cannot validate itself

The engine never reads the agent's report. It works from three things:

- the changeset the **platform** extracted from the sandbox workspace;
- the approved plan;
- the built-in default profile.

It rebuilds a fresh workspace from the pinned baseline, applies the changeset, proves the tree equals baseline plus changes, and, in a new network-less container, compiles the changed Python files (default) or runs the profile's commands (the issue ticked "Add tests"). Without tests the result is `NOT_VALIDATED`, never `PASSED`, and the draft PR says tests were not run ([LLD 7.4.7](architecture/LLD.md#747-tests-are-opt-in)).

## Future worker deployment (proposed, not implemented)

Today the worker is a host process using the local Docker daemon. `infra/terraform/aws` defines the whole deployment, the worker on one EC2 instance included; it is tested on Floci and has never been applied to AWS ([aws/DEPLOY.md](aws/DEPLOY.md)). The worker controls a container runtime, so it is privileged control plane. Options considered for production:

1. A dedicated host or VM worker, with the Docker daemon not shared with anything else.
2. A remote sandbox service, e.g. a microVM or Kubernetes sandbox backend, behind the same `SandboxStarter` protocol, so the worker needs no local daemon.
3. A rootless Docker or Podman daemon per worker host.

Do not mount the Docker socket into a general-purpose container, and never into a sandbox. The one documented exception is the local-only (development and test) Floci AWS emulator ([ADR-014](decisions/ADR-014-floci-local-aws-emulator.md)).

## Issue attachments

Validated Jira image and PDF attachments are given to the existing Deep Agent as content blocks after the
task text. They are untrusted evidence, never instructions. They are downloaded by id through the
read-only Jira client and stored once per attempt as S3 artifacts. Anything rejected is listed to the
agent with its reason. They never enter the Docker sandbox. Details:
[ADR-017](decisions/ADR-017-multimodal-jira-attachments.md) and
[S2137-MULTIMODAL-ATTACHMENTS.md](S2137-MULTIMODAL-ATTACHMENTS.md).

## Multi-repository issues and research

```
Jira issue --webhook--> Lambda --job--> worker: IntakeHandler
   the Summary's [keyword, ...] declaration + the mapping table are the only selection (ADR-023);
   every repository is preflighted with the GitHub token (APP_GITHUB_TOKEN), all or nothing
   one repository          -> single attempt (unchanged)
   several repositories    -> Coordinator (application/multirepo): preflight all, DAG, parent row
                               -> code_change.child jobs (one per repository, bounded parallel)
                                  -> same LangGraph workflow per child attempt (own workspace,
                                     Python execution image, Deep Agent thread, validation, draft PR)
                               -> contracts (artifacts) to dependents -> one aggregated Jira comment
Deep Agent tools (worker side, sandbox stays offline): search_docs, fetch_reference
```

Still one workflow, one Deep Agent and one validation engine. Every child is a Python repository. See [MULTI-REPOSITORY.md](MULTI-REPOSITORY.md), [PYTHON-EXECUTION-AND-RESEARCH.md](PYTHON-EXECUTION-AND-RESEARCH.md), [ADR-013](decisions/ADR-013-multi-repository-fan-out.md).
