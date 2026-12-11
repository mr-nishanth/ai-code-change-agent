# Architecture documentation

Current-state architecture of the AI Code Change Agent, last re-checked against commit `cf07578`. The code is the source of truth. Statements the repository cannot prove are marked **UNVERIFIED**; items not implemented are listed as deferred.

| Document | Audience | Covers |
|---|---|---|
| [HLD.md](HLD.md) | leadership, new developers | purpose, scope, system context, runtime units (webhook Lambda, worker, sandboxes, managed and external services, local-only infrastructure), end-to-end workflow with approval gates, refusal, retry and failure paths, infrastructure (local Floci vs. staging/production), security architecture, operations, known limitations, deferred decisions |
| [LLD.md](LLD.md) | developers, reviewers | package tree, composition and configuration loading, Jira intake, DynamoDB tables, keys, indexes and transactions, outbox, queue and worker, LangGraph workflow and the Deep Agent, cost ledger, Docker execution and dependency egress, GitHub delivery, durable Jira reporting, artifacts, state machines, configuration and CLI reference, observability, known code findings, deferred items; with `path:line` citations |

Shorter existing summaries: [../ARCHITECTURE.md](../ARCHITECTURE.md), [../SECURITY.md](../SECURITY.md), [../aws/DYNAMODB-DATA-MODEL.md](../aws/DYNAMODB-DATA-MODEL.md).

## Diagrams

Each diagram has an HTML source (editable) and a rendered PNG in [diagrams/](diagrams/).

| Diagram | Used in | PNG | Source |
|---|---|---|---|
| System context | HLD 4 | [system-context.png](diagrams/system-context.png) | [system-context.html](diagrams/system-context.html) |
| High-level architecture | HLD 5 | [high-level-architecture.png](diagrams/high-level-architecture.png) | [high-level-architecture.html](diagrams/high-level-architecture.html) |
| End-to-end workflow | HLD 6 | [end-to-end-workflow.png](diagrams/end-to-end-workflow.png) | [end-to-end-workflow.html](diagrams/end-to-end-workflow.html) |
| Infrastructure | HLD 7 | [infrastructure.png](diagrams/infrastructure.png) | [infrastructure.html](diagrams/infrastructure.html) |
| Docker execution security | HLD 8, LLD 7 | [docker-execution-security.png](diagrams/docker-execution-security.png) | [docker-execution-security.html](diagrams/docker-execution-security.html) |
| DynamoDB data model | LLD 4 | [dynamodb-data-model.png](diagrams/dynamodb-data-model.png) | [dynamodb-data-model.html](diagrams/dynamodb-data-model.html) |
| Data and messaging flow | LLD 5 | [data-messaging-flow.png](diagrams/data-messaging-flow.png) | [data-messaging-flow.html](diagrams/data-messaging-flow.html) |
| Agent orchestration | LLD 6 | [agent-orchestration.png](diagrams/agent-orchestration.png) | [agent-orchestration.html](diagrams/agent-orchestration.html) |

State machines (request, job, attempt, durable Jira report, multi-repository parent, child and parent report round) are Mermaid `stateDiagram-v2` blocks in [LLD.md section 11](LLD.md#11-state-machines); they render on GitHub and need no build step.

## Regenerating the diagrams

The diagrams are built with the `stack-diagram` skill (from `caru-ini/stack-diagram`; the installed copy has skill folder hash `573ed9a5d8bf50f22ce49ee724bbc78066e13383`).

1. Edit the diagram's HTML source (or the skill's input for it) in `docs/architecture/diagrams/`.
2. Build the HTML with the skill's `scripts/build.py`.
3. Render the PNG with the skill's `scripts/render_png.py`, run with Playwright available: `uv run --with playwright python <skill>/scripts/render_png.py ...` (see the skill's own instructions for arguments).
4. Commit the HTML and PNG together.

Do **not** use the skill's `share.py` or any public gallery: these are internal documents.

## Last verified

Commit `cf07578`. When the code changes, re-check the cited symbols in LLD.md and update this line. The end-to-end workflow HTML lede matches the FINAL override. The system-context, high-level-architecture, end-to-end-workflow, infrastructure, data-messaging-flow and docker-execution-security PNGs were re-rendered for the native Lambda webhook ingress (ADR-016) on `feature/native-lambda-webhook-ingress`; follow HLD section 6.1 if a caption disagrees.
