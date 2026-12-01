# GitHub setup (fine-grained personal access token)

The worker reaches GitHub with one **fine-grained personal access token** (PAT), `GITHUB_PAT_TOKEN`. It replaced the GitHub App on 2026-12-01; there is no App code, no App setting and no fallback. Classic tokens (`ghp_...`) are refused at startup.

## Create the token

GitHub > Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token.

| Item | Value |
|---|---|
| Resource owner | the account or organisation that owns the repositories |
| Expiration | set one (for example 90 days) and rotate before it expires |
| Repository access | **Only select repositories**: the repositories the platform may change. Granting a repository to the token is the first onboarding step; nothing in the code lists repositories |
| Repository permissions | **Metadata: Read-only**, **Contents: Read and write**, **Pull requests: Read and write**. Nothing else (no Workflows, Administration, Actions, Secrets) |
| Account permissions | none |

Why each permission is needed (GitHub REST docs, "Permissions required for fine-grained personal access tokens", checked 2026-12-01):

| Call made by ACCA | Permission |
|---|---|
| `GET /repos/{owner}/{repo}`, `GET /repositories/{id}` (identity, archived, default branch; registration) | Metadata read |
| `GET git/ref/heads/{branch}`, `GET git/commits/{sha}`, `GET git/trees/{sha}`, `GET git/blobs/{sha}`, `GET tarball/{sha}` (baseline, delivery checks) | Contents read |
| `POST git/blobs`, `POST git/trees`, `POST git/commits`, `POST git/refs` (create-only branch) | Contents write |
| `GET pulls`, `GET pulls/{number}` (duplicate-PR reconciliation, re-read) | Pull requests read |
| `POST pulls` (draft PR) | Pull requests write |

`POST git/refs` additionally needs Workflows write only for commits that touch `.github/workflows/`; ACCA refuses those paths (protected paths), so Workflows is not granted.

## Give it to the worker

- **Local development:** `GITHUB_PAT_TOKEN=github_pat_...` in `.env` (git-ignored; never commit, print or paste it). The worker and the CLI read it through `Settings` as a `SecretStr`.
- **Staging and production:** store the token in **AWS Secrets Manager** (one secret, for example `acca/<env>/github-pat`) and inject it into the **worker** process environment as `GITHUB_PAT_TOKEN` at start. The worker IAM role gets `secretsmanager:GetSecretValue` on that one secret ARN only (plus `kms:Decrypt` on its key if a customer-managed key is used). The webhook ingress never receives it. This is documentation only: no Secrets Manager integration or infrastructure exists in this repository yet (see docs/aws/AWS-DEPLOYMENT-READINESS.md).
- **Rotation:** generate a new token with the same repositories and permissions, replace the secret (or `.env` value), restart the worker, then revoke the old token.

## How the platform uses the token

1. **Headers.** Every call goes to the fixed host `https://api.github.com` with `Authorization: Bearer <token>`, `Accept: application/vnd.github+json` and `X-GitHub-Api-Version: 2022-11-28`. The token is never put in a URL, a query string, a git remote, git config, a subprocess, a log, an exception, an artifact, DynamoDB, S3, a Jira comment or a PR body, and never reaches the Docker sandbox. There is no git CLI: all Git operations are REST (Git Database API).
2. **Access check per operation.** Every baseline read and every delivery starts by re-reading the repository (`GET /repositories/{id}` or `GET /repos/{owner}/{repo}`): a repository removed from the token's selection answers 404 and is refused (`repository_inaccessible`). A 401 (invalid, expired or revoked token) fails at once with `github_token_invalid` and is not retried. Rate limits, timeouts and 5xx keep their existing handling.
3. **Baseline.** The registered default branch is pinned to one commit. The tree is read and verified, and the tarball is fetched from `codeload.github.com` without the bearer token, then verified file by file.
4. **Publishing.** Only after the final approval, and only with `CODE_CHANGE_DELIVERY_ENABLED=true` and `GITHUB_PR_CREATE_ENABLED=true`:
   - create blobs, the tree and the commit, plus the branch ref (create-only);
   - open a **draft** PR (`maintainer_can_modify: false`);
   - re-read the PR to verify it.

   Never merge, force-push or write to the default branch.

Least privilege compared with the App: a PAT cannot be down-scoped per call, so the same token serves reads and writes. The reader and the registration helper only issue GET requests (guarded by tests); writes exist only in `integrations/github/publisher.py`.

## Local verification procedure

```bash
uv run python -c "from ai_code_change_agent.core.config import Settings; print(Settings().github_configured)"
uv run ai-code-change github verify            # read-only: owner, expiry, accessible repositories, registry access (same as `make github-verify`)
uv run ai-code-change github verify --strict   # also exit 2 when an ACTIVE registry repository is not readable
uv run ai-code-change --json github verify     # one JSON document (login, expiry, repositories, registry)
uv run ai-code-change repositories register --from-provider <owner>/<repo>
```

`github verify` issues GET requests only and never prints the token. It exits 0 when the token is valid and 1 with a fixed code (`github_token_invalid`, `github_access_forbidden`, `provider_*`) otherwise; with `--strict` it exits 2 when any ACTIVE registry repository is not readable (404, 403, or moved). A registry repository that answers 3xx is reported as `moved (301)` with a hint to update its registry entry (renamed or transferred; redirects are never followed). The registry section is skipped with a message when DynamoDB is not reachable. GitHub lists every public repository a fine-grained token can read, and its `permissions` object is the user's role, so neither proves the token's repository selection or write grants. The `register` command is a read-only identity lookup plus a local DISABLED registry row with the standard profile and the access reference `secret:github-pat` (a name, never the token); add `--project <KEY> --enable` to make it usable. Repositories registered under the App keep their old `app-installation:<id>` access reference: it is an opaque label that the baseline reader and the publisher do not use, so they keep working.
