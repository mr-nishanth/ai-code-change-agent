# GitHub setup (personal access tokens)

The worker reaches GitHub with **fine-grained personal access tokens** (PATs), **one per repository owner** ([ADR-021](decisions/ADR-021-owner-scoped-credentials-and-jira-field-repository-selection.md)). GitHub limits a fine-grained PAT to a single resource owner (one user or one organisation; multi-organisation access is not supported), so a Story whose repositories belong to several owners needs a token for each owner. Tokens replaced the GitHub App on 2026-12-01; there is no App code, no App setting and no fallback. Fine-grained tokens are recommended. Classic tokens (`ghp_...`) also work with no extra setting ([below](#classic-tokens)).

| Setting | What it is | Why it exists / when to use it | Format (placeholders only) | Required |
|---|---|---|---|---|
| `GITHUB_PAT_TOKENS` | JSON map owner -> token | **Preferred.** GitHub limits a fine-grained PAT to one resource owner, so every owner needs its own token. Use it for two or more owners, and also for one owner when you want to add owners later without changing the shape | One-line JSON object: `{"acme":"github_pat_<token-for-acme>","acme-labs":"github_pat_<token-for-acme-labs>"}` (owners case-insensitive, at most 50, one token per owner) | The worker needs this **or** `GITHUB_PAT_TOKEN` (+ owner) |
| `GITHUB_PAT_TOKEN` | Legacy single token | Kept for existing single-owner setups. Bound to exactly one owner and never used for another | `github_pat_<token-for-acme>` | No (alternative to `GITHUB_PAT_TOKENS`) |
| `GITHUB_PAT_TOKEN_OWNER` | The owner `GITHUB_PAT_TOKEN` belongs to | The owner is never guessed (`GET /user` names the token's user, not an organisation owner), so it must be stated | A user or organisation login, for example `acme` (no `_`; must not also be a `GITHUB_PAT_TOKENS` key) | **Yes** whenever `GITHUB_PAT_TOKEN` is set; startup error `GITHUB_PAT_TOKEN needs GITHUB_PAT_TOKEN_OWNER (the owner it was created for)` otherwise |

Which to use: **one owner** -> legacy `GITHUB_PAT_TOKEN` + `GITHUB_PAT_TOKEN_OWNER` (example A) or a one-entry `GITHUB_PAT_TOKENS`; **two or more owners** -> `GITHUB_PAT_TOKENS` (example B); **staging/production** -> the same JSON held in AWS Secrets Manager and injected into the worker environment (example C). A repository whose owner has no token is refused with `github_owner_not_configured` before any request; another owner's token is never tried. Tokens are read by the worker and the CLI only, never by the webhook Lambda or a sandbox. Never put a real token in a document, a ticket or a commit; `.env` is git-ignored.

**Classic tokens (`ghp_...`)** work by default; `GITHUB_ALLOW_CLASSIC_TOKENS=false` refuses them. They need the `repo` scope (`public_repo` is enough for a public repository), and one classic token may serve several owners. **Security trade-off:** a classic token reaches every repository its user can, so the mapping table, and who can write it, becomes the practical boundary. Fine-grained tokens remain recommended.

**Commit identity** (needed to open pull requests): set both before `GITHUB_PR_CREATE_ENABLED=true`. They are the author and committer of every commit ACCA creates.

```bash
GIT_COMMIT_IDENTITY_NAME=<name>
GIT_COMMIT_IDENTITY_EMAIL=<email-address>
```

Changing them while a delivery is being retried causes `branch_conflict`, so drain jobs first.

**Example A: one owner, legacy token** (`.env`)

```bash
GITHUB_PAT_TOKEN=github_pat_<token-for-acme>
GITHUB_PAT_TOKEN_OWNER=acme
```

Mappings must name `acme/<repo>` repositories only; a repository of any other owner fails with `github_owner_not_configured`.

**Example B: two owners** (`.env`; one line, valid JSON, no trailing comma)

```bash
GITHUB_PAT_TOKENS={"acme":"github_pat_<token-for-acme>","acme-labs":"github_pat_<token-for-acme-labs>"}
```

Leave `GITHUB_PAT_TOKEN` and `GITHUB_PAT_TOKEN_OWNER` empty (or, if you keep them, `GITHUB_PAT_TOKEN_OWNER` must be an owner that is **not** a key of `GITHUB_PAT_TOKENS`). A Story may now declare keywords for `acme/<repo-a>` and `acme-labs/<repo-b>` together; each is authorised with its owner's token, all or nothing.

**Example C: production through AWS Secrets Manager** (documentation only: no Secrets Manager integration or infrastructure exists in this repository yet; LIVE_ENVIRONMENT_UNVERIFIED)

```bash
# 1. the secret value is the same JSON object as example B (kept in a file outside the repository)
aws secretsmanager create-secret --name acca/<env>/github-pat-tokens --secret-string file://<owners.json>
# 2. the deployment injects the secret into the WORKER process environment at start, for example an
#    ECS task-definition secret: name GITHUB_PAT_TOKENS, valueFrom <secret-arn>
```

The worker role gets `secretsmanager:GetSecretValue` on that one secret ARN (plus `kms:Decrypt` for a customer-managed key); the webhook Lambda never receives it. Adding an owner means updating the secret and restarting the worker; rotating a token means replacing that owner's entry, restarting, then revoking the old token.

**Upgrade note:** an `.env` written before ADR-021 that holds only `GITHUB_PAT_TOKEN` now fails every Settings load (worker, `make run-story`, `github verify`) with `GITHUB_PAT_TOKEN needs GITHUB_PAT_TOKEN_OWNER (the owner it was created for)` until `GITHUB_PAT_TOKEN_OWNER` is set. It is fail-closed on purpose; nothing is guessed.

Owner logins with an underscore (GitHub Enterprise Managed Users, `name_shortcode`) are not accepted as keys (refused at startup, fail closed). The same owner configured twice is refused at startup (Settings), so no owner is served until it is fixed. A repository whose owner has no token is refused with `github_owner_not_configured` **before any request**; ACCA never tries another owner's token and has no global owner or default token.

**PAT limits to plan for:** one owner per token; each organisation may require an administrator to approve the token (pending tokens read public resources only, and the token cannot query its own approval state); each token has its own expiry to rotate; at most 50 fine-grained tokens per user; the token's Pull requests grant cannot be read without writing (see "No probing").

**GitHub App (future, out of scope):** an App would give one installation per owner and short-lived installation tokens behind the same `CredentialProvider.for_owner` seam. It is not implemented; see ADR-021.

## Create the token

GitHub > Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token.

| Item | Value |
|---|---|
| Resource owner | the account or organisation that owns the repositories (one token per owner) |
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

A classic token (`ghp_...`) works in `GITHUB_PAT_TOKENS` or `GITHUB_PAT_TOKEN` with no extra setting. To refuse classic tokens, set `GITHUB_ALLOW_CLASSIC_TOKENS=false`.

- Scope `repo`; `public_repo` is enough when the repositories are public. The live check reads the token's scopes and refuses a missing one with `github_required_permission_missing`.
- One classic token may serve several owners: repeat it under each owner key.
- **Security trade-off:** a classic token has no repository selection. It reaches every repository its user can, so the repository mapping table, and who can write it, becomes the practical boundary. Prefer fine-grained tokens. If you must use a classic token, use a dedicated user with access to only the intended repositories, set an expiry, and restrict write access to the table.

## Give it to the worker

- **Local development:** `GITHUB_PAT_TOKENS={"acme":"github_pat_...","acme-labs":"github_pat_..."}` in `.env` (git-ignored; never commit, print or paste it), or the legacy `GITHUB_PAT_TOKEN` plus `GITHUB_PAT_TOKEN_OWNER` for a single owner. The worker and the CLI read them through `Settings` as `SecretStr`.
- **Staging and production:** store the owner map in **AWS Secrets Manager** (one secret holding the JSON object, for example `acca/<env>/github-pat-tokens`) and inject it into the **worker** process environment as `GITHUB_PAT_TOKENS` at start (LIVE_ENVIRONMENT_UNVERIFIED). The worker IAM role gets `secretsmanager:GetSecretValue` on that one secret ARN only (plus `kms:Decrypt` on its key if a customer-managed key is used). The webhook ingress never receives it. This is documentation only: no Secrets Manager integration or infrastructure exists in this repository yet (see docs/aws/AWS-DEPLOYMENT-READINESS.md).
- **Rotation:** per owner: generate a new token for that owner with the same repositories and permissions, replace its entry in the secret (or `.env` value), restart the worker, then revoke the old token. `uv run ai-code-change github verify` checks every owner's token.

## How the platform uses the token

1. **Headers.** Every call goes to the fixed host `https://api.github.com` with `Authorization: Bearer <token>`, `Accept: application/vnd.github+json` and `X-GitHub-Api-Version: 2022-11-28`. The token is never put in a URL, a query string, a git remote, git config, a subprocess, a log, an exception, an artifact, DynamoDB, S3, a Jira comment or a PR body, and never reaches the Docker sandbox. There is no git CLI: all Git operations are REST (Git Database API).
2. **Access check per operation** (see "Live authorisation" below). Every baseline read and every delivery starts by re-reading the repository (`GET /repositories/{id}` or `GET /repos/{owner}/{repo}`): a repository removed from the token's selection answers 404 and is refused (`repository_operation_not_authorized`). The publisher checks again immediately before creating the draft pull request. A write refused with 403 stops the attempt with `github_required_permission_missing` and names the missing permission (Contents or Pull requests read and write); write access is never probed with a test branch or pull request. A 401 (invalid, expired or revoked token) fails at once with `github_token_invalid` and is not retried. Rate limits, timeouts and 5xx: see "Rate limits and edge cases" below.
3. **Baseline.** The default branch stored on the authorised target is pinned to one commit. The tree is read and verified, and the tarball is fetched from `codeload.github.com` without the bearer token, then verified file by file.
4. **Publishing.** Only after the final approval, and only with `CODE_CHANGE_DELIVERY_ENABLED=true` and `GITHUB_PR_CREATE_ENABLED=true`:
   - create blobs, the tree and the commit, plus the branch ref (create-only);
   - open a **draft** PR (`maintainer_can_modify: false`);
   - re-read the PR to verify it.

   Never merge, force-push or write to the default branch.

Least privilege compared with the App: a PAT cannot be down-scoped per call, so the same token serves reads and writes. The live resolver, the reader and `github verify` only issue GET requests (guarded by tests); writes exist only in `integrations/github/publisher.py`.

## Live authorisation (how a repository becomes allowed)

A Story only names keywords in its Summary, which the mapping table turns into `owner/repo` values (see [GETTING-STARTED.md](GETTING-STARTED.md#naming-the-repository-in-a-story)). GitHub itself says whether the owner's token may use it:

1. **Intake (all-or-nothing preflight).** For every mapped repository, the owner's credential is resolved (none: `github_owner_not_configured`, no request), then `LiveRepositoryResolver` makes one `GET /repos/{owner}/{repo}` with that owner's PAT. A private repository not selected in a fine-grained token answers 404. A **public** repository is readable by any token, so ACCA also requires a public target in the owner's token's `GET /user/repos` list (all pages, read once per owner per job): absent is `repository_not_accessible`; a list that cannot be read fails closed (`github_grant_unverifiable`, or `github_rate_limited` / `github_unavailable`, retried). That `/user/repos` lists exactly a fine-grained token's selection is LIVE_ENVIRONMENT_UNVERIFIED. `permissions.pull` false is `github_access_denied`, `permissions.push` false is `github_push_permission_missing` (these flags reflect the token user's role, not the token's grants). One failure refuses the whole Story before any branch, clone or PR; a safe record per repository (owner, visible, pull, push, code; never the token) is logged and stored on the multi-repository parent. On 200 the worker stores the authorised target on the request and the attempt: provider, canonical owner/name (GitHub's casing), immutable GitHub repository id, default branch and the time. The ACCA repository id is derived from the GitHub id, so keys, approval seals and the cost ledger stay stable. The token is never stored. Archived repositories and a primary language that is not Python are refused (`repository_profile_unsupported`); a repository that reports no language is accepted. The built-in default Python profile applies.
2. **Baseline read.** Every pin, workspace build and fresh validation baseline re-reads the repository **by id** (`GET /repositories/{id}`) and checks id, name, archived and the default branch. A removed grant is `repository_operation_not_authorized`; a rename or transfer is `repository_identity_changed`; an archive is `repository_archived`.
3. **Before push.** The publisher re-checks before its first write (blobs, tree, commit, ref).
4. **Before the pull request.** The publisher checks again immediately before `POST pulls` (only when a PR is to be created).
5. **Retries.** A retried job re-checks live but keeps the stored identity (same GitHub id); it never re-reads the Story for another repository. A stored name that now answers with another id fails with `repository_identity_changed`.

The agent, its tools and the sandbox never receive a repository, owner, branch or remote argument. The target is fixed on the attempt before the agent runs.

**No probing.** Write permission cannot be proven without writing, so ACCA does not create a test branch or PR. A missing Contents write or Pull requests write permission surfaces at the write itself: GitHub answers 403 and the attempt stops with `github_required_permission_missing`, naming Contents or Pull requests in the Jira report. A read-only token therefore passes intake and the baseline and fails at delivery.

## Diagnosing GitHub permission errors

The Jira comment (or `make story-status`) carries `Reason: <code>`. `github verify` is a read-only helper for the token itself.

| Code | Where | Meaning | Fix | Retried |
|---|---|---|---|---|
| `github_owner_not_configured` | intake, baseline, delivery | no token for the repository's owner; no request was sent | add a token for that owner to `GITHUB_PAT_TOKENS`, restart the worker | no |
| `github_grant_unverifiable` | intake | a public repository, and the owner's token's `GET /user/repos` list could not be read in full (403, malformed, more than 10,000 repositories) | check the token (organisation approval, SSO) | no |
| `github_credential_invalid` | intake | 401 on the repository read with the owner's token | new token for that owner in `GITHUB_PAT_TOKENS`, restart the worker | no |
| `github_push_permission_missing` | intake | `permissions.push` is false for the token user | grant write access | no |
| `github_token_invalid` | baseline, delivery | 401 later in the run | same | no |
| `github_access_denied` | intake | 403, or `permissions.pull` false | check selection and permissions; when GitHub hints at SAML SSO or approval (`X-GitHub-SSO`, "approv"/"saml" in the message; heuristic) an organisation owner must approve the token | no |
| `repository_not_accessible` | intake | 404 or another refusal: wrong name, deleted, or **repository not selected in the owner's PAT** (GitHub answers the same for all) | fix the mapping, or add the repository under "Only select repositories" of that owner's token | no |
| `github_rate_limited` | intake | 429 or rate-limited 403 | wait; honours `Retry-After` / `x-ratelimit-reset` (cap 900 s) | yes, automatically |
| `github_unavailable` | intake | 5xx, timeout, transport error | wait for GitHub | yes, automatically |
| `repository_operation_not_authorized` | baseline, publisher | 403/404 on a re-check: the grant was removed (or the repository deleted) after intake | restore the grant, then file a new Story | no |
| `github_required_permission_missing` | publisher | 403 on a write; the report names "Contents: Read and write" or "Pull requests: Read and write" | grant the named permission under Repository permissions, then file a new Story | no |
| `repository_identity_changed` | intake retry, baseline | renamed, transferred or replaced | file a new Story with the new name | no |
| `repository_archived` | baseline | archived after authorisation | unarchive | no |
| `repository_profile_unsupported` | intake | archived or non-Python | see GETTING-STARTED | no |

A repository change to a token takes effect immediately for the next check (no worker restart); changing `GITHUB_PAT_TOKENS` or `GITHUB_PAT_TOKEN` needs a worker restart. Rate-limit and outage retries use the job's `JOB_MAX_ATTEMPTS` (default 3); when they run out the attempt ends with `job_attempts_exhausted`.

## Limitations

- **No Jira-project guard** beyond the webhook's `JIRA_PROJECT_KEYS` filter. Anyone who can create a Story in an accepted project can use any enabled keyword. The token is the repository authorisation: keep a fine-grained token's selection minimal, use a separate token per trust boundary, and restrict who can write the mapping table.
- **Python only.** One built-in default Python profile (toolchain, test command, limits) applies to every repository. There are no per-repository profiles.
- **Repositories come only from the Summary keywords and the mapping table.** One repository is a single-repository Story; several are the multi-repository fan-out ([MULTI-REPOSITORY.md](MULTI-REPOSITORY.md)); every repository is authorised by the same live check with its owner's token.
- **Archived and rename edge cases.** An archive after intake reports `repository_archived` from the baseline but `repository_inaccessible` from the publisher; a rename is reported as `repository_identity_changed` by the baseline read, but the publisher's by-name read sees a redirect and ends terminal with `provider_response_unexpected`. Redirects are never followed.
- The built-in profile id is bound to its content: changing the standard profile makes in-flight attempts fail closed with `profile_version_unknown_rerun_the_story`.

## Local verification procedure

```bash
uv run python -c "from ai_code_change_agent.core.config import Settings; print(Settings().github_configured)"
uv run ai-code-change github verify            # read-only, per owner: login, expiry, accessible repositories (same as `make github-verify`)
uv run ai-code-change --json github verify     # one JSON document ({"owners": {...}} with GITHUB_PAT_TOKENS)
```

`github verify` issues GET requests only and never prints a token. With `GITHUB_PAT_TOKENS` it checks every owner's token and prints how many listed repositories belong to that owner (none may mean the token still awaits organisation approval). It exits 0 when every token is valid and 1 with a fixed code (per owner) (`github_token_invalid`, `github_access_forbidden`, `provider_*`) otherwise. It does not prove a repository is selectable for a Story: `make run-story ISSUE=... DRY_RUN=1` runs the worker's own live check. GitHub lists every public repository a fine-grained token can read, and its `permissions` object is the user's role, so neither proves the token's repository selection or write grants.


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
- **Retries exhausted.** After `JOB_MAX_ATTEMPTS` attempts, the Story fails with `github_rate_limited`. The Jira note says when the limit resets.
- **No thundering herd, per owner.** A rate limit closes a gate for that credential (one per owner) until the reset. No other job sends a request into it with the same token; other owners' requests are not held.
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
