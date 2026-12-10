"""LangChain exports runs to LangSmith by itself when the environment asks for it. Prompts carry
Jira and repository content, so importing this package switches that off, whatever the shell has."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest

_PROBE = """
import ai_code_change_agent
from langchain_core.callbacks.manager import CallbackManager
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.tracers.langchain import LangChainTracer

handlers = CallbackManager.configure().handlers
print(any(isinstance(h, LangChainTracer) for h in handlers))
print(FakeListChatModel(responses=["ok"]).invoke("jira text").content)
"""


@pytest.mark.parametrize(
    "name",
    [
        "LANGSMITH_TRACING",
        "LANGSMITH_TRACING_V2",
        "LANGCHAIN_TRACING_V2",
        "LANGCHAIN_TRACING",
        "LANGCHAIN_HANDLER",
    ],
)
def test_a_shell_cannot_turn_langsmith_tracing_on(name: str) -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("LANGSMITH_", "LANGCHAIN_"))}
    env |= {name: "true", "LANGSMITH_API_KEY": "lsv2-test"}
    env["LANGSMITH_ENDPOINT"] = "http://127.0.0.1:9"  # nothing listens: never a real send
    run = subprocess.run(  # noqa: S603 - a fresh interpreter, so the SDK reads a fresh environment
        [sys.executable, "-c", _PROBE], env=env, capture_output=True, text=True, timeout=60
    )
    assert run.returncode == 0, run.stderr
    assert run.stdout.split() == ["False", "ok"]
