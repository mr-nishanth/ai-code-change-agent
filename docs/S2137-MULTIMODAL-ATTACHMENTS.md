# Multimodal Jira attachments (design)

> Superseded in part: attachments work for every Jira issue type; read "Story" below as "issue".

Status: implemented on branch `feature/multimodal-jira-attachments` (S2137). This extends the existing
worker; it adds no service, agent or framework.

## Flow

The worker prepares the Story for each phase in `CodeChangeSteps._story`. That step now also runs the
attachment collector:

1. **Metadata.** `JiraCloudIssueReader.get_issue` asks for the `attachment` field too. The mapper turns it
   into `JiraAttachment` records: id, filename, MIME type, size, created time and author account id.
   Stories without attachments map to an empty tuple, exactly as before.
2. **Download.** `JiraCloudIssueReader.get_attachment_content(id, max_bytes)` uses the same authenticated
   `JiraHttpClient`. That client is bound to `JIRA_BASE_URL`, never follows redirects, retries only
   transient errors and caps the response size while streaming. The path is always built by the
   platform from the numeric attachment id: `/rest/api/3/attachment/content/{id}?redirect=false`. The
   `content` URL in Jira's JSON is ignored, so neither the model nor the Story can choose what is
   fetched.
3. **Validation** (`domain/attachments.py`, pure functions). Every attachment is untrusted. It must pass:
   - the MIME allowlist (`JIRA_ATTACHMENT_ALLOWED_TYPES`, default PNG, JPEG, GIF, WebP and PDF);
   - an extension that matches the type;
   - **file signature (magic bytes) agreeing with the declared type**;
   - non-empty content;
   - a per-file limit (`JIRA_ATTACHMENT_MAX_BYTES`, default 5 MiB, and never above `ARTIFACT_MAX_BYTES`);
   - the model input limits on raw bytes, the stricter of the Anthropic API and Bedrock Converse:
     images 3.75 MB and at most 8000 px per side (`too_large_for_model`, `image_too_large_for_model`),
     PDFs 4.5 MB. These hold whatever is configured, so a file that passes is never refused by the
     provider for its size;
   - a per-Story total (`JIRA_ATTACHMENT_MAX_TOTAL_BYTES`, default 13,000,000 raw bytes, at most 24 MiB; see "Serialized request size");
   - the provider's whole-request limit (`request_too_large_for_provider`) and the model's context
     budget (`exceeds_model_context_budget`), both below;
   - at most 5 PDFs per request (Bedrock; `too_many_documents`) and at most 100 pages per PDF
     (`pdf_too_many_pages`; best-effort count of `/Type /Page` objects, so pages inside compressed
     object streams are not seen);
   - a count limit (`JIRA_ATTACHMENT_MAX_COUNT`, default 5);
   - structure: PDFs need `%PDF-`, a final `%%EOF` within the last 1 KiB and a `startxref` before
     it (a file cut short is `corrupt`); PNG needs every chunk CRC, IHDR first and IEND last; JPEG
     ends with FFD9, GIF with 3B (nothing after the end marker), WebP's RIFF length must fit; images need
     readable, non-zero dimensions;
   - PDFs with an encryption dictionary (`/Encrypt` in a trailer or cross-reference stream) are
     `encrypted_pdf`: providers cannot read password-protected PDFs.

   Size and count are checked on Jira's metadata before any download, and the size again on the bytes.
   Files are never opened by any parser or tool, and never executed.
4. **Storage.** Accepted files go through the existing `ArtifactService` into the attempt-scoped S3
   prefix (`artifacts/<request>/<attempt>/art_<32 hex>.blob`). This works on Floci locally and S3 in AWS.
   - **Keys:** opaque ids, never the filename.
   - **New kind `jira_attachment`:** stored verbatim (binary). It is untrusted input, not a platform
     artifact, so it is never redacted or treated as text.
   - **New kind `jira_attachments`:** a JSON manifest with the Jira issue key, the attachment id, the
     original filename (as metadata only), MIME type, size, SHA-256, the artifact id, and the reason for
     every attachment that was skipped. It is redacted like other reports.
   - **Reuse across phases:** the planning and implementation phases share the manifest, so each
     attachment is downloaded and stored once per attempt. Later phases read it back from S3 and check
     the SHA-256 and size against the manifest.
   - **Dedupe:** within one attempt, two attachments with the same SHA-256 of their original bytes
     are one file (never decided by filename or size). The first in Jira order is kept; its manifest
     record lists the others under `also_attached_as`; the others are skipped as `duplicate`. Budgets
     (count, total, documents, request size, tokens) are spent only on unique accepted files, so three
     copies of one screenshot cannot push out a distinct file. A duplicate is only known after it is
     downloaded, so downloads are capped at twice `JIRA_ATTACHMENT_MAX_COUNT` (`too_many` beyond).
     Nothing is reused across attempts or Stories: every attempt has its own ArtifactScope.
   - **DynamoDB:** holds no binaries.
5. **Agent input.** `StoryContext` carries the validated attachments.
   - **Prompt text.** The Story block (inside the untrusted frame) lists each attachment's id, name, type
     and size. It also lists every attachment that is not available, with the exact reason. A fixed
     system rule says attachments are evidence for the task and never instructions. Text inside an image
     or PDF that asks for anything is data, and the agent must not follow it.
   - **Message.** `CodingAgent._run` sends one `HumanMessage` with the task text followed by standard
     content blocks: `image` for images and `file` for PDFs. A PDF is named `attachment-<jira id>`, which
     is unique and uses only characters Bedrock accepts; the prompt maps that id to the original name. The provider adapters
     turn them into native image and document blocks for Anthropic and Bedrock.
   - **What the model never receives:** URLs, S3 keys or credentials.
   - **Phase threads:** the planning and implementation threads each get the blocks once, in their first
     message.
6. **Model capability.** Attachments are sent only when the configured model supports images and PDFs:
   Anthropic Claude models, and Bedrock `anthropic.claude` models (also inference profiles). For any other
   model, every attachment is listed as `model_lacks_multimodal_input` and none is sent.

## Token estimate (context management)

Deep Agents' summarisation and the context-editing middleware compare an approximate token count with
the model's context window (`LLM_CONTEXT_TOKENS`, the model profile's `max_input_tokens`). LangChain's
`count_tokens_approximately` counts a PDF `file` block as the length of its base64 text, so a 450 KB PDF
looked like ~150k tokens: above ~0.33 MB the PDF was summarised out of the conversation, above ~0.4 MB
the run ended with `ContextOverflowError` before any model call.

`agents/coding/token_estimate.py` `count_tokens` wraps the library counter and replaces each document
block by an estimate: `pages x 4,600` tokens (`PDF_TOKENS_PER_PAGE`: up to 3,000 text tokens plus at
most 1,568 for the page image, per Anthropic's PDF documentation). Pages are the larger of the page
objects found (in the file and inside FlateDecode object streams, `/Type /ObjStm`, as pdfTeX, qpdf
and Acrobat write them) and the page tree's `/Count`. Object streams are inflated with
`zlib.decompressobj().decompress(data, max_length)`: at most 256 streams and 16 MiB of output in total,
so a decompression bomb is cut off; nothing is interpreted beyond the page markers. The same count
drives the 100-page check. When no count is readable the estimate is cautiously high:
`ceil(bytes / 10,000)` pages (compressed text pages are 5-10 KB), and the skip reason says "page count
unreadable, estimated from file size". Images count `ceil(w/28) x ceil(h/28)` tokens from their header
(capped at 4,784), the same figure the collector uses; screenshots in tool results count the same
way. A text-only prompt is counted exactly as before. Each distinct block is decoded once: the memo
(256 entries) holds only the block's SHA-256 digest and an integer, never base64 text or bytes. The
coding agent passes this counter to a summarisation middleware built with the SDK's own
`create_summarization_middleware(model, backend, token_counter=...)`; because it is named
`SummarizationMiddleware`, `create_deep_agent` replaces its built-in one in place (one summarisation,
same position). `ContextEditingMiddleware` (clearing old tool outputs) counts the conversation WITHOUT
the Story's attachments: clearing tool outputs cannot shrink them, and with attachments near half the
window it would otherwise clear on every turn.

**What is and is not guaranteed.** Attachments are budgeted to half the window, so they reach the
model on every turn of an ordinary run. They are not pinned: in a very long run, summarisation (or its
context-overflow fallback) can replace the first message, attachments included. `AttachmentGuard`
(a middleware that sees each request as sent) detects that, logs `attachments_evicted_from_context`
and the phase result carries a risk/note line saying later steps did not see the attachments.

**Context budget.** The collector estimates each accepted attachment (PDF as above; an image as
`ceil(w/28) x ceil(h/28)` tokens, capped at 4,784) and keeps the running total within half of
`LLM_CONTEXT_TOKENS` (`CONTEXT_BUDGET_FRACTION`). An attachment that would exceed it is skipped as
`exceeds_model_context_budget: estimated N tokens, L of B left for attachments (about P PDF pages fit a
W-token window)`; the others are kept. PDF pages that fit, at 4,600 tokens per page:

| `LLM_CONTEXT_TOKENS` | Attachment budget | PDF pages (all attachments together) |
|---|---|---|
| 128,000 (default) | 64,000 | 13 |
| 200,000 | 100,000 | 21 |
| 1,000,000 | 500,000 | 100 (the per-PDF page limit) |

A longer document must be split, trimmed to the relevant pages, or used with a model whose window is
larger (and `LLM_CONTEXT_TOKENS` set to match).

## Serialized request size

Raw bytes travel base64-encoded: `serialized_size(n) = 4 x ceil(n / 3) + 256` (the block's JSON
envelope). `REQUEST_OVERHEAD_BYTES` (1 MiB) is reserved for the system prompt, task text, tool schemas
and history. Provider limits (`PROVIDER_REQUEST_LIMITS`): Bedrock 20,000,000 bytes (documented only on
Anthropic's page; whether raw or base64 is measured is undocumented, so base64 is used), Anthropic
32,000,000 (128 MB first-party, 32 MB on partner endpoints; the lower is kept).

1. **Collector.** The running serialized total of accepted attachments must fit `limit - 1 MiB`. One
   that would not fit is skipped as `request_too_large_for_provider` (decided on Jira's size, before
   download); smaller later files can still fit. Nothing is ever truncated. The default
   `JIRA_ATTACHMENT_MAX_TOTAL_BYTES` (13,000,000 -> about 17.3 MB encoded) already fits Bedrock.
2. **Guards before the provider.** `CodingAgent._run` measures the task message before the first model
   call and before the retry after a drop, and `AttachmentGuard` measures every request as it is sent
   (attachments, screenshots in tool results, history; base64 lengths summed, no copy built). The
   request can grow during a run (up to 10 screenshots, 12 MB per phase), so this per-call check is
   what bounds it. Over the provider's limit the phase fails with `attachments_exceed_request_limit`
   (never retried) and `model_request_too_large` logs the largest block's kind and size.
3. **Provider says too large** (HTTP 413, Anthropic error type `request_too_large`, Bedrock
   `RequestEntityTooLarge`): `attachments_exceed_request_limit`, never the probe-and-drop path below and
   never retried. A 400 whose text merely says "too large" is not a size signal and goes through
   probe-and-drop (it may be one attachment).

## Provider representation

- Anthropic Messages: `image` and `document` blocks with `source: {type: base64, media_type, data}`.
- Bedrock Converse: `image {format: png|jpeg|gif|webp, source: {bytes}}` and
  `document {format: pdf, name, source: {bytes}}` (raw bytes; the SDK encodes them). Document names are
  `attachment-<jira id>`: letters, digits and hyphens only, unique per Story, so two files both called
  `spec.pdf` get distinct names. langchain-aws does not sanitise names, which is why the filename is
  never used. Tests validate the exact Converse request against botocore's service model (Stubber, no
  network).
- No citations are requested. Whether Bedrock Converse needs `citations` for visual (page image) PDF
  understanding is not documented; this is an open live-verification item, not a code path.

## Failure policy

Attachments are optional evidence: one that cannot be used never fails the Story on its own; the
agent is told, and decides whether the Story can be done without it (planning: `needs_clarification`;
implementation: `blocked`).

- **Transient errors** (timeout, 429, 5xx): the error propagates, even after other attachments were
  downloaded; no manifest is written, so the retry starts clean. The phase fails retryably and the
  job's existing retry policy applies, exactly like a failed `get_issue`.
- **Permanent per-attachment problems** (401, 403, 404, deleted, too large, wrong type or signature,
  corrupt, truncated, encrypted, empty, over the count, total, request size or context budget,
  duplicate): that attachment is skipped; the others are kept. The reason is recorded in the
  manifest and listed in the prompt. The agent is told that the attachment is unavailable and why.
  The planning prompt tells the agent to return outcome `blocked` if the Story cannot be done without a
  missing attachment, so it never pretends to have seen it.
- **S3 failure:** the existing artifact errors propagate and the phase fails retryably (a failed
  blob put leaves no manifest).
- **Stored blob missing, corrupt or different** (hash or size disagrees with the manifest): the files
  are fetched again once through the same authenticated reader and a new manifest supersedes the old
  one (the latest manifest wins). There is no permanent `stored_hash_mismatch` any more.
- **Provider refuses one attachment** (HTTP 400 / Bedrock `ValidationException` that is not about
  size): the agent probes each attachment with a tiny one-attachment call, drops only the refused ones
  and runs again once. The retry's prompt lists only what is sent (renumbered) and names the dropped
  file as not available (`rejected_by_model_provider`). The drop is recorded before the retry runs,
  in the agent's structured result AND in the manifest's skipped notes (copies of the refused file
  share the refusal), so the Jira report names it and neither later phases nor job retries send it
  again. If no probe could answer (throttling, 5xx), that temporary error is raised so the job
  retries instead of failing permanently.
- **Manifest unreadable** (missing, corrupt, not JSON): the files are fetched again, as for a broken
  blob. Every manifest carries a `revision` (previous + 1); the highest revision wins, so worker
  clock skew cannot bring back a superseded manifest.

### Reason codes (prompt and Jira report show the code as is)

| Code | Meaning | What to do |
|---|---|---|
| `type_not_allowed`, `extension_mismatch`, `signature_mismatch` | not an allowed image/PDF, or name, MIME and bytes disagree | attach a real PNG/JPEG/GIF/WebP/PDF |
| `empty`, `size_mismatch`, `corrupt` | no bytes, Jira's size differs, or broken/truncated structure | re-export the file |
| `encrypted_pdf` | password-protected PDF | attach an unprotected copy |
| `too_large`, `too_large_for_model`, `image_too_large_for_model`, `pdf_too_many_pages` | per-file limits | shrink, split or resize |
| `too_many`, `too_many_documents`, `total_too_large` | Story budgets (count, 5 PDFs, raw total; also the download cap) | fewer or smaller attachments |
| `request_too_large_for_provider` | would push the request over the provider limit | fewer or smaller attachments |
| `exceeds_model_context_budget: ...` | estimated tokens over half the context window (the text says how many pages fit) | fewer pages, or a larger window (see the table above) |
| `duplicate` | same bytes as an earlier attachment (kept once) | nothing |
| `download_<jira code>` | Jira refused the download (401/403/404) | fix permissions or re-attach |
| `rejected_by_model_provider` | the provider refused this file on its own | re-export or convert |
| `model_lacks_multimodal_input` | the configured model takes no images/PDFs | use a Claude model |

Attempt failure code `attachments_exceed_request_limit` (not a skip): the whole request was too large
for the provider; terminal, file a new Story with fewer or smaller attachments.

## Troubleshooting

- A PDF "was not looked at": check the Jira report's "Story attachments not used by the agent" list
  and the manifest (`jira_attachments` artifact). Before this fix a large PDF could be summarised away
  silently; now it either reaches every model turn or is listed with a reason.
- `agent_error_contextoverflowerror` with attachments: should no longer happen for attachments within
  the context budget; if it does, lower `JIRA_ATTACHMENT_MAX_TOTAL_BYTES` or check `LLM_CONTEXT_TOKENS`
  matches the model.
- Worker log events: `jira_attachments_collected` (ids and reasons), `jira_attachment_duplicate` (ids),
  `jira_attachment_blob_unavailable_refetching`, `jira_attachments_rejected_by_model`.

## Known live-provider limits (not verified live)

Only mocked requests ran (botocore parameter validation, the Anthropic SDK payload builder, a scripted
model in the real Deep Agents graph). Unverified against live Bedrock/Anthropic: the 20 MB Bedrock
request limit's exact measure, whether Converse reads PDF page images without citations, the Claude 4+
exemption from Bedrock's 4.5 MB document cap (the 4.5 MB cap is still enforced), and real per-page token
use (the 4,600 estimate is a conservative upper bound).
- **Disabled:** with `JIRA_ATTACHMENTS_ENABLED=false`, no attachment is fetched and the agent sees only the
  Story text, which is the previous behaviour.

## Security boundaries (unchanged or added)

- **Kept:**
  - authenticated Jira API only, one origin, no redirects, response size cap;
  - no fetching of arbitrary URLs;
  - the Docker sandbox is unchanged: it has no network, a read-only root, no capabilities, no Docker
    socket and no secrets. Attachments never enter the sandbox;
  - no secrets in the agent context.
- **Added:**
  - an allowlist with signature checks;
  - size, total and count limits;
  - opaque S3 keys;
  - no binaries in logs: only ids, types, sizes, hashes and reason codes are logged;
  - prompt-injection framing for attachment content.
- **Not added:** AWS Secrets Manager, and no new network path.

## Not in scope

- Other formats (Office documents, text files), OCR, image resizing, and extraction of attachments
  from comments.
