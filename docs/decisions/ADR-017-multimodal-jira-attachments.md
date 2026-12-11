# ADR-017: Jira Story attachments as multimodal agent input

> 2026-12-10: the `ACCA_` prefix was dropped from every environment variable; the AWS region and endpoint are `APP_AWS_REGION` and `APP_AWS_ENDPOINT_URL`.

Status: accepted (2026-12-01, milestone S2137). Design and limits:
[S2137-MULTIMODAL-ATTACHMENTS.md](../S2137-MULTIMODAL-ATTACHMENTS.md).

## Context

Stories often point at a screenshot or a PDF ("see the attached layout"). The coding agent used to get
the Story text only, so it could not see what the Story referred to. The configured Claude models,
on the Anthropic API and on Bedrock, accept images and PDFs as message content.

## Decision

- **Extension, not a new service.** The worker's existing Story preparation (`CodeChangeSteps._story`)
  gains an `AttachmentCollector` (`application/attachments/collector.py`). It adds no microservice, no
  second agent and no new framework.
- **Download by id only.** The download goes through the existing authenticated, single-origin,
  no-redirect `JiraHttpClient`:
  `GET /rest/api/3/attachment/content/{id}?redirect=false`, with the size capped while streaming.
  The `content` URL in Jira's JSON is never used.
- **Validation is untrusted-input handling** (`domain/attachments.py`). It covers the MIME allowlist
  (PNG, JPEG, GIF, WebP, PDF; configurable), the extension, file signature (magic bytes), a light
  structure check, and size, total and count limits. Files are never parsed further or executed.
- **Storage reuses the artifact store** (S3, Floci locally).
  - Kind `jira_attachment` (verbatim bytes, a new third policy next to refuse and redact).
  - Kind `jira_attachments` (a redacted JSON manifest with ids, hashes, original names and skip reasons).
  - Object keys are opaque, attempt-scoped and hash-verified on read. Each file is downloaded once per
    attempt, and later phases reuse the manifest.
- **Agent input** is the task text followed by LangChain standard `image` and `file` content blocks.
  The provider adapters turn them into native image and document blocks. The Story block lists every
  attachment, and every unavailable one with its reason, inside the untrusted-data frame. A system
  rule says attachments are evidence, never instructions, and that the agent must not guess the
  content of an unavailable attachment.
- **Model check.** Attachments are sent only to models that accept them: Claude on Anthropic, and
  `anthropic.claude` on Bedrock. Otherwise every attachment is listed as not available.
- **Failure policy.**
  - Transient Jira or S3 errors fail the phase and the job retries.
  - Permanent per-attachment problems skip that file with a stated reason.
  - `JIRA_ATTACHMENTS_ENABLED=false` restores text-only behaviour.

## Consequences

- **Agent input:** the agent can use screenshots and specification PDFs.
- **Cost:** image and PDF tokens count against the existing per-phase and campaign budgets.
  (Note, 2026-12-10: the campaign budget was removed; the per-phase budget and call caps remain.)
- **Phase threads:** each phase thread carries the blocks once, in its first message.
- **Sandbox unchanged:** attachments never enter the Docker sandbox. Its isolation (no network,
  read-only root, no capabilities, no socket, no secrets) is unchanged.
- **Checkpoints:** they contain the messages, so attachment bytes are stored in the LangGraph
  checkpoint (offloaded to S3 above the size threshold) and expire with `ACCA_CHECKPOINT_TTL_DAYS`.
  (Superseded: the coding agent now runs with no checkpointer, so attachment bytes are not in checkpoints.)
- **Package boundary:** the Jira package stays read-only (an architecture test). The collector, which
  writes artifacts, lives outside `application/jira`.

## Alternatives rejected

- **A separate attachment-processing service:** more moving parts for one bounded step.
- **A dedicated image-analysis agent:** duplicates the coding agent's reasoning, and its summary would
  be lossy.
- **Letting the model fetch Jira URLs:** this means arbitrary fetching with credentials. It is refused.
- **OCR or text extraction from PDFs:** the models read PDFs natively, and an extractor would be new
  parsing attack surface.
