# Architecture decisions (owner-approved 2026-11-25)

Status: **approved**. These are the owner decisions for the project, with the refinements below; C1 and C8 are defined by [ADR-015](decisions/ADR-015-dynamodb-sqs-s3-persistence.md). The authoritative description of the current system is [architecture/HLD.md](architecture/HLD.md) and [architecture/LLD.md](architecture/LLD.md).

> Superseded 2026-12-10: `CODE_CHANGE_DELIVERY_ENABLED`, `GITHUB_PR_CREATE_ENABLED` and `JIRA_REPORTING_ENABLED` were removed. Configured means on: GitHub credentials open draft pull requests, Jira REST posts the outcome comment. This replaces the default named in C4 and the three names listed in C6.

> Superseded in part 2026-12-10: third-party tracing was removed; one GitHub token (`APP_GITHUB_TOKEN`) replaced the per-owner `GITHUB_PAT_*` settings; environment variables lost the `ACCA_` prefix (`APP_AWS_REGION`, `APP_AWS_ENDPOINT_URL`); accepted repository languages come from the execution adapters; the review command is `/revise`; the browser is on by default. The text below is the historical record.

> Superseded in part 2026-12-11: tests are opt-in. Rows that require tests (ADR-024, source coverage) apply only when the issue ticks "Add tests" ([Tests are opt-in](#tests-are-opt-in-2026-12-11-replaces-the-2026-12-09-task-options)).

| # | Decision | As implemented |
|---|---|---|
| C1 | **Durable job queue ([ADR-015](decisions/ADR-015-dynamodb-sqs-s3-persistence.md)).** Job state in DynamoDB; the intake job is written in the same `TransactWriteItems` as the Jira webhook receipt; delivery through an SQS standard queue with a DLQ; outbox relay and lost-message sweep run inside the worker process; conditional claim with lease, heartbeat, retry limit with backoff, and recovery from worker crashes. | `persistence/dynamodb/job_queue.py`, `persistence/dynamodb/webhook_repository.py`, `application/jobs/worker.py` |
| C2 | **The Deep Agent may execute commands only inside its sandbox**, under these controls: non-root, read-only root filesystem, only the workspace writable, no host paths, no Docker socket, no credentials, not privileged, all capabilities dropped, Docker's default seccomp, CPU/memory/PID/disk/time limits (disk: one file bounded by the kernel, `--ulimit fsize`; the workspace total and entry count monitored by the worker and the run killed on a breach, not a filesystem quota; see SECURITY.md residual risk 2), no network, a fresh workspace for validation, destroyed afterwards. **Dependencies:** repository-specific profiles; when dependencies cannot be prepared offline the attempt is reported **BLOCKED**, never given network access. | `execution/docker/sandbox.py`, `orchestration/steps.py::dependency_preparation` |
| C3 | **Two hash-bound gates with the same Deep Agent in two phases** (decided by automatic policy by default, see the C3 amendment): planning with read-only access, then plan approval of the exact plan hash, then implementation, then independent validation, then final approval of the exact manifest hash, then delivery. Any change to an approved artifact invalidates the approval. | `domain/changes/models.py`, `orchestration/langgraph/*` |
| C4 | **Jira reporting via application services only**: one outcome comment (draft PR URL, validation summary, attempt information). No transitions or field edits. `JIRA_REPORTING_ENABLED=false` by default. The token's comment permission is an external verification item. | `integrations/jira/reporting.py` |
| C5 | **Two LLM providers, one factory**: Anthropic (`ChatAnthropic`) for local development and tests, AWS Bedrock (`ChatBedrockConverse`) for staging and production; Settings refuse Anthropic outside development/test. Ollama and NVIDIA were tried in and removed on 2026-11-26. Since ADR-015, `bedrock` can also run locally through the Floci Bedrock Runtime proxy (`ACCA_BEDROCK_ENDPOINT_URL`, development/test only). | `providers/llm/factory.py` |
| C6 | **Descriptive, unprefixed variable names** (`CODE_CHANGE_DELIVERY_ENABLED`, `GITHUB_PR_CREATE_ENABLED`, `JIRA_REPORTING_ENABLED`, `JIRA_PROJECT_KEYS`, `GITHUB_PAT_TOKENS`, ...), with a documented contract. Only settings that are used exist. | `core/config.py`, [CONFIGURATION.md](CONFIGURATION.md) |
| C7 | **Webhook intake as a native Lambda behind an API Gateway HTTP API ([ADR-016](decisions/ADR-016-native-lambda-webhook-ingress.md); it replaced the API container in Compose); the worker as a trusted host process (`uv run`)** controlling the host Docker daemon. No socket inside sandboxes, and no worker Dockerfile yet. Future containerisation is described in [ARCHITECTURE.md](ARCHITECTURE.md#future-worker-deployment-proposed-not-implemented). | `ingress/lambda_handler.py`, `infra/terraform/webhook-ingress/`, `cli/operations.py` |
| C8 | **DynamoDB persistence ([ADR-015](decisions/ADR-015-dynamodb-sqs-s3-persistence.md)).** An application table and a checkpoint table (schemas in `infra/floci/schema/`, no migrations); LangGraph checkpoints through `DynamoDBSaver` with S3 offload. | `infra/floci/schema/`, `persistence/dynamodb/`, `orchestration/langgraph/checkpointer.py` |
| C9 | **GitHub API-based publishing** (blobs, tree, commit, create-only ref, draft PR, re-read verification). No `git push` credential. Never merge, never touch the default branch. | `integrations/github/publisher.py` |

## SDK finding recorded during implementation

`deepagents` 0.7.41 rejects tool-level filesystem `permissions` for backends that can execute commands:

> FilesystemMiddleware does not yet support permissions with backends that provide command execution

The planning phase is therefore read-only through:

- the **read-only bind mount** of the workspace into the planning container;
- the backend refusing uploads in read-only mode.

These are OS-level guarantees and stronger than tool-level rules. Real-Docker tests prove the planning sandbox cannot change the workspace, including an attempted `write_file`.


## Amendments (2026-11-25, owner-approved)

| Decision | Amendment |
|---|---|
| C2 | Dependencies: trusted, hash-locked wheel bundles prepared outside the sandbox and mounted read-only ([ADR-010](decisions/ADR-010-dynamic-dependency-provisioning.md)). Two harness-side tools, `search_docs` and `fetch_reference`, for documentation on the exact hosts listed in `config/reference_sources.yaml` ([ADR-011](decisions/ADR-011-harness-side-reference-fetching.md)). Sandbox and validation containers remain without network. |
| C3 | The two gates remain and still bind exact hashes, but by default they are decided by deterministic policy (`WORKFLOW_APPROVAL_MODE=automatic`, actor `policy:automatic`, reasons stored). Operator approval is the `manual` mode. See [AUTOMATED-PIPELINE.md](AUTOMATED-PIPELINE.md). |
| C4 | Reporting covers failures too: one comment per attempt outcome (success with branch and draft PR; failure with stage, reason and retryability), plus one when no attempt can start (unresolvable repository). |

## Multi-repository, research and cost guards (2026-11-26)

- [ADR-013](decisions/ADR-013-multi-repository-fan-out.md): multi-repository Stories by parent/child fan-out. Deterministic coordination; no new agents or services.
- **Python-only execution:** one Python execution image (`WORKSPACE_IMAGE`) for every repository; the command policy has only the `python` family. Other languages are out of scope. See [PYTHON-EXECUTION-AND-RESEARCH.md](PYTHON-EXECUTION-AND-RESEARCH.md).
- **Documentation search:** worker-side Anthropic web search behind a `ReferenceSearcher` port. The sandbox stays offline.
- **Runaway-cost guards for any model:** a call cap, a phase USD budget and bounded structured-output retries.

## Local AWS emulator (2026-11-27)

| Decision | As implemented |
|---|---|
| [ADR-014](decisions/ADR-014-floci-local-aws-emulator.md): **Floci as the local AWS emulator** (development and test only). Own Compose project and network, loopback ports, dummy credentials; the local AWS endpoint of the API and worker (ADR-015). The only container with the Docker socket (an explicit, local-only exception). There is no production infrastructure as code; see [aws/AWS-DEPLOYMENT-READINESS.md](aws/AWS-DEPLOYMENT-READINESS.md). | `infra/docker-compose.yml`, `infra/floci/init/`, `tests/integration/floci/`, `tests/support/floci.py` |

## Story attachments (2026-12-01)

| Decision | As implemented |
|---|---|
| [ADR-017](decisions/ADR-017-multimodal-jira-attachments.md): **validated Jira image/PDF attachments are multimodal input for the existing coding agent**; downloaded by id through the authenticated read-only client, checked by allowlist, extension, signature, structure and limits, stored as verbatim attempt-scoped S3 artifacts with a manifest, sent as standard content blocks and framed as untrusted evidence. No new service or agent. | `domain/attachments.py`, `application/attachments/collector.py`, `integrations/jira/{issues,client,mapper}.py`, `agents/coding/{agent,prompts,configuration}.py`, `orchestration/steps.py` |
| [ADR-018](decisions/ADR-018-browser-credentials-login-and-screenshot-evidence.md): **host-bound browser credentials in a local 0600 file, one single-use login POST owned by the runner, screenshots delivered as real image content blocks, and browser evidence stored through the existing artifact service.** No secret manager, no new service or agent. | `application/browser/{credentials,evidence}.py`, `execution/browser/{adapter,runner}.py`, `agents/coding/browser_tools.py`, `execution/docker/browser_proxy.py` |

## Simplified repository resolution (2026-12-02)

| Decision | As implemented |
|---|---|
| [ADR-019](decisions/ADR-019-live-pat-repository-resolution.md) (amended by ADR-021): **a Story names one `owner/repo`; the fine-grained PAT's selected repositories authorise it live.** Strict extractor, one live read at intake, authorised target stored on request and attempt, re-checks at baseline, before push and before the PR; no probing writes; no static allowlist, no Jira-project guard beyond the webhook filter. | `domain/repositories/{selection,target}.py`, `application/repositories/live_resolver.py`, `integrations/github/{repositories,baseline,publisher}.py`, `orchestration/{intake,steps,transient}.py` |
| [ADR-020](decisions/ADR-020-repository-registry-removed.md): **the repository registry is removed.** No registration, mapping, registry profile or `repositories` CLI; the attempt's stored target is the only repository input and its absence fails closed (`repository_target_missing`). No migration. | `application/workspaces/target_baseline.py`, `application/repositories/profile_reader.py`, `persistence/dynamodb/keys.py` |
| [ADR-021](decisions/ADR-021-owner-scoped-credentials-and-jira-field-repository-selection.md) (field selection superseded by ADR-023): **the Jira multi-select field is the only repository selection; one fine-grained PAT per owner.** `JIRA_REPOSITORY_FIELD` required (option values are `owner/repo`; one value single, several fan-out in selection order; no description fallback); `GITHUB_PAT_TOKENS` owner -> token, legacy `GITHUB_PAT_TOKEN` bound to one owner; a missing owner credential fails closed before any request; all-or-nothing preflight (credential, visibility, pull/push) before any parent, child, branch or PR; per-credential rate-limit gate. GitHub App: future, out of scope. Amends ADR-019. | `integrations/github/{authentication,repositories,baseline,publisher,http}.py`, `application/multirepo/preflight.py`, `application/repositories/live_resolver.py`, `domain/repositories/selection.py`, `domain/changes/multirepo.py`, `core/config.py` |
| [ADR-023](decisions/ADR-023-summary-keyword-repository-mapping.md): **the Jira Summary's `[keyword, ...]` declaration is the only repository selection, through a DynamoDB mapping table.** The table names repositories and grants nothing; all or nothing; a resolution snapshot is stored once per request; `JIRA_REPOSITORY_FIELD` removed; commit identity configured; classic tokens opt-in. Supersedes ADR-021's selection. | `domain/repositories/{declaration,mapping}.py`, `application/repositories/summary_selection.py`, `persistence/dynamodb/repository_mapping_store.py`, `cli/mappings.py`, `orchestration/intake.py` |

## Review feedback (2026-12-04)

| Decision | As implemented |
|---|---|
| [ADR-022](decisions/ADR-022-same-pr-review-revision.md): **an authorised `/acca revise <feedback>` Jira comment revises the Story's existing draft PR.** `comment_created` webhook, the worker re-reads the comment and authorises the issue's reporter or assignee; `JIRACOMMENT#` guard + revision record + `code_change.revise` job in one transaction; a NEW attempt linked to the delivered one, baseline = the PR head verified live; the publisher's only ref update is a fast-forward `PATCH` with `force: false` (`pr_head_changed` otherwise); `AGENT_MAX_REVIEW_REVISIONS` durable slots, consumed only when the agent starts (revalidated before every agent run and the push); single-repository only. | `application/webhooks/{receive,payload}.py`, `domain/webhooks/{policy,revision_command}.py`, `domain/changes/revisions.py`, `orchestration/{revision,steps}.py`, `persistence/dynamodb/{webhook_repository,revision_store,change_store}.py`, `integrations/github/publisher.py`, `integrations/jira/issues.py` |

## Validation outcomes (2026-12-04)

| Decision | As implemented |
|---|---|
| ADR-023 (recorded here): **validation results are PASSED, FAILED, BLOCKED or SKIPPED, and only FAILED is repaired.** Deterministic code classifies every command (exit code, runtime reason, output; never a model) and can only err toward BLOCKED or FAILED; the report decision is PASSED, FAILED or BLOCKED (no overall SKIPPED: no approved skip policy exists, and a mandatory check is never silently skipped). A BLOCKED report (infrastructure, workspace limits, a missing executable, runner, plugin or third-party module, nothing collected, configuration the change did not touch) ends the attempt with the existing terminal `BLOCKED` status and its reason code: no repair cycle, repair count and evidence unchanged, nothing delivered, and Jira says it is not a verdict on the change. A `dependency_*` policy failure is BLOCKED at any phase. Existing failure codes, the repair budget, the no-progress guard, transient retries, gates and delivery rules are unchanged; a command timeout stays a repairable FAILED. Pytest plugin autoload stays off; the platform loads an allow-list (pytest-asyncio, pytest-cov, anyio) only from the verified bundle, in the sandbox and validation alike. Cost if wrong: revert the BLOCKED transitions; stored reports stay readable (new fields are optional). | `validation/{classification,decision,engine,test_runner}.py`, `execution/docker/pytest_env.py`, `domain/changes/states.py`, `orchestration/{steps,repair}.py`, `application/jira/comment_lines.py`, `application/multirepo/coordinator.py` |

## Platform test result capture (2026-12-05)

| Decision | As implemented |
|---|---|
| [ADR-024](decisions/ADR-024-platform-owned-test-result-capture.md): **a pytest test command passes only on verified platform-captured evidence.** A root-owned launcher in execution image 0.3.0 runs the approved pytest arguments with a result plugin, a per-execution nonce on stdin and one framed, digested result on a private copy of stdout; the worker keeps a tail ring, verifies exactly one frame of this execution, stores `ResultEvidence` on the command record and PASSES exit 0 only for complete, consistent, failure-free evidence with a passed test and (when the change added test files or ids) a passed change test in some required test command (per-command baseline collect-only for modified test files or changed pytest configuration; a configuration change that drops collected tests is BLOCKED `test_selection_changed`). Everything else on exit 0 is BLOCKED, never repaired; non-zero exits keep the classifier. A tamper-risk scan of added lines (wins over a failing test), an image protocol label checked at worker start, and one shared delivery eligibility rule (verified, self-consistent evidence bound to attempt, changeset and the profile's test commands) for manifest, FINAL policy and publish. Attestation `in_process`: in-process forgery stays possible and is documented, not hidden. | `docker/execution/{Dockerfile,acca_pytest_launcher.py}`, `execution/docker/{runtime,process}.py`, `validation/{test_evidence,test_runner,classification,eligibility,engine,rules,decision,schemas}.py`, `orchestration/steps.py`, `application/jira/comment_lines.py`, `application/delivery/pull_request.py` |


## Source coverage (2026-12-09)

| Decision | As implemented |
|---|---|
| Recorded here: **a changed source file must be imported by a passing test, and only Python can be validated.** One mandatory check `source_coverage` (`validation/source_coverage.py`, called by the engine after the commands): a created or modified `.py`/`.pyw` file must be reachable through static imports (`ast`, transitive, package `__init__` chain, relative imports, roots: repository root, `src/`, `lib/`, the importing file's directory and ancestors; ancestor `conftest.py` files count) from a test file with a PASSED test in the verified evidence of a required test command, and a deleted one must not be imported by any remaining `.py` file, else BLOCKED `source_change_unvalidated`; any path that is not Python, a test, docs or data (JavaScript, TypeScript, Java, Node and other build manifests, CI and compose files, `.github/`, unknown extensions) is BLOCKED `unsupported_source_technology`. Both are never repaired, even when lint also FAILED; when the required tests did not pass, the linkage is SKIPPED so existing outcomes and repair stay. No new test is required. The check is mandatory for delivery eligibility, so reports written before it are refused (fail closed). Imports under `if TYPE_CHECKING:` are not followed, and in a test file or conftest the change writes an import counts only when its bound name is used. Limitation: static import linkage is not proof of execution; dynamic imports, tests that drive code through a subprocess, and migrations, scripts, `manage.py`, `docs/conf.py` or `setup.py` that no test imports give a false BLOCK. Cost if wrong: drop the kind from `MANDATORY_KINDS` and the engine call. | `validation/{source_coverage,engine,test_runner,test_evidence,eligibility,classification,schemas}.py`, `orchestration/steps.py`, `application/jira/comment_lines.py`, `agents/coding/prompts.py` |
| Recorded here: **literal loads and test-side launches count as linkage; frameworks get no exemption.** `validation/execution_references.py` adds `import_module`/`__import__` with a literal name, and in test-side files `runpy`, an executed `spec_from_file_location` and a checked subprocess of this interpreter. Rejected: exempting migrations or Django paths, reading framework settings, and treating every module loaded in the pytest process as tested (framework start-up loads code no test uses) | LLD 7.4.6; execution attribution (which lines ran) stays unimplemented |

## Tests are opt-in (2026-12-11, replaces the 2026-12-09 task options)

| Decision | As implemented |
|---|---|
| Recorded here: **by default no test is written or run; the "Add tests" checkbox is the only task option.** Owner decision: most target repositories have no tests, so requiring them blocked the pull request or produced tests nobody asked for. One pure parser (`application/jira/task_options.py`, `JIRA_OPTIONS_FIELD`); unknown values BLOCK `task_option_unrecognised`; the attempt records the option before the first agent run. Without it: no test file may change (`validation/task_options_rules.py`, FAILED and repairable; the PLAN policy refuses such a plan), changed `.py` files are compiled in the sandbox (check `syntax`, FAILED and repairable), and the decision is `NOT_VALIDATED` (never PASSED), delivered by one explicit branch of `delivery_refusals` as a draft that says tests were not run. No dependency is discovered or prepared either (`needs_packages`, `orchestration/steps.py`), so a repository whose packages cannot be installed is not blocked. With it: validation as before, except that packages that cannot be obtained deliver a TESTS NOT RUN draft instead of blocking (allow-list, [ADR-010](decisions/ADR-010-dynamic-dependency-provisioning.md)). The options "Skip validation", "No new tests", "No new test files", "No test file changes" and the setting `ALLOW_UNVALIDATED_DELIVERY` were removed. Accepted cost: a change that compiles but breaks behaviour is caught only by review ([SECURITY.md](SECURITY.md#delivery-without-tests-the-default)). | `application/jira/task_options.py`, `validation/{task_options_rules,python_checks,engine,decision,eligibility,schemas,classification}.py`, `domain/repositories/command_policy.py`, `orchestration/steps.py`, `agents/coding/prompts.py`, `application/delivery/{pull_request,naming}.py`; LLD 7.4.7 |

## Execution adapters (2026-12-09)

| Decision | As implemented |
|---|---|
| Recorded here: **toolchain-specific execution sits behind one `ExecutionAdapter` record per family; Python is the only adapter.** The record holds the image, a `ContainerToolchain` (environment, launcher argv), a `DependencyToolchain` (discover, merge, bundle) and a `ValidationToolchain` (before change, run checks, coverage); composition builds one `{"python": ...}` mapping and derives every part from it. No registry, factory, plugin loader or class hierarchy. The engine and steps keep the workspace, static and security rules, rebuild proof, decision, eligibility, repair routing and Jira wording. A profile without exactly one toolchain with an adapter is `BLOCKED` `unsupported_toolchain` when validation is required (nothing executes); an unknown family has no image or host fallback (the sandbox start now raises instead of using the default image). Python behaviour is unchanged (characterization tests pin the built-in profile id, launcher argv, container and sandbox env/argv and the image map). Cost if wrong: inline the Python implementations back into the runtime, sandbox, steps and engine. | `execution_adapters.py`, `composition.py`, `execution/docker/{toolchain,python_toolchain,runtime,sandbox}.py`, `application/dependencies/{toolchain,python}.py`, `validation/{adapter,python_checks,engine,classification}.py`, `orchestration/steps.py`; LLD 7.8 |

## Execution sandbox acceptance (2026-12-09)

| Decision | As implemented |
|---|---|
| Recorded here: **the execution image can be pinned by id or digest and is then verified and run by id; every container that runs repository-influenced or build tooling has cpu, open-file and file-size limits; Linux acceptance is a recorded run on a genuine Linux Docker Engine, never inferred.** `WORKSPACE_IMAGE_ID` / a digest `WORKSPACE_IMAGE` are checked at worker start (no pull, no fallback) and the pin is mandatory when `REQUIRE_PINNED_EXECUTION_IMAGE` is set or `APP_ENV` is staging or production. The resolver, installer and CA reader gain `--cpus`, `nofile`, `core=0` and `fsize` (the bundle cap; 4x for the installer); the egress proxy gains cpus, swap and `nofile`. Linux acceptance counts only from a harness run (`scripts/linux_sandbox_acceptance.py`) on a genuine Linux engine with no skipped test. Not changed: the execution adapter records, Jira validation policy, the opt-out, evidence, the browser runtime. Details: LLD 7.8.1. |

## Persistence on DynamoDB, SQS and S3 (2026-11-27)

| Decision | As implemented |
|---|---|
| [ADR-015](decisions/ADR-015-dynamodb-sqs-s3-persistence.md): **DynamoDB is the only application database** (application table + checkpoint table), **jobs** are DynamoDB state plus SQS delivery with a DLQ and a transactional outbox relayed by the worker, **checkpoints** use `DynamoDBSaver` (`langgraph-checkpoint-aws==1.3.0`) with mandatory S3 offload, **artifacts** are write-once S3 objects. DynamoDB started empty. Defines C1 and C8; extends ADR-014 (Floci is the local AWS endpoint, behind a loopback-only endpoint guard with dummy credentials). | `integrations/aws/clients.py`, `persistence/dynamodb/`, `orchestration/langgraph/checkpointer.py`, `execution/s3_artifacts.py`, `infra/floci/`, `core/config.py` |
