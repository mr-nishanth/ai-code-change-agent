"""The single coding agent, built with the Deep Agents SDK (`create_deep_agent`).

The same agent runs in two controlled phases:
- planning: sandbox mounted read-only (the container cannot write the workspace and the backend
  refuses uploads), structured `ImplementationPlan`. The SDK's tool-level `permissions` are not
  used: deepagents 0.7 rejects them for backends with command execution, and the OS-level
  read-only mount is the actual boundary;
- implementation: writable sandbox, structured `ImplementationReport`.

The SDK's built-in tools (ls, read_file, write_file, edit_file, delete, glob, grep, execute, and
write_todos in the implementation phase; no `task`) all operate on the `DockerSandbox` backend.
The only other tools are the injected, harness-side research tools: `fetch_reference`
(allow-listed documentation over https, executed by the worker, ADR-011) and `search_docs`
(injected only with the Anthropic provider and REFERENCE_SEARCH_ENABLED). There is no Git,
GitHub or Jira access and the sandbox has no network.
The agent's own graph has no checkpointer: screenshots and attachment images stay in
memory and are never written to DynamoDB or S3. Every phase run uses a fresh thread id and
nothing resumes an agent thread; only the parent workflow graph is checkpointed.
"""

import asyncio
import base64
import json
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, replace
from typing import Any

from deepagents import (
    GeneralPurposeSubagentProfile,
    HarnessProfile,
    create_deep_agent,
    register_harness_profile,
)
from deepagents._models import get_model_provider
from deepagents.backends import CompositeBackend, StateBackend
from deepagents.middleware.summarization import create_summarization_middleware
from langchain.agents.middleware import (
    AgentMiddleware,
    ClearToolUsesEdit,
    ContextEditingMiddleware,
    ModelCallLimitMiddleware,
    ModelFallbackMiddleware,
    TodoListMiddleware,
    ToolCallLimitMiddleware,
)
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool
from pydantic import BaseModel, ValidationError

from ai_code_change_agent.agents.coding.browser_tools import build_browser_tools
from ai_code_change_agent.agents.coding.configuration import (
    AgentPhase,
    CodingAgentConfig,
    StoryAttachment,
    StoryAttachmentNote,
    StoryContext,
)
from ai_code_change_agent.agents.coding.prompts import (
    BROWSER_RULES,
    implementation_system,
    implementation_task,
    planning_system,
    planning_task,
)
from ai_code_change_agent.agents.coding.schemas import ImplementationPlan, ImplementationReport
from ai_code_change_agent.agents.coding.token_estimate import (
    count_tokens_without_attachments,
    media_block,
    summarization_token_counter,
)
from ai_code_change_agent.application.browser.ports import BrowserPort
from ai_code_change_agent.application.errors import WorkflowError
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.domain.attachments import (
    BLOCK_JSON_OVERHEAD_BYTES,
    Rejection,
    document_name,
    request_limit,
)
from ai_code_change_agent.domain.changes.models import TaskOption
from ai_code_change_agent.execution.docker.sandbox import DockerSandbox

# The SDK keeps oversized tool results and summarised history as files. On the sandbox backend
# those writes are refused (outside /workspace; everything in planning), so the content would stay
# in the prompt. These routes keep them in graph state instead; commands still run in the sandbox.
_SDK_STATE_ROUTES = ("/large_tool_results/", "/conversation_history/")
_log = get_logger("agents.coding")


def _single_agent_profile(model: BaseChatModel) -> None:
    """One Deep Agent: no implicit general-purpose subagent (`task` tool) for this provider."""
    provider = get_model_provider(model) or model._llm_type
    register_harness_profile(
        provider,
        HarnessProfile(general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False)),
    )


class AgentRunError(WorkflowError):
    code = "agent_run_failed"


# Stable codes of the per-run budgets (never job-retried, never a repair cycle).
MODEL_CALL_LIMIT_CODE = "agent_model_call_limit"
TOOL_CALL_LIMIT_CODE = "agent_tool_call_limit"
RECURSION_LIMIT_CODE = "agent_recursion_limit"


@dataclass
class AgentRunUsage:
    """What one phase run spent: provider calls made and tool calls executed. Read by the
    workflow after the run (also after a failed run) and added to the attempt's durable
    counters."""

    model_calls: int = 0
    tool_calls: int = 0


class RunUsageCounter(AgentMiddleware[Any, Any, Any]):
    """Counts the model calls that reach the provider and the tool calls that execute. Placed
    after the limit middleware, so a call a limit refused is not counted."""

    def __init__(self) -> None:
        super().__init__()
        self.usage = AgentRunUsage()

    def wrap_model_call(self, request: Any, handler: Callable[[Any], Any]) -> Any:
        self.usage.model_calls += 1
        return handler(request)

    async def awrap_model_call(self, request: Any, handler: Callable[[Any], Awaitable[Any]]) -> Any:
        self.usage.model_calls += 1
        return await handler(request)

    def wrap_tool_call(self, request: Any, handler: Callable[[Any], Any]) -> Any:
        self.usage.tool_calls += 1
        return handler(request)

    async def awrap_tool_call(self, request: Any, handler: Callable[[Any], Awaitable[Any]]) -> Any:
        self.usage.tool_calls += 1
        return await handler(request)


# The SDK's two retried structured-output errors (langchain agents/structured_output.py), as it
# words the ToolMessages it feeds back: bad arguments, and two or more answers in one turn.
_SO_ERRORS = (
    "Error: Failed to parse structured output",
    "Error: Model incorrectly returned multiple structured responses",
)


class BoundStructuredOutputRetries(AgentMiddleware[Any, Any, Any]):
    """Stops a run whose final structured answer keeps being refused. The SDK feeds each error
    back and retries without a limit (observed: 176 identical retries); after `limit` consecutive
    failed turns the run ends as agent_output_invalid instead of burning tokens. A turn is one
    model answer; it failed when every ToolMessage answering it is one of those errors."""

    def __init__(self, limit: int = 3) -> None:
        super().__init__()
        self.limit = limit

    def _check(self, state: Any) -> None:
        failures = 0
        answers: list[bool] = []  # of the turn being read, newest first: is each one an error?
        for message in reversed(state.get("messages", []) if isinstance(state, dict) else []):
            if isinstance(message, ToolMessage):
                answers.append(str(message.content).startswith(_SO_ERRORS))
                continue
            if not isinstance(message, AIMessage) or not all(answers):
                break
            failures += bool(answers)
            answers = []
        if failures >= self.limit:
            raise AgentRunError("agent_output_invalid")

    def before_model(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        self._check(state)
        return None

    async def abefore_model(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        self._check(state)
        return None


def task_message(task: str, attachments: tuple[StoryAttachment, ...] = ()) -> HumanMessage:
    """The task text, then one standard content block per validated attachment: `image` for
    images, `file` for PDFs, named `attachment-<jira id>` (unique, and within Bedrock's allowed
    name characters; the prompt maps that id to the original filename). The provider adapters
    turn them into native image and document blocks (Anthropic and Bedrock Converse). Never a
    URL."""
    if not attachments:
        return HumanMessage(content=task)
    blocks: list[str | dict[str, Any]] = [{"type": "text", "text": task}]
    for a in attachments:
        data = base64.b64encode(a.content).decode("ascii")
        if a.mime_type.startswith("image/"):
            blocks.append({"type": "image", "base64": data, "mime_type": a.mime_type})
        else:
            blocks.append(
                {
                    "type": "file",
                    "base64": data,
                    "mime_type": a.mime_type,
                    "name": document_name(a.attachment_id),
                }
            )
    return HumanMessage(content=blocks)


REQUEST_LIMIT_CODE = "attachments_exceed_request_limit"
_TOO_LARGE_CODES = frozenset({"RequestEntityTooLarge", "RequestEntityTooLargeException"})
_MESSAGE_OVERHEAD_BYTES = 64  # role and JSON punctuation of one message


def _part_size(block: object) -> tuple[int, str | None]:
    """(serialized bytes, media kind or None) of one content block, without building a copy of
    its base64 text: a media block is its base64 length plus the block envelope."""
    found = media_block(block)
    if found is not None and found[2] is not None:
        return len(found[2]) + BLOCK_JSON_OVERHEAD_BYTES, found[0]
    if isinstance(block, str):
        return len(block), None
    return len(json.dumps(block, default=str)), None


def request_bytes(messages: Sequence[BaseMessage]) -> tuple[int, str]:
    """The approximate serialized size of a model request's messages (media as base64, text, tool
    calls) and a description of its largest block (kind, message type, size; never content)."""
    total = 0
    largest, label = 0, "none"
    for message in messages:
        total += _MESSAGE_OVERHEAD_BYTES
        parts = message.content if isinstance(message.content, list) else [message.content]
        for part in parts:
            size, kind = _part_size(part)
            total += size
            if size > largest:
                largest, label = size, f"{kind or 'text'} in {message.type} message, {size} bytes"
        if isinstance(message, AIMessage) and message.tool_calls:
            total += len(json.dumps(message.tool_calls, default=str))
    return total, label


def request_size(message: HumanMessage) -> int:
    """The serialized size of the task message alone (see `request_bytes`)."""
    return request_bytes([message])[0]


class AttachmentGuard(AgentMiddleware[Any, Any, Any]):
    """Runs inside the summarisation middleware, so it sees each request exactly as it is sent.

    - Request size: the whole request (attachments, screenshots in tool results, history) must
      fit the provider's limit, also as it grows during the run; otherwise the run stops with the
      non-retryable REQUEST_LIMIT_CODE before the provider is called, and the largest block is
      logged (kind and size only).
    - Attachment presence: the Story's attachments travel in the first message. If summarisation
      (or its context-overflow fallback) removes them, `evicted` is set and the run's result
      says so; the model is never left believing it still sees them without a trace."""

    def __init__(self, limit: int | None) -> None:
        super().__init__()
        self.limit = limit
        self.reset()

    def reset(self) -> None:
        """A new run of the agent (the retry after a drop sends fewer attachments on purpose)."""
        self.expected = 0
        self.evicted = False

    def _check(self, request: Any) -> None:
        messages = list(request.messages)
        system = getattr(request, "system_message", None)
        size, largest = request_bytes([system, *messages] if system is not None else messages)
        if self.limit is not None and size > self.limit:
            _log.warning(
                "model_request_too_large", bytes=size, limit=self.limit, largest_block=largest
            )
            raise AgentRunError(REQUEST_LIMIT_CODE)
        present = sum(
            1
            for m in messages
            if isinstance(m, HumanMessage) and isinstance(m.content, list)
            for b in m.content
            if media_block(b) is not None
        )
        if present >= self.expected:
            self.expected = present
        elif not self.evicted:
            self.evicted = True
            _log.warning("attachments_evicted_from_context", expected=self.expected, seen=present)

    def wrap_model_call(self, request: Any, handler: Callable[[Any], Any]) -> Any:
        self._check(request)
        return handler(request)

    async def awrap_model_call(self, request: Any, handler: Callable[[Any], Awaitable[Any]]) -> Any:
        self._check(request)
        return await handler(request)


_MAX_PENDING_GUARDS = 32
_EVICTED_NOTE = (
    "The issue's attachments were summarised out of the conversation during this run "
    "(context limit); later steps did not see them"
)


def _is_request_too_large(exc: BaseException) -> bool:
    """The provider refused the request for its size: HTTP 413, Anthropic error type
    request_too_large, or Bedrock RequestEntityTooLarge. Only such a size signal counts (a 400
    whose text merely says "too large" may be one attachment, which probe-and-drop handles). Not a
    single-attachment problem, and retrying the same request cannot succeed."""
    if getattr(exc, "status_code", None) == 413:
        return True
    body = getattr(exc, "body", None)
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict) and error.get("type") == "request_too_large":
        return True
    response = getattr(exc, "response", None)
    if isinstance(response, dict):
        code = response.get("Error")
        meta = response.get("ResponseMetadata")
        if isinstance(code, dict) and code.get("Code") in _TOO_LARGE_CODES:
            return True
        if isinstance(meta, dict) and meta.get("HTTPStatusCode") == 413:
            return True
    return False


def _is_bad_request(exc: BaseException) -> bool:
    """A provider HTTP 400 (Anthropic API) or Bedrock ValidationException: the input was refused."""
    if getattr(exc, "status_code", None) == 400:
        return True
    response = getattr(exc, "response", None)
    error = response.get("Error") if isinstance(response, dict) else None
    return isinstance(error, dict) and error.get("Code") == "ValidationException"


class CodingAgent:
    def __init__(
        self,
        model: BaseChatModel,
        config: CodingAgentConfig | None = None,
        tools: Callable[[str], Sequence[BaseTool]] | None = None,
        callbacks: Callable[[str], Sequence[BaseCallbackHandler]] | None = None,
        fallback_model: BaseChatModel | None = None,
    ) -> None:
        """`tools` builds the harness-side tools afresh for every phase (per-phase budgets):
        `fetch_reference` and, with the Anthropic provider, `search_docs` (run in the worker).
        `callbacks` builds the callback handlers for one phase run from its thread id (the
        worker's LLM usage and cost capture); they see every model call of that run.
        `fallback_model` is asked when a call to `model` fails (LLM_FALLBACK_MODEL)."""
        self._model = model
        self._fallback_model = fallback_model
        self._config = config or CodingAgentConfig()
        self._tools = tools
        self._callbacks = callbacks
        self._guards: dict[str, AttachmentGuard] = {}  # per phase run, by thread id
        self._usage: dict[str, RunUsageCounter] = {}  # per phase run, by thread id

    def run_usage(self, thread_id: str) -> AgentRunUsage | None:
        """The usage of the phase run built for `thread_id` (once; None if none was built)."""
        counter = self._usage.pop(thread_id, None)
        return None if counter is None else counter.usage

    def build(
        self,
        phase: AgentPhase,
        sandbox: DockerSandbox,
        thread_id: str = "",
        browser_tools: Sequence[BaseTool] = (),
        task_options: Sequence[TaskOption] = (),
    ) -> Any:
        planning = phase is AgentPhase.PLANNING
        if planning == sandbox.writable:
            raise AgentRunError("sandbox_mode_does_not_match_phase")
        _single_agent_profile(self._model)
        backend = CompositeBackend(
            default=sandbox, routes={route: StateBackend() for route in _SDK_STATE_ROUTES}
        )
        trim_old_tool_outputs = ContextEditingMiddleware(
            edits=[
                ClearToolUsesEdit(
                    trigger=self._config.clear_tool_outputs_tokens,
                    keep=5,
                    exclude_tools=("write_todos",),
                )
            ],
            # counts media by its estimate, never by its base64 length, and leaves the Story's
            # attachments out: clearing tool outputs cannot shrink them (token_estimate.py)
            token_counter=count_tokens_without_attachments,
        )
        guard = AttachmentGuard(request_limit(self._config.provider))
        self._guards[thread_id] = guard
        while len(self._guards) > _MAX_PENDING_GUARDS:  # built but never run: drop the oldest
            self._guards.pop(next(iter(self._guards)))
        counter = RunUsageCounter()
        self._usage[thread_id] = counter
        while len(self._usage) > _MAX_PENDING_GUARDS:  # never read: drop the oldest
            self._usage.pop(next(iter(self._usage)))
        middleware: list[AgentMiddleware[Any, Any, Any]] = [
            # Same name as the SDK's built-in summarisation, so create_deep_agent replaces it in
            # place (graph.py _apply_custom_middleware) instead of adding a second one. Built by
            # the SDK's own factory with the same model and backend; only the token counter
            # differs, so a PDF is no longer mistaken for ~len(base64)/4 tokens. It can still
            # summarise the attachments away in a very long run: AttachmentGuard records that.
            create_summarization_middleware(
                self._model, backend, token_counter=summarization_token_counter(self._model)
            ),
            trim_old_tool_outputs,
            guard,
            BoundStructuredOutputRetries(),
            # With no checkpointer both limits count within this one run; a crashed phase
            # re-runs on a fresh thread and gets a fresh cap.
            ModelCallLimitMiddleware(
                run_limit=self._config.max_model_calls,
                thread_limit=self._config.max_model_calls,
                exit_behavior="error",
            ),
            # Every tool, one budget per run (no checkpointer: run_limit only). "error" ends the
            # run with ToolCallLimitExceededError -> agent_tool_call_limit; never "continue",
            # which would let the model keep looping on refused calls.
            ToolCallLimitMiddleware(run_limit=self._config.max_tool_calls, exit_behavior="error"),
        ]
        if self._fallback_model is not None:
            # Inside both limits: a fallback answer is the same model step, so the model-call cap
            # covers it. Outside the counter, which counts every attempt.
            middleware.append(ModelFallbackMiddleware(self._fallback_model))
        middleware.append(counter)
        if not planning:
            middleware.append(TodoListMiddleware())
        # the Story's task options adjust the test wording (never asking for a forbidden test)
        system = planning_system(task_options) if planning else implementation_system(task_options)
        return create_deep_agent(
            model=self._model,
            tools=[*(self._tools(thread_id) if self._tools else ()), *browser_tools],
            # the browser tools (one session for this phase, only for a Story with a website
            # target) are added to the same agent; there is no separate browser agent
            system_prompt=system + BROWSER_RULES if browser_tools else system,
            backend=backend,
            # implementation is long and multi-step: give it the built-in todo list; planning
            # already returns a structured TODO list in its plan.
            middleware=middleware,
            response_format=ImplementationPlan if planning else ImplementationReport,
            # no checkpointer on purpose: tool results hold raw screenshot base64 and the
            # Story's attachments, which must not be persisted in checkpoints
            checkpointer=None,
            name=f"coding-agent-{phase.value}",
        )

    async def _run[M: BaseModel](
        self,
        agent: Any,
        task: str,
        thread_id: str,
        schema: type[M],
        attachments: tuple[StoryAttachment, ...] = (),
        on_rejected: Callable[[tuple[StoryAttachment, ...]], Awaitable[None]] | None = None,
        retask: Callable[[tuple[StoryAttachment, ...]], str] | None = None,
    ) -> M:
        """`retask(dropped)` rebuilds the task text without the attachments the provider refused
        (they are listed as not available instead), for the one retry after a drop."""
        guard = self._guards.pop(thread_id, None)
        phase = thread_id.split(":")[2] if thread_id.count(":") >= 2 else "agent"
        config: dict[str, Any] = {
            "recursion_limit": self._config.recursion_limit,
            "configurable": {"thread_id": thread_id},
            # Tracing (LangSmith, when enabled): one thread per attempt phase; metadata is
            # inherited by every child run (model, tools, subagents).
            "run_name": f"coding-agent-{phase}",
            "tags": ["ai-code-change-agent", f"phase:{phase}"],
            "metadata": {"thread_id": thread_id, "phase": phase},
        }
        if self._callbacks is not None:
            config["callbacks"] = list(self._callbacks(thread_id))
        budget = asyncio.timeout(self._config.run_timeout_seconds)
        dropped: list[StoryAttachment] = []
        try:
            async with budget:
                message = self._within_request_limit(task_message(task, attachments))
                try:
                    result = await agent.ainvoke({"messages": [message]}, config=config)
                except Exception as exc:
                    if attachments and _is_request_too_large(exc):
                        # the whole request is too big: no attachment is to blame on its own,
                        # and the same request would fail again
                        raise AgentRunError(REQUEST_LIMIT_CODE) from exc
                    if not (attachments and _is_bad_request(exc)):
                        raise
                    # A provider 400 may be one undecodable attachment. Find it (one tiny
                    # call per attachment), drop only that one, and run again once.
                    dropped, probe_error = await self._rejected(attachments, config)
                    if not dropped:
                        if probe_error is not None:
                            # a probe failed for another cause (throttling, 5xx): surface it so
                            # the job's retry policy sees a temporary failure
                            raise probe_error from exc
                        raise
                    # recorded now, so a failing retry below does not lose it (and later job
                    # retries do not send the refused file again)
                    await self._record_rejected(dropped, on_rejected)
                    kept = tuple(a for a in attachments if a not in dropped)
                    retry_task = retask(tuple(dropped)) if retask is not None else task
                    message = self._within_request_limit(task_message(retry_task, kept))
                    if guard is not None:
                        guard.reset()
                    result = await agent.ainvoke({"messages": [message]}, config=config)
        except AgentRunError:
            raise  # raised by our own middleware (e.g. structured-output retries exhausted)
        except Exception as exc:  # the SDK, the model provider or a recursion limit
            guard = getattr(exc, "code", None)
            if guard == "agent_cost_budget_exceeded":
                raise AgentRunError(guard) from exc
            if type(exc).__name__ == "ModelCallLimitExceededError":
                raise AgentRunError(MODEL_CALL_LIMIT_CODE) from exc
            if type(exc).__name__ == "ToolCallLimitExceededError":
                raise AgentRunError(TOOL_CALL_LIMIT_CODE) from exc
            if type(exc).__name__ == "GraphRecursionError":  # DEEP_AGENT_RECURSION_LIMIT
                raise AgentRunError(RECURSION_LIMIT_CODE) from exc
            if budget.expired():  # the phase's wall-clock budget, not a provider timeout
                raise AgentRunError("agent_run_timeout") from None
            raise AgentRunError(f"agent_error_{type(exc).__name__.lower()}"[:64]) from exc
        raw = result.get("structured_response") if isinstance(result, dict) else None
        try:
            out = raw if isinstance(raw, schema) else schema.model_validate(raw)
        except ValidationError as exc:
            raise AgentRunError("agent_output_invalid") from exc
        lines = [  # never silent: recorded in the structured result the humans and gates see
            f"Attachment {a.name} (Jira {a.attachment_id}) was rejected by the model provider "
            "and not used"
            for a in dropped
        ]
        if guard is not None and guard.evicted:
            lines.append(_EVICTED_NOTE)
        if lines:
            field = "risks" if hasattr(out, "risks") else "notes"
            out = out.model_copy(update={field: [*getattr(out, field), *lines][:50]})
        return out

    @staticmethod
    async def _record_rejected(
        dropped: list[StoryAttachment],
        on_rejected: Callable[[tuple[StoryAttachment, ...]], Awaitable[None]] | None,
    ) -> None:
        """The harness records the drop so the delivered Jira report states it (never left to the
        model). Best effort: the risk line in the result remains either way."""
        if on_rejected is None:
            return
        try:
            await on_rejected(tuple(dropped))
        except Exception as exc:
            _log.warning("attachment_rejection_not_recorded", error=type(exc).__name__)

    def _within_request_limit(self, message: HumanMessage) -> HumanMessage:
        """The last guard before the provider: the task message alone must fit the provider's
        request limit (the collector already budgets attachments with headroom; this catches a
        configuration that bypassed it). Non-retryable: the same Story would fail again."""
        limit = request_limit(self._config.provider)
        if (
            limit is not None
            and isinstance(message.content, list)
            and request_size(message) > limit
        ):
            raise AgentRunError(REQUEST_LIMIT_CODE)
        return message

    async def _rejected(
        self, attachments: tuple[StoryAttachment, ...], config: dict[str, Any]
    ) -> tuple[list[StoryAttachment], Exception | None]:
        """The attachments the provider refuses on their own (a 400 for a one-attachment call),
        and the first probe failure that was not a refusal (e.g. throttling), if any."""
        probe = {"callbacks": config["callbacks"]} if "callbacks" in config else {}
        rejected: list[StoryAttachment] = []
        other: Exception | None = None
        for a in attachments:
            try:
                await self._model.ainvoke([task_message("Reply with OK.", (a,))], config=probe)  # type: ignore[arg-type]
            except Exception as exc:
                if _is_bad_request(exc):
                    rejected.append(a)
                elif other is None:
                    other = exc
        return rejected, other

    def _browser_tools(
        self, story: StoryContext, browser: BrowserPort | None, thread_id: str
    ) -> list[BaseTool]:
        """Browser tools only when the worker opened a session AND the Story names a website."""
        if browser is None or not story.browser_targets:
            return []
        return build_browser_tools(
            browser,
            target_urls=[t.url for t in story.browser_targets],
            max_calls=self._config.browser_max_actions,
            navigation_timeout_ms=self._config.browser_navigation_timeout_ms,
            action_timeout_ms=self._config.browser_action_timeout_ms,
            thread_id=thread_id,
            credentials=story.browser_credentials,
            max_screenshots=self._config.browser_max_screenshots,
            screenshots=self._config.browser_screenshots,
        )

    async def plan(
        self,
        story: StoryContext,
        sandbox: DockerSandbox,
        *,
        thread_id: str,
        browser: BrowserPort | None = None,
    ) -> ImplementationPlan:
        agent = self.build(
            AgentPhase.PLANNING, sandbox, thread_id,
            self._browser_tools(story, browser, thread_id), story.task_options,
        )  # fmt: skip
        return await self._run(
            agent, planning_task(story), thread_id, ImplementationPlan, story.attachments,
            story.on_attachments_rejected,
            lambda dropped: planning_task(_without(story, dropped)),
        )  # fmt: skip

    async def implement(
        self,
        story: StoryContext,
        plan: ImplementationPlan,
        sandbox: DockerSandbox,
        *,
        thread_id: str,
        feedback: str | None = None,
        browser: BrowserPort | None = None,
    ) -> ImplementationReport:
        agent = self.build(
            AgentPhase.IMPLEMENTATION, sandbox, thread_id,
            self._browser_tools(story, browser, thread_id), story.task_options,
        )  # fmt: skip
        task = implementation_task(story, plan, feedback)
        return await self._run(
            agent, task, thread_id, ImplementationReport, story.attachments,
            story.on_attachments_rejected,
            lambda dropped: implementation_task(_without(story, dropped), plan, feedback),
        )  # fmt: skip


def _without(story: StoryContext, dropped: tuple[StoryAttachment, ...]) -> StoryContext:
    """The Story as the retry after a drop presents it: the refused attachments are no longer
    listed (or numbered) as sent, but as not available with the provider's refusal."""
    return replace(
        story,
        attachments=tuple(a for a in story.attachments if a not in dropped),
        unavailable_attachments=(
            *story.unavailable_attachments,
            *(
                StoryAttachmentNote(
                    a.attachment_id, a.name, a.mime_type, Rejection.PROVIDER_REJECTED.value
                )
                for a in dropped
            ),
        ),
    )
