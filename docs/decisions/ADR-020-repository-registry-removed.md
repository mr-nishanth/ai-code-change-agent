# ADR-020: Repository registry removed

Status: accepted (2026-12-03). Completes ADR-019.

## Context

After ADR-019 the PAT's selected repositories authorised every Story, including multi-repository ones. The registry
(repositories, aliases, locators, profile versions, Jira project mappings, audit events, the `repositories` CLI) was
no longer the authority anywhere, but it was still code, keys, tests and documentation to maintain. The project is in
development, so there is nothing to migrate.

## Decision

- Delete the registry: its domain model, service, resolver, validation, DynamoDB store and key helpers, the
  `repositories` CLI group, the registry-backed baseline provider and `github verify --strict`.
- Keep only what the live path uses: the extractor, `LiveRepositoryResolver`, the stored `RepositoryTarget`, the
  built-in Python profile and command policy, and the derived ids (`repository_id` and `profile_version_id` are
  uuid5 values; no schema or index change).
- The baseline reader takes the target from the attempt; an attempt without one fails closed with
  `repository_target_missing`.
- No migration, no compatibility shim, no flag. Local Floci rows with the removed prefixes were deleted by hand.

## Consequences

- One source of truth (the PAT selection) and one resolution path.
- No per-repository profiles, test commands or limits; a test asserts the registry names stay out of `src`.
- `github verify` reports the token owner, expiry and the repositories it can list, nothing per registry entry.
