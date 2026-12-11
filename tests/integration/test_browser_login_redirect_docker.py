"""Real browser, real runner: redirects cannot carry the login POST, or a navigation, past the checks.

Playwright calls a route handler only for the FIRST request of a redirect chain. These tests make
the test website answer the login POST with 307 and 308 (which make the browser repeat the POST,
password included) to another origin and to another path of the same origin, and answer GETs with
redirects to /logout, and read the website's own unfiltered logs (/bodies, /requests) from outside
the browser to see what really arrived. Also the second-submit-button case of the login form check
(formaction="/session?_method=DELETE"). Skipped with a reason when Docker or the browser image is
missing.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest

from ai_code_change_agent.execution.browser.session import BrowserCommandError, BrowserSession
from ai_code_change_agent.execution.docker.process import SubprocessRunner
from tests.support.browser_e2e import (
    APP_PORT,
    IMAGE,
    OTHER_PORT,
    Site,
    docker,
    left_over,
    reach,
    require_browser_runtime,
    site,
    unique_password,
)

pytestmark = pytest.mark.docker
RUNNER = SubprocessRunner()


@pytest.fixture(scope="module", autouse=True)
def _requirements() -> None:
    require_browser_runtime()


def bodies(s: Site) -> list[str]:
    """Every non-GET request that reached the website on either port: "PORT METHOD path body"."""
    script = (
        "import urllib.request as u\n"
        f"print(u.urlopen('http://127.0.0.1:{APP_PORT}/bodies', timeout=10).read().decode())"
    )
    out = docker("exec", s.container, "python3", "-c", script)
    return [] if out == "none" else out.splitlines()


@asynccontextmanager
async def website_and_browser() -> AsyncIterator[tuple[Site, BrowserSession, str]]:
    password = unique_password()
    async with (
        site(password) as s,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(s.ip)) as b,
    ):
        yield s, b, password
    assert left_over(b) == []


async def login(b: BrowserSession, s: Site, password: str) -> object:
    """The login outcome: the result, or the error code (never its text: it is checked apart)."""
    try:
        return await b.request(
            "login", host=s.ip, port=APP_PORT, username="alice", password=password,
            allow_http=True, timeout_ms=8000,
        )  # fmt: skip
    except BrowserCommandError as exc:
        assert password not in str(exc)
        return exc.code


@pytest.mark.parametrize(
    ("page", "first"),
    [
        ("/login-307-other", "/session-307-other"),  # 307 to another origin (OTHER_PORT)
        ("/login-308-other", "/session-308-other"),  # 308 to another origin
        ("/login-307-same", "/session-307-same"),  # 307 to another path of the bound origin
    ],
)
async def test_a_307_or_308_answer_to_the_login_post_never_repeats_the_password(
    page: str, first: str
) -> None:
    async with website_and_browser() as (s, b, password):
        await b.request("open", url=f"{s.base}{page}")
        outcome = await login(b, s, password)
        await asyncio.sleep(1.0)
        arrived = bodies(s)
        with_password = [line for line in arrived if password in line]
        # the one POST the login was granted, and nothing else: no repeat, on no port, no path
        assert with_password == [f"{APP_PORT} POST {first} user=alice&pass={password}"], arrived
        assert not any(line.startswith(f"{OTHER_PORT} ") for line in arrived), arrived
        assert not any(" /sink " in line for line in arrived), arrived
        # the login failed closed: not signed in, and the page that saw the password is gone
        assert outcome in ("login_failed", {"logged_in": False, "host_ok": False}) or (
            isinstance(outcome, dict) and outcome.get("logged_in") is False
        ), outcome
        assert (await b.request("info"))["url"] == "about:blank"


async def test_a_redirect_of_the_login_post_to_a_state_changing_path_is_not_followed() -> None:
    async with website_and_browser() as (s, b, password):
        await b.request("open", url=f"{s.base}/login-302")
        outcome = await login(b, s, password)
        await asyncio.sleep(1.0)
        assert "GET /logout" not in s.requests(), s.requests()
        assert outcome == "login_failed" or (
            isinstance(outcome, dict) and outcome.get("logged_in") is False
        ), outcome


@pytest.mark.parametrize("path", ["/away", "/away-twice"])
async def test_a_get_redirect_chain_to_a_state_changing_path_never_reaches_it(path: str) -> None:
    async with website_and_browser() as (s, b, _):
        with pytest.raises(BrowserCommandError):
            await b.request("open", url=f"{s.base}{path}")
        await asyncio.sleep(0.5)
        seen = s.requests()
        assert f"GET {path}" in seen  # the first hop was allowed...
        assert "GET /logout" not in seen, seen  # ...the hop to /logout never left the browser
        # an ordinary redirect still works (/account -> /login without a session)
        opened = await b.request("open", url=f"{s.base}/account")
        assert opened["url"] == f"{s.base}/login" and opened["title"] == "Sign in"


async def test_a_second_submit_button_with_a_state_changing_query_makes_it_no_login_form() -> None:
    async with website_and_browser() as (s, b, password):
        await b.request("open", url=f"{s.base}/login-override")
        assert await login(b, s, password) == "login_form_untrusted"
        assert bodies(s) == []  # nothing was submitted, by either button


async def test_the_plain_login_still_signs_in_with_exactly_one_post() -> None:
    async with website_and_browser() as (s, b, password):
        await b.request("open", url=f"{s.base}/login")
        assert await login(b, s, password) == {"logged_in": True, "host_ok": True}
        assert (await b.request("info"))["title"] == "Home (authenticated)"
        assert [line for line in bodies(s) if password in line] == [
            f"{APP_PORT} POST /session user=alice&pass={password}"
        ]
