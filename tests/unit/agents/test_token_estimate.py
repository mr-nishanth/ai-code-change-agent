"""The attachment-aware token counter and its wiring into the Deep Agent's middleware."""

import base64
import inspect
from functools import partial
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from langchain.agents.middleware import ContextEditingMiddleware
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.messages.utils import count_tokens_approximately
from langchain_core.tools import tool
from pydantic import SecretStr

from ai_code_change_agent.agents.coding import token_estimate
from ai_code_change_agent.agents.coding.agent import CodingAgent, task_message
from ai_code_change_agent.agents.coding.configuration import AgentPhase, StoryAttachment
from ai_code_change_agent.agents.coding.token_estimate import (
    count_tokens,
    count_tokens_without_attachments,
    summarization_token_counter,
)
from ai_code_change_agent.domain import attachments as rules
from tests.support import attachment_files as files
from tests.support.models import ScriptedChatModel
from tests.unit.agents.test_coding_agent import sandbox


@tool
def lookup(path: str) -> str:
    """Look a path up."""
    return path


def _att(attachment_id: str, mime: str, content: bytes) -> StoryAttachment:
    return StoryAttachment(
        attachment_id, f"f{attachment_id}", mime, len(content), "0" * 64, content
    )


TEXT_ONLY = [
    SystemMessage("rules"),
    HumanMessage("please fix the layout " * 50),
    AIMessage(
        "",
        tool_calls=[{"name": "lookup", "args": {"path": "/x"}, "id": "c1"}],
        usage_metadata={"input_tokens": 900, "output_tokens": 20, "total_tokens": 920},
        response_metadata={"model_provider": "anthropic"},
    ),
    ToolMessage("result " * 30, tool_call_id="c1"),
]


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"tools": [lookup]},
        {"chars_per_token": 3.3, "use_usage_metadata_scaling": True},
        {"use_usage_metadata_scaling": False, "tools": [lookup]},
    ],
)
def test_text_only_prompts_count_exactly_as_the_library(kwargs: dict[str, Any]) -> None:
    assert count_tokens(TEXT_ONLY, **kwargs) == count_tokens_approximately(TEXT_ONLY, **kwargs)


def test_a_pdf_block_counts_by_pages_not_by_its_base64_length() -> None:
    pdf = files.pdf(4, 450_000)
    message = task_message("do it", (_att("1", "application/pdf", pdf),))
    library = count_tokens_approximately([message])
    ours = count_tokens([message])
    text_only = count_tokens_approximately([task_message("do it")])
    assert library > 100_000  # the bug: ~len(base64)/4
    assert ours == text_only + 4 * rules.PDF_TOKENS_PER_PAGE
    assert ours != len(base64.b64encode(pdf)) // 4


def test_an_image_counts_by_its_dimensions_never_by_its_byte_size() -> None:
    """The run-time counter uses the collector's figure (review M6), not the library's flat 85."""
    small = task_message("x", (_att("1", "image/png", files.png(100, 100)),))
    large = task_message("x", (_att("1", "image/png", files.png_of_size(3_000_000, 100, 100)),))
    text = count_tokens_approximately([task_message("x")])
    assert count_tokens([small]) == count_tokens([large]) == text + 16  # ceil(100/28) ** 2
    huge = task_message("x", (_att("1", "image/jpeg", files.jpeg(8000, 8000)),))
    assert count_tokens([huge]) == text + rules.IMAGE_TOKENS_MAX
    assert count_tokens([small]) - text == rules.estimated_tokens("image/png", files.png(100, 100))


def test_screenshots_in_tool_results_count_too() -> None:
    shot = ToolMessage(
        content=[
            {"type": "text", "text": "Screenshot 1"},
            {"type": "image", "base64": base64.b64encode(files.png(560, 280)).decode(),
             "mime_type": "image/png"},
        ],
        tool_call_id="c1",
    )  # fmt: skip
    plain = ToolMessage(content=[{"type": "text", "text": "Screenshot 1"}], tool_call_id="c1")
    assert count_tokens([shot]) - count_tokens([plain]) == 20 * 10


def test_anthropic_document_blocks_and_invalid_base64_are_never_counted_as_text() -> None:
    pdf = files.pdf(2)
    data = base64.b64encode(pdf).decode()
    native = HumanMessage(
        content=[
            {"type": "text", "text": "t"},
            {
                "type": "document",
                "source": {"type": "base64", "media_type": "application/pdf", "data": data},
            },
        ]
    )
    assert (
        count_tokens([native])
        == count_tokens_approximately([HumanMessage(content=[{"type": "text", "text": "t"}])])
        + 2 * rules.PDF_TOKENS_PER_PAGE
    )
    broken = HumanMessage(content=[{"type": "file", "base64": "!" * 400_000, "mime_type": "x"}])
    empty = count_tokens_approximately([HumanMessage(content=[])])
    assert count_tokens([broken]) == empty + 30 * rules.PDF_TOKENS_PER_PAGE  # size estimate


def test_each_distinct_document_is_decoded_once(monkeypatch: pytest.MonkeyPatch) -> None:
    token_estimate._memo.clear()
    decoded: list[int] = []
    real = base64.b64decode

    def counting(data: Any, *a: Any, **k: Any) -> bytes:
        decoded.append(len(data))
        return real(data, *a, **k)

    monkeypatch.setattr(base64, "b64decode", counting)
    message = task_message("x", (_att("1", "application/pdf", files.pdf(3, 100_000)),))
    for _ in range(5):
        count_tokens([message, message])
    assert len(decoded) == 1


def test_the_memo_keeps_only_digests_and_integers() -> None:
    """Review M1: nothing of an attachment (base64 text or bytes) outlives a count."""
    token_estimate._memo.clear()
    big = files.pdf(3, 2_000_000)
    count_tokens([task_message("x", (_att("1", "application/pdf", big),
                                     _att("2", "image/png", files.png_of_size(500_000))))])  # fmt: skip
    assert len(token_estimate._memo) == 2
    for key, value in token_estimate._memo.items():
        assert isinstance(key, bytes) and len(key) == 32
        assert type(value) is int
    for _ in range(token_estimate._MEMO_SIZE + 10):  # bounded
        token_estimate.media_tokens("image", "image/png", base64.b64encode(uuid4().bytes).decode())
    assert len(token_estimate._memo) == token_estimate._MEMO_SIZE


def test_tool_output_clearing_ignores_the_story_attachments_but_not_screenshots() -> None:
    """Review M2: clearing tool outputs cannot shrink the attachments, so they do not trigger it."""
    pdf = task_message("x", (_att("1", "application/pdf", files.pdf(13)),))
    text_only = count_tokens([task_message("x")])
    assert count_tokens_without_attachments([pdf]) == text_only
    assert count_tokens([pdf]) == text_only + 13 * rules.PDF_TOKENS_PER_PAGE
    shot = ToolMessage(
        content=[{"type": "image", "base64": base64.b64encode(files.png(28, 28)).decode(),
                  "mime_type": "image/png"}],
        tool_call_id="c",
    )  # fmt: skip
    assert count_tokens_without_attachments([shot]) == count_tokens([shot])


def test_the_counter_accepts_the_keywords_the_middleware_passes() -> None:
    from deepagents.middleware.summarization import _token_counter_accepts_tools

    assert _token_counter_accepts_tools(count_tokens) is True
    assert "tools" in inspect.signature(count_tokens).parameters


def test_summarisation_counter_is_tuned_like_the_library_default() -> None:
    anthropic = ChatAnthropic(model="claude-haiku-5-5", api_key=SecretStr("k"), max_retries=0)
    tuned = summarization_token_counter(anthropic)
    assert isinstance(tuned, partial) and tuned.func is count_tokens
    assert tuned.keywords == {"use_usage_metadata_scaling": True, "chars_per_token": 3.3}
    other = summarization_token_counter(ScriptedChatModel(script=[]))
    assert isinstance(other, partial) and other.keywords == {"use_usage_metadata_scaling": True}
    # identical to the library's own default for a text-only prompt
    assert tuned(TEXT_ONLY) == count_tokens_approximately(
        TEXT_ONLY, use_usage_metadata_scaling=True, chars_per_token=3.3
    )


@pytest.mark.parametrize("phase", [AgentPhase.PLANNING, AgentPhase.IMPLEMENTATION])
def test_the_built_agent_has_one_summarisation_using_our_counter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, phase: AgentPhase
) -> None:
    import deepagents.graph as graph

    stacks: list[list[Any]] = []
    real = graph._apply_custom_middleware

    def spy(base: Any, custom: Any, **kw: Any) -> Any:
        result = real(base, custom, **kw)
        if kw.get("core_names") is not None:  # the main agent's stack (not a subagent's)
            stacks.append(result)
        return result

    monkeypatch.setattr(graph, "_apply_custom_middleware", spy)
    model = ScriptedChatModel(script=[])
    model.profile = {"max_input_tokens": 128_000}
    writable = phase is AgentPhase.IMPLEMENTATION
    CodingAgent(model).build(phase, sandbox(tmp_path, writable))
    (stack,) = stacks
    summarising = [m for m in stack if m.name == "SummarizationMiddleware"]
    assert len(summarising) == 1
    counter = summarising[0].token_counter
    assert isinstance(counter, partial) and counter.func is count_tokens
    editing = [m for m in stack if isinstance(m, ContextEditingMiddleware)]
    assert len(editing) == 1 and editing[0].token_counter is count_tokens_without_attachments
