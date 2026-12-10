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

A Story selects its repositories ONLY with the keywords at the start of its Jira Summary (`[billing] Title`; ADR-023). A description line (`Repository:`, `Target Repository:`) never selects one. Each keyword is looked up in the mapping table, and ACCA verifies each repository live with the token of its owner (`GITHUB_PAT_TOKENS`, `GET /repos/{owner}/{name}`), all or nothing; there is no default. Format and failure codes: [MULTI-REPOSITORY.md](MULTI-REPOSITORY.md#choosing-repositories-summary-keywords).

### Repository mappings

Local setup: `make infra-bootstrap` (or `sh infra/floci/init/bootstrap.sh`) creates the table `acca-local-repository-mappings`. The worker does not start without it.

```bash
uv run ai-code-change mappings list                       # keyword, repository, enabled, role, description
uv run ai-code-change mappings add billing --repository acme/billing-api \
  --role "Billing backend" --description "Invoices and payment status"
uv run ai-code-change mappings add invoices --repository acme/billing-api \
  --role "Billing backend" --description "Invoices and payment status"   # an alias: the repository still runs once
uv run ai-code-change mappings update billing --repository acme/billing-service
uv run ai-code-change mappings disable billing            # new Stories using it are refused
uv run ai-code-change mappings enable billing             # re-enable
```

- Edits affect only jobs that are not yet resolved. A resolved request keeps its stored snapshot (`repository_resolution`) through retries; access is still checked live.
- IAM: operators need `dynamodb:PutItem`, `UpdateItem`, `Scan` and `BatchGetItem` on the table; the worker needs `BatchGetItem` and `DescribeTable`; the webhook Lambda needs nothing. Restrict write access: whoever can write the table chooses which repositories Stories reach.
- Token permissions (fine-grained, recommended): Metadata read, Contents read/write, Pull requests read/write ([SETUP-GITHUB-PAT.md](SETUP-GITHUB-PAT.md)).

| Symptom | Check |
|---|---|
| `repository_declaration_*` or `repository_keyword_empty` / `_invalid` / `_limit` | the Summary's leading bracket group; file a new Story |
| `repository_keyword_unknown` | `mappings list`; add the mapping or correct the keyword |
| `repository_mapping_disabled` | `mappings enable <keyword>` |
| `repository_mapping_invalid` | the item lacks or has a bad `repository`, `role`, `description` or `enabled`; fix with `mappings update` |
| `mappings add` says the mapping exists | use `mappings update`; `add` never overwrites |
| `error: storage: ...`, or the worker stops on the mapping table | Floci is up and bootstrapped; `ACCA_DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME` matches; IAM allows the calls above |
| A Story still uses the old repository after a mapping change | its snapshot was already stored; file a new Story |

### Commit identity

Set `GIT_COMMIT_IDENTITY_NAME` and `GIT_COMMIT_IDENTITY_EMAIL` before `GITHUB_PR_CREATE_ENABLED=true`; they are the author and committer of every commit and the worker does not start without them. **Drain jobs before changing them:** a delivery retried with another identity computes another commit and ends with `branch_conflict`.

Owner credentials:

```bash
uv run ai-code-change github verify          # every owner's token: login, expiry, repositories (read-only)
make run-story ISSUE=KAN-123 DRY_RUN=1       # the worker's own preflight: declaration, mapping, owner credential, visibility, pull/push
```

| Refusal | Operator action |
|---|---|
| `github_owner_not_configured` | the repository's owner has no token (the owner of a mapped repository is missing from `GITHUB_PAT_TOKENS`, or does not match `GITHUB_PAT_TOKEN_OWNER`): add `{"<owner>": "github_pat_..."}` to `GITHUB_PAT_TOKENS` (a token created with that resource owner), restart the worker, file a new Story |
| `github_credential_invalid` | that owner's token expired or was revoked: issue a new one, update the secret, restart |
| `repository_not_accessible` | the repository is missing or not in that owner's token selection; an organisation may still have the token pending approval |
| `github_push_permission_missing` | the token user has no write access to the repository |
| `github_grant_unverifiable` | a public repository: the owner's token's repository list could not be read (403 pending approval/SSO, or more than 10,000 repositories) |
| startup error `GITHUB_PAT_TOKEN needs GITHUB_PAT_TOKEN_OWNER (the owner it was created for)` | an old `.env` with only `GITHUB_PAT_TOKEN`: set `GITHUB_PAT_TOKEN_OWNER=<owner>` or move the token into `GITHUB_PAT_TOKENS` ([CONFIGURATION.md](CONFIGURATION.md#repository-mapping-and-github-tokens-how-to-configure)) |

A Story that is not accepted can be edited and a **new** Story filed: an attempt that has ended, and its Story, are never restarted.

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

## 6. Workspace limits and the workspace reaper

What is enforced, per environment (sources: Docker run reference https://docs.docker.com/reference/cli/docker/container/run/, tmpfs https://docs.docker.com/engine/storage/tmpfs/, getrlimit(2) https://man7.org/linux/man-pages/man2/getrlimit.2.html):

| Limit | macOS Docker Desktop | Generic Linux | Linux/EC2 with the optional xfs project quota |
|---|---|---|---|
| One file (`WORKSPACE_MAX_FILE_MB`, `--ulimit fsize`) | hard (kernel in the Docker VM) | hard | hard |
| `/tmp` (tmpfs size, counted against the container memory limit) | hard | hard | hard |
| Workspace total bytes (`WORKSPACE_DISK_LIMIT_MB`) and entries (`WORKSPACE_MAX_ENTRIES`) | monitored; overshoot up to interval + scan time + container kill time; not a bound under host overload | monitored; overshoot up to interval + scan time + container kill time; not a bound under host overload | hard by the quota (LIVE_ENVIRONMENT_UNVERIFIED) plus monitored |
| Free space floor (`WORKSPACE_MIN_FREE_MB`) | monitored (the Docker VM disk is separate) | monitored | monitored |

| Symptom | Cause | What to do |
|---|---|---|
| Attempt FAILED `workspace_limit_exceeded` | the agent's or a validation command wrote more than `WORKSPACE_DISK_LIMIT_MB` into the workspace (disk blocks, hard links counted once), or the tree could not be measured (log `reason=measurement_failed`, e.g. a directory made unreadable) | worker log `workspace_limit_exceeded`: `limit`, `measured`, `bytes`, `entries`, ids. Check the Story for generated or downloaded data; raise the limit only for a repository that needs it. File a new Story. |
| Attempt FAILED `workspace_file_count_exceeded` | more than `WORKSPACE_MAX_ENTRIES` files and directories | same log line, `reason=entries` |
| Attempt FAILED `workspace_disk_space_low` | the filesystem holding `WORKSPACE_ROOT` had less free space than `WORKSPACE_MIN_FREE_MB`: at create (new workspaces are refused), or while running, where only the workspace that grew most since its monitor started is stopped and the others continue (one at a time: the next is chosen only after that workspace was destroyed or free space recovered); when no workspace grew (log `workspace_disk_space_low_unattributed`: Docker images, logs) none is stopped. Trade-off: the stopped job may be a legitimate one that merely grew most, and running jobs can still fill the disk until it is full | free space on the worker host (Docker images, old workspaces in `.quarantine`); then file a new Story |
| `workspace_reaper_decision decision=quarantine` in the log | a workspace whose owner cannot be proven (meta.json missing or unreadable, job unknown, attempt not terminal) and with no running container, older than `WORKSPACE_TIMEOUT_SECONDS` + grace; or a deletion that failed (`reason=delete_failed`) | see "Quarantine" below |
| `workspace_monitor_stalled` and FAILED `workspace_limit_exceeded` (`reason=monitor_stalled`) | a scan did not finish within `WORKSPACE_MONITOR_STALL_SECONDS` (an overloaded or hung filesystem); fail closed | check host I/O; scans run on their own daemon threads, so busy sandbox commands do not cause it; a hung scan thread cannot be cancelled (it keeps one of 12 slots until the kernel call returns; never blocks the worker's exit) |
| `workspace_destroyed ... reason=containers_not_confirmed_gone` | Docker did not confirm the workspace's containers were removed, so nothing was deleted | retried by the attempt's next run or the reaper; check Docker |
| FAILED `workspace_limit_exceeded` with `reason=measurement_failed` | the tree could not be measured (an unreadable directory, nesting deeper than 128 levels) | fail closed by design; the agent cannot hide data from the monitor |
| `decision=skip reason=state_unavailable` | DynamoDB (Floci locally) could not be read: the reaper never deletes on doubt | fix the store; the next maintenance round decides again |
| `decision=skip reason=runtime_unavailable` / `containers_not_confirmed_gone` | Docker did not answer or a container survived `rm -f` | check `docker ps -a --filter label=aica.workspace=<ws id>` |
| `decision=keep reason=lease_active` for an old workspace | its job is RUNNING with a lease in the future (possibly another worker's) | nothing; it is removed after the lease ends |
| `workspace_destroyed ... quarantined=true` | the workspace directory could not be deleted (permissions, busy files); it was moved aside so the attempt can continue | see "Quarantine" below |

Reaper decisions (start-up and every `JOB_SWEEP_SECONDS` maintenance round; never age alone, never TTL): KEEP (lease active, recent, or a running container with an unknown owner), REMOVE (attempt terminal, or the job's lease released or expired for `WORKSPACE_REAPER_GRACE_SECONDS`: containers killed and confirmed gone, state read again, directory claimed by rename into `.reaping`, deleted, verified), QUARANTINE, SKIP. The job lease is read strongly consistent from the job item and `lease_expires_at` is compared by the reaper, the same code on Floci and AWS (DynamoDB TTL may delete expired items only days later, https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/howitworks-ttl.html; GSI reads are never strongly consistent, https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html).

### Quarantine: inspect and release by hand

- List: `ls <WORKSPACE_ROOT>/.quarantine`; each `ws_<id>` directory has `ws_<id>.json` beside it (workspace, attempt and job ids, reason, time).
- Check the owner: `uv run ai-code-change changes show <attempt-id>` (terminal?) and `make story-status ISSUE=...` (job not RUNNING), and `docker ps -a --filter label=aica.workspace=<ws id>` (no container).
- Release: when all three say the owner is gone, delete both entries: `rm -rf <WORKSPACE_ROOT>/.quarantine/ws_<id> <WORKSPACE_ROOT>/.quarantine/ws_<id>.json` (if `rm` is refused, `chmod -R u+rwx` the directory first). Otherwise the reaper deletes it after `WORKSPACE_QUARANTINE_RETENTION_SECONDS` once its attempt is terminal or its job's lease released; an ambiguous one stays until an operator decides.
- `<WORKSPACE_ROOT>/.reaping/ws_<id>.<epoch>` entries are deletions in progress; the reaper finishes them after the grace period.

### Optional production hardening (NOT implemented, LIVE_ENVIRONMENT_UNVERIFIED): xfs project quota on Linux/EC2

The monitor cannot bound a writer between two measurements. A hard per-workspace byte and inode bound on Linux needs a filesystem quota on the host directory; nothing in ACCA sets one up. Prerequisites, from xfs(5) https://man7.org/linux/man-pages/man5/xfs.5.html and xfs_quota(8) https://man7.org/linux/man-pages/man8/xfs_quota.8.html:

1. `WORKSPACE_ROOT` on its own filesystem, e.g. a dedicated EBS volume formatted xfs (https://docs.aws.amazon.com/ebs/latest/userguide/ebs-using-volumes.html), mounted with `prjquota` (`pquota`) in /etc/fstab (accounting must be enabled at mount time). Keep the Docker data-root (`/var/lib/docker`) on another volume. A separate volume alone already keeps a full workspace disk away from the OS and Docker.
2. Per workspace: a project id (never 0) assigned to the `ws_<id>` directory (`xfs_quota -x -c 'project -s -p <dir> <id>'`) and limits (`limit -p bhard=<bytes> ihard=<inodes> <id>`), done as root (a small privileged helper via sudoers; the worker stays non-root), removed after destroy.
3. Whether the quota applies identically through a Docker bind mount is not documented; verify on the target AMI before relying on it.
4. Disk alarms: CloudWatch agent `disk_used_percent` and `inodes_free` for the volume (https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-Agent-Configuration-File-Details.html).

## 7. Agent loop: repair cycles, budgets and retries

The agent runs a ReAct loop (model call, tool calls, model call ...) inside one phase run. Separate counters bound it; see [CONFIGURATION.md](CONFIGURATION.md#agent-loop-semantics). `make story-status` shows the attempt's failure code; the attempt item also holds `repair_count`, `model_call_count`, `tool_call_count` and the last `repair_note` (why the last repair cycle ran). The worker log has `repair_cycle_started` (cycle, max, fingerprint prefix, note) per cycle.

| Symptom | Cause | What to do |
|---|---|---|
| FAILED `validation_failed`, `repair_count` = `AGENT_MAX_REPAIR_CYCLES` - 1 | every cycle failed validation; the Jira comment lists the last cycle's failed checks and commands | read the last `validation_report`; fix the Story, profile or tests; file a new Story. Raise `AGENT_MAX_REPAIR_CYCLES` (at most 5) only when the log shows each cycle making progress |
| FAILED `validation_failed` with `repair_count` 0 and `AGENT_MAX_REPAIR_CYCLES` > 1 | the report had nothing the agent could act on, or `AGENT_MAX_REPAIR_CYCLES=1` | check the report; nothing to repair |
| FAILED `repair_no_progress` | a repair produced the same changeset and the same failure fingerprint as the cycle before (log `repair_no_progress`); another cycle would repeat it | the cause is outside the agent's reach (unclear requirement, a test that cannot pass, a plan that is too narrow: a repair never widens the plan); fix it and file a new Story |
| FAILED `agent_model_call_limit` / `agent_tool_call_limit` / `agent_recursion_limit` | one phase run used `DEEP_AGENT_MAX_MODEL_CALLS`, `AGENT_MAX_TOOL_CALLS_PER_RUN` or `DEEP_AGENT_RECURSION_LIMIT`; terminal, no repair cycle, no job retry | look at the run's trace or cost ledger (`costs --issue`) for a loop before raising a limit; file a new Story |
| BLOCKED `validation_infrastructure_unavailable` / `validation_command_not_found`, `repair_count` unchanged | Docker, the execution image (`execution_image_missing` in the detail: build it) or the profile, not the change; no cycle is spent | fix Docker or the profile/image; file a new Story |
| worker start error "built before the current test result protocol" | `WORKSPACE_IMAGE` has an older `ai-code-change-agent.test-result-protocol` label | `make image-build` (rebuilds the outdated tag), restart the worker |
| BLOCKED with a validation reason code (Jira: "Validation could not be completed (BLOCKED). This is not a verdict on the generated code.") | validation could not run to a verdict; no cycle is spent and nothing is delivered; the comment's `Hint (<code>)` line and "Validation detail" name the cause | see the table below; fix the repository or environment; file a new Story |
| BLOCKED `dependency_*` (stage "dependency preparation") | the dependency bundle could not be prepared offline (policy, wheels, hashes, platform) | see [DYNAMIC-DEPENDENCY-PROVISIONING.md](DYNAMIC-DEPENDENCY-PROVISIONING.md); file a new Story |
| BLOCKED `dependency_manifest_invalid` at planning | a root manifest could not be read as data (including a TOML key of more than 16 dotted parts, or a symlinked runtime `requirements.txt` beside a `pyproject.toml` without `[project].dependencies`: `non_regular_manifest_file`), or the repository has only formats the platform cannot provision from | the worker log `repository_dependencies_refused` names the detail code and file, plus the inventory counts and codes; add a supported `uv.lock`, `[project].dependencies` or regular requirements file; file a new Story |
| BLOCKED `dependency_manifest_conflict` | `uv.lock` and `poetry.lock` beside a `pyproject.toml` with `[tool.poetry]` | keep the lockfile of the manager the repository uses, remove the other; file a new Story |
| attempt runs, but a dependency is missing | the file declaring it was not selected (nested project, unread lockfile, dev-only requirements files beside a `pyproject.toml`, dynamic dependencies, `[tool.uv]`/`[tool.pdm]` dev tables, a symlinked requirements file) | read the warning codes in the log line `repository_dependencies_discovered` or the `repository_dependencies` artifact; see [ADR-010](decisions/ADR-010-dynamic-dependency-provisioning.md#amendment-manifest-discovery-2026-12-04) |
| job retried, attempt still `IMPLEMENTING` with the same `repair_count` | a transient provider or infrastructure failure during a run: a job attempt (`JOB_MAX_ATTEMPTS`), not a repair cycle | nothing; after the job's attempts the dead hook ends it `job_attempts_exhausted` |
| startup error `MAX_REPAIR_ATTEMPTS is deprecated and disagrees with AGENT_MAX_REPAIR_CYCLES` | an old `.env` sets `MAX_REPAIR_ATTEMPTS` (repairs only) and a different `AGENT_MAX_REPAIR_CYCLES` | remove `MAX_REPAIR_ATTEMPTS`; `AGENT_MAX_REPAIR_CYCLES` = old value + 1 |

### Upgrading to platform test result capture (ADR-024)

1. Build the new execution image: `make image-build` (tag `ai-code-change-agent/execution-python:0.3.0`, label `ai-code-change-agent.test-result-protocol=v4`). An existing 0.3.0 built from an earlier checkout has an older label: `make image-check` reports it `outdated` and `make image-build` rebuilds it without `FORCE=1`.
2. Set `WORKSPACE_IMAGE` to that tag in `.env`. The worker refuses to start on an image whose label is not `v4`; an older image that still reaches validation ends BLOCKED `execution_image_outdated`, never PASSED.
3. Before stopping the old workers, let attempts in `DELIVERING` finish (`make local-status`), or note them: a DELIVERING attempt with an older report is refused at publish, and an older worker may already have pushed its branch or opened its draft pull request.
4. Drain and stop every worker, then start the new one: old workers cannot read reports a new worker writes.
5. In-flight attempts: one waiting at FINAL approval (or still DELIVERING) with an older report fails at publish (`validation_evidence_missing`). The new worker writes nothing to GitHub; the Jira comment carries the hint, the operator advice and the manifest's branch name. Check the repository for that branch and a draft pull request left by an earlier worker, then file the Story again.

The `validation_report` artifact now holds, per test command, `evidence` (verification, reason, runner counts, binding, the change's tests). Jira and the draft PR show the counts; node ids and output never leave the artifact.

### Upgrading to the source-coverage check

Before deploying, drain attempts waiting at FINAL approval or still `DELIVERING` (`make local-status`). A report written by an older worker has no `source_coverage` check and is never delivered by a new one (`validation_report_inconsistent`): the automatic FINAL policy rejects it, and an approved or `DELIVERING` attempt ends FAILED at publish. A stored report is not revalidated in place: file the Story again, after checking for a branch or draft pull request an earlier worker may have left.

### Validation BLOCKED: reason codes

`make story-status` shows the attempt BLOCKED with the code; the `validation_report` artifact holds each command's `outcome`, `reason_code` and a redacted output tail (never in Jira). Full classification: [LLD 7.4.2](architecture/LLD.md#742-outcomes-and-aggregation).

| Code | Cause | What to do |
|---|---|---|
| `no_tests_found` | pytest collected nothing (exit 5) and the repository has no `test_*.py`/`*_test.py` files | add tests to the repository (the change did not touch tests; when it does, exit 5 is `FAILED` `changeset_tests_not_collected` and repaired) |
| `tests_present_not_collected` | exit 5 although test files exist | check `testpaths`, `python_files` and the test file naming |
| `no_tests_executed` | exit 0 but the platform evidence shows no passed test: every test skipped, xfailed or deselected, only collected, or no call phase (`--setup-plan`, `--setup-only`, `--collect-only` in `addopts`) | check skip markers, `-k`/`-m` and `addopts` in the repository's configuration |
| `test_result_missing` | exit 0 but no platform result frame: the process ended before pytest finished (`os._exit`, `--help` in `addopts`) or the repository disabled the plugin | look for `os._exit`/early exits in the repository and its conftest; the printed summary is never accepted |
| `test_result_invalid` | a frame of another execution, a duplicate (something printed a fake one), a modified, oversized or malformed frame; the record's `evidence.detail` names which | inspect the test suite for code that writes to stdout outside pytest; never retried as a pass |
| `test_result_inconsistent` | exit 0 while the evidence counts failures or errors, or collected tests have no final outcome (a conftest forcing the exit status) | fix the repository hook that overrides the exit status |
| `tests_interrupted` | `pytest.exit(...)`, a KeyboardInterrupt or a stop request ended the session early | remove the early exit from the tests |
| `changeset_tests_not_executed` | none of the tests the change added passed in any required test command (skipped, xfailed, deselected, outside `testpaths`, not collected); a created `test_*.py` without a test function or `Test` class is not counted as a test file | check why the new tests do not run in the offline sandbox (missing optional dependency, markers, `testpaths`); file a new Story |
| `test_selection_changed` | the change touches a pytest configuration file (`pytest.toml`, `pytest.ini`, `tox.ini`, `setup.cfg`, `pyproject.toml`), a `conftest.py`, `setup.py`, a `pytest_plugins` module or adds a pytest hook, or the run used a config file, rootdir or plugin file that says configuration changed, and an existing test was hidden compared with the baseline; `evidence.detail` is `test_files_dropped`, `test_ids_dropped` (an unchanged file no longer selects a test it selected before; also a false BLOCK when node ids are unstable, e.g. parametrize ids computed from edited code), `deselection_increased`, `collection_error_dropped` (a file that failed to collect before the change does not collect after it) or `selection_unverifiable` (no usable baseline collection) | a person reviews the configuration change (it may hide failing tests); adjust the Story if the change was legitimate |
| `baseline_collection_failed` | the collect-only run on the baseline tree timed out or could not run (the `rebuild_integrity` detail names the runtime code; Docker codes end `validation_infrastructure_unavailable` instead) | check the worker host, Docker and the profile's test timeout; file a new Story |
| `test_result_unsupported_runner` | the test command is not pytest, or pytest-xdist, pytest-rerunfailures or flaky is active | remove `-n`/`--reruns` from the repository's `addopts` (results of those plugins cannot be attributed) |
| `test_evidence_tamper_risk` | the change adds a line with `os._exit`, `pytest.exit(`, `.pluginmanager.register`/`unregister`/`set_blocked`, `pytest_runtest_makereport`/`logreport`/`call`/`setup`/`protocol`, `pytest_pyfunc_call`, `pytest_collection_modifyitems`, `pytest_ignore_collect`, `pytest_sessionfinish`, `force_result`/`force_exception`, `collect_ignore`, `.runtest =`, `setattr(..., "runtest"`, `_getframe`, `f_locals`, `gc.get_objects` or the platform's names; it wins over a failing test (no repair cycle) | a person reviews the change; adjust the Story if the line was legitimate (an ordinary marker hook in `pytest_collection_modifyitems`, a custom skip marker in `pytest_runtest_setup` or a cleanup `pytest_sessionfinish` also matches) |
| `no_required_test_command` | every test command of the profile is optional | fix the profile |
| `validation_evidence_missing`, `validation_evidence_mismatch`, `validation_report_inconsistent` | the report lacks verified, self-consistent evidence bound to this attempt, changeset, job and the profile's test commands (for example written by an older worker: always `validation_evidence_missing` first), or contradicts itself | at publish the attempt ends FAILED (DELIVERING cannot end BLOCKED) and nothing is written by this run; the comment names the branch an earlier worker may have left: check it, then file the Story again with an up-to-date worker |
| worker start error `manifest_missing`, `manifest_invalid`, `execution_image_not_approved`, `execution_image_mismatch`, `execution_image_platform_mismatch`, `execution_image_missing`, `execution_image_unverifiable` (staging/production) | `release/execution-image.json` absent or invalid, `WORKSPACE_IMAGE` is not its `repository@digest`, or the local image is not that artifact on that platform | `docker pull <repository>@<digest>` (as an operator with registry access), set `WORKSPACE_IMAGE` to exactly that reference, restart. Rollback: restore a previously approved manifest entry through review. Never edit the digest to match a local build |
| `execution_image_outdated` | `WORKSPACE_IMAGE` names an image without the current result launcher (older than 0.3.0, or 0.3.0 built before protocol `v4`); normally the worker refuses to start first | `make image-build` and set `WORKSPACE_IMAGE=ai-code-change-agent/execution-python:0.3.0`, restart the worker; file a new Story |
| `test_runner_missing` | pytest is not importable in the container | declare pytest as a test dependency so the bundle carries it |
| `pytest_plugin_unavailable` | every failure is a plugin that is not active: async tests without pytest-asyncio (or an unmarked async test in strict mode), a plugin fixture (`mocker`, `httpx_mock`, `requests_mock`, `benchmark`, `freezer`) or a plugin mark under `--strict-markers` (`django_db`, `asyncio`, `anyio`, `trio`, `timeout`, `flaky`); `Missing required plugins`; `--cov`/`--asyncio*` options without the plugin | declare the plugin as a test dependency; only pytest-asyncio, anyio and pytest-cov are loaded by the platform (autoload is off), so another plugin (pytest-mock, pytest-django, ...) needs a reviewed allow-list change |
| `pytest_plugin_conflict` | "Plugin already registered under a different name": the repository loads a plugin by module name where the platform cannot see it (nested `conftest.py`, `pytest_plugins` in a test module, a subdirectory configuration) | load it in the root configuration, `conftest.py` or `tests/conftest.py` (then the platform does not load it again), or drop the module-form load |
| `missing_python_module` | every failure or collection error is a `ModuleNotFoundError` for a third-party module (even if the change added the import, or misspelt a first-party module it never created) | declare the dependency |
| `pytest_internal_error`, `test_configuration_invalid`, `invalid_test_path` | pytest exit 3 or an exit 4 crash whose traceback names no file the change created or modified (it could not be attributed to the change), an invalid configuration, or a test path that does not exist, none touched by the change | read the validation output; fix the repository's pytest configuration or the profile |
| `command_killed` | a signal or out of memory | check `WORKSPACE_MEMORY_LIMIT_MB` and the test suite |
| `command_rejected_by_policy`, `command_blocked` | the command policy refused a profile command | fix the profile |
| `workspace_disk_space_low`, `workspace_limit_exceeded`, `workspace_file_count_exceeded` | the host or a validation command hit a workspace limit | free disk on the worker host, or check what the commands write |
| a Git host code (`repository_archived`, `github_access_denied`, ...) | the baseline could not be read again while validating | fix the repository access (see the Retryable line) |

## 8. Review revisions (`/acca revise`, ADR-022)

A revision is a new attempt on the same Story (`make story-status` shows attempt 2, 3, ...; the attempt item carries `revision_id`, `revision_number`, `parent_attempt_id`, `pr_number`, `pr_branch`, `pr_head_sha`). The revision record is `REQ#<rid>/REV#<revision_id>` (status and `reason`); slots are `REQ#<rid>/REVSLOT#<n>` (`state` `reserved` or `started`). The record's `agent_started_at` means the slot is consumed, `slot_released_at` that it was given back. Before deploying the slot lifecycle, drain old workers (an old one runs the agent without marking the slot). Worker log events: `revision_attempt_adopted`, `revision_agent_refused`, `revision_push_refused`, `revision_started`, `revision_refused` (reason, status), `revision_status_not_recorded`; webhook: `webhook_comment_conflict`.

| Symptom | Cause | What to do |
|---|---|---|
| comment ignored, no reply | ordinary comment, invalid `/acca` command (`comment_command_invalid`), ACCA's own comment, an edit/deletion, an issue ACCA has no request for, or **Comment: created** not ticked on the Jira webhook | check the delivery item's `ignore_reason`; tick the event |
| reply `revision_not_authorized` | the author is neither the issue's reporter nor its assignee (read from Jira at revision time; no list) | ask the reporter or assignee to comment, or reassign the issue |
| reply `revision_command_invalid` | not `/acca revise <feedback>`, empty or too long feedback | post a corrected comment |
| reply `revision_pr_closed` / `revision_pr_missing` | the PR is closed or merged, or the Story has no recorded PR (delivered before ADR-022, or never delivered) | file a new Story |
| `AWAITING_HUMAN_INTERVENTION`, `pr_head_changed` | someone pushed to the PR branch (before or during the revision); nothing was written | review the branch; continue by hand or file a new Story; ACCA never overwrites it |
| reply `revision_already_running` | an attempt or another revision of the Story is still running (or paused at a gate) | wait for it (or approve/reject it), then comment again |
| `REVISION_LIMIT_REACHED` (reason `revision_limit_reached`) | `AGENT_MAX_REVIEW_REVISIONS` slots consumed (revisions whose agent started, plus slots claimed before the slot lifecycle) | a person takes over; raising the limit only for new revisions |
| reply `revision_comment_edited` | the comment was edited after it was posted (before the claim, an agent run or the push) | post a new `/acca revise` comment; never edit one |
| attempt FAILED `revision_reservation_lost` | the revision no longer held its slot when the agent was about to start; no model call | check the record and slots; comment again |
| attempt FAILED `revision_check_unavailable` | the worker has no revision revalidation wired; fail closed | fix the worker configuration or deployment; comment again |
| job failed `jira_response_invalid` | Jira returned a comment without `created`/`updated` | check the Jira response; comment again |
| reply `revision_parent_stale` | another revision of the PR was delivered while this one was checked; no model run happened | comment again if still needed |
| revision attempt FAILED with `revision_not_authorized` / `revision_comment_*` / `revision_pr_closed`, or `pr_head_changed`, and no push | the push-time re-check (`revision_push_refused` log): the author is no longer reporter or assignee, the comment changed or went away, or the PR moved while the attempt waited at a gate | fix the cause; comment again |
| reply `revision_multirepo_unsupported` | a multi-repository Story | file a new Story per follow-up |
| `REVISION_FAILED`, result comment says "NOT applied" | validation failed or was BLOCKED, or the agent failed; nothing was pushed and the pull request is untouched | read the attempt's validation report like any failed attempt; the slot is consumed only if the agent started (else the report says "No revision slot was used.") |
| `revision_job_failed` | Jira or GitHub unavailable through every job retry | check the services; comment again |

### Stuck revision slot (every new `/acca revise` is refused `revision_already_running`)

A slot `REQ#<rid>/REVSLOT#<n>` whose owner revision never finished (its job died and the dead hook failed too, so the record stays `REVIEW_FEEDBACK_RECEIVED` or `REVISION_QUEUED` with no `attempt_id`) blocks later revisions. Nothing releases it automatically (fails closed). Check first that the owner's job is `DEAD` (the revision item carries `job_id`; read it with `aws dynamodb get-item --table-name "$ACCA_DYNAMODB_TABLE_NAME" --key '{"PK":{"S":"JOB#<job_id>"},"SK":{"S":"JOB"}}' --projection-expression '#s' --expression-attribute-names '{"#s":"status"}'`), then end the record; the next revision's claim releases its reservation (a slot with no `state` predates the lifecycle and stays consumed):

```bash
# list the Story's revision records (status, attempt_id, job_id); <rid> = request id from make story-status
aws dynamodb query --table-name "$ACCA_DYNAMODB_TABLE_NAME" \
  --key-condition-expression 'PK = :pk AND begins_with(SK, :sk)' \
  --expression-attribute-values '{":pk":{"S":"REQ#<rid>"},":sk":{"S":"REV#"}}' \
  --projection-expression 'SK, #s, attempt_id, job_id, #n' \
  --expression-attribute-names '{"#s":"status","#n":"number"}'
# end the stuck one (only if it has no attempt_id and its job is DEAD)
aws dynamodb update-item --table-name "$ACCA_DYNAMODB_TABLE_NAME" \
  --key '{"PK":{"S":"REQ#<rid>"},"SK":{"S":"REV#<revision_id>"}}' \
  --update-expression 'SET #s = :rej, reason = :why' \
  --condition-expression 'attribute_not_exists(attempt_id) AND #s IN (:r, :q)' \
  --expression-attribute-names '{"#s":"status"}' \
  --expression-attribute-values '{":rej":{"S":"REVISION_REJECTED"},":why":{"S":"revision_job_failed"},":r":{"S":"REVIEW_FEEDBACK_RECEIVED"},":q":{"S":"REVISION_QUEUED"}}'
```

Locally add `--endpoint-url http://127.0.0.1:4566` (Floci, dummy credentials `test`/`test`). A revision that has an `attempt_id` is never ended this way: end its attempt (`changes reject`, or let the dead hook run) and the next revision re-syncs the record.
