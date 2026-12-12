# AI Code Change Agent

Turns a Jira issue into a **draft pull request** on your Python repository. An AI agent writes the change in an offline sandbox, a separate validator checks it, and a person decides whether to merge. The result is reported back as a Jira comment.

**Tests are opt-in.** By default ACCA does not write or run any test: it checks that the changed Python files compile, applies its safety checks and opens a draft pull request that says tests were not run. Tick **Add tests** on the Jira issue to have tests written and run ([how](#tests-are-opt-in)).

> Be aware: by default, a change that compiles but breaks existing behaviour will reach the PR with nothing catching it. Your developers' review becomes the only check.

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
    G --> H["8. Independent validation in a fresh container (tests only if the issue asks)"]
    H -->|failed: repair| G
    H -->|ok| I["9. GitHub: new branch and draft pull request"]
    I --> J["10. Jira comment: PR link, summary, checks"]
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
| Dependencies | The tests need packages (**Add tests** only) | The worker prepares a hash-locked wheel bundle, mounted read-only |
| Documentation search | The agent needs current library docs | Two tools limited to trusted documentation hosts, run outside the sandbox |
| Independent validation | Do not trust the agent's own report | A fresh container rebuilds the change and checks it (scope, protected paths, secrets, size limits, compile); it alone decides whether a PR is allowed |
| Tests on request | Your repository has tests, or you want them | Tick **Add tests**: the agent writes tests and the repository's tests must pass (if the packages cannot be installed at all, the draft PR says tests were not run). Otherwise no test file is touched and no test runs |
| Repair cycles | A first attempt does not compile or fails its tests | The failure goes back to the agent (3 cycles by default) |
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

## Opt-in and opt-out

| Feature | Default | How to switch it | Why that is the default |
|---|---|---|---|
| Write and run tests | Off | Tick **Add tests** on the issue ([setup](#tests-are-opt-in)) | Most company repositories have no tests, and requiring them blocked the pull request |
| A person approves the plan and the result | Off (policy decides). In staging and production the final approval is always a person | `WORKFLOW_APPROVAL_MODE=manual` | The result is only a draft PR, which a person still reviews and merges |
| `/revise` comments on the open PR | Off | Tick **Comment: created** on the Jira webhook ([setup](docs/SETUP-JIRA-WEBHOOK.md#review-revisions-revise)) | The webhook only needs "issue created" to work; reacting to comments is your choice |
| Your own branch names | Off (`aica/<key>-a<attempt>-<id>`) | `GIT_BRANCH_FORMAT=feature/{key}` | The built-in name never collides with an existing branch |
| A fallback model when a model call fails | Off (but `.env.example` fills it in) | `LLM_FALLBACK_MODEL=<model>`, empty for none | Another model can cost and behave differently, so you pick it |
| Browser, for issues that name a website | On | `BROWSER_ENABLED=false` | Other issues are unaffected, and if the browser cannot start the run continues without it |
| Browser login | Off | `BROWSER_CREDENTIALS_FILE=<file>` | No password is used unless you provide one |
| Issue attachments (images, PDFs) given to the agent | On | `JIRA_ATTACHMENTS_ENABLED=false` | A mock-up or spec is usually part of the request |
| Library documentation search (Anthropic API only) | On | `REFERENCE_SEARCH_ENABLED=false` | Current docs mean fewer wrong API calls; only trusted documentation sites |

## Tests are opt-in

Without the checkbox, ACCA does not run tests, does not add, change or delete test files, and does not need the repository to have any. It also installs no packages, so a dependency it could not install (a source-only package such as PySpark, a private package) does not stop the run. To be able to ask for tests, create the checkbox once:

1. In Jira, create a custom field of type **Checkboxes** (for example "AI options") with one option named exactly `Add tests`.
2. Add the field to your project's create and edit screens.
3. Look up the field id (`customfield_<number>`), set `JIRA_OPTIONS_FIELD=customfield_<number>` in `.env` and restart the worker.

Tick **Add tests** when you create the issue. Only the checkbox counts: writing "add tests" in the description does nothing. With it, a repository whose tests cannot run or do not pass gets no pull request, with one exception: when its packages cannot be installed at all (a source-only package such as PySpark, a private package that is not on the index, an unsupported Python version or platform), you still get a draft pull request with the written tests. It says **TESTS NOT RUN** and why. An index outage or expired credentials still blocks, as does a missing package that only the agent asked for, and a `/revise` that could not run its tests on a pull request whose tests passed.

## Status

Last updated 2026-12-12.

### Verified

A ticked box means it was seen working.

- [x] Full test suite: 6931 passed, coverage 94.42% (2026-12-12, local Floci and Docker)
- [x] Linux runtime acceptance on a genuine Linux Docker Engine (GitHub Actions, Ubuntu 24.04, both approved images by digest), [run 48950123356](https://github.com/mr-nishanth/ai-code-change-agent/actions/runs/48950123356) on commit `e27a761`: Python sandbox 106 tests, browser runtime 47 tests, boundary between the two runtimes 4 tests, none skipped, nothing left running. Covers browser and Python failure cleanup, concurrent and repeated sessions, namespace sharing, UDP and the open-file limit (LLD 7.8.1)
- [x] Documentation checked against the code (2026-12-11); live, AWS and external claims were not re-checked
- [x] Issue to draft PR, end to end, on local Floci with the worker on a Floci EC2 instance and a real model (Claude Haiku): signed webhook (forwarded locally, because Jira cannot reach a laptop), API Gateway, Lambda, DynamoDB, SQS, EC2 worker, Docker sandbox, agent, validation (39 tests), draft PR, Jira comment. About 2 minutes and USD 0.014
- [x] `make aws-local-test`: Terraform apply, smoke checks, destroy
- [x] Default run without tests, single repository: verified live on 2026-12-11 on local Floci with the worker on a Floci EC2 instance (draft PR and Jira comment both say tests were not run; only source files changed)
- [x] Several repositories per issue, default run without tests: verified live on 2026-12-11 with two repositories (one draft PR each, one Jira comment)
- [x] Custom branch names (`GIT_BRANCH_FORMAT`): verified live on 2026-12-11 with `KAN-{key}` and `KAN-{key}-{id}`

### Pending testing

- [ ] "Add tests" checkbox, live. Needs a Checkbox field with option "Add tests" added by hand to the Jira project (team-managed projects cannot get fields through the API), then `JIRA_OPTIONS_FIELD=customfield_<number>`
- [ ] `/revise` comment, live. Needs a second Jira user as reporter or assignee (ACCA ignores comments from the account whose API token it uses)
- [ ] `/revise` refused on a closed PR, live
- [ ] Skipping dependencies without "Add tests", and the TESTS NOT RUN fallback when packages cannot be installed, live (automated tests only; no live run or real package index)
- [ ] Jira attachments, live
- [ ] Browser testing, live (the approved browser image is amd64; the local Floci instance is arm64)
- [ ] Real AWS deployment and one end-to-end run (AWS account, region, network, Bedrock model access)
- [ ] Real Jira webhook calling AWS directly

### Not built yet

- `/revise` on a closed PR (it is refused with `revision_pr_closed`)
- Node.js and Java repositories (Python only)
- A uv workspace whose root has an empty dependency list gets no member dependencies installed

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
