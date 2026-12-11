"""Regression tests for the independent security review of S2138 slice 4 (M1, M2, L2, L3, L4, L6).

Report: .work/s5-security-fixes-report.md. No browser and no Docker: the Playwright driver is driven
with stub objects, the adapter with a fake session."""

import asyncio
import json
import os
import threading
import time
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from ai_code_change_agent.application.browser.credentials import (
    MIN_VALUE_CHARS,
    CredentialError,
    load_credentials,
)
from ai_code_change_agent.application.browser.ports import BrowserToolError
from ai_code_change_agent.execution.browser import protocol, runner, session
from ai_code_change_agent.execution.browser.adapter import (
    MAX_FAILED_LOGINS_PER_ATTEMPT,
    LoginAttempts,
    SessionPort,
)
from ai_code_change_agent.execution.browser.session import BrowserCommandError, BrowserSession
from tests.unit.browser.test_agent_tools import FakePort, make, run
from tests.unit.browser.test_login_adapter import FakeSession, store
from tests.unit.browser.test_runner import FakeDriver
from tests.unit.browser.test_runner_driver import Route, driver

_E = protocol.ErrorCode
SECRET = "S3cret-Test-Pass!"
ORIGIN = ("http", "app.corp", 8080)


def nav(url: str, method: str = "GET") -> Route:
    route = Route(url, method)
    route.request.resource_type = "document"
    route.request.is_navigation_request = lambda: True
    return route


async def decide(d: runner.PlaywrightDriver, route: Route) -> str:
    await d._route(route)
    return route.outcome


# ---- M1: a failed login's page gets no request out while it is discarded ----------------------


class FakeContext:
    """A browser context: records the order of events; its close() lets the page of this context
    try to send requests (a script reacting to unload), through the driver's own route handler."""

    def __init__(
        self, name: str, events: list[str], d: runner.PlaywrightDriver | None = None
    ) -> None:
        self.name, self.events, self.d = name, events, d
        self.tried: dict[str, str] = {}
        self.fail_close = False
        self.hang_close = False

    def set_default_navigation_timeout(self, _ms: int) -> None: ...
    def set_default_timeout(self, _ms: int) -> None: ...
    def on(self, *_: Any) -> None: ...

    async def route(self, *_: Any) -> None: ...
    async def route_web_socket(self, *_: Any) -> None: ...

    async def storage_state(self, **_: Any) -> dict[str, Any]:
        return {"cookies": [], "origins": []}

    async def new_cdp_session(self, _page: Any) -> Any:
        async def send(*_: Any) -> None: ...
        async def detach() -> None: ...

        return SimpleNamespace(send=send, detach=detach)

    async def new_page(self) -> Any:
        self.events.append(f"{self.name}.new_page")
        return SimpleNamespace(on=lambda *_: None, url="about:blank")

    async def close(self) -> None:
        self.events.append(f"{self.name}.close")
        if self.d is not None:  # the old page's scripts try to get the typed value out
            for url in (
                "http://app.corp:8080/collect?pw=x",  # its own origin
                "http://other.corp/collect?pw=x",  # another (proxy-allowed) host
                "https://cdn.example/pixel.gif?pw=x",
            ):
                route = Route(url, "GET")
                await self.d._route(route)
                self.tried[url] = route.outcome
        if self.hang_close:
            await asyncio.sleep(3600)
        if self.fail_close:
            raise RuntimeError("target closed")


class FakeBrowser:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.made: list[FakeContext] = []

    async def new_context(self, **_: Any) -> FakeContext:
        self.events.append("browser.new_context")
        ctx = FakeContext(f"ctx{len(self.made) + 1}", self.events)
        self.made.append(ctx)
        return ctx

    def is_connected(self) -> bool:
        return True


def driver_with_context() -> tuple[runner.PlaywrightDriver, FakeContext, list[str]]:
    d = driver()
    events: list[str] = []
    old = FakeContext("old", events, d)
    d._context = old
    d._browser = FakeBrowser(events)
    return d, old, events


async def test_the_reset_closes_the_old_context_before_it_opens_a_new_one() -> None:
    d, old, events = driver_with_context()
    d._login_origin = ORIGIN
    await d._reset_context()
    assert events.index("old.close") < events.index("browser.new_context")
    assert d._context is not old and d._quarantined is False


async def test_nothing_leaves_while_the_page_that_saw_the_password_is_being_closed() -> None:
    d, old, _ = driver_with_context()
    d._login_origin = ORIGIN
    await d._reset_context()
    assert old.tried and set(old.tried.values()) == {"abort"}  # even its own origin


async def test_a_failed_login_keeps_the_origin_lock_until_the_old_context_is_gone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    d, old, events = driver_with_context()
    d._page = SimpleNamespace(url="http://app.corp:8080/login")
    seen_during_close: list[object] = []

    async def typed_then_failed(*_: Any) -> tuple[bool, bool]:
        d._login_origin = ORIGIN  # as _attempt_login does just before it types
        raise runner.RunnerError(_E.LOGIN_FAILED, "the login request failed")

    real_close = old.close

    async def close() -> None:
        seen_during_close.append(d._login_origin)
        await real_close()

    old.close = close  # type: ignore[method-assign]
    monkeypatch.setattr(d, "_attempt_login", typed_then_failed)
    with pytest.raises(runner.RunnerError) as err:
        await d.login("app.corp", 8080, "alice", SECRET, True, 5000)
    assert err.value.code == _E.LOGIN_FAILED
    assert seen_during_close == [ORIGIN]  # the lock was still on while the old page lived
    assert set(old.tried.values()) == {"abort"}
    assert d._login_origin is None and d._quarantined is False and not d.crashed.is_set()
    assert "browser.new_context" in events
    # afterwards ordinary read-only browsing works again on the fresh context
    assert await decide(d, Route("http://other.corp/page")) == "continue"


async def test_a_reset_that_fails_keeps_everything_blocked_and_stops_the_runner() -> None:
    d, old, _ = driver_with_context()
    old.fail_close = True
    d._page = SimpleNamespace(url="http://app.corp:8080/login")

    async def failed(*_: Any) -> tuple[bool, bool]:
        d._login_origin = ORIGIN
        return False, True

    d._attempt_login = failed  # type: ignore[method-assign,assignment]
    out = await d.login("app.corp", 8080, "alice", SECRET, True, 5000)
    assert out == {"logged_in": False, "host_ok": True}
    assert d.crashed.is_set() and d._quarantined is True
    assert await decide(d, Route("http://app.corp:8080/home")) == "abort"


async def test_a_successful_login_does_not_reset_nor_quarantine() -> None:
    d, _old, events = driver_with_context()
    d._page = SimpleNamespace(url="http://app.corp:8080/login", frames=[])

    async def ok(*_: Any) -> tuple[bool, bool]:
        d._login_origin = ORIGIN
        return True, True

    d._attempt_login = ok  # type: ignore[method-assign,assignment]
    assert await d.login("app.corp", 8080, "alice", SECRET, True, 5000) == {
        "logged_in": True,
        "host_ok": True,
    }
    assert events == [] and d._login_origin is None and d._quarantined is False


# ---- L3: the login always answers inside the worker's request limit ---------------------------


def test_the_reset_bound_fits_inside_the_workers_margin() -> None:
    reset = protocol.LOGIN_RESET_TIMEOUT_MS / 1000
    assert reset == runner._LOGIN_RESET_SECONDS
    assert reset + 2 <= session._TIMEOUT_MARGIN  # 2 s for everything around the two bounded parts


async def test_a_slow_login_and_a_hanging_reset_still_answer_in_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    d, old, _ = driver_with_context()
    old.hang_close = True
    d._page = SimpleNamespace(url="http://app.corp:8080/login")
    monkeypatch.setattr(runner, "_LOGIN_RESET_SECONDS", 0.2)

    async def hangs(*_: Any) -> tuple[bool, bool]:
        d._login_origin = ORIGIN
        await asyncio.sleep(3600)  # fills, submit and navigation never finish
        return True, True

    d._attempt_login = hangs  # type: ignore[method-assign,assignment]
    start = time.monotonic()
    with pytest.raises(runner.RunnerError) as err:
        await d.login("app.corp", 8080, "alice", SECRET, True, 300)
    elapsed = time.monotonic() - start
    assert err.value.code == _E.TIMEOUT  # a runner answer (login timed out), not a dead session
    assert elapsed < 0.3 + 0.2 + 0.5
    assert d.crashed.is_set() and d._quarantined is True  # the reset did not finish: fail closed


# ---- M2: a GET whose QUERY asks for a state change ---------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://app.corp/items/9?action=remove",
        "http://app.corp/items/9?action=removeItem",
        "http://app.corp/items/9?_method=DELETE",
        "http://app.corp/items/9?_method=put",
        "http://app.corp/items/9?%5Fmethod=DELETE",  # encoded name
        "http://app.corp/items/9?_method=%2544ELETE",  # double-encoded value
        "http://app.corp/items/9?X-HTTP-Method-Override=PATCH",
        "http://app.corp/account?do=logout",
        "http://app.corp/account?op=cancelOrder",
        "http://app.corp/account?cmd=sign_out",
        "http://app.corp/account?logout",
        "http://app.corp/account?logOut=1",
        "http://app.corp/items?delete=9",
        "http://app.corp/items?id=9;action=delete",  # ; separator
        "http://app.corp/items?id=9%26action%3Ddelete",  # a %26 hides a second parameter
        "http://app.corp/items?id=9%2526action%253Dunsubscribe",  # ...even twice encoded
        "http://app.corp/subs?Action=Unsubscribe+all",
    ],
)
async def test_a_navigation_whose_query_asks_for_a_state_change_is_refused(url: str) -> None:
    assert runner._changes_state(url)
    assert await decide(driver(), nav(url)) == "abort"


@pytest.mark.parametrize(
    "url",
    [
        "http://app.corp/search?q=delete+account",  # a search for the words is fine
        "http://app.corp/users?include_disabled=1",
        "http://app.corp/list?sort=removed_at&page=2",
        "http://app.corp/items/9?_method=GET",
        "http://app.corp/items/9?action=view",
        "http://app.corp/help?topic=how+to+cancel",
        "http://app.corp/login?next=/dashboard",
    ],
)
async def test_ordinary_queries_still_open(url: str) -> None:
    assert not runner._changes_state(url)
    assert await decide(driver(), nav(url)) == "continue"


def test_a_login_form_posting_to_a_state_changing_query_is_not_a_login_form() -> None:
    action = "https://app.corp/session?action=delete"
    targets = {"ok": True, "submits": [{"action": action, "method": "post", "target": ""}]}
    with pytest.raises(runner.RunnerError) as err:
        runner.PlaywrightDriver._check_login_targets(targets, "https", "app.corp", 443)
    assert err.value.code == _E.LOGIN_FORM_UNTRUSTED


async def test_browser_open_already_refuses_a_query_outside_the_storys_own_urls() -> None:
    # the agent-side check (browser_tools) was not path-only: a non-Story URL may not carry any
    # query, and the Story's own URLs are opened as written (then judged by the runner, above)
    tools, port = make(FakePort())
    out = await run(tools, "browser_open", url="http://intranet.corp:8080/x?action=remove")
    assert str(out).startswith("REFUSED: url_too_detailed") and port.calls == []


# ---- L2: scrub first, then cut; short credentials are refused ----------------------------------


def straddling(limit: int) -> str:
    """Text whose cut at `limit` would split SECRET and leave its start."""
    return "x" * (limit - 5) + SECRET + "y" * 50


async def test_title_and_url_are_scrubbed_before_they_are_cut() -> None:
    d = driver()
    d._secrets = {SECRET}

    class Page:
        url = "http://app.corp/" + straddling(protocol.MAX_URL_CHARS)[16:]

        async def title(self) -> str:
            return straddling(protocol.MAX_TITLE_CHARS)

    d._page = Page()
    state = await d.info()
    for key, limit in (("url", protocol.MAX_URL_CHARS), ("title", protocol.MAX_TITLE_CHARS)):
        assert SECRET[:4] not in state[key] and len(state[key]) == limit


async def test_console_and_page_errors_are_scrubbed_before_they_are_cut() -> None:
    d = driver()
    d._secrets = {SECRET}
    d._on_console(SimpleNamespace(text=straddling(protocol.MAX_CONSOLE_TEXT), type="log"))
    d._on_page_error(straddling(protocol.MAX_CONSOLE_TEXT))
    out = await d.console()
    assert SECRET[:4] not in json.dumps(out)
    assert len(out["messages"][0]["text"]) == protocol.MAX_CONSOLE_TEXT


async def test_a_secret_learned_after_a_message_was_kept_is_still_scrubbed_whole() -> None:
    d = driver()
    d._on_console(SimpleNamespace(text=straddling(protocol.MAX_CONSOLE_TEXT), type="log"))
    d._secrets = {SECRET}  # the login starts after the page logged it
    assert SECRET[:4] not in json.dumps(await d.console())


async def test_the_snapshot_is_scrubbed_before_it_is_cut() -> None:
    d = driver()
    d._secrets = {SECRET}
    text = straddling(protocol.MAX_SNAPSHOT_CHARS)

    class Body:
        async def aria_snapshot(self, **_: Any) -> str:
            return text

    d._page = SimpleNamespace(locator=lambda _sel: Body())
    out = await d.snapshot()
    assert SECRET[:4] not in out["text"] and out["truncated"] is True


def test_a_playwright_error_message_is_scrubbed_before_it_is_cut() -> None:
    d = driver()
    d._secrets = {SECRET}
    error_type = d._mod.Error
    d._browser = SimpleNamespace(is_connected=lambda: True)
    with pytest.raises(runner.RunnerError) as err, d._mapped(_E.INTERNAL_ERROR):
        raise error_type(straddling(200))
    assert SECRET[:4] not in err.value.message


@pytest.mark.parametrize("field", ["username", "password"])
async def test_the_runner_refuses_a_credential_too_short_to_scrub(field: str) -> None:
    fake = FakeDriver()
    args = {"host": "app.corp", "port": 80, "username": "alice", "password": "pw-1"}
    args[field] = "ab"
    with pytest.raises(runner.RunnerError) as err:
        await runner._dispatch(fake, "login", args)
    assert err.value.code == _E.INVALID_ARGUMENTS and "ab" not in err.value.message
    assert fake.calls == []
    args[field] = "abc"  # the minimum itself is accepted
    await runner._dispatch(fake, "login", args)
    assert len(fake.calls) == 1


def test_loader_and_runner_share_one_minimum() -> None:
    assert MIN_VALUE_CHARS == protocol.MIN_CREDENTIAL_CHARS == runner._SECRET_MIN


def write_file(tmp_path: Path, document: object) -> Path:
    directory = tmp_path / "cfg"
    directory.mkdir(exist_ok=True)
    os.chmod(directory, 0o700)
    path = directory / "creds.json"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as handle:
        json.dump(document, handle)
    return path


def entry(**over: str) -> dict[str, object]:
    return {
        "credentials": {
            "main": {"username": "alice-7", "password": "pw-Z9-x", "hosts": ["a.corp"], **over}
        }
    }


def code_of(path: Path) -> str:
    with pytest.raises(CredentialError) as info:
        load_credentials(path)
    assert str(info.value) == info.value.code
    return info.value.code


@pytest.mark.parametrize("field", ["username", "password"])
def test_the_loader_refuses_a_credential_value_too_short_to_scrub(
    tmp_path: Path, field: str
) -> None:
    assert code_of(write_file(tmp_path, entry(**{field: "ab"}))) == "credentials_value_too_short"
    assert len(load_credentials(write_file(tmp_path, entry(**{field: "abc"})))) == 1


# ---- L4: no hang on a FIFO, no second hard link ------------------------------------------------


def test_a_fifo_without_a_writer_is_refused_at_once_instead_of_hanging(tmp_path: Path) -> None:
    directory = tmp_path / "cfg"
    directory.mkdir()
    os.chmod(directory, 0o700)
    fifo = directory / "creds.json"
    os.mkfifo(fifo, 0o600)
    outcome: list[str] = []

    def load() -> None:
        try:
            load_credentials(fifo)
        except CredentialError as exc:
            outcome.append(exc.code)

    worker = threading.Thread(target=load, daemon=True)
    worker.start()
    worker.join(5)
    if worker.is_alive():  # unblock the stuck open() so the test run can end
        os.close(os.open(fifo, os.O_WRONLY | os.O_NONBLOCK))
        worker.join(5)
        pytest.fail("loading a FIFO with no writer blocked")
    assert outcome == ["credentials_file_unreadable"]


def test_a_credentials_file_with_a_second_hard_link_is_refused(tmp_path: Path) -> None:
    path = write_file(tmp_path, entry())
    assert len(load_credentials(path)) == 1
    other = tmp_path / "copy.json"
    os.link(path, other)
    assert code_of(path) == "credentials_file_links"
    assert code_of(other) == "credentials_file_links"
    other.unlink()
    assert len(load_credentials(path)) == 1


# ---- L6: failed logins are counted per workflow attempt, across its phase runs ----------------


def port(session: FakeSession, ledger: LoginAttempts, attempt: uuid.UUID) -> SessionPort:
    return SessionPort(
        cast(BrowserSession, session),
        credentials=store(),
        login_attempts=ledger,
        attempt_id=attempt,
    )


async def test_failed_logins_are_counted_per_attempt_not_per_phase_run() -> None:
    ledger, attempt = LoginAttempts(), uuid.uuid4()
    failed = {"logged_in": False, "host_ok": True}
    for _ in range(MAX_FAILED_LOGINS_PER_ATTEMPT):  # e.g. one in planning, one in implementation
        assert await port(FakeSession(login=failed), ledger, attempt).login("main") == failed
    later = FakeSession(login=failed)  # a third phase run: fresh session, fresh tools
    with pytest.raises(BrowserToolError) as err:
        await port(later, ledger, attempt).login("main")
    assert err.value.code == "login_attempts_exhausted"
    assert "login" not in later.commands  # nothing was typed
    other = FakeSession(login=failed)  # another attempt is not affected
    await port(other, ledger, uuid.uuid4()).login("main")
    assert "login" in other.commands


async def test_success_and_refusals_before_typing_do_not_count_timeouts_do() -> None:
    ledger, attempt = LoginAttempts(), uuid.uuid4()
    await port(FakeSession(), ledger, attempt).login("main")  # signed in
    untrusted = FakeSession(login=BrowserCommandError("login_form_untrusted", "x"))
    with pytest.raises(BrowserToolError):
        await port(untrusted, ledger, attempt).login("main")
    assert ledger.used(attempt) == 0
    timed_out = FakeSession(login=BrowserCommandError("timeout", "the login timed out"))
    with pytest.raises(BrowserToolError):
        await port(timed_out, ledger, attempt).login("main")
    assert ledger.used(attempt) == 1  # typed, then no answer: it may have reached the site


def test_the_ledger_is_bounded() -> None:
    ledger = LoginAttempts(limit=1, size=3)
    attempts = [uuid.uuid4() for _ in range(4)]
    for a in attempts:
        assert ledger.reserve(a)
    assert ledger.used(attempts[0]) == 0  # the oldest was forgotten
    assert not ledger.reserve(attempts[3])


async def test_a_port_without_an_attempt_keeps_the_per_phase_limit_only() -> None:
    session = FakeSession(login={"logged_in": False, "host_ok": True})
    p = SessionPort(cast(BrowserSession, session), credentials=store(), login_attempts=None)
    for _ in range(MAX_FAILED_LOGINS_PER_ATTEMPT + 1):
        await p.login("main")
    assert session.commands.count("login") == MAX_FAILED_LOGINS_PER_ATTEMPT + 1


# ---- round 2 (.work/s5-security-fixes-round2-report.md) -----------------------------------------
# F1: overlapping credentials are scrubbed whole, whatever the order of the set


@pytest.mark.parametrize(
    ("secrets", "text"),
    [
        (("alice", "alice-pw-123"), "user alice typed alice-pw-123 here"),
        (("alice-pw-123", "alice"), "alice-pw-123alice-pw-123"),
        (("abcde", "cdefg"), "xxabcdefgyy"),  # overlapping, neither contains the other
        (("aaa", "aaaa"), "aaaaaaa"),
        (("pw-1", "pw-12", "pw-123"), "[pw-123] pw-12 pw-1"),
    ],
)
def test_every_order_of_overlapping_secrets_scrubs_them_whole(
    secrets: tuple[str, ...], text: str
) -> None:
    import itertools

    results = {protocol.redact(text, order) for order in itertools.permutations(secrets)}
    assert len(results) == 1, results  # independent of the order
    (out,) = results
    for secret in secrets:
        assert secret not in out
    for i in range(len(out)):  # not even a 3-char rest of a value survives outside a mark
        for secret in secrets:
            rest = secret[-3:]
            assert out.find(rest, i) == -1 or "[redacted]" in out, out


def test_the_runner_scrubs_a_username_that_is_part_of_the_password() -> None:
    d = driver()
    d._secrets.update(("alice", "alice-pw-123"))
    out = d._scrub("title alice-pw-123 / alice")
    assert out == "title [redacted] / [redacted]"
    assert "-pw-123" not in out and "pw" not in out


def test_scrubbing_does_not_depend_on_the_hash_seed() -> None:
    import subprocess
    import sys

    code = (
        "from ai_code_change_agent.execution.browser import runner, protocol\n"
        "import asyncio, types\n"
        "d = runner.PlaywrightDriver(types.SimpleNamespace(TimeoutError=TimeoutError,"
        " Error=Exception), 'http://p:3128', False)\n"
        "d._secrets.update(('alice', 'alice-pw-123', 'bob-alice-pw'))\n"
        "print(d._scrub('alice-pw-123 bob-alice-pw alice'))\n"
    )
    outs = set()
    for seed in ("0", "1", "2", "3", "42", "1234"):
        done = subprocess.run(  # noqa: S603
            [sys.executable, "-c", code], capture_output=True, text=True, check=True,
            env={**os.environ, "PYTHONHASHSEED": seed}, timeout=60,
        )  # fmt: skip
        outs.add(done.stdout.strip())
    assert outs == {"[redacted] [redacted] [redacted]"}


async def test_the_adapter_scrubs_overlapping_values_whole() -> None:
    from ai_code_change_agent.application.browser.credentials import Credential, CredentialStore

    overlapping = CredentialStore(
        [Credential("main", frozenset({"app.corp"}), False, "alice", "alice-pw-123")]
    )
    error = BrowserCommandError("login_failed", "echo alice-pw-123 and alice")
    session = FakeSession(login=error)
    p = SessionPort(cast(BrowserSession, session), credentials=overlapping)
    with pytest.raises(BrowserToolError) as err:
        await p.login("main")
    assert err.value.message == "echo [redacted] and [redacted]"


# F2: bracketed names, more action keys, end-session paths


@pytest.mark.parametrize(
    "url",
    [
        "http://app.corp/x?action[]=delete",
        "http://app.corp/x?action%5B0%5D=logout",
        "http://app.corp/x?action%255B%255D=remove",
        "http://app.corp/x?_method[]=DELETE",
        "http://app.corp/x?form[action]=destroy",
        "http://app.corp/x?mode=delete",
        "http://app.corp/x?a=logout",
        "http://app.corp/x?m=signout",
        "http://app.corp/x?method=DELETE",
        "http://app.corp/x?type=unsubscribe",
        "http://app.corp/endsession",
        "http://app.corp/oauth/end-session?x=1",
        "http://app.corp/connect/end_session",
        "http://app.corp/x?endsession=1",
    ],
)
def test_round2_state_changing_urls_are_recognised(url: str) -> None:
    assert runner._changes_state(url)


@pytest.mark.parametrize(
    "url",
    [
        "http://app.corp/x?mode=dark",
        "http://app.corp/x?type=pdf",
        "http://app.corp/x?a=1",
        "http://app.corp/x?m=2024-01",
        "http://app.corp/x?method=GET",
        "http://app.corp/x?type=cancelled",  # a filter, not an action
        "http://app.corp/x?mode=view&type=list",
        "http://app.corp/x?items[]=1&items[]=2",
        "http://app.corp/sessions/list",
        "http://app.corp/weekend-session-notes",
    ],
)
def test_round2_ordinary_urls_still_open(url: str) -> None:
    assert not runner._changes_state(url)


# F3: every submit URL is judged, and the grant is for the exact URL, query included


def _targets(*actions: str) -> dict[str, Any]:
    return {
        "ok": True,
        "action": actions[0],
        "submits": [{"action": a, "method": "post", "target": ""} for a in actions],
    }


@pytest.mark.parametrize(
    "actions",
    [
        ("http://app.corp:8080/session", "http://app.corp:8080/session?_method=DELETE"),
        ("http://app.corp:8080/session?_method=DELETE", "http://app.corp:8080/session"),
        ("http://app.corp:8080/session", "http://app.corp:8080/session?next=1"),
    ],
)
def test_a_second_submit_url_with_another_or_state_changing_query_is_refused(
    actions: tuple[str, ...],
) -> None:
    with pytest.raises(runner.RunnerError) as err:
        runner.PlaywrightDriver._check_login_targets(_targets(*actions), "http", "app.corp", 8080)
    assert err.value.code == _E.LOGIN_FORM_UNTRUSTED


def test_the_grant_is_for_the_exact_url_query_included() -> None:
    url = "http://app.corp:8080/session?next=%2Fhome"
    action = runner.PlaywrightDriver._check_login_targets(
        _targets(url, url + "#frag"), "http", "app.corp", 8080
    )
    assert action == url
    d = driver()
    frame = object()
    d._page = SimpleNamespace(main_frame=frame)

    def post(target: str) -> Any:
        return SimpleNamespace(
            url=target, method="POST", resource_type="document", frame=frame,
            is_navigation_request=lambda: True,
        )  # fmt: skip

    d._login_grant = runner._LoginGrant(action=action, expires=time.monotonic() + 5)
    assert not d._is_the_login_post(post("http://app.corp:8080/session?_method=DELETE"))
    assert not d._is_the_login_post(post("http://app.corp:8080/session"))
    assert d._is_the_login_post(post(url))


# F4: redirect hops (which Playwright never routes) are judged by the browser-wide guard


def hop(url: str, method: str = "GET", kind: str = "Document", first: bool = False) -> Any:
    event: dict[str, Any] = {
        "requestId": "interception-job-1.0", "resourceType": kind,
        "request": {"url": url, "method": method},
    }  # fmt: skip
    if not first:
        event["redirectedRequestId"] = "interception-job-0.0"
    return event


@pytest.mark.parametrize(
    ("event", "allowed"),
    [
        (hop("http://app.corp:8080/session", "POST", first=True), True),  # _route decides it
        (hop("http://app.corp:8080/home"), True),  # 302/303 after the login: a GET
        (hop("http://other.corp:8090/sink", "POST"), False),  # 307/308 repeat of the POST
        (hop("http://app.corp:8080/sink", "POST"), False),  # even on the same origin
        (hop("http://app.corp:8080/sink", "PUT"), False),
        (hop("http://app.corp:8080/logout"), False),  # a GET redirect to a state change
        (hop("http://app.corp:8080/x?action=delete"), False),
        (hop("http://app.corp:8080/logout", kind="Image"), True),  # not a page: like _route
        (hop("file:///etc/passwd"), False),
        (hop("chrome://settings"), False),
    ],
)
def test_a_redirect_hop_is_judged_like_a_request_of_its_own(
    event: dict[str, Any], allowed: bool
) -> None:
    assert driver()._hop_allowed(event) is allowed


def test_during_login_a_redirect_hop_cannot_leave_the_bound_origin() -> None:
    d = driver()
    d._login_origin = ORIGIN
    assert d._hop_allowed(hop("http://app.corp:8080/home"))
    assert not d._hop_allowed(hop("http://other.corp:8080/home"))
    assert not d._hop_allowed(hop("http://app.corp:9090/home"))
    assert not d._hop_allowed(hop("https://app.corp:8080/home"))


def test_while_quarantined_every_paused_request_is_refused() -> None:
    d = driver()
    d._quarantined = True
    assert not d._hop_allowed(hop("http://app.corp:8080/", first=True))
    assert not d._hop_allowed(hop("http://app.corp:8080/home"))


class FakeGuard:
    def __init__(self, fail: bool = False) -> None:
        self.sent: list[tuple[str, dict[str, Any]]] = []
        self.fail = fail

    async def send(self, method: str, params: dict[str, Any]) -> None:
        self.sent.append((method, params))
        if self.fail:
            raise RuntimeError("target closed")


async def test_every_paused_request_is_answered_continue_or_fail() -> None:
    d = driver()
    d._guard = FakeGuard()
    await d._answer_paused(hop("http://app.corp:8080/home"))
    await d._answer_paused(hop("http://other.corp/sink", "POST"))
    await d._answer_paused({"requestId": "x", "redirectedRequestId": "y"})  # malformed: refused
    assert [m for m, _ in d._guard.sent] == [
        "Fetch.continueRequest", "Fetch.failRequest", "Fetch.failRequest",
    ]  # fmt: skip
    assert d._guard.sent[1][1]["errorReason"] == "BlockedByClient"


async def test_a_decision_that_raises_is_a_refusal_and_a_dead_target_is_ignored(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    d = driver()
    d._guard = FakeGuard()

    def boom(_event: Any) -> bool:
        raise ValueError("bad")

    monkeypatch.setattr(d, "_hop_allowed", boom)
    await d._answer_paused(hop("http://app.corp:8080/home"))
    assert d._guard.sent[0][0] == "Fetch.failRequest"
    d._guard = FakeGuard(fail=True)
    await d._answer_paused(hop("http://app.corp:8080/home"))  # does not raise


async def test_the_guard_is_enabled_for_every_request_before_any_page_opens() -> None:
    events: list[str] = []

    class Session:
        def on(self, name: str, _handler: Any) -> None:
            events.append(f"on {name}")

        async def send(self, method: str, params: dict[str, Any]) -> None:
            events.append(f"{method} {params['patterns']}")

    class Browser:
        async def new_browser_cdp_session(self) -> Session:
            return Session()

    d = driver()
    d._browser = Browser()
    await d._guard_redirects()
    assert events == [
        "on Fetch.requestPaused",
        "on close",
        "Fetch.enable [{'urlPattern': '*', 'requestStage': 'Request'}]",
    ]


# F5: an HTTP error page without a password field is not "signed in"


class _Loc:
    def __init__(self, page: "_LoginPage", selector: str) -> None:
        self.page, self.selector = page, selector

    @property
    def first(self) -> "_Loc":
        return self

    async def count(self) -> int:
        if "password" in self.selector:
            return 0 if self.page.navigated else 1
        return 1

    async def evaluate(self, _js: str) -> dict[str, Any]:
        return _targets("http://app.corp:8080/session")

    def locator(self, selector: str) -> "_Loc":
        return _Loc(self.page, selector)

    async def fill(self, *_: Any, **__: Any) -> None: ...

    async def click(self, *_: Any, **__: Any) -> None:
        self.page.navigated = True
        self.page.url = "http://app.corp:8080/after"


class _LoginPage:
    def __init__(self, status: int) -> None:
        self.url = "http://app.corp:8080/login"
        self.navigated = False
        self.status = status

    def locator(self, selector: str) -> _Loc:
        return _Loc(self, selector)

    def expect_navigation(self, **_: Any) -> Any:
        page = self

        class Nav:
            async def __aenter__(self) -> Any:
                async def value() -> Any:
                    return SimpleNamespace(status=page.status)

                return SimpleNamespace(value=value())

            async def __aexit__(self, *_: Any) -> None: ...

        return Nav()


@pytest.mark.parametrize(("status", "signed_in"), [(200, True), (302, True), (403, False),
                                                    (401, False), (429, False), (500, False)])  # fmt: skip
async def test_an_http_error_page_without_a_password_field_is_not_signed_in(
    status: int, signed_in: bool
) -> None:
    d = driver()
    page = _LoginPage(status)
    result = await d._attempt_login(page, "app.corp", 8080, "alice", SECRET, True, 8000)
    assert result == (signed_in, True)


# F6: the directory that is checked is the one the file is read from


def test_the_credentials_file_is_opened_through_the_checked_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = write_file(tmp_path, entry())
    opened: list[tuple[Any, Any]] = []
    real_open = os.open

    def spy(target: Any, flags: int, *args: Any, **kwargs: Any) -> int:
        opened.append((target, kwargs.get("dir_fd")))
        return real_open(target, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", spy)
    assert len(load_credentials(path)) == 1
    assert opened[0] == (path.parent, None)
    assert opened[1][0] == path.name and isinstance(opened[1][1], int)


# ---- round 3 -------------------------------------------------------------------------------------
# R2: while a login runs, the guard refuses ANY request outside the bound origin, first or hop


def test_during_login_the_guard_also_refuses_a_first_request_outside_the_origin() -> None:
    d = driver()
    d._login_origin = ORIGIN
    assert d._hop_allowed(hop("http://app.corp:8080/static/app.js", kind="Script", first=True))
    for url in ("http://other.corp:8080/x", "http://app.corp:9090/x", "https://app.corp:8080/x"):
        assert not d._hop_allowed(hop(url, first=True)), url
        assert not d._hop_allowed(hop(url)), url
    assert d._hop_allowed(hop("data:text/plain,x", kind="Image", first=True))
    d._login_origin = None
    assert d._hop_allowed(hop("http://other.corp:8080/x", first=True))  # _route decides then


# R3: a closed guard session stops the runner


async def test_a_closed_guard_session_marks_the_runner_crashed() -> None:
    handlers: dict[str, Any] = {}

    class Session:
        def on(self, name: str, handler: Any) -> None:
            handlers[name] = handler

        async def send(self, *_: Any) -> None: ...

    class Browser:
        async def new_browser_cdp_session(self) -> Session:
            return Session()

    d = driver()
    d._browser = Browser()
    await d._guard_redirects()
    assert not d.crashed.is_set()
    handlers["close"](object())
    assert d.crashed.is_set()
    quiet = driver()  # a close during the runner's own shutdown is not a crash
    quiet._closed = True
    quiet._on_guard_closed()
    assert not quiet.crashed.is_set()


# R7: the loader re-checks the size of what it really read


def test_a_file_that_grew_after_its_size_was_checked_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ai_code_change_agent.application.browser import credentials as module

    path = write_file(tmp_path, entry())
    monkeypatch.setattr(module, "MAX_FILE_BYTES", path.stat().st_size - 1)
    real_fstat = os.fstat

    def small(fd: int) -> os.stat_result:  # fstat reports a size within the limit...
        info = real_fstat(fd)
        fields = list(info)
        fields[6] = 1  # st_size
        return os.stat_result(fields)

    monkeypatch.setattr(os, "fstat", small)
    with pytest.raises(CredentialError) as err:  # ...but more bytes than the limit are read
        load_credentials(path)
    assert err.value.code == "credentials_file_too_large"
