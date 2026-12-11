# ADR-019: Live PAT repository resolution

> 2026-12-10: superseded in part. One token, `APP_GITHUB_TOKEN`, is used for every repository; the per-owner tokens and the `GITHUB_PAT_*` settings were removed.

Status: accepted (2026-12-02), amended by [ADR-021](ADR-021-owner-scoped-credentials-and-jira-field-repository-selection.md) (2026-12-03): repositories come only from the Jira field `JIRA_REPOSITORY_FIELD` (no `Repository:` lines), and the authority is the token **of the repository's owner** (`GITHUB_PAT_TOKENS`), checked all or nothing before anything starts; codes `github_authentication_failed` and `github_repository_inaccessible` are now `github_credential_invalid` and `repository_not_accessible`. Builds on ADR-013 (multi-repository) and ADR-015 (persistence); ADR-020 removed the registry. [ADR-023](ADR-023-summary-keyword-repository-mapping.md) (2026-12-10) later replaced the Jira field with Summary keywords.
Details: [GETTING-STARTED.md](../GETTING-STARTED.md#naming-the-repository-in-a-story),
[SETUP-GITHUB-PAT.md](../SETUP-GITHUB-PAT.md), [SECURITY.md](../SECURITY.md).

## Context

Onboarding a repository needed the PAT grant and a separate repository entry (state, project mapping, profile): two
sources of truth that drifted, and a command per repository. The PAT's "Only select repositories" list is already the
boundary GitHub enforces.

## Decision

- *Superseded by ADR-021: repositories now come only from the `JIRA_REPOSITORY_FIELD` multi-select; the text below is historical.* **A Story names exactly one repository** (the multi-repository format, ADR-013, names several, each checked the same way): `Repository: owner/repo` (or `Repo:`), or the `JIRA_REPOSITORY_FIELD` value.
  A pure extractor refuses URLs, clone/SSH forms, `.git`, bad characters and several distinct repositories
  (`repository_reference_invalid`, `repository_selection_ambiguous`, `repository_selection_required`). No model, no
  project-mapping fallback, no default repository.
- **The PAT is the authority** (*amended by ADR-021: the token of the repository's owner; the codes below are now
  `repository_not_accessible` and `github_credential_invalid`; a public repository must also be in the token's grant
  list*). Intake reads `GET /repos/{owner}/{repo}`; a repository not selected answers 404
  (`github_repository_inaccessible`). Other codes: `github_authentication_failed`, `github_access_denied`,
  `github_rate_limited` and `github_unavailable` (both retried, provider wait honoured), `repository_profile_unsupported`
  (archived or non-Python).
- **The authorised target is stored** on the request and attempt (and on each multi-repository child) (provider, canonical owner/name, immutable GitHub id,
  default branch, time). `repository_id` is a uuid5 of the GitHub id, so keys, approval seals and the ledger keep working.
  Retries re-check live and keep the stored identity (`repository_identity_changed` if the id differs). The token is never stored.
- **Re-checked** at each baseline read (by id), before the first push and immediately before `POST pulls`
  (`repository_operation_not_authorized`). Write permission is never probed: a refused write is
  `github_required_permission_missing` naming Contents or Pull requests.
- **Built-in default Python profile** for every repository; its version id is bound to its content. The agent and its tools receive no repository argument.
- **Still no static allowlist:** the PAT selection is the dynamic authority. **No Jira-project guard** beyond the webhook's
  `JIRA_PROJECT_KEYS` (owner decision, recorded as a limitation).

## Consequences

- Granting a repository to the PAT is the whole onboarding step; nothing is registered, mapped or enabled.
- An attempt without a stored target fails closed (`repository_target_missing`).
- Any Story author in an accepted project can name any repository the PAT reaches: keep the selection minimal.
- Python-only; there are no per-repository profiles. Changing the built-in profile fails in-flight attempts closed
  (`profile_version_unknown_rerun_the_story`).
- Archive and rename after intake are terminal; the by-name publisher read does not follow redirects.
