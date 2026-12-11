# ADR-023: The Jira Summary's keywords select repositories through a mapping table

> 2026-12-10: the review command is now `/revise <feedback>`, and accepted repository languages come from the execution adapters (no setting).

Status: accepted (2026-12-10). Supersedes the repository selection of [ADR-021](ADR-021-owner-scoped-credentials-and-jira-field-repository-selection.md) (the Jira multi-select field). ADR-021's owner-scoped credentials and all-or-nothing preflight stand. Related: [ADR-019](ADR-019-live-pat-repository-resolution.md) (live authorisation), [ADR-020](ADR-020-repository-registry-removed.md) (repository registry removed).

> Superseded 2026-12-10: `CODE_CHANGE_DELIVERY_ENABLED`, `GITHUB_PR_CREATE_ENABLED` and `JIRA_REPORTING_ENABLED` were removed. Configured means on: GitHub credentials open draft pull requests, Jira REST posts the outcome comment. The commit identity is now always required by the worker.

## Context

ADR-021 made a Jira multi-select field the only repository selection. Every site needed a custom field, a Jira administrator had to add one option per repository, and the option value had to be the exact `owner/repo`. A Story author could not say what each repository is for.

## Decision

- **Only the Summary's leading declaration selects repositories:** `[keyword] Title` or `[keyword-a, keyword-b] Title` (`domain/repositories/declaration.py`). Brackets later in the Summary are task text. The description never selects a repository, and there is no default. The Jira repository field and `JIRA_REPOSITORY_FIELD` are removed.
- **A DynamoDB table maps keywords to repositories** (partition key `keyword`; `repository`, `role`, `description`, `enabled`), maintained with `ai-code-change mappings list|add|update|enable|disable`. Several keywords may name one repository; it runs once. Any unknown, disabled or invalid keyword refuses the whole Story.
- **The worker only reads the table** (consistent `BatchGetItem`, 100 keys per request, `UnprocessedKeys` retried with bounded jittered backoff). The webhook Lambda needs no access.
- **A resolution snapshot is stored once** on the request item (`repository_resolution`), after every repository passed the live check. Retries reuse it, so a later edit of the Summary or the table affects only unresolved jobs. Authorisation is still checked live on every run.
- **Role and description reach the agent as untrusted context**, never as permission. In a multi-repository run the agent also sees what the other repositories are for.
- **Multi-repository execution is unchanged** (ADR-013): the same coordinator, one workspace, branch and draft PR per repository. `/acca revise` remains unsupported for multi-repository issues (ADR-022).

Two settings arrive with the same change:

- `GIT_COMMIT_IDENTITY_NAME` and `GIT_COMMIT_IDENTITY_EMAIL` are the author and committer of every commit. The worker requires both when `GITHUB_PR_CREATE_ENABLED=true`; there is no default identity.
- Classic `ghp_` tokens are accepted (owner decision, 2026-12-10); there is no switch to refuse them. They need the `repo` scope (`public_repo` is enough for a public repository), and one classic token may serve several owners.

## Relation to ADR-020

ADR-020 removed a repository registry that took part in authorisation. The mapping table is not that registry: it only turns a keyword into a name. It grants nothing, stores no credential and no execution profile. The owner's token still decides, live, whether ACCA may touch the repository.

## Consequences

- Whoever can write the mapping table can point a keyword at any repository the configured tokens reach. Give write access to operators only.
- With fine-grained tokens, the token's repository selection still bounds what a mapping can reach. **With classic tokens it does not:** a classic token reaches every repository its user can, so the mapping table, and who can write it, becomes the practical boundary. Fine-grained tokens remain recommended.
- Existing Stories that rely on the Jira field no longer start (`repository_declaration_missing`). Create the mappings, then file a new Story with a declaration.
- The commit identity is part of the commit hash. Changing it while a delivery is being retried causes `branch_conflict`; drain jobs first.
- The worker needs the mapping table to exist at start-up, and IAM `dynamodb:BatchGetItem` and `dynamodb:DescribeTable` on it. Operators need `PutItem`, `UpdateItem`, `Scan` and `BatchGetItem`.
