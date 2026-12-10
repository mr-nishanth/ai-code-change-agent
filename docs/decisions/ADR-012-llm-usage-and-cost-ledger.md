# ADR-012: LLM usage and cost ledger

Status: accepted (2026-11-25). Storage amended by [ADR-015](ADR-015-dynamodb-sqs-s3-persistence.md): each call is a DynamoDB item in the application table (`persistence/dynamodb/usage_store.py`), not a relational row. The name `llm_usage_records` below is the original decision and is not a current table.

## Context

The owner needs the actual Anthropic API cost of each Jira task, of each attempt and of each worker session. That cost must survive restarts and must not be estimated.

## Decision

- **Capture:** a LangChain callback handler is attached to every coding-agent phase run, through a factory injected into `CodingAgent`. It reads the provider-reported usage of every chat-model call.
- **Pricing:** one versioned price table (`application/costs/pricing.py`, overridable with `LLM_PRICING_FILE`).
- **Storage (original wording, superseded by ADR-015):** each call becomes one append-only record. The original name was `llm_usage_records`. Current storage is DynamoDB usage items. There is no SQL table.
  - The call id and the provider message id are unique, so a replay is not counted twice.
  - Missing usage is stored without a token count and reported as unknown, never as zero.
- **Reports:** the worker prints task reports and a session summary, recomputed from those DynamoDB items. The CLI worker prints the session summary before it shuts down its executor (`cli/operations.py`).
- **Scope:**
  - No new agent, service, queue or model router.
  - The agent package stays free of persistence imports: it only receives callbacks.

## Consequences

- **Gaps:** a call that the Anthropic SDK retries internally can be billed without being recorded (see docs/LLM-COST-TRACKING.md).
- **Escalation to Sonnet is deferred:** Haiku 5.5 completed the work. If escalation is added later, the ledger already prices Sonnet 5.5 and records the model per call.
  (Note, 2026-12-10: an optional `LLM_FALLBACK_MODEL` was added for provider failures only; it is not escalation.)
