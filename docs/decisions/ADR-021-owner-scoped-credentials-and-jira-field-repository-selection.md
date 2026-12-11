# ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection

> 2026-12-10: superseded in part. One token, `APP_GITHUB_TOKEN`, is used for every repository; the per-owner tokens and the `GITHUB_PAT_*` settings were removed.

Status: accepted (2026-12-03). Amends ADR-019 (live PAT resolution) and ADR-013 (multi-repository fan-out); ADR-020 unchanged.

> **Partially superseded by [ADR-023](ADR-023-summary-keyword-repository-mapping.md) (2026-12-10).** The Jira repository field and `JIRA_REPOSITORY_FIELD` no longer exist: repositories are selected by the Jira Summary's keywords through a mapping table. Classic tokens are accepted too. The owner-scoped credentials and the all-or-nothing preflight below still apply. The text is kept as history.
Details: [SETUP-GITHUB-PAT.md](../SETUP-GITHUB-PAT.md), [SETUP-JIRA-WEBHOOK.md](../SETUP-JIRA-WEBHOOK.md),
[MULTI-REPOSITORY.md](../MULTI-REPOSITORY.md), [SECURITY.md](../SECURITY.md).

## Context

- GitHub scopes a fine-grained PAT to **one resource owner** (a user or one organisation); multi-organisation access is
  not supported. One global `GITHUB_PAT_TOKEN` therefore reached one owner only, and a cross-owner Story could not work.
- Repositories were selected from `Repository:` lines in the description and an optional Jira field. Free text is easy to
  get wrong, a field holding several repositories was refused as ambiguous, and two sources could disagree.

## Decision

- **The Jira multi-select field is the only repository selection.** `JIRA_REPOSITORY_FIELD` (for example "Target
  Repositories", `customfield_10067`) is required by the worker and validated at startup (`customfield_<number>`). Each
  selected option's `value` is a canonical `owner/repo` (option ids are ignored). One value is a single-repository run;
  several are the existing multi-repository fan-out in selection order (ties in the dependency order keep it).
  Refusals, each a fixed code: `repository_field_missing`, `repository_field_invalid_type` (not a select field),
  `repository_field_empty`, `repository_reference_invalid` (URL, other separator, empty owner/repo, invalid GitHub
  name; never repaired), `repository_reference_duplicate` (case-insensitive; original case kept). No fallback to the
  description, no default repository. The description still carries requirements and per-repository annotations
  (Role, Responsibility, Depends on, a Dependencies section); an annotation for a repository the field does not select
  is ignored.
- **One credential per owner.** `GITHUB_PAT_TOKENS` is a JSON object `{"owner": "github_pat_..."}` (secret; owner keys
  case-insensitive; each value a fine-grained PAT; one token never under two owners). The legacy `GITHUB_PAT_TOKEN`
  stays supported but is bound to exactly one owner: `GITHUB_PAT_TOKEN_OWNER`, required with it (never guessed from
  `GET /user`, whose login is the token's user, not an organisation resource owner). The same owner twice, or a
  repeated JSON key, is a startup error. Owner logins with `_` (Enterprise Managed Users) are refused. `GitHubCredentials.for_owner(owner)` returns that
  owner's token or fails with `github_owner_not_configured` **before any request**; another owner's token is never
  substituted and there is no global owner. The live check, baseline reader and publisher choose the credential by the
  stored target's owner. The rate-limit gate is per credential (a one-way digest of the header), so one owner's limit
  does not hold another. A small `CredentialProvider` protocol is the only seam.
- **All-or-nothing preflight** (`application/multirepo/preflight.py`, shared by `Coordinator.start` and
  `make run-story`; the single-repository intake runs the same resolver): for every selected repository, the owner's
  credential, `GET /repos` with it (401 `github_credential_invalid`, 404 `repository_not_accessible`: GitHub hides
  missing and not granted alike; a public repository must also be in the token's `GET /user/repos` list, read once
  per owner per job, else `repository_not_accessible`, and an unreadable list fails closed with
  `github_grant_unverifiable` (grant semantics LIVE_ENVIRONMENT_UNVERIFIED); 403 `github_access_denied` with SSO/approval advice when GitHub hints at it, which is
  heuristic), `permissions.pull` and `permissions.push` (`github_push_permission_missing`), archived and language. A
  safe record per repository (owner, visible, pull, push, code; never a secret) is logged and stored on the
  multi-repository parent. Pull-request permission is not observable without a write and is not claimed; it is
  re-checked live just before `POST pulls`. One failure refuses the whole Story before any parent child, branch,
  clone, push, PR or model call, listing every repository with owner and code through the existing Jira report.
- Unchanged: job and attempt identity, payloads (no owner, repository or credential), DynamoDB schema, concurrency,
  queue, engine and agents; live re-checks at the baseline read, first push and `POST pulls` (a token revoked mid-run
  fails the step, never a reported success).

## GitHub App (future, out of scope)

Not implemented. An App gives one installation per owner and short-lived installation tokens (JWT RS256 of at most 10
minutes, `POST /app/installations/{id}/access_tokens` for a 1-hour `ghs_` token whose format is not a fixed 40
characters), with readable installation permissions. It would be a second `CredentialProvider` behind the same
`for_owner` seam; ADR-019's "the grant is the authority" would then mean the installation's repository selection.

## Consequences

- Existing Stories that name repositories only in the description no longer start: fill the "Target Repositories"
  field and file a new Story (the refusal is `repository_field_empty` or `repository_field_missing`).
- Operators keep one token per owner, each with its own expiry and organisation approval; `github verify` checks each.
- A repository whose owner has no token is refused at intake with `github_owner_not_configured`.
