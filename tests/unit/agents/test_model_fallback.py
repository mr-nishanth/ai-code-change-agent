"""LLM_FALLBACK_MODEL: LangChain's ModelFallbackMiddleware on the same provider. The real
ChatAnthropic clients over a fake HTTP layer: the primary model is down, the fallback answers."""

import json
import uuid
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx2
import pytest
from langchain_core.tools import tool

from ai_code_change_agent.agents.coding.agent import AgentRunError, CodingAgent
from ai_code_change_agent.agents.coding.configuration import AgentPhase, CodingAgentConfig
from ai_code_change_agent.application.costs.pricing import PriceTable
from ai_code_change_agent.application.costs.usage import BudgetGuard, UsageTracker
from ai_code_change_agent.composition import build_fallback_model
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.providers.llm.factory import build_chat_model
from tests.support.models import ScriptedChatModel, anthropic_over_fake_http
from tests.support.workflow import PLAN
from tests.unit.agents.test_coding_agent import STORY, sandbox
from tests.unit.costs.test_costs import MemoryStore

PRIMARY = "claude-haiku-5-5"
FALLBACK = "claude-sonnet-5-5"
SONNET_CALL = Decimal("0.012")  # 1,000 input and 1,000 output tokens


def settings(**kw: object) -> Settings:
    base: dict[str, object] = {
        "llm_model": PRIMARY,
        "llm_fallback_model": FALLBACK,
        "anthropic_api_key": "sk-test",
        "llm_max_retries": 1,
    }
    return Settings(_env_file=None, **(base | kw))  # type: ignore[arg-type]


def answer(model: str, name: str, args: dict[str, Any], n: int) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": f"msg_{n}",
            "type": "message",
            "role": "assistant",
            "model": model,
            "content": [{"type": "tool_use", "id": f"toolu_{n}", "name": name, "input": args}],
            "stop_reason": "tool_use",
            "stop_sequence": None,
            "usage": {"input_tokens": 1000, "output_tokens": 1000},
        },
    )


def plan_answer(n: int) -> httpx2.Response:
    """Sonnet 5.5 has native structured output, so LangChain asks it for the plan as JSON text
    (ProviderStrategy), while Haiku 5.5 is asked for a tool call (ToolStrategy)."""
    response = answer(FALLBACK, "unused", {}, n)
    body = json.loads(response.content)
    body["content"] = [{"type": "text", "text": PLAN.model_dump_json()}]
    body["stop_reason"] = "end_turn"
    return httpx2.Response(200, json=body)


def down() -> httpx2.Response:
    body = {"type": "error", "error": {"type": "api_error", "message": "unavailable"}}
    return httpx2.Response(500, json=body)


def provider(
    monkeypatch: pytest.MonkeyPatch, fallback_answer: Callable[[int], httpx2.Response]
) -> list[dict[str, Any]]:
    """The primary always fails; `fallback_answer(n)` answers the fallback's nth request.
    Returns the request bodies the provider received."""
    bodies: list[dict[str, Any]] = []

    def respond(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        bodies.append(body)
        if body["model"] == PRIMARY:
            return down()
        return fallback_answer(sum(b["model"] == FALLBACK for b in bodies))

    anthropic_over_fake_http(monkeypatch, respond)
    return bodies


@tool
def note(text: str) -> str:
    """Record one planning note."""
    return text


def run(
    budget: str = "1", config: CodingAgentConfig | None = None, **kw: Any
) -> tuple[CodingAgent, MemoryStore, UsageTracker, str]:
    loaded = settings()
    store = MemoryStore()
    tracker = UsageTracker(
        store, PriceTable(), provider="anthropic", model=PRIMARY, phase_budget_usd=Decimal(budget)
    )
    agent = CodingAgent(
        build_chat_model(loaded),
        config,
        callbacks=tracker.handlers,
        fallback_model=build_fallback_model(loaded, PriceTable()),
        **kw,
    )
    return agent, store, tracker, f"attempt:{uuid.uuid4()}:planning:run1"


async def test_the_fallback_answers_when_the_primary_is_down(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bodies = provider(monkeypatch, plan_answer)
    agent, store, _tracker, thread = run()
    assert await agent.plan(STORY, sandbox(tmp_path, False), thread_id=thread) == PLAN
    # the primary's own retry (LLM_MAX_RETRIES=1) comes first, then one fallback call
    assert [b["model"] for b in bodies] == [PRIMARY, PRIMARY, FALLBACK]
    # still one agent: the fallback is offered the primary's tools, none of them a subagent
    asked = {t["name"] for t in bodies[0]["tools"]}
    offered = {t["name"] for t in bodies[-1]["tools"]}
    assert offered == asked - {"ImplementationPlan"}
    assert "execute" in offered and "task" not in offered
    assert "output_config" in bodies[-1] and "output_config" not in bodies[0]
    # each call is in the ledger under the model that was asked
    failed, answered = store.records
    assert (failed.model, failed.succeeded, failed.cost_usd) == (PRIMARY, False, None)
    assert (answered.model, answered.succeeded, answered.cost_usd) == (FALLBACK, True, SONNET_CALL)


async def test_a_failed_fallback_call_is_recorded_under_its_own_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider(monkeypatch, lambda _: down())
    agent, store, _tracker, thread = run()
    with pytest.raises(AgentRunError, match="agent_error_anthropicapierror"):
        await agent.plan(STORY, sandbox(tmp_path, False), thread_id=thread)
    assert [(r.model, r.succeeded) for r in store.records] == [(PRIMARY, False), (FALLBACK, False)]


async def test_the_fallbacks_spend_counts_against_the_phase_cost_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bodies = provider(monkeypatch, lambda n: answer(FALLBACK, "note", {"text": "n"}, n))
    built: list[BudgetGuard] = []
    agent, _store, tracker, thread = run(budget="0.001", tools=lambda _thread: [note])
    handlers = tracker.handlers

    def watched(thread_id: str) -> Any:
        made = handlers(thread_id)
        built.extend(h for h in made if isinstance(h, BudgetGuard))
        return made

    agent._callbacks = watched
    with pytest.raises(AgentRunError, match="agent_cost_budget_exceeded"):
        await agent.plan(STORY, sandbox(tmp_path, False), thread_id=thread)
    assert built[0].spent == SONNET_CALL
    # once spent, neither model is asked again
    assert [b["model"] for b in bodies] == [PRIMARY, PRIMARY, FALLBACK]


async def test_fallback_calls_stay_under_the_model_call_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bodies = provider(monkeypatch, lambda n: answer(FALLBACK, "note", {"text": f"n{n}"}, n))
    agent, _store, _tracker, thread = run(
        config=CodingAgentConfig(max_model_calls=5), tools=lambda _thread: [note]
    )
    with pytest.raises(AgentRunError, match=r"^agent_model_call_limit$"):
        await agent.plan(STORY, sandbox(tmp_path, False), thread_id=thread)
    assert sum(b["model"] == FALLBACK for b in bodies) == 5
    usage = agent.run_usage(thread)
    assert usage is not None and usage.model_calls == 10  # every attempt is counted


@pytest.mark.parametrize("phase", list(AgentPhase))
def test_a_fallback_adds_no_subagent_tool(tmp_path: Path, phase: AgentPhase) -> None:
    agent = CodingAgent(ScriptedChatModel(script=[]), fallback_model=ScriptedChatModel(script=[]))
    graph = agent.build(phase, sandbox(tmp_path, phase is AgentPhase.IMPLEMENTATION))
    assert "task" not in graph.nodes["tools"].bound.tools_by_name


@pytest.mark.parametrize("value", [None, "", "  "])
def test_no_fallback_model_means_no_fallback(value: str | None) -> None:
    loaded = settings(llm_fallback_model=value)
    assert loaded.llm_fallback_model is None
    assert build_fallback_model(loaded, PriceTable()) is None


def test_the_fallback_is_built_by_the_same_factory_as_the_primary() -> None:
    loaded = settings(
        llm_max_retries=4, llm_request_timeout_seconds=90, llm_max_output_tokens=1024,
        llm_context_tokens=200_000,
    )  # fmt: skip
    model = build_fallback_model(loaded, PriceTable())
    assert model is not None and model.__class__.__name__ == "ChatAnthropic"
    assert model.model == FALLBACK  # type: ignore[attr-defined]
    assert (model.max_retries, model.default_request_timeout, model.max_tokens) == (4, 90, 1024)  # type: ignore[attr-defined]
    assert model.profile is not None and model.profile["max_input_tokens"] == 200_000
    assert loaded.llm_model == PRIMARY  # the primary's settings are untouched


def test_an_unpriced_fallback_model_is_refused() -> None:
    with pytest.raises(
        ConfigurationError, match="LLM_FALLBACK_MODEL claude-unknown-1 has no price"
    ):
        build_fallback_model(settings(llm_fallback_model="claude-unknown-1"), PriceTable())
