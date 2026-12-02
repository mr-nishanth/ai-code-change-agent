"""Regression tests for the review of S2138 (.work/s5-fix-scrubbing.md): credentials are scrubbed in
every encoded form, a successful login clears storage of every origin but the bound one, a malformed
request URL is refused, a TOO_MANY rejection is redacted, and the session's cleanup and its gateway
helper are named, limited, reaped and logged. No browser and no Docker."""

import html
import json
from types import SimpleNamespace
from typing import Any
from urllib.parse import quote, quote_plus

import pytest

from ai_code_change_agent.application.browser.ports import BrowserToolError
from ai_code_change_agent.domain.browser.targets import MAX_TARGETS, Rejection, extract_targets
from ai_code_change_agent.execution.browser import protocol, runner, session
from ai_code_change_agent.execution.browser.runner import secret_variants
from ai_code_change_agent.execution.browser.session import BrowserCommandError, BrowserSession
from tests.unit.browser.test_login_adapter import PASSWORD, USER, FakeSession, port_for
from tests.unit.browser.test_runner_driver import Route, driver
from tests.unit.browser.test_session import Docker, Spawner, _opts, _value

SECRET = 'p&s "w/rd+x<y>%é'  # every encoder changes it
ORIGIN = ("http", "app.corp", 8080)


def encoded_forms(value: str) -> list[str]:
    once = html.escape(value)
    return [
        value,
        quote(value, safe=""),
        quote_plus(value),
        json.dumps(value)[1:-1],
        json.dumps(value, ensure_ascii=False)[1:-1],
        once,
        html.escape(once),
    ]


# ---- every encoded form of a credential is scrubbed ----------------------------------------------


def test_the_variants_cover_raw_percent_form_json_and_html_forms() -> None:
    assert set(encoded_forms(SECRET)) == set(secret_variants(SECRET))
    assert len(set(encoded_forms(SECRET))) == 7  # each form differs for this value
    assert secret_variants("") == frozenset()


@pytest.mark.parametrize("form", encoded_forms(SECRET))
def test_the_runner_scrubs_each_encoded_form_from_output(form: str) -> None:
    d = driver()
    d._secrets.update(secret_variants(SECRET))
    out = d._scrubbed(f"before {form} after", 500)
    assert out == "before [redacted] after"


def test_a_long_encoded_form_cut_at_the_limit_leaves_no_prefix() -> None:
    long_secret = "é" * protocol.MAX_CREDENTIAL_CHARS  # percent-encoded: 6 chars per character
    encoded = quote(long_secret, safe="")
    assert len(encoded) > runner._SCRUB_SLACK
    d = driver()
    d._secrets.update(secret_variants(long_secret))
    limit = 100
    out = d._scrubbed("a" * (limit - 10) + encoded, limit)
    assert "%C3" not in out and out.startswith("a" * (limit - 10))


async def test_console_text_is_kept_long_enough_to_scrub_a_long_encoded_form() -> None:
    long_secret = "é" * protocol.MAX_CREDENTIAL_CHARS
    encoded = quote(long_secret, safe="")
    d = driver()
    d._secrets.update(secret_variants(long_secret))
    d._on_console(SimpleNamespace(type="log", text="x" * 10 + encoded))
    assert "%C3" not in (await d.console())["messages"][0]["text"]


PASSWORD_ODD = PASSWORD + '&<""/ +'


@pytest.mark.parametrize("form", encoded_forms(PASSWORD_ODD) + encoded_forms(USER))
async def test_the_adapter_scrubs_each_encoded_form_from_a_runner_error(form: str) -> None:
    failed = BrowserCommandError(protocol.ErrorCode.LOGIN_FAILED, f"echo {form} done")
    port = port_for(FakeSession(login=failed))
    with pytest.raises(BrowserToolError) as err:
        await port._request("login", _scrub=(PASSWORD_ODD, USER))
    text = err.value.message
    assert "[redacted]" in text
    for leaked in encoded_forms(PASSWORD_ODD) + encoded_forms(USER):
        assert leaked not in text


# ---- a successful login clears every origin but the bound one, under the origin lock ------------


class Cdp:
    def __init__(self, d: runner.PlaywrightDriver, fail: bool = False) -> None:
        self.d, self.fail = d, fail
        self.sent: list[tuple[str, dict[str, Any], object]] = []
        self.detached = False

    async def send(self, method: str, params: dict[str, Any]) -> None:
        self.sent.append((method, params, self.d._login_origin))
        if self.fail:
            raise RuntimeError("target closed")

    async def detach(self) -> None:
        self.detached = True


class Context:
    def __init__(self, cdp: Cdp, events: list[str]) -> None:
        self.cdp, self.events = cdp, events

    async def storage_state(self, **kw: Any) -> dict[str, Any]:
        assert kw == {"indexed_db": True}
        return {
            "origins": [
                {"origin": "http://app.corp:8080", "localStorage": []},
                {"origin": "https://cdn.example", "localStorage": []},
            ],
            "cookies": [
                {"name": "sid", "domain": "app.corp", "path": "/"},
                {"name": "wide", "domain": ".corp", "path": "/"},
                {"name": "stash", "domain": ".evil.example", "path": "/x"},
            ],
        }

    async def new_cdp_session(self, _page: Any) -> Cdp:
        return self.cdp

    async def close(self) -> None:
        self.events.append("close")


class Browser:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def new_context(self, **_: Any) -> Any:
        self.events.append("new_context")
        return SimpleNamespace(
            set_default_navigation_timeout=lambda _ms: None,
            set_default_timeout=lambda _ms: None,
            on=lambda *_: None,
            route=_noop,
            route_web_socket=_noop,
            new_page=_new_page,
        )

    def is_connected(self) -> bool:
        return True


async def _noop(*_: Any) -> None: ...


async def _new_page() -> Any:
    return SimpleNamespace(on=lambda *_: None, url="about:blank", frames=[])


def logged_in_driver(fail: bool = False) -> tuple[runner.PlaywrightDriver, Cdp, list[str]]:
    d = driver()
    events: list[str] = []
    cdp = Cdp(d, fail)
    d._context = Context(cdp, events)
    d._browser = Browser(events)
    d._page = SimpleNamespace(
        url="http://app.corp:8080/login",
        frames=[
            SimpleNamespace(url="http://app.corp:8080/login"),
            SimpleNamespace(url="http://widget.example:9000/frame"),
            SimpleNamespace(url="about:blank"),
        ],
    )
    d._seen_origins = {"http://app.corp:8080", "https://evil.example"}

    async def ok(*_: Any) -> tuple[bool, bool]:
        d._login_origin = ORIGIN
        return True, True

    d._attempt_login = ok  # type: ignore[method-assign,assignment]
    return d, cdp, events


async def test_a_successful_login_clears_storage_of_every_other_origin_before_the_lock_lifts() -> (
    None
):
    d, cdp, events = logged_in_driver()
    assert await d.login("app.corp", 8080, "alice", SECRET, True, 5000) == {
        "logged_in": True,
        "host_ok": True,
    }
    cleared = [p["origin"] for m, p, _ in cdp.sent if m == "Storage.clearDataForOrigin"]
    assert cleared == ["http://widget.example:9000", "https://cdn.example", "https://evil.example"]
    assert all(p["storageTypes"] == "all" for m, p, _ in cdp.sent if m.startswith("Storage"))
    deleted = [p for m, p, _ in cdp.sent if m == "Network.deleteCookies"]
    assert deleted == [{"name": "stash", "domain": ".evil.example", "path": "/x"}]
    assert {lock for _, _, lock in cdp.sent} == {ORIGIN}  # all while the origin lock was on
    assert cdp.detached and events == [] and d._login_origin is None


async def test_a_failed_storage_clear_is_a_failed_login_and_replaces_the_context() -> None:
    d, cdp, events = logged_in_driver(fail=True)
    with pytest.raises(RuntimeError):
        await d.login("app.corp", 8080, "alice", SECRET, True, 5000)
    assert events == ["close", "new_context"]  # the context that saw the password is gone
    assert cdp.detached and d._login_origin is None and not d.crashed.is_set()


async def test_an_allowed_request_records_its_origin_for_the_clear() -> None:
    d = driver()
    await d._route(Route("https://cdn.example:443/lib.js"))
    await d._route(Route("data:text/plain,x"))
    assert d._seen_origins == {"https://cdn.example"}


# ---- a request URL that cannot be parsed is refused, never left unanswered ----------------------


@pytest.mark.parametrize("url", ["http://[::1", "http://[bad]/x"])
async def test_a_malformed_request_url_is_aborted(url: str) -> None:
    route = Route(url)
    await driver()._route(route)
    assert route.outcome == "abort"


# ---- a TOO_MANY rejection is redacted like every other ------------------------------------------


def test_a_too_many_rejection_carries_no_query_fragment_or_userinfo() -> None:
    many = "\n".join(
        f"Site: https://h{i}.example.com/p?token=SECRET{i}#frag" for i in range(MAX_TARGETS + 2)
    )
    result = extract_targets(description=many)
    extra = [r for r in result.rejected if r.reason is Rejection.TOO_MANY]
    assert len(extra) == 2
    for r in extra:
        assert "token" not in r.text and "SECRET" not in r.text and "#" not in r.text


# ---- the gateway helper is named, limited and reaped; cleanup failures are logged ---------------


class Log:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, Any]]] = []

    def warning(self, event: str, **kw: Any) -> None:
        self.events.append((event, kw))

    error = info = warning


async def test_the_gateway_helper_has_a_name_and_small_limits() -> None:
    docker = Docker()
    async with BrowserSession.open(**_opts(docker, Spawner())) as s:
        pass
    helper = docker.sub("run")[2]
    assert _value(helper, "--name") == [s.netfix_container]
    assert s.netfix_container.startswith(session._NAME_PREFIX)
    assert _value(helper, "--pids-limit") == [str(session._NETFIX_PIDS)]
    assert _value(helper, "--memory") == [f"{session._NETFIX_MEMORY_MB}m"]
    assert _value(helper, "--memory-swap") == [f"{session._NETFIX_MEMORY_MB}m"]
    assert "browser-netfix" in session._ROLES
    rm = docker.sub("rm", "-f")[-1]
    assert s.netfix_container not in rm  # it ran and removed itself (--rm)


async def test_a_failed_gateway_helper_is_removed_by_the_cleanup() -> None:
    docker = Docker(rules=[("blackhole", 124)])
    with pytest.raises(session.BrowserSessionError):
        async with BrowserSession.open(**_opts(docker, Spawner())):
            raise AssertionError("must not start")
    rm = docker.sub("rm", "-f")[-1]
    assert any(name.startswith(f"{session._NAME_PREFIX}netfix-") for name in rm)


async def test_the_reaper_removes_a_dead_workers_gateway_helper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import time

    monkeypatch.setattr(session, "pid_alive", lambda _pid: False)
    now = int(time.time())
    docker = Docker(ps=f"aica-browser-netfix-aaaaaaaaaa browser-netfix 111 {now}\n")
    removed = await session.reap_orphans(docker)
    assert removed == ["aica-browser-netfix-aaaaaaaaaa"]
    assert ["docker", "rm", "-f", "aica-browser-netfix-aaaaaaaaaa"] in docker.calls


async def test_cleanup_failures_are_logged_with_exit_codes_and_types_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    log = Log()
    monkeypatch.setattr(session, "_log", log)
    monkeypatch.setattr(session, "_DETACH_WAIT", 0)
    docker = Docker()
    async with BrowserSession.open(**_opts(docker, Spawner())):
        docker.rules = [("rm -f", 1), ("network rm", 1)]
    names = [e for e, _ in log.events]
    assert "browser_container_remove_failed" in names and "browser_network_remove_failed" in names
    for event, kw in log.events:
        if event.endswith("_remove_failed"):
            assert set(kw) == {"exit_code"} and kw["exit_code"] == 1


async def test_a_cleanup_that_raises_is_logged_by_type_and_still_removes_the_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    log = Log()
    monkeypatch.setattr(session, "_log", log)

    class Boom(Docker):
        async def run(self, argv: Any, *, deadline: float, max_output: int) -> Any:
            if self.calls and list(argv[1:3]) == ["rm", "-f"]:
                self.calls.append(list(argv))
                raise RuntimeError("secret-looking text must not be logged")
            return await super().run(argv, deadline=deadline, max_output=max_output)

    docker = Boom()
    async with BrowserSession.open(**_opts(docker, Spawner())):
        pass
    assert ("browser_container_remove_failed", {"error_type": "RuntimeError"}) in log.events
    assert docker.sub("network", "rm")  # tried even though the container step raised
    assert "secret-looking" not in repr(log.events)


async def test_finish_logs_a_failing_cleanup_by_type(monkeypatch: pytest.MonkeyPatch) -> None:
    log = Log()
    monkeypatch.setattr(session, "_log", log)

    async def fails() -> None:
        raise ValueError("do not log this text")

    await session._finish(fails())
    assert log.events == [("browser_cleanup_failed", {"error_type": "ValueError"})]
