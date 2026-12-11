# Automated Jira-to-draft-PR pipeline

An Ops user creates a Jira issue that names a repository. The platform plans, prepares dependencies, implements, validates, opens a **draft** pull request and comments on the issue. In development and test, `WORKFLOW_APPROVAL_MODE=automatic` can do that with no human step. In staging and production, when GitHub credentials are configured, a person must approve FINAL before any GitHub write. The only human decision after a draft exists is reviewing and merging it. Nothing is ever merged automatically.

## Flow

```
Jira issue_created ─► webhook Lambda (HMAC, dedupe) ─► intake job (DynamoDB + SQS)
   ─► Jira GET issue ─► Summary [keyword, ...] ─► mapping table ─► live GET per repository
      with the GitHub token (APP_GITHUB_TOKEN; what it may access is the authority; all or
      nothing; active, writable Python repo; built-in profile)
      └─ not resolvable ─► Jira comment "could not start" (no attempt)
   ─► attempt: pin default-branch commit (repository re-read with the GitHub PAT = access check)
   ─► PLAN  (Deep Agent, read-only sandbox, may fetch allow-listed docs)
   ─► PLAN policy gate (automatic) ─ reject ─► REJECTED ─► Jira comment
   ─► "Add tests" only: dependency bundle (wheels only, hash-locked, offline install, cached) ─ fail ─► BLOCKED
      (no wheel for the target: continue, tests not run, the draft PR says why)
   ─► IMPLEMENT (writable sandbox, bundle read-only at /opt/deps, --network none)
   ─► independent VALIDATION (fresh container; default: static checks and compile, no tests.
      With the "Add tests" checkbox: profile commands, tests must run and pass)
        ├─ FAILED ─► bounded repair (AGENT_MAX_REPAIR_CYCLES) ─► still failing ─► FAILED ─► Jira comment
        └─ BLOCKED (could not prove anything) ─► BLOCKED, no repair ─► Jira comment
   ─► FINAL gate (automatic in development/test; manual in staging/production when GitHub is configured)
   ─► DELIVER: the FINAL check again, then create-only branch, commit, draft PR
      (unknown write outcome retries the job; never force-pushes)
   ─► REPORT: one Jira comment with repository, branch, draft PR URL, summary, checks
```

## Automatic policy gates

Gate decisions are recorded exactly like operator approvals: bound to the plan or manifest SHA-256, append-only, with actor `policy:automatic`. The reasons are stored as an `automatic_decision` artifact. A changed artifact invalidates the decision.

| Gate | Rejects when |
|---|---|
| PLAN | the dependency request is invalid (URL, path, VCS, extras, markers, duplicates, over limit); a planned path is unsafe or protected (`.git`, `.github`, CI, secrets…); more files than the profile allows; without "Add tests", a test file in the plan; **with "Add tests", the profile defines no test command** |
| FINAL | independent validation did not pass (without "Add tests": the static and compile checks); with "Add tests", no test command ran or a test command's outcome is not PASSED (a run that exited 0 without executing a test is BLOCKED); the manifest does not match the approved plan |

`WORKFLOW_APPROVAL_MODE=manual` restores operator gates (`make change-approve` / `make change-reject`, which run `ai-code-change changes approve|reject`). In staging and production with GitHub credentials configured, FINAL is manual even when the mode is `automatic`. The PLAN gate still follows the mode. `deliver` refuses to publish while the latest FINAL approval is missing or is `policy:automatic`. Worker startup logs `manual_final_approval_required` in that case. Development and test are unchanged. There is no `local` value of `APP_ENV`. `changes reject --reason TEXT` (optional, one line, at most 500 characters) records why; the Jira comment shows it as "Reason given by the operator: ..." (withheld when it looks like a secret), otherwise "(no rejection reason is recorded)". The comment shows up to 500 characters of it; a multi-repository issue comment shows up to 300 per child, within that comment's detail budget.

## What is checked independently (validation engine)

Before the plan is stored and approved, the platform completes its scope deterministically: an existing file that the plan's own `findings` or `todo` say must change (no negation), or a path named in a `tests` entry (an existing file, or a new `test_*.py`/`*_test.py` module), is added to `changes` with a "added by the platform" purpose when it is missing; protected paths are never added (nor any test file, unless the issue ticked "Add tests"; without it no test is written or run, [LLD 7.4.7](architecture/LLD.md#747-tests-are-opt-in)), and the PLAN policy and validation treat the added entries like any other. Test-harness control files are not protected. A plan that names `conftest.py`, `pytest.ini`, `pytest.toml`, `tox.ini`, `setup.cfg`, `pyproject.toml` or `noxfile.py` can therefore include that exact path. Validation then allows it. An unlisted touch fails with `test_harness_control_unapproved`. Nested `conftest.py` is matched by file name, and one path does not approve another. Sandbox and validation pytest set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`; a profile cannot pass `-p` (the command policy refuses it). The platform loads pytest-asyncio, pytest-cov and anyio itself, only when the repository's verified dependency bundle declares them and the repository does not already load them by module name in its root configuration, `conftest.py` or `tests/conftest.py` ([LLD 7.4.1](architecture/LLD.md#741-pytest-plugins)); a missing plugin ends `BLOCKED` `pytest_plugin_unavailable`, a double registration `BLOCKED` `pytest_plugin_conflict`. The implementation prompt forbids touching any other file (a repair cannot widen the plan). A validation's Jira comment lists the failed checks with their detail (for example the files outside the approved plan), then blocked and skipped checks and failed, blocked and skipped commands under their own labels, never file content or command output.

The rebuilt tree must equal baseline + changes. Also checked: path safety, protected paths, plan scope, change limits and secrets in the diff. By default no test runs: the changed `.py` files are compiled in a fresh, network-less container, the result is `NOT_VALIDATED` (never `PASSED`) and the draft PR says TESTS NOT RUN. When the issue ticked "Add tests", every profile command (re-checked against the command policy) must pass in a fresh, network-less container with the same dependency bundle, and **a profile without a test command can never pass** (`profile_defines_no_test_command`). The agent's own report is never an input.

## Failure, retry and idempotency

| Situation | Behaviour |
|---|---|
| Duplicate webhook or duplicate issue | API dedupe on delivery id and issue id (200 `duplicate`); no second request or job |
| Jira read at intake fails | A permanent error (400 and other 4xx, 401, 403, 501/505, a redirect, an oversized or wrongly shaped response) makes the intake job DEAD after one attempt with the error's code (for example `jira_authentication_failed`); 404 stays `jira_issue_not_found`. A transient error (429, 408, 425, 5xx, timeout, connection, a non-JSON page such as a proxy or maintenance page, a malformed JSON body) is retried by the job queue within the job's attempts, with exponential backoff raised to the server's `Retry-After` when given. The delay is capped at 900 s, so a longer `Retry-After` retries inside the server's window and may exhaust the job's attempts |
| Intake refused or dead | An issue intake refuses (repository not resolvable, for example `repository_unknown_repository`; invalid declarations, including a blocked multi-repository start; project changed; a permanent Jira read error) leaves the intake job DEAD with that code. An intake job the worker records DEAD any other way (a transient Jira error, a storage failure or an unexpected exception on its last attempt) is treated the same. So is a job whose worker died on its last attempt (the next claim records it DEAD, `lease_expired_attempts_exhausted`): every DEAD path runs the job kind's on_dead hook ([DYNAMODB-DATA-MODEL.md 8.5](aws/DYNAMODB-DATA-MODEL.md)). Either way no attempt will start from this intake, which is never re-run, so the request moves from RECEIVED to BLOCKED (idempotent). A refusal is reported once with its reason; an intake that died for any other reason gets one "could not start" comment with the job's code; both use the same durable report (`intake-<rid>`), so they never add up to two. An intake that died while running the workflow it started ends that attempt instead (next row) |
| A job dies with attempts exhausted | A resume, child or intake job that ended DEAD while its attempt was not terminal ends the attempt: FAILED `job_attempts_exhausted` (the active-attempt guard is released). The issue's webhook guard stays permanent, so the same issue does not start another attempt; file a new issue. The comment says the retries were exhausted on a temporary cause. That sentence is what the code writes even when the last error was not classified as transient. Reported once per attempt; an attempt in REPORTING (its pull request exists) completes through the report step instead. An attempt in DELIVERING is reported as delivered when its delivery result says the pull request was created; otherwise it fails with `delivery_outcome_unknown` and its comment says a branch or draft pull request may exist. A multi-repository child is recorded FAILED and its parent advances, finishes and posts its aggregated comment once. A worker that lost its lease cannot overwrite any of this (its writes are conditional on its lease) |
| Worker shutdown (SIGINT, SIGTERM) | Both stop claiming. A job claimed during the stop is given back at once with its attempt refunded; a running job gets 30 s to finish, then (or at once on a second signal) it is cancelled and its lease released with its attempt refunded (at most 3 times per job, then the attempt counts), so another worker or a restart resumes it immediately instead of after the lease. A handler that swallows the cancel is released, never recorded as succeeded. The first signal also arms a 90 s hard deadline; the third signal or the deadline exits the process at once (`worker_shutdown_hard_exit`) |
| LLM timeouts, 429/5xx | SDK retries (`LLM_MAX_RETRIES`; Anthropic SDK backoff, botocore standard retries on Bedrock); per-phase wall-clock budget `DEEP_AGENT_RUN_TIMEOUT_SECONDS` → `agent_run_timeout` |
| Issue needs clarification | The planner may answer a vague or ambiguous issue with `needs_clarification` and up to 10 questions instead of a plan. The attempt stops before any approval, in both approval modes: FAILED `story_needs_clarification`, no implementation, no pull request, and the Jira comment lists the questions. Not retryable until the issue is updated |
| Dependency failure ("Add tests" only) | Packages that cannot be obtained (allow-list) → TESTS NOT RUN draft. Any other `dependency_*` code (conflict, limit, hash mismatch, corrupted bundle, index error) at any phase → attempt BLOCKED (no repair cycle), Jira comment at the dependency preparation stage; a temporary cause is a job retry first; nothing falls back to network |
| Validation failure | A code failure (a check or command failed, or a command exceeded the profile's per-command timeout) gets further implementation cycles with the validator's feedback, up to `AGENT_MAX_REPAIR_CYCLES` in total (default 3, the first included), then FAILED (`validation_failed`); a repair that repeats the same failure with the same change ends FAILED `repair_no_progress`. A timeout counts as a code failure because the change itself is the usual cause (a hang, or a call blocking under `--network none`). Nothing is published |
| Validation could not prove anything | The report is BLOCKED (no test collected or executed, pytest, a plugin or a third-party module missing, a plugin conflict, pytest internal error or invalid configuration the change did not touch, a killed command, a policy-refused command, a Git host refusal or workspace error while rebuilding): attempt BLOCKED with the first blocking reason code, no repair run, repair count and evidence unchanged, nothing published. Exit 5 (nothing collected) is FAILED `changeset_tests_not_collected` only when the change touched tests or test configuration. Jira comment: "Validation could not be completed (BLOCKED). This is not a verdict on the generated code.", the reason code and a fixed hint. Codes: [LLD 7.4.2](architecture/LLD.md#742-outcomes-and-aggregation) |
| Validation infrastructure failure | Docker unavailable, a container that did not start (exit 125/126), a missing execution image, or a sandbox or workspace runtime failure, when the engine returns that code in the report: BLOCKED `validation_infrastructure_unavailable` with no repair run and no job retry; it wins over a command that failed in the same run. A transient exception raised before that report is a job retry (`JOB_MAX_ATTEMPTS`). After this failure the attempt is terminal; a later try is a new issue |
| Validation command not found | A profile command's executable is missing from the image (exit 127): BLOCKED `validation_command_not_found` with no repair run (the agent cannot install tools in the network-less sandbox); not retryable until the profile or image is fixed |
| Known limitation: 126/127 caused by the change | Exit 126 and 127 are classified without looking at the change. A profile command that runs a repository script (`./scripts/test.sh`) which the change deleted (127) or made non-executable (126) is reported as `validation_command_not_found` or `validation_infrastructure_unavailable` and gets no repair run, although the change caused it; a retry of the 126 case fails the same way. Profile commands are usually tools from the image, so this is rare |
| GitHub timeout or unknown outcome | The publisher re-reads remote state before every write and reconciles; create-only refs; no duplicate branch, commit or PR. An unknown write outcome (`DeliveryOutcomeUnknownError`) keeps the attempt in DELIVERING and retries the job. A definite refusal, such as `provider_response_unexpected`, fails the attempt at once |
| Jira comment | Exactly one per attempt outcome (`attempt-<aid>`) or per intake that started nothing (`intake-<rid>`), durable: see "Jira reporting" below. Multi-repository parents: one per report round, with their own durable lifecycle and Report-ID reconciliation ([MULTI-REPOSITORY.md](MULTI-REPOSITORY.md#jira-reporting-parent-issue)). A reporting failure never changes the outcome: the attempt's status and the report's state are separate fields |
| Security or policy failures | Never retried automatically |
| Re-running an issue | A new attempt is created only by a new intake job; it adopts the built-in default profile |

## Jira reporting

Every app-posted comment is stored as a report (`JIRAREPORT#<id>`, [DYNAMODB-DATA-MODEL.md 8.6](aws/DYNAMODB-DATA-MODEL.md)) **before** it is posted, then delivered:

- **States:** PENDING -> IN_PROGRESS -> POSTED, FAILED_PERMANENT, or back to PENDING with `next_retry_at` and `last_error`. The attempt (or request) status never depends on it.
- **Transient** (429, 5xx, timeout, connection error): up to 3 POSTs in the call (429 waits its `Retry-After` up to 10 s; otherwise 1 s, 2 s with jitter). A timeout or connection error ends the call's round at once (the outcome is unknown). The next round is scheduled 30 s later, doubling to 900 s (+-25 % jitter, never before `Retry-After` nor the client timeout + 1 s); the worker's maintenance task (beside the relay, never in its way) picks due reports up on the sweep cadence (`JOB_SWEEP_SECONDS`, default 300 s), at most 10 a round with one POST each, across restarts. After 6 rounds the report is FAILED_PERMANENT (`retries_exhausted:<code>`).
- **Permanent** (400, 401, 403, 404, 405, 410, 413, 422, invalid key): FAILED_PERMANENT at once, never retried.
- **No duplicates:** Jira has no idempotency key, so the comment ends with `Report ID: aica-report-<id>`. Before any POST that might repeat an earlier one (a later try or round, or a claim left by a crashed worker, taken over after 300 s), the issue's newest 100 comments written by the reporting account (`GET /myself`, cached) are searched for the marker; a match is recorded as POSTED and nothing is posted. A user who pastes the marker into a comment cannot suppress a report. A failed lookup never leads to a blind POST. The report is stored before anything it reports is written (an intake refusal stores it before the request becomes BLOCKED), so it is never lost.
- **Multi-repository parent:** the aggregated comment is the report `parent-<pid>-r<round>`, with the marker its comments always had (`aica-report-<pid>-r<round>`): a comment posted before this release is found, not repeated. The parent's `jira_report` fields are a projection of the report, refreshed when the report settles (also when a later maintenance retry posts it); when the report job is used up, its on_dead hook settles the projection once its claim is stale (never left IN_PROGRESS, a SUCCEEDED projection is never overwritten). Maintenance retries of a parent report always look for its marker first.
- **Observability:** `jira_report_pending`, `jira_report_retry`, `jira_report_retry_scheduled`, `jira_report_posted`, `jira_report_failed_permanent` in the worker log (codes only, never the text); `ai-code-change reports list [--state PENDING|FAILED_PERMANENT] [--limit N]` (`--state` filters the newest `--limit` reports, at most 200: there is no index by state) and `reports show <id>`.
- **Residual duplicate windows** (Jira has no idempotency key):
  1. *A POST in flight:* a POST whose reply timed out can still be created by Jira after the next round's lookup. The next round starts no sooner than the client timeout + 1 s (30 s or more in practice), so this needs Jira to complete a request more than that long after the client gave up.
  2. *A suspended holder:* a worker that sent its POST and then stops (process suspended, laptop asleep) for more than 300 s before Jira answers loses its claim; the new holder's lookup can run before Jira creates the first comment.
  3. *More than 100 newer comments* between an unknown outcome and the retry hide the first comment from the marker search.
  A permanently failed report is not re-posted automatically.

## LLM cost

Every model call is recorded and priced from provider-reported usage. The worker prints a task cost report when an attempt ends and a session summary when it stops (`ai-code-change costs --issue KEY` prints the reports on demand). See [LLM-COST-TRACKING.md](LLM-COST-TRACKING.md).

## Configuration (production-like)

Draft pull requests and the Jira comment need no switch: they happen whenever GitHub credentials and Jira REST are configured.

```env
WORKFLOW_APPROVAL_MODE=automatic
DEPENDENCY_INDEX_URL=https://pypi.org/simple
DEPENDENCY_MAX_PACKAGES=60
DEPENDENCY_MAX_BYTES=314572800
DEPENDENCY_TIMEOUT_SECONDS=600
REFERENCE_MAX_FETCHES=20
DEEP_AGENT_RUN_TIMEOUT_SECONDS=5400
AGENT_MAX_REPAIR_CYCLES=2
```

There is no switch that turns delivery or reporting off. When evaluating a new model or repository, set `WORKFLOW_APPROVAL_MODE=manual` and do not approve FINAL: nothing is published, and the attempt waits at the FINAL gate.

## Onboarding a repository (no registration, no redeploy)

What the GitHub token may access is the authority ([ADR-019](decisions/ADR-019-live-pat-repository-resolution.md)); a keyword mapping only names the repository ([ADR-023](decisions/ADR-023-summary-keyword-repository-mapping.md)). To onboard a repository:

1. Give the token access to it (fine-grained: add it to the selected repositories, with Metadata read, Contents read and write, Pull requests read and write).
2. Map a keyword to it (`uv run ai-code-change mappings add <keyword> --repository <owner>/<repo> --role "<role>" --description "<what it does>"`) and start the issue's Summary with `[keyword]`.

The worker reads it live (`GET /repos/{owner}/{name}` with the token), refuses an archived, read-only or non-Python repository and uses the built-in Python profile (default test command `python -m pytest -q`). There is no redeploy. `make run-issue ISSUE=KAN-123 [DRY_RUN=1]` runs the same keyword resolution and the same read-only preflight and prints the canonical `owner/repo`, the default branch and, on refusal, the fix per code (`repository_keyword_unknown`: add the mapping; `repository_not_accessible`: give the token access to this repository; `github_credential_invalid`: replace the token).

There is no repository registry (removed, ADR-020). For an issue with "Add tests", the PLAN gate rejects a plan when the effective profile has no test command (`profile_defines_no_test_command`).

## Several repositories in one issue

Declare several keywords (`[backend, client] Title`); they create a parent. Description blocks only annotate them (`Role:`, `Responsibility:`, `Depends on:`). The worker runs one isolated child per repository in dependency order, hands upstream contracts to dependents and posts one aggregated Jira comment. See [MULTI-REPOSITORY.md](MULTI-REPOSITORY.md).
