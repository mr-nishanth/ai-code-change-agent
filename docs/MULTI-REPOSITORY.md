# Multi-repository issues

One Jira issue can change several authorised **Python** repositories (for example a backend API plus a Python client, SDK or worker). Other languages (Node.js, React/Next.js, Android, Kotlin/Java, Flutter, iOS/Swift) are out of scope. Each repository is changed by its own **child execution**. A **parent execution** coordinates them deterministically; no model makes coordination or authorisation decisions.

## Choosing repositories: Summary keywords

This applies to every issue, with one repository or several ([ADR-023](decisions/ADR-023-summary-keyword-repository-mapping.md)). The **only** thing that selects a repository is the declaration at the start of the Jira Summary:

```text
[automation] Reject negative quantities
[automation, billing] Migrate the approval workflow
```

Each keyword names a repository in the mapping table. The description never selects, adds or overrides a repository, and there is no default.

### Declaration format

- The Summary must start with `[` (leading spaces are ignored). Only that first bracket group is read; brackets later in the title are task text.
- Keywords are separated by commas, trimmed and lowercased: `[ Billing , AUTOMATION ]` means `billing, automation`.
- A keyword is 1 to 64 ASCII letters, digits, `-` or `_`, starting and ending with a letter or digit.
- A repeated keyword counts once. At most 20 keywords. The declared order is kept.
- A second bracket group directly after the first (`[a] [b] Title`) is refused as ambiguous.

### Mappings

One item per keyword in DynamoDB (`ACCA_DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME`, default `acca-local-repository-mappings`; locally `sh infra/floci/init/bootstrap.sh` creates it):

| Attribute | Meaning |
|---|---|
| `keyword` | partition key, normalised as above; cannot be renamed |
| `repository` | exactly `owner/repo` |
| `role` | short role, one line, at most 100 characters |
| `description` | what the repository is responsible for, one line, at most 500 characters |
| `enabled` | a disabled mapping refuses the issue |

```bash
uv run ai-code-change mappings list                      # --json goes before "mappings"
uv run ai-code-change mappings add billing --repository acme/billing-api \
  --role "Billing backend" --description "Invoices and payment status"
uv run ai-code-change mappings update billing --description "Invoices, payments and refunds"
uv run ai-code-change mappings disable billing
uv run ai-code-change mappings enable billing
```

Shortcuts: `make repo-list`, `repo-add`, `repo-update`, `repo-disable`, `repo-enable` ([LOCAL-POC.md](LOCAL-POC.md#register-list-update-unregister)).

`add` creates an enabled mapping and never overwrites one. `update` changes only the fields given (`--repository`, `--role`, `--description`). There is no delete command; disable instead.

**Aliases:** several keywords may name the same repository (compared case-insensitively). `[billing, invoices]` then runs that repository **once**, with the role and description of the first declared keyword.

### Resolution and the snapshot

The worker reads the Summary from Jira (not from the webhook payload), looks up every keyword in one consistent `BatchGetItem`, and then checks every repository live with its owner's token. Resolution is all or nothing: one unknown, invalid or disabled keyword, or one inaccessible repository, refuses the issue. One repository after de-duplication is a single-repository run; two or more are a multi-repository issue, in declared order.

Once every repository has passed the live check, the result (Summary, keywords, repositories, roles, descriptions) is stored once on the request item as `repository_resolution`. Retries reuse it, so editing the Summary or a mapping affects only jobs that are not yet resolved. Authorisation is still checked live on every run.

A mapping only names a repository; it grants nothing. The agent receives the repository's role and description, and in a multi-repository run also those of the other repositories, as context only, never as permission.

### Failure codes

| Code | Cause | Fix |
|---|---|---|
| `repository_declaration_missing` | the Summary does not start with `[` | start it with `[keyword]` |
| `repository_declaration_malformed` | bracket not closed, nested bracket or stray `]` | use one well-formed bracket group |
| `repository_declaration_ambiguous` | two bracket groups at the start | put all keywords in one group |
| `repository_keyword_empty` | `[]` or an empty entry (`[a,,b]`, trailing comma) | remove the empty entry |
| `repository_keyword_invalid` | disallowed character or length | use ASCII letters, digits, `-`, `_` |
| `repository_keyword_limit` | more than 20 keywords | split the issue |
| `repository_keyword_unknown` | no mapping for the keyword | fix the Summary, or `mappings add` |
| `repository_mapping_disabled` | the mapping is disabled | `mappings enable`, or use another keyword |
| `repository_mapping_invalid` | the stored item is incomplete or invalid | fix the item with `mappings update` |
| `repository_selection_ambiguous` | more repositories than one issue may change | declare fewer |

A refused issue is not re-evaluated: fix the cause and file a new issue. GitHub access codes are listed in [GETTING-STARTED.md](GETTING-STARTED.md#naming-the-repository-in-an-issue).

### Description annotations (optional)

The description may annotate the declared repositories (free text is never read). What it leaves out of `Role` and `Responsibility` is filled from the mapping's role and description.

```text
Repositories:

- Repository: <owner>/backend-api
  Role: backend
  Responsibility: create tracking endpoints and response schemas
  Depends on: none

- Repository: <owner>/python-client
  Role: client
  Responsibility: add a typed client method for the tracking endpoint
  Depends on: backend-api

Dependencies:            (optional, same meaning as "Depends on")
- python-client depends on backend-api
```

- **Annotations:**
  - at most `MULTI_REPO_MAX_REPOSITORIES` (default 5) repositories per issue;
  - a description block (`Repository:` or `Target Repository:` line with Role, Responsibility, Depends on) only **annotates** a declared repository; a block naming another repository is ignored: the description can never add, remove or override a repository. It can still **refuse** an issue: a `Dependencies:` edge whose source is not a declared repository is `dependency_unknown_repository`, and a bare dependency name shared by two declared repositories (`acme/api`, `globex/api`: "Depends on: api") is `dependency_ambiguous_repository` (write `owner/name`). Dependency text reaches Jira only sanitised (letters, digits, `._-`).
- **Owner-scoped authorisation:** every declared repository is authorised with the token **of its owner** (`GITHUB_PAT_TOKENS`; fine-grained recommended, [token permissions](SETUP-GITHUB-PAT.md)), one `GET /repos/{owner}/{name}` each (`LiveRepositoryResolver`). Repositories of several owners need one token per owner; an owner without one is `github_owner_not_configured` (no request sent). The repository must be visible to that token, readable and writable (`permissions.pull`, `permissions.push`), not archived or disabled, and its primary language must be in `ACCA_REPOSITORY_LANGUAGES` (default `Python`). There is no allowlist.
- **All or nothing, before any child work** (`application/multirepo/preflight.py`, shared with `make run-issue`): every repository is checked before a parent or child exists.
  - One failing repository fails the whole issue. The Jira comment lists each failing repository by `owner/name` with its code (`github_owner_not_configured`, `github_credential_invalid`, `repository_not_accessible`, `github_access_denied`, `github_push_permission_missing`, `github_grant_unverifiable` (a public repository whose owner's grant list could not be read), `repository_archived`, `repository_profile_unsupported`, ...) and how to fix it; nothing is cloned, branched or published. The job fails with the first code.
  - A temporary failure (`github_rate_limited`, `github_unavailable`) stops the checks at once and stores nothing. The intake job is rescheduled through the queue's retry path, honouring GitHub's wait. When its `JOB_MAX_ATTEMPTS` are used up, the issue is refused with `github_rate_limited`, and the comment says when the limit resets (UTC) and to file a new issue after that.
  - A safe verification record per repository (owner, credential configured, visible, pull, push, code; never a token) is stored on the parent's declaration and logged as `repository_preflight`. Pull-request permission cannot be observed without a write; it is re-checked live just before the PR is created.
- **Duplicates and order:** two values that turn out to be the same GitHub repository id are refused. Each child stores GitHub's canonical `owner/name`; children run in dependency order, ties in declared order.
- **Authorised target per child:** each child (DynamoDB item) and each child attempt stores its own `repository_target` (provider, owner, name, provider repository id, default branch; never a token). The child's baseline download and its publish use that stored target, the owner's token and the live check by id, exactly like a single-repository attempt.
- **`make run-issue`:** its preflight makes the same decision as the intake (same declaration and mappings, same shared preflight). Several repositories: every one is resolved live (read-only GETs, same cap and duplicate rules, same dependency validation), one failure refuses the run naming each failing repository with its code and fix, and the summary lists `Repositories: a (main), b (master)`. Draft PRs are looked up per repository; `issue-status` shows the parent and each child.
- **Single- vs multi-repository:** the worker always wires the coordinator. An intake built without a coordinator refuses several repositories as `repository_selection_ambiguous` and never picks one of them.
- **Dependencies:** they name declared repositories (key or repository name). They must form a DAG.
- **Nothing is hard-coded:** no repository, owner, role or project is named in code.

## Lifecycle

```
Issue -> intake: Summary keywords -> mapping table -> preflight EVERY repository (owner's token) -> validate the dependency DAG
      -> parent (code_change_parents) + one child per repository (code_change_children)
      -> queue the children whose dependencies are complete (job code_change.child, dedupe key)
child: own attempt -> own workspace + sandbox (the Python execution image) -> own Deep Agent
       thread -> plan -> automatic PLAN gate -> implement -> independent validation
       -> draft PR (token scoped to that one repository) -> contract artifact (if published)
parent: when every child is final -> COMPLETED | PARTIALLY_COMPLETED | FAILED
        -> one aggregated Jira comment per report round, on the parent issue (durable lifecycle below)
```

- **Blocked before any work:** if any repository fails its live check (see above), or a dependency is unknown or cyclic, the parent is **BLOCKED** before anything runs (no download, workspace or model call). One Jira comment then lists exactly what to fix, and the parent stores the failure code so that a replay is refused the same way.
- **Ordering:** independent children run in parallel, bounded by `MAX_CONCURRENT_JOBS`. A dependent child is queued only after every upstream child has **COMPLETED** (validated, PR created) **and** published a contract.
- **Manual approval mode:** a child that stops at a gate leaves its `code_change.child` job SUCCEEDED and stays RUNNING. The `code_change.resume` job started by the approval finishes it: once the resumed attempt is terminal (COMPLETED, FAILED, REJECTED, or FAILED with `checkpoint_expired` when its checkpoint expired first) the child is recorded and the parent advanced, so the parent never stays RUNNING after its last child. A child still at a gate notifies nothing; a duplicate notification records nothing new and the parent is reported once. A late `code_change.resume` job for an old attempt that `retry-child` already unlinked from its child posts no comment of its own when its checkpoint has expired: the attempt's request has a parent, so it is never reported as a single-repository failure on the issue.
- **Isolation:** each child has its own attempt, branch, workspace, sandbox, agent thread, validation and PR. Workspaces are never shared. Each child uses its owner's token, only in worker GitHub code; no token is ever stored, logged, put in a job payload or shown to a model.

## Cross-repository contracts

- **Publishing:** an upstream child whose repository has dependents is told to fill `published_contract` in its implementation report (endpoints, schemas, status codes and so on).
- **Storage:** after the child completes, the worker stores that text as an immutable `cross_repo_contract` artifact. The artifact is refused, never redacted, if it contains a secret. Its sha256 is recorded on the child.
- **Delivery to dependents:** dependent children receive the contract as **read-only context**. It is re-loaded for every phase run and used only when its hash, its schema **and** its origin match: the stored document must name this parent, the declared upstream repository and the upstream child's recorded attempt. Otherwise the dependent fails before any workspace or agent run with `artifact_hash_mismatch`, `artifact_schema_invalid`, `artifact_missing` or `artifact_provenance_mismatch`.
- **Integrity failures are not invited to retry:** for those codes the parent report says `Retryable: no (artifact integrity failure: an operator must investigate the artifact store before retry-child <id>)` instead of `yes`: a stored artifact (an upstream contract or the child's own plan, changeset, lock or manifest) failed its hash, schema or origin check, which points to corruption or tampering in the artifact store. The child stays FAILED and `retry-child` remains available once an operator has investigated. Storage errors (`artifact_too_large`, `artifact_storage_error`) and every other failure keep `Retryable: yes`.
- **No contract:** dependents are **BLOCKED** (`upstream_contract_missing:<repository>`) instead of guessing an API.

## Failures, retries and idempotency

- **GitHub rate limits:** see [SETUP-GITHUB-PAT.md](SETUP-GITHUB-PAT.md#rate-limits-and-edge-cases). Each owner's token has its own per-process rate-limit gate (one owner's limit does not hold another's children), and each job has its own request budget (`ACCA_GITHUB_MAX_REQUESTS_PER_JOB`).

- **Review revisions:** `/acca revise` is not supported for multi-repository issues ([ADR-022](decisions/ADR-022-same-pr-review-revision.md)).
- **Failed child:** its dependents are BLOCKED (`upstream_failed:<repository>`). Siblings that completed keep their PRs.
- **Retry:** `uv run ai-code-change changes retry-child <child-id>` re-runs only that child, plus the children it blocked. It starts a new attempt and branch; history is kept. The parent then reports again in a new round.
- **Replays:** a replayed webhook or intake reuses the existing parent. Every status change is compare-and-set, and every child job has a dedupe key.
- **Worker crash:** the job is reclaimed when its lease expires. The child resumes its own attempt, and a stale workspace from the dead run is removed first.

## Jira reporting (parent issue)

The aggregated result is posted to the **parent issue** (the issue the webhook came from), never to another issue. It lists every repository, its status, branch and draft PR (or `not recorded`), failure reason and `retry-child` command, published contracts, runs, the total LLM cost, the completion time and a **Report ID** (`aica-report-<parent-id>-r<round>`).

- **Execution status vs reporting status:** `code_change_parents.status` says what the code change did; `jira_report` says whether Jira has the comment. A reporting failure never changes the execution status and never re-runs a child or creates a PR.
- **Lifecycle** (`jira_report`): `NULL` (pending) -> `IN_PROGRESS` -> `SUCCEEDED` | `RETRYABLE_FAILURE` | `PERMANENT_FAILURE` (`DISABLED` when Jira REST is not configured). The Jira comment id, the attempt count, the last error class and the time are stored with it. Since S2119 this is a projection of the durable report `parent-<pid>-r<round>` (`reports list`, [AUTOMATED-PIPELINE.md](AUTOMATED-PIPELINE.md#jira-reporting)), which owns the POST, its retries (Retry-After honoured) and its bound; when the report job is used up its on_dead hook settles the projection.
- **Classification:** 201 = success (comment id stored). 400/401/403/404 and an invalid issue key are permanent. 429, 5xx, timeouts and network errors are retryable.
- **Idempotency:** the POST is never retried blindly. Before any second POST of a round (after a timeout, a 429/5xx, or a claim left `IN_PROGRESS` by a crashed worker for more than 5 minutes), the worker reads the issue's comments and looks for the round's Report ID. Found: the existing comment id is stored and nothing is posted. Lookup failed: nothing is posted, and the report stays retryable.
- **Retries:** a retryable outcome enqueues one `code_change.parent_report` job per round, which refreshes the projection with backoff; the durable report retries the POST itself and becomes FAILED_PERMANENT (`retries_exhausted:...`) after 6 rounds. Only comments by the reporting account count as a Report ID match.
- **Rounds:** `retry-child` opens a new round, so earlier comments of the issue stay as history and the new outcome gets one new comment.
- **Limits:** the lookup reads the newest 100 comments of the issue. Comments posted before this lifecycle existed have no Report ID; KAN-9's final comment (10009) was reconciled by hand.

## Verified (2026-11-26, KAN-9, claude-haiku-5-5)

| Repository | Role | Result | Draft PR |
|---|---|---|---|
| autoSoft_connector | backend (FastAPI tracking endpoint) | COMPLETED, contract sha256 `314bf81684b6` | https://github.com/mr-nishanth/autoSoft_connector/pull/1 |
| cdk_connector | client (httpx client, depends on backend) | COMPLETED; calls exactly the published `GET /api/v1/orders/{order_id}/tracking` | https://github.com/mr-nishanth/cdk_connector/pull/1 |

What the run exercised:
- dependency ordering: the client was queued only after the backend completed;
- contract hand-off;
- partial failure plus `retry-child`, used twice with siblings kept;
- one aggregated Jira comment per round (final: COMPLETED with both PRs);
- per-repository cost: $0.4261 backend, $0.0089 client.

The backend cost includes a planning loop (176 structured-output retries) that is now prevented; see LLM-COST-TRACKING.md, "Runaway-cost guards".
'

## Verified live run: KAN-10 (2026-11-26)

issue "Shared vehicle lookup contract across three connectors", created in Jira project KAN at 12:47:31 UTC; parent `baddad59-2ce6-4019-ab9d-e27ebbf19b32` COMPLETED at 12:51:49 UTC (about 4.5 minutes). Haiku (`claude-haiku-5-5`), automatic approval mode, `$2` per phase.

| Repository | Role | Attempt | Order (worker time) | Tests (offline) | Contract sha256 | Draft PR |
|---|---|---|---|---|---|---|
| reynolds_connector | backend | `111a8a7e` | 18:17:39 to 18:18:57 | 16 passed | `a66b3aea7e26...` | reynolds_connector#2 |
| automate_connector | client | `a2d47163` | 18:19:04 to 18:20:38 | 22 passed | `d17cd99962e8...` | automate_connector#3 |
| autoSoft_connector | worker | `2aa6eb60` | 18:20:44 to 18:21:50 | 18 passed | (no dependents) | autoSoft_connector#2 |

- **Order:** each child started only after its upstream job succeeded, and each downstream plan used the upstream contract (the client'\''s plan quotes the backend'\''s VehicleRecord contract; the worker'\''s the client'\''s interface). The contract artifacts'\'' content hashes equal the hashes stored on the children.
- **Dependencies:** the client'\''s plan requested `httpx`, `pytest` and `tenacity`. A bundle (key `18d20a90...`, 13 wheels including `tenacity==9.2.1`) was resolved through the internal resolver network and egress proxy, and every wheel'\''s sha256 matched PyPI'\''s published PEP 691 hash (9 of 13 have a PEP 740 attestation published, recorded but not verified). The bundle is read-only and validation reused it (cache hit).
- **GitHub (read back through the API):** three open **draft** PRs on new `aica/kan-10-*` branches against `master`, one commit each, no auto-merge, exactly one KAN-10 PR per repository.
- **Jira (read back through the API):** exactly one comment (`10010`) with three repository results, three PR links, Validation PASSED, the two published contract hashes, total LLM cost $0.0265; `jira_report=SUCCEEDED` and `jira_comment_id=10010` persisted on the parent.
- **Cost:** reynolds $0.0099, automate $0.0100, autosoft $0.0067 (36 model calls in total). The research tools were registered but the agents did not call them in this run (the issue needed no external documentation); agent-driven use is shown separately in ADR-011.
'
