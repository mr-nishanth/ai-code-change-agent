# How the project works (end to end)

AI Code Change Agent turns a Jira issue into reviewed-ready **draft pull requests**. It uses one LangGraph workflow, one Deep Agent (the coding agent) and one independent Python validation engine. No PR is ever merged automatically.

## Components

| Component | Where | Does |
|---|---|---|
| Webhook ingress | API Gateway HTTP API → native Python Lambda (`ingress/lambda_handler.py`); locally the same Lambda on Floci | Receives the Jira webhook, verifies its HMAC signature over the exact raw body, de-duplicates it and queues an intake job. Holds only the webhook secret ([ADR-016](decisions/ADR-016-native-lambda-webhook-ingress.md)) |
| DynamoDB, SQS, S3 | AWS; locally the Floci container `acca-floci` | DynamoDB: requests, attempts, approvals, job state and outbox, parent/child executions, LLM usage ledger, LangGraph checkpoints. SQS (+ DLQ): job delivery. S3: artifacts and large checkpoint payloads ([ADR-015](decisions/ADR-015-dynamodb-sqs-s3-persistence.md)) |
| Worker | `uv run ai-code-change worker` (host process; `make worker-start` / `make worker-stop`) | The trusted control plane: runs jobs, the workflow, Docker sandboxes, validation, GitHub delivery and Jira reporting. Holds the credentials |
| Repository resolution | `application/repositories/summary_selection.py`, `live_resolver.py`, `application/multirepo/preflight.py` | Keywords at the start of the Jira Summary, looked up in the mapping table (the description is never a selection), then every repository checked live with the GitHub token (`APP_GITHUB_TOKEN`), all or nothing; the authorised target and a resolution snapshot are stored on the request. No registry (ADR-020, ADR-021, ADR-023) |
| Coding agent | `agents/coding` (Deep Agents) | Plans (read-only sandbox), then implements (writable sandbox). Has no network and no credentials |
| Validation engine | `validation/` | Rebuilds a fresh workspace from the pinned commit plus the changeset and checks paths, limits and secrets. Compiles the changed Python files, or, when the issue ticked "Add tests", runs the profile's test command offline. Decides PR eligibility |
| Multi-repo coordinator | `application/multirepo` | One child per repository of an issue: ordering, contracts, aggregation |

## Single-repository issue

```
Jira issue created (Summary: "[keyword] Title")
  -> webhook -> HTTP API -> Lambda: verify HMAC, dedupe, store, queue "intake" job
  -> worker intake: re-read the issue from Jira (payload is never trusted)
       -> look up the Summary keywords in the mapping table, authorise the repository live with the PAT
          (GET /repos/{owner}/{repo}); store the target (GitHub id, canonical name, default branch)
       -> create attempt -> start the LangGraph workflow (checkpointed in DynamoDB)
  1 prepare    pin the default branch to one commit (GitHub PAT; the repository is re-read first)
               issue attachments (images, PDFs): downloaded by id, validated, stored once in S3,
               given to both agent phases as untrusted evidence (ADR-017)
  2 plan       Deep Agent in a read-only, offline sandbox -> structured ImplementationPlan
               (may use search_docs / fetch_reference, which run in the worker)
  3 PLAN gate  automatic policy, unless WORKFLOW_APPROVAL_MODE=manual: safe paths, no protected
               files, limits, valid dependency request; without "Add tests" no test file in
               the plan, with it a test command exists -> approved (bound to the plan's hash). Staging/production delivery does not change this gate
  4 deps       only with "Add tests", for the repository's and the plan's packages: a trusted resolver container on an internal network
               downloads hash-locked wheels -> read-only bundle mounted into the offline sandbox
               (ADR-010, DYNAMIC-DEPENDENCY-PROVISIONING.md); packages that cannot be obtained
               -> no bundle, no test run, the draft PR says TESTS NOT RUN
  5 implement  Deep Agent in a writable offline sandbox: edits, reports. It writes and runs tests
               only when the issue ticked "Add tests"
  6 validate   independent engine: fresh rebuild and static checks. Default: compile the changed
               .py files (no test runs; the draft PR says TESTS NOT RUN). With "Add tests": the
               test command offline, with pytest plugin autoload disabled
               -> FAILED -> bounded correction runs (AGENT_MAX_REPAIR_CYCLES) -> validate again
               -> BLOCKED (could not prove anything) -> attempt BLOCKED, no correction run
               -> Git host outage during the baseline fetch -> retried inside this step
  7 FINAL gate development/test: the approval mode. staging/production with GitHub configured:
               a person must approve. policy:automatic cannot publish
  8 deliver    the same FINAL check runs again, then create branch + commit + DRAFT PR
               (create-only, never merge). An unknown write outcome retries the job
  9 report     one Jira comment with the PR link; LLM cost printed in the worker terminal
```

## Multi-repository issue

Several repositories (`[backend, client] Title`) create a parent with one child per repository (description blocks only annotate them with `Role`, `Responsibility` and `Depends on`):
- **Before anything runs:** every repository must resolve, and the dependency graph must have no cycle. Otherwise nothing runs and Jira gets one comment explaining why.
- **Isolation:** each child runs the full single-repository flow above, in its own workspace, sandbox, agent thread and branch, with its own PR.
- **Order:** children start in dependency order. An upstream child publishes its API contract (an immutable, hashed artifact), and its dependents receive it as read-only context.
- **Reporting:** one aggregated Jira comment lists every repository, PR and outcome. `changes retry-child` re-runs one failed child.

Details: [MULTI-REPOSITORY.md](MULTI-REPOSITORY.md).

## Local run from a fresh clone

`make doctor`, `make install`, `make infra-up infra-bootstrap`, `make image-build`, give the token (`APP_GITHUB_TOKEN`) access to the repository, map a keyword to it (`ai-code-change mappings add`) and start the issue's Summary with `[keyword]` ( see [GETTING-STARTED.md](GETTING-STARTED.md#naming-the-repository-in-an-issue)), then `make run-issue ISSUE=KAN-n DRY_RUN=1` and `make run-issue ISSUE=KAN-n`. The run needs no terminal prompt; with GitHub and Jira configured the worker makes real draft-PR and Jira writes. Exact commands, the repository error codes and the corporate-CA setup: [GETTING-STARTED.md](GETTING-STARTED.md#fresh-clone-checklist).

## Safety in one place

- **Access:** the GitHub PAT's repository selection is the authority, checked live at intake, at each baseline read, before the push and before the PR. The issue only names the repository and never grants access. No static allowlist.
- **Sandboxes:** no network, non-root user, read-only root filesystem, no capabilities, no Docker socket and no secrets. Dependencies come only from verified, read-only bundles.
- **Validation:** independent of the model. Only changes that pass it are delivered, always as draft PRs. By default that means static and compile checks, not tests.
- **Cost:**
  - every model call is recorded and priced;
  - per phase run there are hard caps on model calls and USD, and bounded retries;
  - reports are available per stage, attempt, repository, issue and worker session.

## Optional: investigate a website the issue names

When the issue text names a website (a labelled or lone URL) and the browser is on (the default), each agent phase run gets a fresh, disposable browser behind a policy proxy; otherwise nothing starts and the flow is unchanged. The agent can open that site's pages, read their accessibility snapshot, interact read-only and take screenshots it can actually see (saved as `browser_screenshot` and `browser_evidence` artifacts of the attempt). If the issue's host has a credential reference in `BROWSER_CREDENTIALS_FILE`, `browser_login` signs in with it without the agent ever seeing the values; the login form's single POST is the only write the browser can make. Details and limits: [S2138-DYNAMIC-BROWSER-ARCHITECTURE.md](S2138-DYNAMIC-BROWSER-ARCHITECTURE.md), [SECURITY.md](SECURITY.md).

## Where to go next

- **Set up and run:** [GETTING-STARTED.md](GETTING-STARTED.md); local POC commands and test levels: [LOCAL-POC.md](LOCAL-POC.md).
- **Run a real issue locally (no ngrok):** `make run-issue ISSUE=KAN-123`. It reads the issue you created, checks it and posts the signed `jira:issue_created` to the local Floci HTTP API. The worker then re-reads the issue itself and runs the whole flow. `make webhook-synthetic` sends a synthetic delivery without Jira.
- **Configuration:** [CONFIGURATION.md](CONFIGURATION.md).
- **Security:** [SECURITY.md](SECURITY.md).
- **Architecture and decisions:** [ARCHITECTURE.md](ARCHITECTURE.md), [ARCHITECTURE-DECISIONS.md](ARCHITECTURE-DECISIONS.md).
