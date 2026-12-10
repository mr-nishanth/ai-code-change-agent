"""S2138 slice 5, offline: a Story through the real workflow steps and the real coding agent.

The real `CodeChangeSteps` (via the workflow rig), the real `CodingAgent` with this project's Deep
Agent middleware, a model built by `build_chat_model` whose HTTP layer is fake (the request bodies
are inspected, nothing is sent), the real `SessionPort`, credential store and evidence sink over a
fake browser session. No Docker, no paid call, no real credential.
"""

import asyncio
import json
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx2
import pytest

from ai_code_change_agent.agents.coding.agent import CodingAgent
from ai_code_change_agent.agents.coding.configuration import StoryContext
from ai_code_change_agent.agents.coding.schemas import ImplementationPlan
from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
from ai_code_change_agent.application.browser.credentials import CredentialStore, load_credentials
from ai_code_change_agent.application.browser.evidence import (
    BrowserEvidenceContext,
    BrowserEvidenceSink,
)
from ai_code_change_agent.application.browser.ports import BrowserPort, BrowserToolError
from ai_code_change_agent.domain.browser.destinations import DestinationPolicy
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.execution.browser.adapter import SessionPort
from tests.support.attachment_files import png
from tests.support.browser_e2e import b64, credentials_file
from tests.support.models import anthropic_over_fake_http
from tests.support.workflow import PLAN, FakeAgent, Rig, make_rig
from tests.unit.agents.test_coding_agent import sandbox
from tests.unit.browser.test_multimodal_tool_result import (
    bodies,
    images_of,
    model,
    scripted,
    tool_results,
    tool_use,
)
from tests.unit.browser.test_workflow_browser import _StoryJira

SITE = "http://intranet.corp:8080/app"
STORY_WITH_SITE = f"Website: {SITE}\nAcceptance criteria:\n- greet returns Goodbye"
STORY_WITHOUT_SITE = "Acceptance criteria:\n- greet returns Goodbye"
REF, OTHER_REF = "intranet-admin", "billing-admin"
PNG = png()
PNG_B64 = b64(PNG)
FINISH = ("ImplementationPlan", PLAN.model_dump())
OPEN = ("browser_open", {"url": SITE})
SNAP: tuple[str, dict[str, Any]] = ("browser_snapshot", {})
SHOT = ("browser_screenshot", {"label": "banner"})
LOGIN = ("browser_login", {"credential": REF})


class FakeSession:
    """Stands in for BrowserSession: the runner's answers, and every command it received."""

    def __init__(self, hang: asyncio.Event | None = None) -> None:
        self.id = uuid.uuid4().hex[:24]
        self.url = "about:blank"
        self.received: list[tuple[str, dict[str, Any]]] = []
        self.hang = hang
        self.entered = asyncio.Event()

    async def request(self, cmd: str, **args: Any) -> dict[str, Any]:
        self.received.append((cmd, args))
        if cmd == "open":
            self.entered.set()
            if self.hang is not None:
                await self.hang.wait()
            self.url = args["url"]
            return {"url": self.url, "title": "Shop", "status": 200}
        if cmd == "info":
            return {"url": self.url, "title": "Shop"}
        if cmd == "snapshot":
            return {"text": '- heading "Shop banner" [level=1]', "truncated": False}
        if cmd == "screenshot":
            return {"mime_type": "image/png", "base64": PNG_B64, "bytes": len(PNG)}
        if cmd == "login":
            return {"logged_in": True, "host_ok": True}
        return {}


class OfflineProvider:
    """A BrowserProvider like DockerBrowserProvider (real SessionPort, credential store and
    evidence sink) whose sessions are FakeSessions."""

    policy = DestinationPolicy()
    ignore_hosts: frozenset[str] = frozenset()

    def __init__(self, store: CredentialStore, artifacts: Any, hang: asyncio.Event | None = None):
        self.store, self.artifacts, self.hang = store, artifacts, hang
        self.opened = self.closed = 0
        self.sessions: list[FakeSession] = []
        self.ports: list[SessionPort] = []
        self.asked: list[list[str]] = []

    def credential_refs(self, hosts: Any) -> tuple[str, ...]:
        hosts = list(hosts)
        self.asked.append(hosts)
        return self.store.refs_for_hosts(hosts)

    @asynccontextmanager
    async def open(
        self, evidence: BrowserEvidenceContext | None = None, *, targets: Any = ()
    ) -> AsyncIterator[Any]:
        self.opened += 1
        session = FakeSession(self.hang)
        self.sessions.append(session)
        sink = None
        if evidence is not None:
            context = replace(evidence, session_id=session.id)
            sink = BrowserEvidenceSink(self.artifacts, context, max_screenshots=10)
        port = SessionPort(session, credentials=self.store, sink=sink)  # type: ignore[arg-type]
        self.ports.append(port)
        try:
            yield port
        finally:
            port.close()
            self.closed += 1


class RealPlanner(FakeAgent):
    """The workflow's agent: planning is the REAL CodingAgent (fake HTTP model); implementation
    stays the rig's scripted agent (it makes no model call)."""

    def __init__(self, tmp_path: Path) -> None:
        super().__init__()
        self.real = CodingAgent(model())
        self.box = sandbox(tmp_path, False)

    async def plan(
        self,
        story: StoryContext,
        sandbox: Any,
        *,
        thread_id: str,
        checkpointer: Any = None,
        browser: Any = None,
    ) -> ImplementationPlan:
        self.threads.append(thread_id)
        self.stories.append(story)
        self.browsers.append(browser)
        return await self.real.plan(story, self.box, thread_id=thread_id, browser=browser)


def passwords() -> dict[str, str]:
    return {REF: f"offline-{uuid.uuid4().hex}", OTHER_REF: f"offline-{uuid.uuid4().hex}"}


def store(tmp_path: Path, secret: dict[str, str]) -> CredentialStore:
    entries: dict[str, dict[str, Any]] = {
        REF: {"username": "alice", "password": secret[REF], "hosts": ["intranet.corp"],
              "ports": [8080], "allow_http": True},
        OTHER_REF: {"username": "bob", "password": secret[OTHER_REF], "hosts": ["billing.corp"]},
    }  # fmt: skip
    path = credentials_file(tmp_path, entries)
    try:
        return load_credentials(path)
    finally:
        path.unlink()


async def workflow(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    text: str,
    respond: Callable[[httpx2.Request], httpx2.Response],
    *,
    secret: dict[str, str] | None = None,
    hang: asyncio.Event | None = None,
) -> tuple[Rig, OfflineProvider, list[httpx2.Request]]:
    received = anthropic_over_fake_http(monkeypatch, respond)
    rig = await make_rig(tmp_path, approval_mode="automatic")
    rig.deps.jira = _StoryJira(text)
    provider = OfflineProvider(store(tmp_path, secret or passwords()), rig.artifacts, hang)
    rig.deps.browser = provider
    rig.agent = rig.deps.agent = RealPlanner(tmp_path / "sbx")
    return rig, provider, received


def tool_names(body: dict[str, Any]) -> list[str]:
    return [t["name"] for t in body.get("tools", [])]


async def scope_of(rig: Rig) -> ArtifactScope:
    attempt = await rig.deps.changes.get_attempt(rig.attempt_id)
    return ArtifactScope(attempt.request_id, attempt.id)


async def status(rig: Rig) -> AttemptStatus:
    return (await rig.deps.changes.get_attempt(rig.attempt_id)).status


async def test_a_story_without_a_website_gets_no_browser_tools_and_never_opens_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig, provider, received = await workflow(
        tmp_path, monkeypatch, STORY_WITHOUT_SITE, scripted([FINISH])
    )
    await rig.runner.start(rig.attempt_id)
    assert await status(rig) is not AttemptStatus.FAILED
    (body,) = bodies(received)
    assert tool_names(body) and not [n for n in tool_names(body) if n.startswith("browser_")]
    assert "BROWSER (available" not in json.dumps(body)
    assert provider.opened == 0 and provider.asked == []
    assert all(s.browser_targets == () and s.browser_credentials == () for s in rig.agent.stories)


async def test_only_references_bound_to_the_story_host_reach_the_story_and_the_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret = passwords()
    rig, provider, received = await workflow(
        tmp_path, monkeypatch, STORY_WITH_SITE, scripted([FINISH]), secret=secret
    )
    await rig.runner.start(rig.attempt_id)
    assert await status(rig) is not AttemptStatus.FAILED
    assert provider.asked and all(h == ["intranet.corp"] for h in provider.asked)
    assert rig.agent.stories and all(s.browser_credentials == (REF,) for s in rig.agent.stories)
    (body,) = bodies(received)
    text = json.dumps(body)
    assert "BROWSER (available for this Story)" in text and "browser_login" in tool_names(body)
    assert {"browser_open", "browser_snapshot", "browser_screenshot"} <= set(tool_names(body))
    assert SITE in text
    assert OTHER_REF not in text  # bound to another host: never named to the agent
    assert all(value not in text for value in secret.values())
    assert provider.opened == provider.closed == 2  # planning and implementation, one each


async def test_open_snapshot_screenshot_through_the_workflow_reaches_the_model_as_an_image(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret = passwords()
    turns = [OPEN, LOGIN, SNAP, SHOT, FINISH]
    rig, provider, received = await workflow(
        tmp_path, monkeypatch, STORY_WITH_SITE, scripted(turns), secret=secret
    )
    await rig.runner.start(rig.attempt_id)
    assert await status(rig) is not AttemptStatus.FAILED
    sent = bodies(received)
    assert len(sent) == len(turns)
    # the request right after the screenshot call carries a real image inside its tool_result
    shot_result = tool_results(sent[4])[-1]
    (image,) = images_of(shot_result)
    assert image["source"] == {"type": "base64", "media_type": "image/png", "data": PNG_B64}
    assert not any(images_of(r) for body in sent[:4] for r in tool_results(body))
    # base64 is in no text block of any request, and no credential value is in any request
    for body in sent:
        for message in body["messages"]:
            blocks = message["content"] if isinstance(message["content"], list) else []
            for block in blocks:
                inner = block.get("content") if block.get("type") == "tool_result" else [block]
                texts = [inner] if isinstance(inner, str) else [b.get("text", "") for b in inner]
                assert all(PNG_B64 not in t for t in texts)
        assert all(value not in json.dumps(body) for value in secret.values())
    assert REF in json.dumps(sent[2])  # the reference name is what the model used
    # the password reached only the browser session's login command
    planning = provider.sessions[0]
    (login,) = [args for cmd, args in planning.received if cmd == "login"]
    assert login["password"] == secret[REF] and login["host"] == "intranet.corp"
    snapshot_text = json.dumps(tool_results(sent[3])[-1])
    assert "UNTRUSTED DATA" in snapshot_text and "Shop banner" in snapshot_text
    # the screenshot is evidence of this attempt, recorded with the planning session's id
    listed = await rig.artifacts.list(await scope_of(rig))
    kinds = sorted(m.kind.value for m in listed if m.kind.value.startswith("browser_"))
    assert kinds == ["browser_evidence", "browser_screenshot"]
    (record,) = [m for m in listed if m.kind is ArtifactKind.BROWSER_EVIDENCE]
    evidence = json.loads(await rig.artifacts.get(await scope_of(rig), record.id))
    assert evidence["session_id"] == planning.id and evidence["sha256"] == image_sha()
    assert all(value not in json.dumps(evidence) for value in secret.values())
    assert provider.opened == provider.closed == 2


async def test_the_model_is_told_which_credential_references_it_may_use(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig, _, received = await workflow(tmp_path, monkeypatch, STORY_WITH_SITE, scripted([FINISH]))
    await rig.runner.start(rig.attempt_id)
    (body,) = bodies(received)
    assert REF in json.dumps(body)  # the only usable reference is named somewhere in the request


def image_sha() -> str:
    import hashlib

    return hashlib.sha256(PNG).hexdigest()


async def test_a_model_failure_mid_phase_closes_the_session_and_fails_the_attempt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    count = 0

    def respond(_request: httpx2.Request) -> httpx2.Response:
        nonlocal count
        count += 1
        if count == 1:
            return httpx2.Response(200, json=tool_use(*OPEN, count))
        error = {"type": "error", "error": {"type": "invalid_request_error", "message": "boom"}}
        return httpx2.Response(400, json=error)

    rig, provider, _ = await workflow(tmp_path, monkeypatch, STORY_WITH_SITE, respond)
    await rig.runner.start(rig.attempt_id)
    assert await status(rig) is AttemptStatus.FAILED
    assert provider.opened == provider.closed == 1
    assert [c for c, _ in provider.sessions[0].received].count("open") == 1  # it was mid-phase
    with pytest.raises(BrowserToolError) as closed:
        await provider.ports[0].call("snapshot")
    assert closed.value.code == "session_closed"


async def test_a_cancellation_mid_phase_closes_the_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hang = asyncio.Event()  # never set: the page never finishes loading
    rig, provider, _ = await workflow(
        tmp_path, monkeypatch, STORY_WITH_SITE, scripted([OPEN, FINISH]), hang=hang
    )
    task = asyncio.create_task(rig.runner.start(rig.attempt_id))
    for _ in range(200):
        if provider.sessions and provider.sessions[0].entered.is_set():
            break
        await asyncio.sleep(0.05)
    assert provider.sessions and provider.sessions[0].entered.is_set()
    assert provider.opened == 1 and provider.closed == 0  # the browser is busy inside the phase
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert provider.opened == provider.closed == 1
    port: BrowserPort = provider.ports[0]
    with pytest.raises(BrowserToolError) as closed:
        await port.call("info")
    assert closed.value.code == "session_closed"
