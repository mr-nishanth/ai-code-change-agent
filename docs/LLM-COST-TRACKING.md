# LLM API usage and cost tracking

Every model call made by the coding agent is captured and priced. The worker prints the cost in the terminal when an attempt finishes or crashes, and prints a session summary when it stops. The amounts are **LLM API cost only**: Docker, DynamoDB, SQS, S3, GitHub, Jira and servers are not measured (DynamoDB request units are estimated in [DYNAMODB-DATA-MODEL.md](aws/DYNAMODB-DATA-MODEL.md) section 13).

## Provider and model

| Setting | Value used for KAN-7 |
|---|---|
| `LLM_PROVIDER` | `anthropic` (`ChatAnthropic`, langchain-anthropic 1.7.12, anthropic SDK 2.14.0) |
| `LLM_MODEL` | `claude-haiku-5-5` |

On Haiku 5.5, adaptive thinking is on by default and effort defaults to `medium`. The factory sends no `thinking`, `temperature` or `top_p` parameters. Deep Agents adds Anthropic prompt caching on its own, so cache writes and cache reads appear in the usage.

**Fallback, not escalation.** `LLM_FALLBACK_MODEL` (optional, same provider) is asked only when a call to `LLM_MODEL` fails; a poor answer never switches models. Each call is recorded under the model it was sent to, so a fallback shows up in the per-stage "models used". Its cost counts against the phase budget, and it must have a price or the worker does not start. The failed call is recorded with unknown cost. Conversation summarisation always uses `LLM_MODEL`.

## Compatibility test

A local, untracked script under `var/` is run by hand; it makes real model calls. It runs the production `CodingAgent` with the configured model against a real `DockerSandbox` on a throwaway workspace:

- Planning uses the read-only sandbox and returns a structured `ImplementationPlan`.
- Implementation uses the writable sandbox, edits files, runs commands and returns a structured `ImplementationReport`.
- Every model call's usage is captured.

## Capture

- **Hook:** `application/costs/usage.py`. `UsageTracker.handlers(thread_id)` gives each agent phase run a LangChain callback handler, passed in the run config.
- **Usage source:** for each chat-model call, `on_llm_end` reads the provider's own `usage` block from `response_metadata`:
  - `input_tokens` (uncached);
  - `output_tokens`, including thinking;
  - `cache_creation` (`ephemeral_5m` / `ephemeral_1h`);
  - `cache_read_input_tokens`;
  - `inference_geo`.
- **Fallback:** if that block is missing, LangChain's normalised `usage_metadata` is used. Cache reads and writes are subtracted from its `input_tokens`, because LangChain includes them there.
- **Failed calls:** `on_llm_error` records the call with its usage marked unavailable. Its cost is unknown, never zero. The agent never streams (both chat models are built without `streaming`, and `tests/unit/test_llm_provider.py::test_the_production_chat_models_never_stream` pins this), so a failed call has no partial usage. If streaming is ever enabled, both `UsageCallbackHandler` and `BudgetGuard` must read the usage in `on_llm_error`'s `response`, de-duplicated by `run_id` through the existing `_seen` set.
- **Stage:** taken from the thread id:
  - `planning`: repository investigation and the plan;
  - `implementation`: coding, tests and the final structured report;
  - `correction`: an implementation run after failed validation.
- **Fields recorded:** call id (LangChain run id), provider message id (`msg_...`), session id, attempt id, stage, provider, model, success, the four token categories, cost, long-context flag, pricing version and timestamp.
- **Jira issue and repository:** not stored on the record. They are joined from the attempt when a report is built.

### Persistence and idempotency

- **Store:** usage items in the DynamoDB application table (`persistence/dynamodb/usage_store.py`), written once with a condition and never updated or deleted; reports query them by attempt and by issue (GSI1).
- **Unique keys:** the call id and the provider message id each have a uniqueness guard item written in the same transaction as the record. A replayed insert or a replayed response is therefore stored once.
- **Retries:**
  - A LangGraph node that really re-runs after a crash makes new provider calls. These are billed, so they are recorded.
  - Retries inside the Anthropic SDK (`LLM_MAX_RETRIES`) are not visible to the callback. Only the final response is recorded, so a retried request that was billed is missing from the totals.
- **Recording failures:** a failure to record is logged and never fails the workflow.

## Pricing

`application/costs/pricing.py` is the only place that knows a rate. It uses `PRICING_VERSION = anthropic-api-2026-11-25`, from https://platform.claude.com/docs/en/about-claude/pricing, checked on 2026-11-25.

| Model (USD / MTok) | Input | Output | 5m cache write | 1h cache write | Cache read |
|---|---:|---:|---:|---:|---:|
| claude-haiku-5-5, prompt ≤ 100K | 0.10 | 0.50 | 0.125 | 0.20 | 0.01 |
| claude-haiku-5-5, prompt > 100K | 0.50 | 2.50 | 0.625 | 1.00 | 0.05 |
| claude-sonnet-5-5 | 2.00 | 10.00 | 2.50 | 4.00 | 0.10 |

How a call is priced:

```
call_cost = input x input_rate + output x output_rate + cache_write_5m x w5 + cache_write_1h x w1 + cache_read x read
```

- The provider reports the categories without overlap, so nothing is counted twice.
- A Haiku prompt is measured as input + cache writes + cache reads. Over 100,000 tokens, every category of that request pays the long-context rate.
- `inference_geo: "us"` multiplies the cost by 1.1.
- A model without a configured price is reported as unknown cost.
- To override the rates, set `LLM_PRICING_FILE` to a JSON price list. It replaces the built-in table, so list every model you use. Format and example: [CONFIGURATION.md](CONFIGURATION.md#price-file-llm_pricing_file).

## Reports

- **When an attempt reaches a terminal state, or its run raises:** the worker prints a TASK COST REPORT with:
  - the attempt's tokens;
  - cost by stage, with the model(s) used in each stage;
  - the attempt total;
  - the task total over all attempts that have usage records.
- **When the worker stops (Ctrl-C/SIGTERM or `--once`):** it prints an EXECUTION SESSION COST SUMMARY covering every task this session spent money on, including failed ones. It shows:
  - completed, failed and other tasks;
  - total attempts;
  - per task: this session's cost and the cumulative task cost;
  - per attempt: its cost;
  - the session total.
- **Source of the numbers:** both reports are computed from the DynamoDB ledger (strongly consistent reads), so a restarted worker reports correct cumulative totals.
- **On demand:** `make costs ISSUE=KAN-7` prints the same reports (`uv run ai-code-change costs` also takes `--attempt ID` and `--session ID`).
- **Incomplete costs:** missing usage is printed as `at least $X (INCOMPLETE: n call(s) without usage)`, never as zero.

## Bedrock (staging and production)

- **Pricing:** Bedrock is partner-priced, and its model ids (`anthropic.…`, inference profiles) are not in the built-in table. Until you set `LLM_PRICING_FILE` with your Bedrock rates and model ids, Bedrock calls are reported as **unknown cost**, never $0.
- **Usage capture:** comes from LangChain's normalised `usage_metadata`, the fallback path described under Capture.

## Bedrock through Floci (local only): provider `bedrock-floci`

With `LLM_PROVIDER=bedrock` and `ACCA_BEDROCK_ENDPOINT_URL` (development and test only), `ChatBedrockConverse` talks to the Floci Bedrock Runtime, whose `proxy` backend forwards to Anthropic's OpenAI-compatible endpoint ([ADR-015](decisions/ADR-015-dynamodb-sqs-s3-persistence.md)). That is a real, paid Anthropic call.

- **Ledger label:** rows are recorded with provider `bedrock-floci` (`Settings.llm_ledger_provider`), and the cost report shows that label, so they are never mistaken for real Bedrock spend. Real Bedrock keeps `bedrock`.
- **Usage:** input and output tokens only; the OpenAI-compatible path reports no cache tokens, so prompt caching neither shows up nor is billed as cached.
- **Pricing:** by the configured (Bedrock-style) model id, like real Bedrock: unknown cost unless `LLM_PRICING_FILE` prices that id. The budget guard uses the matching Claude list price.
- **Canary (2026-11-27, owner-approved):** 5 calls with `claude-haiku-5-5` through a throwaway Floci (simple reply, tool call, tool-result round trip, two-turn conversation, structured output): all passed, 1,411 input + 140 output = 1,551 tokens, computed cost $0.0002111 (cap $0.10); the 5 ledger rows (provider `bedrock-floci`) matched the token counts. Provider-side spend was not checked against the Anthropic console.
- **Not verified:** streaming (`ConverseStream`; the agent never streams), prompt caching, stop-reason and error/throttle mapping, and real Bedrock model ids (the canary's `us.anthropic.claude-haiku-5-5-v1:0` was only a proxy mapping key).

## Limitations

- **Before 2026-11-25:** attempts 1-7 of KAN-7 ran before this ledger existed. Their cost is not known and is not included.
- **SDK-internal retries:** see Persistence and idempotency.
- **Deep Agents summarisation:** these calls go through the same model and the same callbacks, so they are recorded under the phase that triggered them.

## Verified run: KAN-7, 2026-11-25

| Attempt | Result | Calls | Input / output / cache write / cache read | Cost by stage | Attempt cost |
|---|---|---:|---|---|---:|
| 8 | REJECTED by the PLAN policy (`.gitignore` is protected) | 8 | 98 / 10,035 / 17,905 / 76,109 | planning $0.0080 | $0.0080 |
| 9 | COMPLETED, draft PR #2 | 18 | 222 / 14,739 / 31,490 / 215,394 | planning $0.0024, implementation $0.0061, correction $0.0050 | $0.0135 |

- **Task total:** $0.0215 USD (LLM API only; attempts 1-7 predate the ledger).
- **Model:** every call used `claude-haiku-5-5`; no escalation.
- **Pricing:** no call crossed the 100K long-context threshold.

## Runaway-cost guards (any model)

On KAN-9 the model kept sending one field in the wrong shape, and the SDK retried the structured answer 176 times ($0.40). These guards apply to every model (Haiku, Sonnet, Opus, Bedrock):

| Guard | Effect |
|---|---|
| Tolerant list fields | Lists sent as a JSON string or plain text are accepted (the observed cause) |
| Structured-output retries | 3 consecutive parse failures end the phase as `agent_output_invalid` |
| `DEEP_AGENT_MAX_MODEL_CALLS` (80) | LangChain `ModelCallLimitMiddleware` per phase run → `agent_model_call_limit` |
| `AGENT_MAX_TOOL_CALLS_PER_RUN` (200) | LangChain `ToolCallLimitMiddleware` per phase run → `agent_tool_call_limit` |
| `LLM_MAX_COST_PER_PHASE_USD` (2.0) | Stops before the next model call once the phase run has spent its budget → `agent_cost_budget_exceeded` |

- **Handler order:** `UsageTracker.handlers()` must keep `BudgetGuard` last. LangChain creates every handler's `on_chat_model_start` coroutine before awaiting them in order, so a handler placed after a guard that raises is never awaited (`RuntimeWarning: coroutine ... was never awaited`). `tests/unit/agents/test_coding_agent.py::test_a_tripped_cost_guard_leaves_no_unawaited_callback` pins this. It is last only among our own handlers: a handler the runtime appends after them (for example a LangSmith tracer when tracing is on) can still be skipped, which costs a warning and a missing trace start for a call that never ran, nothing more.

- **Worst case per attempt:** an attempt has at most planning and `AGENT_MAX_REPAIR_CYCLES` implementation phases (the first and its corrections), so it costs at most (1 + AGENT_MAX_REPAIR_CYCLES) × the phase budget. The attempt record also keeps the summed `model_call_count` and `tool_call_count`.
- **Worst case per issue:** a multi-repository issue costs at most that amount per child.
- **No automatic retry:** a guard-stopped attempt is FAILED, never re-run automatically.

**Prices.** Providers return token counts only, never dollars. Opus 5.5 is now in the built-in table. Bedrock bills at its own (partner) prices:
- **Reports** show Bedrock calls as unknown cost unless `LLM_PRICING_FILE` prices the Bedrock model id.
- **The budget guard** still uses the matching Claude list price.
- **A warning is logged at start-up** when `LLM_MODEL` has no configured price.

Documentation searches are recorded as stage `research`: tokens plus $0.01 per search.
