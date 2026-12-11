# AI Code Change Agent

Turns a Jira issue into a **draft pull request** on your Python repository. An AI agent writes the change in an offline sandbox, a separate validator checks it, and a person decides whether to merge. The result is reported back as a Jira comment.

## End-to-end flow

```mermaid
flowchart TD
    A["1. Jira issue: [shop] Add a discount code"] -->|signed webhook| B["2. API Gateway (HTTP API)"]
    B --> C["3. Lambda: verify signature, drop duplicates"]
    C --> D[("4. DynamoDB: request and job")]
    D -->|worker relays the job| E["5. SQS queue (+ dead-letter queue)"]
    E --> F["6. Worker on EC2: find the repository, check GitHub access"]
    F --> G["7. Deep Agent plans, then codes, in an offline Docker sandbox"]
    G <-->|model calls| M["Claude: Anthropic API locally, Amazon Bedrock on AWS"]
    G --> H["8. Independent validation in a fresh container"]
    H -->|failed: repair| G
    H -->|passed| I["9. GitHub: new branch and draft pull request"]
    I --> J["10. Jira comment: PR link, summary, test results"]
    F -.-> S[("S3: plans, changes, reports")]
```

On AWS, the worker reads its secrets from Secrets Manager and sends its logs to CloudWatch. Locally the same AWS services run in the [Floci](https://github.com/floci-io/floci) emulator.

## Features

| Feature | Use case | How it works |
|---|---|---|
| Issue to draft PR | Hand a small, well-described change to the agent | Any issue type. One workflow: plan, code, validate, deliver |
| Pick the repository from the title | No per-issue configuration | `[shop] Title` in the Summary is looked up in a mapping table (`make repo-add`) |
| Access check | The agent only touches repositories you allowed | The one GitHub token is checked live before any work and again before writing |
| Asks when unclear | Avoid guessed code | No code is written; the Jira comment lists the questions |
| Offline sandbox | Safe to run generated code | Docker with no network, no credentials, non-root, read-only system |
| Dependencies | Tests need packages | The worker prepares a hash-locked wheel bundle, mounted read-only |
| Documentation search | The agent needs current library docs | Two tools limited to trusted documentation hosts, run outside the sandbox |
| Independent validation | Do not trust the agent's own report | A fresh container runs the repository's tests and checks; it alone decides whether a PR is allowed |
| Repair cycles | A first attempt fails its tests | The failure goes back to the agent (3 cycles by default) |
| Approval gates | Control what gets published | Plan and final gate, automatic by default; in staging and production a person approves the final one |
| Draft PR only | A human stays in charge | Never merges, never force-pushes, never writes the default branch |
| Your branch names | Match your team's convention | Optional `GIT_BRANCH_FORMAT`, used exactly as written: `feature/{key}` gives `feature/KAN-67`. An existing branch is never overwritten ([details](docs/CONFIGURATION.md#branch-names)) |
| Jira report | See the outcome where you asked | One comment: PR link, summary and checks, or why it stopped. Retried if Jira is down |
| Review changes with `/revise` | Ask for a fix on the open PR | The reporter or assignee comments `/revise <feedback>`; one commit is added to the same PR (3 times by default; single-repository issues) |
| Several repositories | One issue spans a service and its client | `[api, client] Title`; one isolated run and draft PR per repository, in dependency order |
| Attachments | The issue has a mock-up or a spec | Validated images and PDFs are given to the agent as untrusted input |
| Browser | The issue describes a bug on a web page | Read-only browser tools with screenshots, only for sites the issue names |
| Cost limits | No runaway model bill | Call cap and USD budget per phase; every call is recorded (`make costs ISSUE=KAN-123`) |
| One-command AWS stack | Deploy or rehearse the deployment | Terraform in [`infra/terraform/aws`](infra/terraform/aws) |

Only **Python** repositories are supported.

## Status

Last updated 2026-12-11. A ticked box means it was seen working.

- [x] Issue to draft PR, end to end, on local Floci with the worker on a Floci EC2 instance and a real model (Claude Haiku): signed webhook (forwarded locally, because Jira cannot reach a laptop), API Gateway, Lambda, DynamoDB, SQS, EC2 worker, Docker sandbox, agent, validation (39 tests), draft PR, Jira comment. About 2 minutes and USD 0.014
- [x] `make aws-local-test`: Terraform apply, smoke checks, destroy
- [ ] `/revise` updates the open PR: built and unit-tested, **live test pending**. It needs a comment from a second Jira account (the reporter or assignee), because ACCA ignores comments from the account whose API token it uses; a live attempt with that account was correctly refused (`revision_comment_from_bot`)
- [ ] `/revise` after the PR was closed: not supported (refused with `revision_pr_closed`)
- [x] Custom branch names (`GIT_BRANCH_FORMAT`): verified live with `KAN-{key}` and `KAN-{key}-{id}`
- [ ] Deployment to real AWS: Terraform written, tested on Floci only (IAM is not enforced there; Bedrock, real EC2 and the approved amd64 images are untested)
- [ ] Real Jira webhook delivering directly: so far forwarded by hand
- [ ] Several repositories per issue: built, not re-verified live in this round
- [ ] Attachments: built, not re-verified live in this round
- [ ] Browser testing: built, not re-verified live in this round
- [ ] Node.js and Java repositories: not built (Python only)
- [ ] Linux sandbox acceptance workflow on GitHub: not run for this code

## Quick start

You need Docker, [uv](https://docs.astral.sh/uv/), a Jira Cloud project, a [GitHub token](docs/SETUP-GITHUB-PAT.md) and an Anthropic API key. Full guide: [fresh-clone checklist](docs/GETTING-STARTED.md#fresh-clone-checklist).

```bash
make doctor                      # check the prerequisites
make install
cp .env.example .env             # fill it in
make image-build                 # the sandbox image
make local-prepare               # Floci (local AWS) and the webhook Lambda
make repo-add KEY=shop REPO=owner/shop-service ROLE="Shop backend" DESC="Orders API"
```

Create a Jira issue whose Summary starts with `[shop]`, then:

```bash
make run-issue ISSUE=KAN-123 DRY_RUN=1   # checks only, sends nothing
make run-issue ISSUE=KAN-123             # real run: model calls, draft PR, Jira comment
make issue-status ISSUE=KAN-123
```

Test the whole AWS stack locally (needs Terraform; takes about 10 minutes; restarts Floci; calls no model, GitHub or Jira):

```bash
make aws-local-test
```

`make help` lists every command. To let Jira Cloud call your machine, follow [the tunnel instructions](docs/LOCAL-POC.md#test-levels); never run a plain `ngrok http 4566`, which exposes all of Floci.

## Documentation

| Topic | Document |
|---|---|
| Setup and local runs | [Getting started](docs/GETTING-STARTED.md), [local run](docs/LOCAL-POC.md), [settings](docs/CONFIGURATION.md) |
| Jira and GitHub setup | [Jira webhook](docs/SETUP-JIRA-WEBHOOK.md), [GitHub token](docs/SETUP-GITHUB-PAT.md) |
| Architecture | [High-level design](docs/architecture/HLD.md), [low-level design](docs/architecture/LLD.md), [decisions](docs/ARCHITECTURE-DECISIONS.md), [flow in detail](docs/PROJECT-FLOW.md) |
| Security | [Security model](docs/SECURITY.md) |
| Features | [Pipeline and gates](docs/AUTOMATED-PIPELINE.md), [several repositories](docs/MULTI-REPOSITORY.md), [attachments](docs/S2137-MULTIMODAL-ATTACHMENTS.md), [browser](docs/S2138-DYNAMIC-BROWSER-ARCHITECTURE.md), [cost tracking](docs/LLM-COST-TRACKING.md) |
| AWS | [Deploy](docs/aws/DEPLOY.md), [data model](docs/aws/DYNAMODB-DATA-MODEL.md) |
| Operating and debugging | [Runbook](docs/OPERATIONS-RUNBOOK.md), [Docker debugging](docs/DOCKER-DEBUGGING.md) |
| Contributing | [Agent and engineering rules](AGENTS.md), [code graph](docs/GRAPHIFY.md) |
