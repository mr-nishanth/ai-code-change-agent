# GitHub setup (personal access token)

The worker reaches GitHub with **one personal access token**, `APP_GITHUB_TOKEN`, used for every repository. One deployment serves one team and its GitHub organisation, so the recommended token is a **fine-grained token whose resource owner is that organisation**. A fine-grained token covers a single owner: repositories under several owners need a [classic token](#classic-tokens). There is no GitHub App code, setting or fallback.

```bash
APP_GITHUB_TOKEN=github_pat_<your-token>
GIT_COMMIT_IDENTITY_NAME=<name>
GIT_COMMIT_IDENTITY_EMAIL=<email-address>
```

The commit identity is the author and committer of every commit ACCA creates; the worker does not start without both. Changing it while a delivery is being retried causes `branch_conflict`, so drain jobs first. Never put a real token in a document, a ticket or a commit; `.env` is git-ignored.

**Limits to plan for:** an organisation may require an administrator to approve a fine-grained token (pending tokens read public resources only, and the token cannot query its own approval state); the token has an expiry to rotate; its Pull requests grant cannot be read without writing (see "No probing").

## Create the token

GitHub > Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token.

| Item | Value |
|---|---|
| Resource owner | your organisation (or the account that owns the repositories) |
| Expiration | set one (for example 90 days) and rotate before it expires |
| Repository access | **Only select repositories**: the repositories the platform may change. Granting a repository to the token is the whole onboarding step: the token's selection is the authorisation and nothing in the code lists repositories. Do not choose "All repositories" |
| Repository permissions | **Metadata: Read-only**, **Contents: Read and write**, **Pull requests: Read and write**. Nothing else (no Workflows, Administration, Actions, Secrets) |
| Account permissions | none |

Why each permission is needed (GitHub REST docs, "Permissions required for fine-grained personal access tokens", checked 2026-12-01):

| Call made by ACCA | Permission |
|---|---|
| `GET /repos/{owner}/{repo}` (live authorisation at intake), `GET /repositories/{id}` (identity, archived, default branch; re-checks) | Metadata read |
| `GET git/ref/heads/{branch}`, `GET git/commits/{sha}`, `GET git/trees/{sha}`, `GET git/blobs/{sha}`, `GET tarball/{sha}` (baseline, delivery checks) | Contents read |
| `POST git/blobs`, `POST git/trees`, `POST git/commits`, `POST git/refs` (create-only branch) | Contents write |
| `GET pulls`, `GET pulls/{number}` (duplicate-PR reconciliation, re-read) | Pull requests read |
| `POST pulls` (draft PR) | Pull requests write |

`POST git/refs` additionally needs Workflows write only for commits that touch `.github/workflows/`; ACCA refuses those paths (protected paths), so Workflows is not granted.

## Classic tokens

A classic token (`ghp_...`) works in `APP_GITHUB_TOKEN` with no extra setting. It is needed when the repositories sit under several owners.

- Scope `repo`; `public_repo` is enough when the repositories are public. The live check reads the token's scopes and refuses a missing one with `github_required_permission_missing`.
- **Security trade-off:** a classic token has no repository selection. It reaches every repository its user can, so the repository mapping table, and who can write it, becomes the practical boundary. Prefer a fine-grained token. If you must use a classic one, use a dedicated user with access to only the intended repositories, set an expiry, and restrict write access to the table.

## Give it to the worker

- **Local development:** `APP_GITHUB_TOKEN` in `.env` (git-ignored; never commit, print or paste it). The worker and the CLI read it through `Settings` as a `SecretStr`. ACCA does not read `GITHUB_TOKEN` or `GH_TOKEN`.
- **Staging and production:** store the token in **AWS Secrets Manager** and inject it into the **worker** process environment as `APP_GITHUB_TOKEN` at start (LIVE_ENVIRONMENT_UNVERIFIED). The worker IAM role gets `secretsmanager:GetSecretValue` on that one secret ARN only (plus `kms:Decrypt` on its key if a customer-managed key is used). The webhook ingress never receives it. This is documentation only: no Secrets Manager integration or infrastructure exists in this repository yet (see docs/aws/AWS-DEPLOYMENT-READINESS.md).
- **Rotation:** generate a new token with the same repositories and permissions, replace the secret (or `.env` value), restart the worker, then revoke the old token. `uv run ai-code-change github verify` checks the token.

## How the platform uses the token

1. **Headers.** Every call goes to the fixed host `https://api.github.com` with `Authorization: Bearer <token>`, `Accept: application/vnd.github+json` and `X-GitHub-Api-Version: 2022-11-28`. The token is never put in a URL, a query string, a git remote, git config, a subprocess, a log, an exception, an artifact, DynamoDB, S3, a Jira comment or a PR body, and never reaches any container (sandbox, browser or dependency resolver). There is no git CLI: all Git operations are REST (Git Database API).
2. **Access check per operation** (see "Live authorisation" below). Every baseline read and every delivery starts by re-reading the repository (`GET /repositories/{id}` or `GET /repos/{owner}/{repo}`): a repository removed from the token's selection answers 404 and is refused (`repository_operation_not_authorized`). The publisher checks again immediately before creating the draft pull request. A write refused with 403 stops the attempt with `github_required_permission_missing` and names the missing permission (Contents or Pull requests read and write); write access is never probed with a test branch or pull request. A 401 (invalid, expired or revoked token) fails at once with `github_token_invalid` and is not retried. Rate limits, timeouts and 5xx: see "Rate limits and edge cases" below.
3. **Baseline.** The default branch stored on the authorised target is pinned to one commit. The tree is read and verified, and the tarball is fetched from `codeload.github.com` without the bearer token, then verified file by file.
4. **Publishing.** Only after the final approval (a configured token is all it needs; there is no separate switch):
   - create blobs, the tree and the commit, plus the branch ref (create-only);
   - open a **draft** PR (`maintainer_can_modify: false`);
   - re-read the PR to verify it.

   Never merge, force-push or write to the default branch.

Least privilege compared with the App: a PAT cannot be down-scoped per call, so the same token serves reads and writes. The live resolver, the reader and `github verify` only issue GET requests (guarded by tests); writes exist only in `integrations/github/publisher.py`.

## Live authorisation (how a repository becomes allowed)

An issue only names keywords in its Summary, which the mapping table turns into `owner/repo` values (see [GETTING-STARTED.md](GETTING-STARTED.md#naming-the-repository-in-an-issue)). GitHub itself says whether the token may use it:

1. **Intake (all-or-nothing preflight).** For every mapped repository, `LiveRepositoryResolver` makes one `GET /repos/{owner}/{repo}` with the token. A private repository not selected in a fine-grained token answers 404. A **public** repository is readable by any token, so ACCA also requires a public target in the token's `GET /user/repos` list (all pages, read once per owner per job): absent is `repository_not_accessible`; a list that cannot be read fails closed (`github_grant_unverifiable`, or `github_rate_limited` / `github_unavailable`, retried). That `/user/repos` lists exactly a fine-grained token's selection is LIVE_ENVIRONMENT_UNVERIFIED. `permissions.pull` false is `github_access_denied`, `permissions.push` false is `github_push_permission_missing` (these flags reflect the token user's role, not the token's grants). One failure refuses the whole issue before any branch, clone or PR; a safe record per repository (owner, visible, pull, push, code; never the token) is logged and stored on the multi-repository parent. On 200 the worker stores the authorised target on the request and the attempt: provider, canonical owner/name (GitHub's casing), immutable GitHub repository id, default branch and the time. The ACCA repository id is derived from the GitHub id, so keys, approval seals and the cost ledger stay stable. The token is never stored. Archived repositories and a primary language that is not Python (other languages are [not built yet](PYTHON-EXECUTION-AND-RESEARCH.md#todo-other-languages)) are refused (`repository_profile_unsupported`); a repository that reports no language is accepted. The built-in default Python profile applies.
2. **Baseline read.** Every pin, workspace build and fresh validation baseline re-reads the repository **by id** (`GET /repositories/{id}`) and checks id, name, archived and the default branch. A removed grant is `repository_operation_not_authorized`; a rename or transfer is `repository_identity_changed`; an archive is `repository_archived`.
3. **Before push.** The publisher re-checks before its first write (blobs, tree, commit, ref).
4. **Before the pull request.** The publisher checks again immediately before `POST pulls` (only when a PR is to be created).
5. **Retries.** A retried job re-checks live but keeps the stored identity (same GitHub id); it never re-reads the issue for another repository. A stored name that now answers with another id fails with `repository_identity_changed`.

The agent, its tools and the sandbox never receive a repository, owner, branch or remote argument. The target is fixed on the attempt before the agent runs.

**No probing.** Write permission cannot be proven without writing, so ACCA does not create a test branch or PR. A missing Contents write or Pull requests write permission surfaces at the write itself: GitHub answers 403 and the attempt stops with `github_required_permission_missing`, naming Contents or Pull requests in the Jira report. A read-only token therefore passes intake and the baseline and fails at delivery.

## Diagnosing GitHub permission errors

The Jira comment (or `make issue-status`) carries `Reason: <code>`. `github verify` is a read-only helper for the token itself.

| Code | Where | Meaning | Fix | Retried |
|---|---|---|---|---|
| `github_not_configured` | `make run-issue` | no token is configured | set `APP_GITHUB_TOKEN` | no |
| `github_grant_unverifiable` | intake | a public repository, and the token's `GET /user/repos` list could not be read in full (403, malformed, more than 10,000 repositories) | check the token (organisation approval, SSO) | no |
| `github_credential_invalid` | intake | 401 on the repository read | new token in `APP_GITHUB_TOKEN`, restart the worker | no |
| `github_push_permission_missing` | intake | `permissions.push` is false for the token user | grant write access | no |
| `github_token_invalid` | baseline, delivery | 401 later in the run | same | no |
| `github_access_denied` | intake | 403, or `permissions.pull` false | check selection and permissions; when GitHub hints at SAML SSO or approval (`X-GitHub-SSO`, "approv"/"saml" in the message; heuristic) an organisation owner must approve the token | no |
| `repository_not_accessible` | intake | 404 or another refusal: wrong name, deleted, or **the token has no access to the repository** (GitHub answers the same for all) | fix the mapping, or give the token access to this repository ("Only select repositories") | no |
| `github_rate_limited` | intake | 429 or rate-limited 403 | wait; honours `Retry-After` / `x-ratelimit-reset` (cap 900 s) | yes, automatically |
| `github_unavailable` | intake | 5xx, timeout, transport error | wait for GitHub | yes, automatically |
| `repository_operation_not_authorized` | baseline, publisher | 403/404 on a re-check: the grant was removed (or the repository deleted) after intake | restore the grant, then file a new issue | no |
| `github_required_permission_missing` | publisher | 403 on a write; the report names "Contents: Read and write" or "Pull requests: Read and write" | grant the named permission under Repository permissions, then file a new issue | no |
| `repository_identity_changed` | intake retry, baseline | renamed, transferred or replaced | file a new issue with the new name | no |
| `repository_archived` | baseline | archived after authorisation | unarchive | no |
| `repository_profile_unsupported` | intake | archived or non-Python | see GETTING-STARTED | no |

A repository change to the token takes effect immediately for the next check (no worker restart); changing `APP_GITHUB_TOKEN` needs a worker restart. Rate-limit and outage retries use the job's `JOB_MAX_ATTEMPTS` (default 3); when they run out the attempt ends with `job_attempts_exhausted`.

## Limitations

- **No Jira-project guard** beyond the webhook's `JIRA_PROJECT_KEYS` filter. Anyone who can create an issue in an accepted project can use any enabled keyword. The token is the repository authorisation: keep a fine-grained token's selection minimal, run a separate deployment per trust boundary, and restrict who can write the mapping table.
- **Python only.** One built-in default Python profile (toolchain, test command, limits) applies to every repository. There are no per-repository profiles.
- **Repositories come only from the Summary keywords and the mapping table.** One repository is a single-repository issue; several are the multi-repository fan-out ([MULTI-REPOSITORY.md](MULTI-REPOSITORY.md)); every repository is authorised by the same live check with the token.
- **Archived and rename edge cases.** An archive after intake reports `repository_archived` from the baseline but `repository_inaccessible` from the publisher; a rename is reported as `repository_identity_changed` by the baseline read, but the publisher's by-name read sees a redirect and ends terminal with `provider_response_unexpected`. Redirects are never followed.
- The built-in profile id is bound to its content: changing the standard profile makes in-flight attempts fail closed with `profile_version_unknown_rerun_the_story`.

## Local verification procedure

```bash
uv run python -c "from ai_code_change_agent.core.config import Settings; print(Settings().github_configured)"
uv run ai-code-change github verify            # read-only: login, expiry, accessible repositories (same as `make github-verify`)
uv run ai-code-change --json github verify     # one JSON document
```

`github verify` issues GET requests only and never prints the token. It exits 0 when the token is valid and 1 with a fixed code (`github_token_invalid`, `github_access_forbidden`, `provider_*`) otherwise. A fine-grained token that lists none of the organisation's repositories may still await approval. It does not prove a repository is selectable for an issue: `make run-issue ISSUE=... DRY_RUN=1` runs the worker's own live check. GitHub lists every public repository a fine-grained token can read, and its `permissions` object is the user's role, so neither proves the token's repository selection or write grants.


## Rate limits and edge cases

Every `api.github.com` request of the worker goes through one request policy per process (`integrations/github/http.py`). It is shared by the live check, the baseline reader and the publisher.

**Rate limits**

- **Detection.** A 429, or a 403 that reports a limit, is a rate limit:
  - the primary limit: `x-ratelimit-remaining: 0`;
  - the secondary or abuse limit: the message says so;
  - any response with `Retry-After`.

  A plain 403 is never a rate limit.
- **Wait time.** In order of preference:
  1. `Retry-After`, given in seconds or as an HTTP date;
  2. the time until `x-ratelimit-reset`, measured against GitHub's own `Date` header, so a skewed local clock does not matter;
  3. otherwise, 60 seconds.

  Malformed headers are ignored. Each wait is capped at one hour and gets random jitter.
- **Short waits.** A read whose wait is within `ACCA_GITHUB_RATE_LIMIT_INLINE_WAIT_SECONDS` (default 30) waits once, inline.
- **Longer waits.** A longer wait raises a transient error that carries the delay. The job is rescheduled through the queue's retry path, and the worker slot is free in the meantime.
- **Retries exhausted.** After `JOB_MAX_ATTEMPTS` attempts, the issue fails with `github_rate_limited`. The Jira note says when the limit resets.
- **No thundering herd.** A rate limit closes a gate for the token until the reset. No job sends a request into it.
- **Request budget.** Each job may send at most `ACCA_GITHUB_MAX_REQUESTS_PER_JOB` requests (default 300). Going over gives `github_request_budget_exceeded`, which is terminal.

**Writes**

- **Never re-sent.** A rate-limited or failed write is never re-sent inline.
- **Reconciled on the next run.** Before any write, the publisher re-reads the branch and looks for an open pull request. A retry therefore never creates a duplicate pull request, and branch creation is idempotent (a 422 "already exists" reuses the branch when it points at our commit).

**Other errors**

| Case | Code |
|---|---|
| 401 | `github_credential_invalid` (intake) / `github_token_invalid` (later; terminal) |
| 403 SAML SSO or organisation approval | `github_access_denied` (authorise the token for the organisation) |
| 403 "Resource not accessible by personal access token" | `github_required_permission_missing` |
| 404, 410, 451 | `repository_not_accessible` |
| 301, 302 or 307 (renamed or transferred) | `repository_identity_changed`. The redirect is never followed; the new name is shown only as a hint. |
| Canonical name differs from the request | `repository_identity_changed`. Casing differences are fine: the comparison is by repository id. |
| Empty repository (no default branch) | `repository_empty` |
| Archived | `repository_archived` |
| Disabled | `repository_disabled` |
| Forks | Allowed; the fork itself is the target. |
| Network, DNS or TLS failure; 5xx | `github_unavailable`. Reads are retried with jittered backoff, then the job is retried. |
| Non-JSON, truncated or oversized body; unexpected schema; 422 on a read | `provider_response_unexpected` (terminal) |
