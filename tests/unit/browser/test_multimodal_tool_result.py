"""A screenshot from the real browser_screenshot tool reaches the model as an image (offline).

The real tool, the installed provider adapters and the real Deep Agent with this project's
middleware are used; only the browser (a fake port) and the HTTP layer are fake. No paid call.
"""

import base64
import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx2
import pytest
from langchain_anthropic import ChatAnthropic
from langchain_aws.chat_models.bedrock_converse import _messages_to_bedrock
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool

from ai_code_change_agent.agents.coding.agent import CodingAgent
from ai_code_change_agent.agents.coding.browser_tools import build_browser_tools
from ai_code_change_agent.agents.coding.configuration import (
    CodingAgentConfig,
    StoryBrowserTarget,
    StoryContext,
)
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.providers.llm.factory import build_chat_model
from tests.support.attachment_files import png
from tests.support.models import anthropic_over_fake_http
from tests.support.workflow import PLAN
from tests.unit.agents.test_coding_agent import sandbox
from tests.unit.browser.test_agent_tools import PAGE, SITE, FakePort, good_capture

PNG = png()
PNG_B64 = base64.b64encode(PNG).decode("ascii")
SECRET = "S3cret-Passw0rd-only-the-fake-port-knows"
CREDENTIAL_REF = "intranet-admin"
BEDROCK_MODEL = "anthropic.claude-sonnet-4-5-20250929-v1:0"
REPO_MODELS = ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5")

STORY = StoryContext(
    "SHOP-1",
    "Check the banner",
    "Look at the site",
    ("the banner is visible",),
    "shop-service",
    "c" * 40,
    ("python -m pytest -q",),
    browser_targets=(StoryBrowserTarget(SITE, "app"),),
    browser_credentials=(CREDENTIAL_REF,),
)


class SecretPort(FakePort):
    """Knows a password; it must never leave this object (not even into a tool result)."""

    def __init__(self, shots: list[bytes]) -> None:
        super().__init__({"open": PAGE, "info": PAGE, "console": {}})
        self._password = SECRET
        self._shots = iter(shots)

    async def capture(self, label: str) -> dict[str, Any]:
        self.calls.append(("capture", {"label": label}))
        data = next(self._shots)
        import hashlib

        return good_capture(
            png_b64=base64.b64encode(data).decode("ascii"), sha256=hashlib.sha256(data).hexdigest()
        )


def screenshot_tool() -> BaseTool:
    """The REAL browser_screenshot tool over a fake port."""
    tools = build_browser_tools(
        FakePort({"info": PAGE}),
        target_urls=[SITE],
        max_calls=10,
        navigation_timeout_ms=1000,
        action_timeout_ms=1000,
    )
    return next(t for t in tools if t.name == "browser_screenshot")


async def real_tool_content() -> list[dict[str, Any]]:
    content = await screenshot_tool().ainvoke({"label": "home"})
    assert isinstance(content, list)
    return content


def history(content: Any) -> list[BaseMessage]:
    return [
        HumanMessage("look"),
        AIMessage("", tool_calls=[{"name": "browser_screenshot", "args": {}, "id": "toolu_1"}]),
        ToolMessage(content=content, tool_call_id="toolu_1"),
    ]


def anthropic_blocks(payload: dict[str, Any]) -> list[dict[str, Any]]:
    result = payload["messages"][-1]["content"]
    assert result[0]["type"] == "tool_result"
    return list(result[0]["content"])


# (a), (e): adapter level, Anthropic


async def test_anthropic_adapter_sends_the_screenshot_as_a_base64_image_block() -> None:
    model = ChatAnthropic(model="claude-haiku-5-5", api_key="k")
    payload = model._get_request_payload(history(await real_tool_content()))
    blocks = anthropic_blocks(payload)
    (image,) = [b for b in blocks if b["type"] == "image"]
    assert image["source"] == {"type": "base64", "media_type": "image/png", "data": PNG_B64}
    (text,) = [b for b in blocks if b["type"] == "text"]
    assert text["text"].startswith("Screenshot 1 (home) of intranet.corp.")
    assert PNG_B64 not in json.dumps([b for b in blocks if b["type"] != "image"])


async def test_a_plain_base64_string_result_is_text_not_an_image() -> None:
    """The old behaviour (base64 as text) must stay detectable: it is NOT an image block."""
    model = ChatAnthropic(model="claude-haiku-5-5", api_key="k")
    payload = model._get_request_payload(history(PNG_B64))
    assert "image" not in json.dumps(payload["messages"][-1]).replace(PNG_B64, "")
    assert payload["messages"][-1]["content"][0]["content"] == PNG_B64  # a plain string


# (b): adapter level, Bedrock


async def test_bedrock_adapter_sends_the_screenshot_as_a_png_image_in_the_tool_result() -> None:
    converted, _system = _messages_to_bedrock(
        history(await real_tool_content()), None, model_id=BEDROCK_MODEL, provider="anthropic"
    )
    (tool_result,) = [
        part["toolResult"] for part in converted[-1]["content"] if "toolResult" in part
    ]
    images = [c["image"] for c in tool_result["content"] if "image" in c]
    assert images == [{"format": "png", "source": {"bytes": PNG}}]
    texts = [c["text"] for c in tool_result["content"] if "text" in c]
    assert texts and all(PNG_B64 not in t for t in texts)


# (c), (d): the real agent over a scripted Anthropic HTTP layer


def tool_use(name: str, args: dict[str, Any], i: int) -> dict[str, Any]:
    return {
        "id": f"msg_{i}",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku-5-5",
        "content": [{"type": "tool_use", "id": f"toolu_{i}", "name": name, "input": args}],
        "stop_reason": "tool_use",
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }


def scripted(
    turns: list[tuple[str, dict[str, Any]]],
) -> Callable[[httpx2.Request], httpx2.Response]:
    """Turn n answers request n; the last turn should be the ImplementationPlan."""
    it: Iterator[tuple[str, dict[str, Any]]] = iter(turns)
    count = 0

    def respond(_request: httpx2.Request) -> httpx2.Response:
        nonlocal count
        count += 1
        name, args = next(it)
        return httpx2.Response(200, json=tool_use(name, args, count))

    return respond


def model() -> Any:
    settings = Settings(
        _env_file=None,
        llm_model="claude-haiku-5-5",
        anthropic_api_key="sk-ant-test-not-a-real-key",
        llm_max_retries=0,
    )
    return build_chat_model(settings)


def bodies(received: list[httpx2.Request]) -> list[dict[str, Any]]:
    return [json.loads(r.content) for r in received]


def tool_results(body: dict[str, Any]) -> list[dict[str, Any]]:
    """Every tool_result block of a request, in order."""
    found: list[dict[str, Any]] = []
    for message in body["messages"]:
        if isinstance(message["content"], list):
            found += [b for b in message["content"] if b.get("type") == "tool_result"]
    return found


def images_of(result: dict[str, Any]) -> list[dict[str, Any]]:
    content = result["content"]
    return [b for b in content if isinstance(content, list) and b.get("type") == "image"]


async def run_plan(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    turns: list[tuple[str, dict[str, Any]]],
    shots: list[bytes],
    config: CodingAgentConfig | None = None,
) -> tuple[list[dict[str, Any]], SecretPort]:
    received = anthropic_over_fake_http(monkeypatch, scripted(turns))
    port = SecretPort(shots)
    plan = await CodingAgent(model(), config=config).plan(
        STORY, sandbox(tmp_path, False), thread_id="t", browser=port
    )
    assert plan == PLAN
    return bodies(received), port


OPEN = ("browser_open", {"url": SITE})
SHOT = ("browser_screenshot", {"label": "home"})
LOGIN = ("browser_login", {"credential": CREDENTIAL_REF})
FINISH = ("ImplementationPlan", PLAN.model_dump())


async def test_the_real_agent_sends_the_screenshot_to_the_model_as_an_image(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent, port = await run_plan(tmp_path, monkeypatch, [OPEN, LOGIN, SHOT, FINISH], [PNG])
    assert [c for c, _ in port.calls if c in {"login", "capture"}] == ["login", "capture"]
    assert len(sent) == 4
    # the request right after the screenshot call carries the image inside the tool_result
    results = tool_results(sent[3])
    shot_result = results[-1]
    (image,) = images_of(shot_result)
    assert image["source"] == {"type": "base64", "media_type": "image/png", "data": PNG_B64}
    assert any(b["type"] == "text" and "Screenshot 1" in b["text"] for b in shot_result["content"])
    # base64 is never in a text block of any request
    for body in sent:
        for result in tool_results(body):
            content = result["content"]
            texts = [b["text"] for b in content if isinstance(content, list) and "text" in b]
            texts += [content] if isinstance(content, str) else []
            assert all(PNG_B64 not in t for t in texts)
    # earlier requests had no image yet
    assert not any(images_of(r) for body in sent[:3] for r in tool_results(body))
    # the credential value is never sent to the model (only the reference name may be)
    assert not any(SECRET in json.dumps(body) for body in sent)
    assert CREDENTIAL_REF in json.dumps(sent[2])


async def test_the_image_stays_in_history_while_the_tool_result_is_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Observed: the image is re-sent on every later request while its tool result is in history
    (the default clear trigger of 60k tokens is not reached); it is never sent twice in ONE
    request, and the tool dedups an identical second screenshot to a text note."""
    turns = [OPEN, SHOT, SHOT, ("browser_console", {}), FINISH]
    sent, _ = await run_plan(tmp_path, monkeypatch, turns, [PNG, PNG])
    per_request = [sum(len(images_of(r)) for r in tool_results(b)) for b in sent]
    assert per_request == [0, 0, 1, 1, 1]
    assert all(body_text.count(PNG_B64) <= 1 for body_text in map(json.dumps, sent))
    second = tool_results(sent[3])[-1]["content"]
    assert "Unchanged: identical to screenshot 1" in json.dumps(second)


async def test_a_large_screenshot_is_not_evicted_by_the_large_result_middleware(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    big = PNG + b"\x00" * 900_000  # far above the text eviction limit if it were counted
    sent, _ = await run_plan(tmp_path, monkeypatch, [OPEN, SHOT, FINISH], [big])
    (image,) = images_of(tool_results(sent[2])[-1])
    assert base64.b64decode(image["source"]["data"]) == big


@pytest.mark.parametrize("name", REPO_MODELS)
def test_the_models_this_repo_uses_accept_images_in_tool_results(name: str) -> None:
    profile = ChatAnthropic(model=name, api_key="k").profile
    assert profile is not None
    assert profile["image_inputs"] is True
    assert profile["image_tool_message"] is True  # UnsupportedContentMiddleware keeps the image


def test_the_bedrock_profile_accepts_images_in_tool_results() -> None:
    from langchain_aws import ChatBedrockConverse

    bedrock = ChatBedrockConverse(
        model_id=BEDROCK_MODEL,
        region_name="us-east-1",
        aws_access_key_id="a",
        aws_secret_access_key="b",
    )
    assert bedrock.profile is not None
    assert bedrock.profile["image_tool_message"] is True


async def test_old_screenshots_are_cleared_but_the_newest_keeps_its_image(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the clear trigger forced low, tool results older than the newest 5 become the
    placeholder (the old image is gone from the request); the newest screenshot stays an image."""
    other = png(2, 2)
    other_b64 = base64.b64encode(other).decode("ascii")
    console: tuple[str, dict[str, Any]] = ("browser_console", {})
    turns = [OPEN, SHOT, console, console, console, console, console, SHOT, FINISH]
    sent, _ = await run_plan(
        tmp_path, monkeypatch, turns, [PNG, other], CodingAgentConfig(clear_tool_outputs_tokens=1)
    )
    last = json.dumps(sent[-1])
    assert PNG_B64 not in last  # the first screenshot's image was cleared from the request
    assert other_b64 in last  # the newest keeps its image
    kept = [r for r in tool_results(sent[-1]) if images_of(r)]
    assert len(kept) == 1 and images_of(kept[0])[0]["source"]["data"] == other_b64
    assert "[cleared]" in last
    assert PNG_B64 in json.dumps(sent[2])  # it was visible before clearing
