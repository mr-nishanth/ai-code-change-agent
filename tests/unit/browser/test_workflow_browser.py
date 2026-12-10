"""S2138 slice 3 in the whole workflow: Story targets, one fresh session per agent phase run, no
browser without a target, cleanup on every exit path, and a browser that cannot start never fails
the attempt."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.browser.ports import BrowserToolError
from ai_code_change_agent.application.jira.models import JiraIssue, JiraRichText
from ai_code_change_agent.domain.browser.destinations import DestinationPolicy
from ai_code_change_agent.domain.changes.states import AttemptStatus
from tests.support.workflow import FakeJira, Rig, make_rig

JIRA_HOST = "acme.atlassian.net"


class _Port:
    def __init__(self) -> None:
        self.closed = False

    async def call(self, cmd: str, **args: Any) -> dict[str, Any]:
        if self.closed:
            raise BrowserToolError("session_closed")
        return {}

    async def login(self, credential: str) -> dict[str, Any]:
        return await self.call("login")

    async def capture(self, label: str) -> dict[str, Any]:
        return await self.call("capture")


class FakeProvider:
    policy = DestinationPolicy()
    ignore_hosts = frozenset({JIRA_HOST})

    def __init__(self, fail: Exception | None = None) -> None:
        self.fail, self.opened, self.closed = fail, 0, 0
        self.ports: list[_Port] = []
        self.evidence: list[Any] = []

    refs: tuple[str, ...] = ()

    def credential_refs(self, hosts: Any) -> tuple[str, ...]:
        self.asked_for = sorted(hosts)
        return self.refs

    @asynccontextmanager
    async def open(self, evidence: Any = None, *, targets: Any = ()) -> Any:
        self.targets = list(targets)
        self.evidence.append(evidence)
        self.opened += 1
        if self.fail is not None:
            raise self.fail
        port = _Port()
        self.ports.append(port)
        try:
            yield port
        finally:
            port.closed = True
            self.closed += 1


class _StoryJira(FakeJira):
    def __init__(self, text: str) -> None:
        self.text = text

    async def get_issue(self, issue_ref: str) -> JiraIssue:
        issue = await super().get_issue(issue_ref)
        return issue.model_copy(update={"description": JiraRichText(text=self.text)})


async def rig_for(tmp_path: Path, text: str | None, provider: FakeProvider | None) -> Rig:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    if text is not None:
        rig.deps.jira = _StoryJira(text)
    rig.deps.browser = provider
    return rig


async def status(rig: Rig) -> AttemptStatus:
    return (await rig.deps.changes.get_attempt(rig.attempt_id)).status


async def test_a_story_without_a_website_never_starts_a_browser(tmp_path: Path) -> None:
    provider = FakeProvider()
    rig = await rig_for(tmp_path, "Acceptance criteria:\n- greet returns Goodbye", provider)
    await rig.runner.start(rig.attempt_id)
    assert provider.opened == 0
    assert rig.agent.browsers and all(b is None for b in rig.agent.browsers)
    assert all(not s.browser_targets and not s.browser_notes for s in rig.agent.stories)


async def test_a_labelled_target_gets_one_fresh_session_per_phase_run(tmp_path: Path) -> None:
    provider = FakeProvider()
    text = "Website: http://intranet.corp:8080/app\nAcceptance criteria:\n- greet returns Goodbye"
    rig = await rig_for(tmp_path, text, provider)
    await rig.runner.start(rig.attempt_id)
    assert len(rig.agent.browsers) >= 2  # planning and implementation
    assert provider.opened == len(rig.agent.browsers) == provider.closed
    assert len({id(p) for p in provider.ports}) == provider.opened  # never reused
    assert all(p.closed for p in provider.ports)  # closed once its phase ended
    for story in rig.agent.stories:
        assert [t.url for t in story.browser_targets] == ["http://intranet.corp:8080/app"]


async def test_the_target_is_not_the_jira_site_or_a_documentation_link(tmp_path: Path) -> None:
    provider = FakeProvider()
    text = f"See docs: https://docs.example.org/guide\nTicket https://{JIRA_HOST}/browse/KAN-1"
    rig = await rig_for(tmp_path, text, provider)
    await rig.runner.start(rig.attempt_id)
    assert provider.opened == 0 and all(not s.browser_targets for s in rig.agent.stories)


async def test_ambiguous_unlabelled_urls_browse_nothing_and_say_so(tmp_path: Path) -> None:
    provider = FakeProvider()
    rig = await rig_for(tmp_path, "http://a.corp/x and http://b.corp/y", provider)
    await rig.runner.start(rig.attempt_id)
    assert provider.opened == 0
    story = rig.agent.stories[0]
    assert not story.browser_targets and "none is labelled" in story.browser_notes[0]


async def test_private_and_plain_http_targets_are_kept(tmp_path: Path) -> None:
    provider = FakeProvider()
    rig = await rig_for(tmp_path, "Staging URL: http://10.1.2.3:3000/login", provider)
    await rig.runner.start(rig.attempt_id)
    assert [t.url for t in rig.agent.stories[0].browser_targets] == ["http://10.1.2.3:3000/login"]


async def test_infrastructure_targets_are_refused_before_any_browser(tmp_path: Path) -> None:
    provider = FakeProvider()
    rig = await rig_for(tmp_path, "Website: http://169.254.169.254/latest/meta-data", provider)
    await rig.runner.start(rig.attempt_id)
    assert provider.opened == 0 and "refused" in rig.agent.stories[0].browser_notes[0]


async def test_disabled_browser_ignores_urls_and_leaves_the_story_unchanged(tmp_path: Path) -> None:
    rig = await rig_for(tmp_path, "Website: http://intranet.corp:8080/app", None)
    await rig.runner.start(rig.attempt_id)
    assert all(not s.browser_targets and not s.browser_notes for s in rig.agent.stories)
    assert all(b is None for b in rig.agent.browsers)


async def test_a_browser_that_cannot_start_does_not_fail_the_attempt(tmp_path: Path) -> None:
    class BoomError(Exception):
        code = "docker_unavailable"

    provider = FakeProvider(fail=BoomError())
    rig = await rig_for(tmp_path, "Website: http://intranet.corp:8080/app", provider)
    await rig.runner.start(rig.attempt_id)
    assert await status(rig) is not AttemptStatus.FAILED
    assert all(b is None for b in rig.agent.browsers)
    story = rig.agent.stories[0]
    assert not story.browser_targets and "browser_unavailable" in story.browser_notes[-1]


async def test_an_agent_failure_still_closes_the_session(tmp_path: Path) -> None:
    provider = FakeProvider()
    rig = await rig_for(tmp_path, "Website: http://intranet.corp:8080/app", provider)

    async def boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("model exploded")

    rig.agent.plan = boom  # type: ignore[method-assign]
    await rig.runner.start(rig.attempt_id)
    assert provider.opened == 1 and provider.closed == 1 and provider.ports[0].closed
    assert await status(rig) is AttemptStatus.FAILED


async def test_a_phase_timeout_still_closes_the_session(tmp_path: Path) -> None:
    provider = FakeProvider()
    rig = await rig_for(tmp_path, "Website: http://intranet.corp:8080/app", provider)

    async def slow(*args: Any, **kwargs: Any) -> Any:
        async with asyncio.timeout(0.05):
            await asyncio.sleep(5)

    rig.agent.plan = slow  # type: ignore[method-assign]
    await rig.runner.start(rig.attempt_id)
    assert provider.opened == provider.closed == 1


async def test_cancellation_still_closes_the_session(tmp_path: Path) -> None:
    provider = FakeProvider()
    rig = await rig_for(tmp_path, "Website: http://intranet.corp:8080/app", provider)
    entered = asyncio.Event()

    async def hang(*args: Any, **kwargs: Any) -> Any:
        entered.set()
        await asyncio.sleep(60)

    rig.agent.plan = hang  # type: ignore[method-assign]
    task = asyncio.create_task(rig.runner.start(rig.attempt_id))
    await asyncio.wait_for(entered.wait(), 10)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert provider.opened == provider.closed == 1 and provider.ports[0].closed


async def test_a_cleanup_failure_after_the_agent_finished_keeps_the_result() -> None:
    from dataclasses import replace

    from ai_code_change_agent.agents.coding.configuration import StoryBrowserTarget, StoryContext
    from ai_code_change_agent.orchestration.browser import browser_for_phase

    class Flaky(FakeProvider):
        @asynccontextmanager
        async def open(self, evidence: Any = None, *, targets: Any = ()) -> Any:
            async with super().open(evidence, targets=targets) as port:
                yield port
            raise RuntimeError("docker rm failed")  # cleanup problem after the phase

    story = StoryContext("S-1", "s", None, (), "r", "c" * 40)
    story = replace(story, browser_targets=(StoryBrowserTarget("http://a.corp/"),))
    async with browser_for_phase(Flaky(), story) as (_, port):
        assert port is not None
    with pytest.raises(ValueError, match="agent failed"):  # the agent's own error still propagates
        async with browser_for_phase(FakeProvider(), story):
            raise ValueError("agent failed")


async def test_an_implementation_phase_failure_or_cancellation_closes_its_session(
    tmp_path: Path,
) -> None:
    provider = FakeProvider()
    rig = await rig_for(tmp_path, "Website: http://intranet.corp:8080/app", provider)
    entered = asyncio.Event()

    async def hang(*args: Any, **kwargs: Any) -> Any:
        entered.set()
        await asyncio.sleep(60)

    rig.agent.implement = hang  # type: ignore[method-assign]
    task = asyncio.create_task(rig.runner.start(rig.attempt_id))
    await asyncio.wait_for(entered.wait(), 10)
    assert provider.opened == 2 and provider.closed == 1  # planning's session already closed
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert provider.closed == 2 and all(p.closed for p in provider.ports)


async def test_each_repair_run_opens_its_own_session_after_the_previous_closed(
    tmp_path: Path,
) -> None:
    events: list[str] = []

    class Ordered(FakeProvider):
        @asynccontextmanager
        async def open(self, evidence: Any = None, *, targets: Any = ()) -> Any:
            events.append("open")
            async with super().open(evidence, targets=targets) as port:
                yield port
            events.append("close")

    provider = Ordered()
    rig = await rig_for(tmp_path, "Website: http://intranet.corp:8080/app", provider)
    rig.agent.edits = [
        {"app/greeting.py": b"x = 1\n", "app/extra.py": b"y = 2\n"},  # outside the plan: fails
        rig.agent.edits[0],
    ]
    await rig.runner.start(rig.attempt_id)
    assert provider.opened >= 3  # planning, implementation, at least one repair
    assert events == ["open", "close"] * provider.opened  # never two sessions at once
    assert len({id(p) for p in provider.ports}) == provider.opened


async def test_two_jobs_sharing_one_provider_never_share_a_session(tmp_path: Path) -> None:
    provider = FakeProvider()
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    a = await rig_for(tmp_path / "a", "Website: http://intranet.corp:8080/app", provider)
    b = await rig_for(tmp_path / "b", "Website: http://intranet.corp:8080/app", provider)
    await asyncio.gather(a.runner.start(a.attempt_id), b.runner.start(b.attempt_id))
    assert len({id(p) for p in provider.ports}) == provider.opened == provider.closed
    seen = [id(x) for x in a.agent.browsers + b.agent.browsers]
    assert len(set(seen)) == len(seen)


def test_other_refused_urls_are_noted_next_to_the_selected_target() -> None:
    from ai_code_change_agent.agents.coding.configuration import StoryContext
    from ai_code_change_agent.orchestration.browser import with_browser_targets

    story = StoryContext(
        "S-1", "s", "Website: http://ok.corp/\nalso http://169.254.169.254/x", (), "r", "c" * 40
    )
    out = with_browser_targets(story, FakeProvider())
    assert [t.url for t in out.browser_targets] == ["http://ok.corp/"]
    assert out.browser_notes == ("1 other URL(s) in the issue were refused.",)


async def test_credential_references_for_the_target_hosts_reach_the_story_and_evidence_scope(
    tmp_path: Path,
) -> None:
    provider = FakeProvider()
    provider.refs = ("staging-account",)
    rig = await rig_for(tmp_path, "Website: http://intranet.corp:8080/app", provider)
    await rig.runner.start(rig.attempt_id)
    assert provider.asked_for == ["intranet.corp"]  # only the Story's target hosts
    assert all(s.browser_credentials == ("staging-account",) for s in rig.agent.stories)
    assert len(provider.evidence) == provider.opened >= 2
    ctx = provider.evidence[0]
    assert ctx.issue_key == "SHOP-1" and ctx.scope.attempt_id == rig.attempt_id
    assert ctx.session_id == ""  # the provider fills in its own session id


async def test_a_browser_that_cannot_start_also_hides_the_credential_references(
    tmp_path: Path,
) -> None:
    provider = FakeProvider(fail=RuntimeError("docker down"))
    provider.refs = ("staging-account",)
    rig = await rig_for(tmp_path, "Website: http://intranet.corp:8080/app", provider)
    await rig.runner.start(rig.attempt_id)
    assert all(not s.browser_credentials for s in rig.agent.stories)


async def test_without_a_website_nothing_asks_for_credentials(tmp_path: Path) -> None:
    provider = FakeProvider()
    provider.refs = ("staging-account",)
    rig = await rig_for(tmp_path, "Acceptance criteria:\n- greet returns Goodbye", provider)
    await rig.runner.start(rig.attempt_id)
    assert all(not s.browser_credentials for s in rig.agent.stories) and provider.opened == 0


async def test_a_tool_call_after_the_phase_fails_safely(tmp_path: Path) -> None:
    provider = FakeProvider()
    rig = await rig_for(tmp_path, "Website: http://intranet.corp:8080/app", provider)
    await rig.runner.start(rig.attempt_id)
    stale = rig.agent.browsers[0]
    with pytest.raises(BrowserToolError) as err:
        await stale.call("snapshot")
    assert err.value.code == "session_closed"
