"""SessionPort login and capture, and the Docker provider's wiring (S2138 slice 4)."""

import base64
import json
import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, cast

import pytest

from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
from ai_code_change_agent.application.artifacts.service import ArtifactService
from ai_code_change_agent.application.browser.credentials import Credential, CredentialStore
from ai_code_change_agent.application.browser.evidence import (
    BrowserEvidenceContext,
    BrowserEvidenceSink,
)
from ai_code_change_agent.application.browser.ports import BrowserToolError
from ai_code_change_agent.domain.browser.destinations import DestinationPolicy
from ai_code_change_agent.execution.browser.adapter import DockerBrowserProvider, SessionPort
from ai_code_change_agent.execution.browser.session import (
    BrowserCommandError,
    BrowserLimits,
    BrowserSession,
    BrowserSessionError,
)
from tests.support import attachment_files as files
from tests.support.local_artifact_store import LocalFilesystemArtifactStore

USER = "alice-unique-7"
PASSWORD = "s3cr3t-pw-Z9"
PAGE = {"url": "https://app.corp/login?next=/x#frag", "title": "Sign in"}


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


class FakeSession:
    """A BrowserSession that records every request and answers from a table."""

    def __init__(self, **answers: Any) -> None:
        self.id = "sess-fake"
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.answers: dict[str, Any] = {
            "info": dict(PAGE),
            "login": {"logged_in": True, "host_ok": True},
            "screenshot": {"base64": b64(files.png())},
        }
        self.answers.update(answers)

    async def request(self, cmd: str, **args: Any) -> dict[str, Any]:
        self.calls.append((cmd, args))
        answer = self.answers.get(cmd, {})
        if isinstance(answer, Exception):
            raise answer
        result = answer(args) if callable(answer) else answer
        return cast(dict[str, Any], result)

    @property
    def commands(self) -> list[str]:
        return [cmd for cmd, _ in self.calls]


def store(
    *,
    allow_http: bool = False,
    hosts: tuple[str, ...] = ("app.corp",),
    ports: frozenset[int] = frozenset({80, 443}),
) -> CredentialStore:
    credential = Credential("main", frozenset(hosts), allow_http, USER, PASSWORD, ports)
    return CredentialStore([credential])


def port_for(session: FakeSession, **kw: Any) -> SessionPort:
    return SessionPort(cast(BrowserSession, session), **kw)


# ---- login ---------------------------------------------------------------------------------


async def test_login_reads_info_first_then_sends_the_credential_once_and_only_there() -> None:
    session = FakeSession()
    result = await port_for(session, credentials=store()).login("main")
    assert result == {"logged_in": True, "host_ok": True}
    assert session.commands == ["info", "login"]
    assert session.calls[1][1] == {
        "host": "app.corp",
        "port": 443,
        "username": USER,
        "password": PASSWORD,
        "allow_http": False,
        "timeout_ms": 15000,
    }
    assert session.calls[0][1] == {}  # no value in the read of the page
    assert sum(USER in str(args) for _, args in session.calls) == 1


async def test_login_passes_allow_http_from_the_credential_only() -> None:
    session = FakeSession(info={"url": "http://app.corp:8080/", "title": ""})
    await port_for(session, credentials=store(allow_http=True, ports=frozenset({8080}))).login(
        "main"
    )
    assert session.calls[1][1]["allow_http"] is True
    assert session.calls[1][1]["host"] == "app.corp" and session.calls[1][1]["port"] == 8080


async def test_the_result_holds_only_two_booleans_whatever_the_runner_sends() -> None:
    session = FakeSession(
        login={"logged_in": 1, "host_ok": "yes", "password": PASSWORD, "username": USER, "x": 1}
    )
    result = await port_for(session, credentials=store()).login("main")
    assert result == {"logged_in": True, "host_ok": True}
    assert PASSWORD not in str(result) and USER not in str(result)
    failed = FakeSession(login={})
    assert await port_for(failed, credentials=store()).login("main") == {
        "logged_in": False,
        "host_ok": False,
    }


async def test_a_page_on_another_host_never_reaches_the_runner() -> None:
    session = FakeSession(info={"url": "https://evil.test/login", "title": "x"})
    with pytest.raises(BrowserToolError) as info:
        await port_for(session, credentials=store()).login("main")
    assert info.value.code == "credential_unavailable"
    assert session.commands == ["info"]  # no login request is ever sent


async def test_the_host_is_read_when_login_is_called_not_when_the_session_began() -> None:
    session = FakeSession()
    port = port_for(session, credentials=store())
    await port.login("main")
    session.answers["info"] = {"url": "https://evil.test/", "title": ""}  # a redirect happened
    with pytest.raises(BrowserToolError) as info:
        await port.login("main")
    assert info.value.code == "credential_unavailable"
    assert session.commands == ["info", "login", "info"]


async def test_a_subdomain_or_lookalike_of_the_bound_host_is_not_the_host() -> None:
    for url in ("https://sub.app.corp/", "https://app.corp.evil.test/", "https://xapp.corp/"):
        session = FakeSession(info={"url": url, "title": ""})
        with pytest.raises(BrowserToolError) as info:
            await port_for(session, credentials=store()).login("main")
        assert info.value.code == "credential_unavailable" and "login" not in session.commands


@pytest.mark.parametrize(
    "url",
    ["about:blank", "", "chrome-error://chromewebdata/", "file:///etc/passwd", "data:text/html,x",
     "javascript:1", "not a url", "https://user:pw@app.corp/", "ftp://app.corp/"],
)  # fmt: skip
async def test_a_page_that_is_not_an_http_page_is_a_host_mismatch(url: str) -> None:
    session = FakeSession(info={"url": url, "title": ""})
    with pytest.raises(BrowserToolError) as info:
        await port_for(session, credentials=store()).login("main")
    assert info.value.code == "login_host_mismatch"
    assert session.commands == ["info"]


async def test_a_missing_url_in_info_is_a_host_mismatch() -> None:
    session = FakeSession(info={})
    with pytest.raises(BrowserToolError) as info:
        await port_for(session, credentials=store()).login("main")
    assert info.value.code == "login_host_mismatch" and session.commands == ["info"]


async def test_an_unknown_reference_is_credential_unavailable() -> None:
    session = FakeSession()
    with pytest.raises(BrowserToolError) as info:
        await port_for(session, credentials=store()).login("nope")
    assert info.value.code == "credential_unavailable" and session.commands == ["info"]


async def test_no_credential_store_is_credential_unavailable() -> None:
    session = FakeSession()
    with pytest.raises(BrowserToolError) as info:
        await port_for(session).login("main")
    assert info.value.code == "credential_unavailable" and session.commands == ["info"]


@pytest.mark.parametrize(
    "code", ["login_form_untrusted", "login_host_mismatch", "login_failed", "no_login_form",
             "navigation_blocked", "timeout"],
)  # fmt: skip
async def test_runner_error_codes_are_kept_and_never_carry_a_value(code: str) -> None:
    error = BrowserCommandError(code, "the login form  is\nnot   trusted")
    session = FakeSession(login=error)
    with pytest.raises(BrowserToolError) as info:
        await port_for(session, credentials=store()).login("main")
    exc = info.value
    assert exc.code == code and exc.message == "the login form is not trusted"
    assert exc.__cause__ is None and exc.__suppress_context__
    for text in (str(exc), exc.message, repr(exc), exc.code):
        assert USER not in text and PASSWORD not in text


async def test_a_session_failure_during_login_is_browser_unavailable() -> None:
    session = FakeSession(login=BrowserSessionError("runner_exited"))
    with pytest.raises(BrowserToolError) as info:
        await port_for(session, credentials=store()).login("main")
    assert (info.value.code, info.value.message) == ("browser_unavailable", "runner_exited")
    assert PASSWORD not in repr(info.value)


async def test_a_session_failure_while_reading_info_stops_before_any_credential() -> None:
    session = FakeSession(info=BrowserSessionError("session_broken"))
    with pytest.raises(BrowserToolError) as info:
        await port_for(session, credentials=store()).login("main")
    assert info.value.code == "browser_unavailable" and session.commands == ["info"]


@pytest.mark.parametrize("args", [{}, {"username": USER, "password": PASSWORD, "host": "app.corp"}])
async def test_the_ordinary_call_path_refuses_login(args: dict[str, Any]) -> None:
    session = FakeSession()
    port = port_for(session, credentials=store())
    with pytest.raises(BrowserToolError) as info:
        await port.call("login", **args)
    assert info.value.code == "invalid_command"
    assert session.calls == []  # nothing, in particular no credential, was sent


async def test_other_commands_still_pass_through_call() -> None:
    session = FakeSession(info={"url": "https://app.corp/", "title": "t"})
    assert await port_for(session).call("info") == {"url": "https://app.corp/", "title": "t"}
    assert session.commands == ["info"]


async def test_nothing_secret_reaches_logs_output_or_reprs(
    capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    ok = port_for(FakeSession(), credentials=store())
    await ok.login("main")
    bad_session = FakeSession(login=BrowserCommandError("login_form_untrusted", "refused"))
    bad = port_for(bad_session, credentials=store())
    with pytest.raises(BrowserToolError) as info:
        await bad.login("main")
    out = capsys.readouterr()
    shown = " ".join(
        [out.out, out.err, caplog.text, repr(ok), str(ok), repr(bad), repr(info.value)]
    )
    assert USER not in shown and PASSWORD not in shown


async def test_login_after_close_is_session_closed_and_sends_nothing() -> None:
    session = FakeSession()
    port = port_for(session, credentials=store())
    port.close()
    with pytest.raises(BrowserToolError) as info:
        await port.login("main")
    assert info.value.code == "session_closed" and session.calls == []


# ---- capture -------------------------------------------------------------------------------


@pytest.fixture
def artifacts(tmp_path: Path) -> ArtifactService:
    return ArtifactService(LocalFilesystemArtifactStore(tmp_path / "a"))


def sink_for(
    artifacts: object, scope: ArtifactScope, *, limit: int = 3, session_id: str = "sess-1"
) -> BrowserEvidenceSink:
    context = BrowserEvidenceContext(scope, "KAN-7", session_id)
    return BrowserEvidenceSink(artifacts, context, max_screenshots=limit)  # type: ignore[arg-type]


def new_scope() -> ArtifactScope:
    return ArtifactScope(uuid.uuid4(), uuid.uuid4())


async def test_capture_without_a_sink_returns_the_image_and_says_it_was_not_saved() -> None:
    session = FakeSession(info={"url": "https://User:pw@App.corp/p?token=1#f", "title": "T"})
    out = await port_for(session).capture("home")
    assert out == {
        "png_b64": b64(files.png()),
        "mime_type": "image/png",
        "sha256": out["sha256"],
        "saved": False,
        "reason": "no_evidence_store",
        "artifact_id": None,
        "index": 0,
        "deduplicated": False,
        "host": "app.corp",
    }
    assert len(out["sha256"]) == 64
    assert session.commands == ["info", "screenshot", "info"]
    assert session.calls[1] == ("screenshot", {"full_page": False})


async def test_capture_with_a_sink_stores_the_png_and_a_sanitised_record(
    artifacts: ArtifactService,
) -> None:
    scope = new_scope()
    session = FakeSession(info={"url": "https://u:pw@App.corp/p?token=abc#f", "title": "Hi\nthere"})
    port = port_for(session, sink=sink_for(artifacts, scope))
    out = await port.capture("after login")
    assert out["saved"] is True and out["reason"] is None and out["index"] == 1
    assert out["deduplicated"] is False and out["artifact_id"].startswith("art_")
    meta = await artifacts.meta(scope, out["artifact_id"])
    assert meta.kind is ArtifactKind.BROWSER_EVIDENCE
    text = (await artifacts.get(scope, out["artifact_id"])).decode()
    record = json.loads(text)
    assert (record["url"], record["host"], record["title"]) == (
        "https://app.corp/p",
        "app.corp",
        "Hi there",
    )
    assert record["sha256"] == out["sha256"] and record["session_id"] == "sess-1"
    for leak in ("token", "abc", "pw", "#f", "u:"):
        assert leak not in record["url"]
    assert await artifacts.get(scope, record["screenshot_artifact_id"]) == files.png()


async def test_the_same_screenshot_twice_is_deduplicated(artifacts: ArtifactService) -> None:
    scope = new_scope()
    port = port_for(FakeSession(), sink=sink_for(artifacts, scope))
    first = await port.capture("a")
    second = await port.capture("b")
    assert (first["deduplicated"], second["deduplicated"], second["index"]) == (False, True, 1)
    assert second["saved"] is True and second["artifact_id"] != first["artifact_id"]
    kinds = [m.kind for m in await artifacts.list(scope)]
    assert kinds.count(ArtifactKind.BROWSER_SCREENSHOT) == 1


async def test_the_screenshot_limit_is_reported_and_the_image_is_still_returned(
    artifacts: ArtifactService,
) -> None:
    scope = new_scope()
    session = FakeSession()
    port = port_for(session, sink=sink_for(artifacts, scope, limit=1))
    await port.capture("a")
    session.answers["screenshot"] = {"base64": b64(files.png(2, 2))}
    out = await port.capture("b")
    assert (out["saved"], out["reason"], out["artifact_id"]) == (False, "screenshot_limit", None)
    assert out["png_b64"] == b64(files.png(2, 2))


class BrokenArtifacts:
    async def list(self, scope: ArtifactScope) -> list[Any]:
        return []

    async def put(self, *args: Any, **kw: Any) -> Any:
        raise RuntimeError(f"disk full for {USER}")


async def test_a_failing_store_is_not_saved_but_the_image_is_returned() -> None:
    session = FakeSession()
    port = port_for(session, sink=sink_for(BrokenArtifacts(), new_scope()))
    out = await port.capture("x")
    assert (out["saved"], out["reason"], out["artifact_id"]) == (False, "store_failed", None)
    assert out["png_b64"] == b64(files.png()) and out["host"] == "app.corp"
    assert USER not in repr(out)


def corrupted() -> str:
    raw = bytearray(files.png())
    raw[-20] ^= 0xFF
    return b64(bytes(raw))


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        ({"base64": corrupted()}, "truncated_or_corrupt"),
        ({"base64": b64(files.png()[:-5])}, "truncated_or_corrupt"),
        ({"base64": b64(files.jpeg())}, "not_png"),
        ({"base64": b64(files.gif())}, "not_png"),
        ({"base64": "not base64 !!"}, "not_base64"),
        ({"base64": "data:image/png;base64," + b64(files.png())}, "not_base64"),
        ({"base64": ""}, "empty"),
        ({}, "empty"),
        ({"base64": "A" * 100_000}, "too_large"),
    ],
)
async def test_an_invalid_screenshot_is_refused_and_nothing_is_stored(
    artifacts: ArtifactService, answer: dict[str, Any], reason: str
) -> None:
    scope = new_scope()
    session = FakeSession(screenshot=answer)
    port = port_for(session, sink=sink_for(artifacts, scope), screenshot_max_bytes=10_000)
    with pytest.raises(BrowserToolError) as info:
        await port.capture("x")
    assert (info.value.code, info.value.message) == ("screenshot_invalid", reason)
    assert await artifacts.list(scope) == []
    assert session.commands == ["info", "screenshot"]  # a bad image is refused before the re-read


async def test_a_valid_png_over_the_configured_size_is_too_large(
    artifacts: ArtifactService,
) -> None:
    size = len(files.png())
    session = FakeSession()
    with pytest.raises(BrowserToolError) as info:
        await port_for(session, screenshot_max_bytes=size - 1).capture("x")
    assert info.value.message == "too_large"
    assert (await port_for(session, screenshot_max_bytes=size).capture("x"))["saved"] is False


async def test_disabled_screenshots_send_nothing(artifacts: ArtifactService) -> None:
    scope = new_scope()
    session = FakeSession()
    port = port_for(session, sink=sink_for(artifacts, scope), screenshots_enabled=False)
    with pytest.raises(BrowserToolError) as info:
        await port.capture("x")
    assert info.value.code == "screenshots_disabled"
    assert session.calls == [] and await artifacts.list(scope) == []


async def test_capture_after_close_is_session_closed() -> None:
    port = port_for(FakeSession())
    port.close()
    with pytest.raises(BrowserToolError) as info:
        await port.capture("x")
    assert info.value.code == "session_closed"


async def test_a_runner_error_while_capturing_keeps_its_code() -> None:
    session = FakeSession(screenshot=BrowserCommandError("timeout", "slow  page"))
    with pytest.raises(BrowserToolError) as info:
        await port_for(session).capture("x")
    assert (info.value.code, info.value.message) == ("timeout", "slow page")


async def test_the_label_can_not_smuggle_a_secret_into_the_record(
    artifacts: ArtifactService,
) -> None:
    scope = new_scope()
    port = port_for(FakeSession(), sink=sink_for(artifacts, scope))
    out = await port.capture("done password=hunter2hunter2")
    text = (await artifacts.get(scope, out["artifact_id"])).decode()
    assert "hunter2" not in text


# ---- provider ------------------------------------------------------------------------------


class Opened:
    def __init__(self) -> None:
        self.kwargs: list[dict[str, Any]] = []
        self.session = FakeSession()


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> Opened:
    state = Opened()

    @asynccontextmanager
    async def fake_open(**kwargs: Any) -> AsyncIterator[FakeSession]:
        state.kwargs.append(kwargs)
        yield state.session

    monkeypatch.setattr(BrowserSession, "open", staticmethod(fake_open))
    return state


def provider(**kw: Any) -> DockerBrowserProvider:
    return DockerBrowserProvider(
        runner=cast(Any, object()),
        image="img:1",
        limits=BrowserLimits(),
        policy=DestinationPolicy(),
        **kw,
    )


def test_credential_refs_are_names_for_the_given_hosts_only() -> None:
    both = CredentialStore(
        [
            Credential("a-ref", frozenset({"a.corp"}), False, USER, PASSWORD),
            Credential("b-ref", frozenset({"b.corp"}), False, "u2", "p2"),
        ]
    )
    p = provider(credentials=both)
    assert p.credential_refs(["a.corp"]) == ("a-ref",)
    assert p.credential_refs(["A.CORP.", "b.corp"]) == ("a-ref", "b-ref")
    assert p.credential_refs(["c.corp"]) == () and p.credential_refs([]) == ()
    assert USER not in repr(p.credential_refs(["a.corp"]))


def test_without_a_store_there_are_no_references() -> None:
    assert provider().credential_refs(["a.corp"]) == ()


async def test_open_passes_the_session_arguments_and_closes_the_port(opened: Opened) -> None:
    p = provider(deny_hosts=("x.corp",), deny_ports=(9200,), deny_ips=("10.9.9.9",))
    async with p.open() as port:
        assert await port.call("info") == PAGE
    kwargs = opened.kwargs[0]
    assert kwargs["image"] == "img:1" and kwargs["deny_hosts"] == ("x.corp",)
    assert kwargs["deny_ports"] == (9200,) and kwargs["deny_ips"] == ("10.9.9.9",)
    with pytest.raises(BrowserToolError) as info:
        await port.call("info")
    assert info.value.code == "session_closed"


async def test_open_with_evidence_builds_a_sink_bound_to_the_real_session_id(
    opened: Opened, artifacts: ArtifactService
) -> None:
    scope = new_scope()
    evidence = BrowserEvidenceContext(scope, "KAN-7", "placeholder-session")
    async with provider(artifacts=artifacts).open(evidence) as port:
        out = await port.capture("x")
    assert out["saved"] is True
    record = json.loads(await artifacts.get(scope, out["artifact_id"]))
    assert record["session_id"] == "sess-fake" and record["issue_key"] == "KAN-7"


async def test_open_with_credentials_lets_the_port_log_in(opened: Opened) -> None:
    async with provider(credentials=store()).open() as port:
        assert await port.login("main") == {"logged_in": True, "host_ok": True}
        with pytest.raises(BrowserToolError):
            await port.call("login", username=USER)
    assert [c for c in opened.session.commands if c == "login"] == ["login"]


@pytest.mark.parametrize(
    ("with_evidence", "with_artifacts", "enabled"),
    [(False, True, True), (True, False, True), (True, True, False)],
)
async def test_no_sink_unless_evidence_artifacts_and_screenshots_are_all_present(
    opened: Opened,
    artifacts: ArtifactService,
    with_evidence: bool,
    with_artifacts: bool,
    enabled: bool,
) -> None:
    evidence = BrowserEvidenceContext(new_scope(), "KAN-7", "s") if with_evidence else None
    p = provider(artifacts=artifacts if with_artifacts else None, screenshots_enabled=enabled)
    async with p.open(evidence) as port:
        if enabled:
            out = await port.capture("x")
            assert (out["saved"], out["reason"]) == (False, "no_evidence_store")
        else:
            with pytest.raises(BrowserToolError) as info:
                await port.capture("x")
            assert info.value.code == "screenshots_disabled"


async def test_the_size_and_count_limits_reach_the_port(
    opened: Opened, artifacts: ArtifactService
) -> None:
    scope = new_scope()
    p = provider(artifacts=artifacts, screenshot_max_bytes=len(files.png()) - 1)
    async with p.open(BrowserEvidenceContext(scope, "K-1", "s")) as port:
        with pytest.raises(BrowserToolError) as info:
            await port.capture("x")
    assert info.value.message == "too_large"
    opened.session.answers["screenshot"] = {"base64": b64(files.png())}
    one = provider(artifacts=artifacts, max_screenshots=1)
    async with one.open(BrowserEvidenceContext(scope, "K-1", "s")) as port:
        assert (await port.capture("a"))["saved"] is True
        opened.session.answers["screenshot"] = {"base64": b64(files.png(2, 2))}
        assert (await port.capture("b"))["reason"] == "screenshot_limit"
