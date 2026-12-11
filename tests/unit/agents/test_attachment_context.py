"""Story attachments through the REAL Deep Agents graph (scripted model, 128k context profile).

Reproduces the S2137 follow-up bug: the default approximate token counter counted a PDF's base64
as text, so a ~450 KB PDF made summarisation drop it or end the run with ContextOverflowError
before any model call. Every model turn must still see the attachment blocks."""

from dataclasses import replace
from pathlib import Path

import pytest
from langchain_core.messages import BaseMessage

from ai_code_change_agent.agents.coding.agent import CodingAgent
from ai_code_change_agent.agents.coding.configuration import StoryAttachment
from ai_code_change_agent.domain import attachments as rules
from tests.support import attachment_files as files
from tests.support.models import ScriptedChatModel, call
from tests.support.workflow import PLAN
from tests.unit.agents.test_coding_agent import STORY, sandbox


def _attachment(attachment_id: str, name: str, mime: str, content: bytes) -> StoryAttachment:
    return StoryAttachment(attachment_id, name, mime, len(content), rules.sha256(content), content)


def _blocks(prompt: list[BaseMessage]) -> list[str]:
    """The non-text content block types of a model prompt (in order)."""
    return [
        b["type"]
        for m in prompt
        if isinstance(m.content, list)
        for b in m.content
        if isinstance(b, dict) and b.get("type") in ("image", "file")
    ]


def _model() -> ScriptedChatModel:
    model = ScriptedChatModel(
        script=[call("ls", {"path": "/"}, 1), call("ImplementationPlan", PLAN.model_dump(), 2)]
    )
    model.profile = {"max_input_tokens": 128_000}  # as providers/llm/factory.py sets it
    return model


@pytest.mark.parametrize("size", [10_000, 330_000, 450_000, 3_000_000])
async def test_a_pdf_reaches_the_model_unsummarised_on_every_turn(
    tmp_path: Path, size: int
) -> None:
    pdf = _attachment("10002", "spec.pdf", "application/pdf", files.pdf(3, size))
    model = _model()
    plan = await CodingAgent(model).plan(
        replace(STORY, attachments=(pdf,)), sandbox(tmp_path, False), thread_id="t"
    )
    assert plan == PLAN
    turns = [p for p in model.seen if p]
    assert len(turns) == 2
    assert all(_blocks(p) == ["file"] for p in turns)


async def test_images_and_a_pdf_together_reach_every_turn(tmp_path: Path) -> None:
    attachments = (
        _attachment("1", "a.png", "image/png", files.png_of_size(3_000_000, 800, 600)),
        _attachment("2", "b.jpg", "image/jpeg", files.jpeg(8000, 10)),
        _attachment("3", "c.gif", "image/gif", files.gif(5, 5, frames=3)),
        _attachment("4", "d.webp", "image/webp", files.webp(1024, 768)),
        _attachment("5", "e.pdf", "application/pdf", files.pdf(5, 2_000_000)),
    )
    model = _model()
    await CodingAgent(model).plan(
        replace(STORY, attachments=attachments), sandbox(tmp_path, False), thread_id="t"
    )
    turns = [p for p in model.seen if p]
    assert len(turns) == 2
    assert all(_blocks(p) == ["image", "image", "image", "image", "file"] for p in turns)
