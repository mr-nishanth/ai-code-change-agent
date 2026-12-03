# Operations runbook: local commands and troubleshooting

Commands for running ACCA locally (Floci + Docker, no ngrok) and the reasons behind the failures seen so far. Anything marked **writes** makes real external changes when the configuration enables them (draft PR, Jira comment) and paid model calls.

## 1. Daily commands

| Goal | Command | Notes |
|---|---|---|
| Check prerequisites | `make doctor` | read-only: uv, Python 3.12, Docker, architecture, corporate CA |
| Start Floci, bootstrap, deploy the webhook Lambda | `make local-prepare` | idempotent; **does not touch the worker** |
| Same, plus the background worker | `make local-up` | refuses unless the job queue is empty (`FORCE=1` overrides) |
| Restart the worker (e.g. after switching branch) | `make worker-stop && make local-up` | the worker loads code at start; `local-up` also redeploys the Lambda |
| Stop the worker | `make worker-stop` | graceful, waits up to 60 s |
| Everything's state | `make local-status` | Floci resources, Lambda/API, queue depth, worker |
| Follow the worker log | `make logs` | `var/log/worker.log` |
| Run one Story, read-only | `make run-story ISSUE=KAN-123 DRY_RUN=1` | resolves the repository live; sends nothing |
| Run one Story | `make run-story ISSUE=KAN-123` | **writes**: model calls, branch, draft PR, Jira report |
| State of a Story | `make story-status ISSUE=KAN-123` | request, job, attempts, failure code, Jira report state; no Jira call |
| Cost of a Story | `uv run ai-code-change costs --issue KAN-123` | from the usage ledger |
| Jira reports | `uv run ai-code-change reports list` / `show <id>` | never prints comment text |
| Retry a permanently failed Jira report | `uv run ai-code-change reports requeue <id>` | after the cause (token, permission) is fixed; always looks for an existing comment first, so no duplicate |
| Dead-lettered jobs | `uv run ai-code-change jobs dlq` | peek only |
| What the GitHub token can see | `uv run ai-code-change github verify` | read-only |
| Images | `make image-status`, `make image-build` | execution image must exist before a run |

### Starting from a clean slate

`make clean-floci-data` (destructive, asks first) deletes Floci and its data volume: all local jobs, requests, attempts, artifacts and the usage ledger. Then `make local-up`. Effects: the per-Story duplicate guard is gone and the campaign spend counter restarts at zero (real model spend is unchanged). Jira and GitHub are not touched.

### Picking the repository

A Story names its repository with `Repository: owner/repo` (or `Repo:`), in the summary or description, or in the configured Jira repository field. ACCA verifies it live with the fine-grained token (`GET /repos/{owner}/{name}`); there is no registry and no default. A bare name such as `Target Repository: my_repo` is rejected as `repository_reference_invalid` because it has no owner. The repository must be in the token's selected repositories. A Story that is not accepted can be edited and a **new** Story filed: an attempt that has ended, and its Story, are never restarted.

## 2. Failure: `validation_failed` with `plan_scope: outside the approved plan: <test file>`

Seen on KAN-57 (repository `mr-nishanth/reynolds_connector`). The repository match was correct; validation rejected a correct change.

**Cause.** Independent validation allows a changed file only if the approved plan named it. A new test file is allowed when the plan's `tests` list names it. The planner wrote `tests` entries as descriptions that merely began with a path (`tests/test_converters.py: known values (0C->32F, ...)`). The old check compared the whole string with the path, so the agent's correct test file counted as outside the plan. The platform's own plan completion (`complete_plan_scope`) did not repair it because it only added files when the entry contained a change verb. The correction round could not help: a repair never widens the plan.

**Fix** (branch `fix/plan-scope-test-paths`):
- `plan_test_path()` (`application/workspaces/paths.py`) reads the leading repository-relative path of a `tests` entry. Negated entries and absolute, traversal or protected paths yield nothing.
- `plan_scope` (`validation/rules.py`) accepts a test file named that way (create or modify, never delete); `complete_plan_scope` (`orchestration/steps.py`) adds it to the plan's changes without needing a verb.
- The planner prompt asks for `tests` entries that start with the path and for following the repository's own test layout.
- Nothing is tied to a directory or file name, and a Story does not have to name any file: the planner chooses the paths and the check follows whatever it chose.

**Still rejected on purpose:** any file the plan does not name, a deleted test file, and any protected path.

## 3. How to read a failed Story

1. `make story-status ISSUE=KEY` gives the request status, attempt status and failure code.
2. The Jira comment states the failure stage, the reason code, fixed validation detail lines (never file content), whether a retry is possible, and whether a branch or pull request may exist.
3. `uv run ai-code-change costs --issue KEY` shows what was spent. `var/run-story/KEY.md` holds the last `run-story` result.
4. Failure codes ending the attempt are final. File a new Story once the cause is fixed.

## 4. Story attachments: skipped files and attachment failures

The Jira comment lists "Story attachments not used by the agent" with a fixed reason per file; the full table is in `docs/S2137-MULTIMODAL-ATTACHMENTS.md` ("Reason codes").

| Symptom | Cause | Action |
|---|---|---|
| `request_too_large_for_provider` on one file | its base64 would push the request over the provider limit (Bedrock 20 MB, Anthropic 32 MB, 1 MiB reserved) | fewer or smaller attachments; others were still used |
| `exceeds_model_context_budget: estimated N tokens ...` | the file's estimated tokens (PDF: 4,600 per page; about 13 pages at the default 128k window) exceed half of `LLM_CONTEXT_TOKENS` together with earlier files; "page count unreadable" means the size-based estimate was used | split or trim the PDF; check `LLM_CONTEXT_TOKENS` matches the model |
| attempt result says attachments were "summarised out of the conversation" | a very long run's summarisation removed the first message (log `attachments_evicted_from_context`) | review the result with that in mind; shorter phase or fewer tool outputs |
| `encrypted_pdf` | password-protected PDF | attach an unprotected copy |
| `rejected_by_model_provider` | the provider refused that one file (400) and the agent dropped it | re-export the file |
| `duplicate` | same bytes as an earlier attachment | nothing (kept once) |
| attempt failed `attachments_exceed_request_limit` | the request was too large for the provider (before the first call, during the run as screenshots and history grew, or a provider 413); log `model_request_too_large` names the largest block | terminal; new Story with fewer or smaller attachments, or fewer screenshots |
| attempt failed `agent_error_contextoverflowerror` with attachments | should not occur within the context budget | lower `JIRA_ATTACHMENT_MAX_TOTAL_BYTES`; report it |

A stored attachment that is missing or altered in S3 is fetched again automatically (log `jira_attachment_blob_unavailable_refetching`); a Jira timeout, 429 or 5xx while downloading fails the phase for the job's normal retry.

## 5. Why the draft PR line can be empty in `run-story`

`run-story` looks the PR up with the `gh` CLI. If `gh` is missing or not logged in, or GitHub search has not indexed the PR yet, the line prints empty or "none found" even when the PR exists. Check the repository's pull request list. (ACCA's own record of the PR URL is the reliable source; making `run-story` read it is a pending improvement.)
