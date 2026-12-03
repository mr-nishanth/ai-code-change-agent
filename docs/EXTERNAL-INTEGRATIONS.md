# External integrations

| Integration | Used for | Configuration | Verified |
|---|---|---|---|
| Jira Cloud | Story intake (signed webhook), Story reads (including image/PDF attachments by id, `GET /rest/api/3/attachment/content/{id}?redirect=false`), one outcome comment per Story or report round | `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` [secret], `JIRA_WEBHOOK_SECRET` [secret], `JIRA_PROJECT_KEYS`, `JIRA_REPORTING_ENABLED`, `JIRA_REPOSITORY_FIELD` (the "Target Repositories" multi-select; the only repository selection) | Live: KAN-7, KAN-8, KAN-9 |
| GitHub (fine-grained PATs, one per owner) | Live repository authorisation (each owner's token's selected repositories, all or nothing per Story), repository identity, pinned baselines, draft PR delivery (create-only, never merge) | `GITHUB_PAT_TOKENS` (legacy `GITHUB_PAT_TOKEN` + `GITHUB_PAT_TOKEN_OWNER`), `CODE_CHANGE_DELIVERY_ENABLED`, `GITHUB_PR_CREATE_ENABLED` | Live: draft PRs on four repositories |
| Anthropic Claude API | LLM for local development and tests; worker-side documentation search | `LLM_PROVIDER=anthropic`, `LLM_MODEL`, `ANTHROPIC_API_KEY` [secret] | Live with claude-haiku-5-5 |
| AWS Bedrock | LLM for staging and production (required there); locally through the Floci Bedrock Runtime proxy | `LLM_PROVIDER=bedrock`, `LLM_MODEL`, `BEDROCK_REGION`, AWS credential chain; locally `ACCA_BEDROCK_ENDPOINT_URL` | Floci proxy: fake-upstream tests and a 5-call canary (2026-11-27); real Bedrock not yet |
| PyPI (`DEPENDENCY_INDEX_URL`) | Hash-locked wheels for dependency bundles (resolver container only); behind TLS inspection the resolver trusts your root CA | `DEPENDENCY_*`, optional `ACCA_CORPORATE_CA_FILE` ([GETTING-STARTED.md](GETTING-STARTED.md#corporate-ca-and-tls-inspection-netskope-and-similar)) | Live: one bundle |
| Documentation sites | `search_docs` / `fetch_reference`, run in the worker | `config/reference_sources.yaml`, `REFERENCE_*` | Search live; fetch mock-tested |
| Docker | Sandboxes and validation containers (offline, hardened) | `WORKSPACE_*` | Docker integration tests |
| Websites named by a Story (optional, off by default) | Disposable Playwright browser behind a policy proxy: read-only browsing, one narrow login, screenshots the model can see, evidence artifacts ([ADR-018](decisions/ADR-018-browser-credentials-login-and-screenshot-evidence.md), [S2138](S2138-DYNAMIC-BROWSER-ARCHITECTURE.md)) | `BROWSER_*`, `BROWSER_CREDENTIALS_FILE` | Real-Docker browser tests; no real site, no real Story yet |
| AWS DynamoDB, SQS, S3 (locally Floci) | All state, job state and delivery, checkpoints, cost ledger, artifacts ([ADR-015](decisions/ADR-015-dynamodb-sqs-s3-persistence.md)) | `ACCA_*` ([CONFIGURATION.md](CONFIGURATION.md#aws-services-dynamodb-sqs-s3)) | Floci integration tests; real AWS not yet |
| LangSmith (optional) | Tracing (off by default) | `LANGSMITH_*` | Configuration tests |

Variable names and defaults: [CONFIGURATION.md](CONFIGURATION.md). Approval and delivery rules: [architecture/HLD.md](architecture/HLD.md#61-approval-gates). STS caller identity is attribution, not authorisation: [SECURITY.md](SECURITY.md).

Setup guides: [SETUP-GITHUB-PAT.md](SETUP-GITHUB-PAT.md) and [SETUP-JIRA-WEBHOOK.md](SETUP-JIRA-WEBHOOK.md).
