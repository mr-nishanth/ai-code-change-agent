"""GitHub rate limits and edge cases, through the real request policy and the real adapters over
a scripted transport (no network, no real sleeps, no token in any output)."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC, datetime
from email.utils import format_datetime
from typing import Any

import httpx
import pytest

from ai_code_change_agent.application.git_providers.ports import RepositoryAccessError
from ai_code_change_agent.integrations.github.authentication import single_owner
from ai_code_change_agent.integrations.github.http import (
    GitHubRateLimitedError,
    GitHubRequestBudgetError,
    GitHubRequestPolicy,
    classify,
    request_budget,
    requests_left,
)
from ai_code_change_agent.integrations.github.repositories import GitHubRepositoryClient
from tests.support.fake_github import FAKE_PAT, pat_auth

NOW = 1_800_000_000.0  # the fake wall clock (epoch seconds)


class Clock:
    """A wall clock that moves only when the policy sleeps."""

    def __init__(self, now: float = NOW) -> None:
        self.now = now
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def policy(clock: Clock, *, cap: float = 30.0, rand: float = 0.0) -> GitHubRequestPolicy:
    return GitHubRequestPolicy(
        inline_wait_cap_seconds=cap, sleep=clock.sleep, clock=clock, rand=lambda: rand
    )


def http_date(epoch: float) -> str:
    return format_datetime(datetime.fromtimestamp(epoch, UTC), usegmt=True)


def limited(status: int = 403, **headers: str) -> httpx.Response:
    return httpx.Response(status, headers=headers, json={"message": "API rate limit exceeded"})


def limited_with(headers: dict[str, str], status: int = 403) -> httpx.Response:
    return limited(status, **headers)


def body(**over: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": 424242, "full_name": "acme/shop-service", "default_branch": "main",
        "archived": False, "disabled": False, "fork": False, "language": "Python",
        "private": True, "permissions": {"admin": False, "push": True, "pull": True},
    }  # fmt: skip
    data.update(over)
    return data


class Script:
    """Answers each request with the next scripted response (a callable may raise)."""

    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        assert isinstance(answer, httpx.Response)
        return answer


async def send(p: GitHubRequestPolicy, script: Script, method: str = "GET") -> httpx.Response:
    async with httpx.AsyncClient(transport=httpx.MockTransport(script)) as client:
        return await p.send(client, method, "https://api.github.com/repos/acme/x", headers={})


# ---- classify: what counts as a rate limit, and how long to wait ------------------------------


@pytest.mark.parametrize(
    ("response", "wait"),
    [
        (limited_with({"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(int(NOW) + 600),
                    "date": http_date(NOW)}), 600),
        (limited(429, **{"retry-after": "42"}), 42),
        (limited(403, **{"retry-after": "7"}), 7),
        (limited(429, **{"retry-after": http_date(NOW + 90), "date": http_date(NOW)}), 90),
        (httpx.Response(403, json={"message": "You have exceeded a secondary rate limit."}), 60),
        (httpx.Response(403, json={"message": "abuse detection mechanism triggered"}), 60),
        (limited(429), 60),
    ],
    ids=["primary", "429-seconds", "403-seconds", "http-date", "secondary", "abuse", "429-bare"],
)  # fmt: skip
def test_rate_limits_are_recognised_with_the_providers_wait(
    response: httpx.Response, wait: float
) -> None:
    limit = classify(response, now=NOW, rand=lambda: 0.0)
    assert limit is not None and limit.wait_seconds == wait


def test_a_primary_limit_message_with_stripped_headers_is_still_a_rate_limit() -> None:
    limit = classify(limited(403), now=NOW, rand=lambda: 0.0)  # no x-ratelimit-*/retry-after
    assert limit is not None and limit.wait_seconds == 60


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(403, json={"message": "Resource not accessible by personal access token"}),
        httpx.Response(403, json={"message": "must use SAML SSO"}),
        httpx.Response(403, text="<html>forbidden</html>"),
        httpx.Response(404),
        httpx.Response(500),
        httpx.Response(403, headers={"x-ratelimit-remaining": "17"}, json={"message": "Forbidden"}),
        httpx.Response(403, headers={"retry-after": "soon"}, json={"message": "Forbidden"}),
    ],
    ids=["permission", "sso", "html", "404", "500", "remaining-left", "garbage-retry-after"],
)
def test_a_plain_403_or_another_status_is_never_a_rate_limit(response: httpx.Response) -> None:
    assert classify(response, now=NOW) is None


@pytest.mark.parametrize(
    "headers",
    [
        {"retry-after": "soon", "x-ratelimit-remaining": "0", "x-ratelimit-reset": "x"},
        {"retry-after": "-5", "x-ratelimit-remaining": "0"},
        {"retry-after": "Mon, 99 Foo 2026 99:99:99 GMT", "x-ratelimit-remaining": "0"},
    ],
    ids=["words", "negative", "bad-date"],
)
def test_malformed_headers_fall_back_to_one_minute_and_never_raise(
    headers: dict[str, str],
) -> None:
    limit = classify(limited_with(headers), now=NOW, rand=lambda: 0.0)
    assert limit is not None and limit.wait_seconds == 60


def test_the_wait_is_measured_against_githubs_clock_not_a_skewed_local_one() -> None:
    """The local clock is two hours fast; the server's Date says the reset is ten minutes out."""
    server_now = NOW - 7200
    response = limited_with(
        {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(int(server_now) + 600),
           "date": http_date(server_now)}
    )  # fmt: skip
    limit = classify(response, now=NOW, rand=lambda: 0.0)
    assert limit is not None and limit.wait_seconds == 600
    assert limit.reset_at == datetime.fromtimestamp(NOW + 600, UTC)  # local estimate, not 2h ago


def test_a_wait_is_capped_at_the_primary_window_and_never_below_a_second() -> None:
    far = classify(limited(429, **{"retry-after": "999999"}), now=NOW, rand=lambda: 0.0)
    past = classify(
        limited(429, **{"retry-after": http_date(NOW - 50), "date": http_date(NOW)}),
        now=NOW, rand=lambda: 0.0,
    )  # fmt: skip
    assert far is not None and far.wait_seconds == 3600
    assert past is not None and past.wait_seconds == 1


def test_jitter_spreads_the_retries_of_jobs_that_share_the_token() -> None:
    response = limited(429, **{"retry-after": "100"})
    limits = [classify(response, now=NOW, rand=lambda r=r: r) for r in (0.0, 0.5, 0.99)]  # type: ignore[misc]
    waits = {limit.wait_seconds for limit in limits if limit is not None}
    assert len(waits) == 3 and min(waits) == 100 and max(waits) < 100 + 15


# ---- the policy: inline wait vs reschedule, herd gate, transient retries, budget ---------------


async def test_a_short_limit_on_a_read_is_waited_out_inline_once() -> None:
    clock = Clock()
    script = Script(limited(429, **{"retry-after": "5"}), httpx.Response(200, json={}))
    response = await send(policy(clock), script)
    assert response.status_code == 200 and clock.sleeps == [5] and len(script.requests) == 2


async def test_a_long_limit_reschedules_the_job_without_sleeping() -> None:
    clock = Clock()
    script = Script(limited(429, **{"retry-after": "120"}))
    with pytest.raises(GitHubRateLimitedError) as err:
        await send(policy(clock), script)
    assert err.value.retry_after_seconds == 120 and clock.sleeps == []
    assert err.value.reset_at == datetime.fromtimestamp(NOW + 120, UTC)


async def test_a_rate_limited_write_is_never_resent() -> None:
    clock = Clock()
    script = Script(limited(429, **{"retry-after": "1"}), httpx.Response(201, json={}))
    with pytest.raises(GitHubRateLimitedError):
        await send(policy(clock), script, "POST")
    assert len(script.requests) == 1 and clock.sleeps == []


async def test_a_second_limit_after_the_inline_wait_reschedules() -> None:
    clock = Clock()
    script = Script(limited(429, **{"retry-after": "3"}))
    with pytest.raises(GitHubRateLimitedError):
        await send(policy(clock), script)
    assert len(script.requests) == 2 and clock.sleeps == [3]


async def test_the_gate_stops_every_other_request_of_the_process_until_the_reset() -> None:
    """No thundering herd: after one 429 with a long wait, other jobs send nothing."""
    clock = Clock()
    shared = policy(clock)
    first = Script(limited(429, **{"retry-after": "600"}))
    with pytest.raises(GitHubRateLimitedError):
        await send(shared, first)
    others = Script(httpx.Response(200, json={}))
    results = await asyncio.gather(
        *(send(shared, others) for _ in range(5)), return_exceptions=True
    )
    assert all(isinstance(r, GitHubRateLimitedError) for r in results)
    assert others.requests == []  # nothing was sent into the known limit
    clock.now += 601
    assert (await send(shared, others)).status_code == 200


async def test_a_short_gate_is_waited_out_by_other_requests() -> None:
    clock = Clock()
    shared = policy(clock)
    with pytest.raises(GitHubRateLimitedError):
        await send(shared, Script(limited(429, **{"retry-after": "10"})), "POST")
    ok = Script(httpx.Response(200, json={}))
    assert (await send(shared, ok)).status_code == 200 and clock.sleeps == [10]


@pytest.mark.parametrize(
    "failure",
    [
        httpx.Response(502),
        httpx.Response(503),
        httpx.ConnectError("dns or tls failure"),
        httpx.ReadTimeout("slow"),
    ],
    ids=["502", "503", "connect", "timeout"],
)
async def test_a_transient_read_failure_is_retried_with_jittered_backoff(failure: Any) -> None:
    clock = Clock()
    script = Script(failure, httpx.Response(200, json={}))
    response = await send(policy(clock, rand=0.5), script)
    assert response.status_code == 200 and clock.sleeps == [0.5]


async def test_transient_read_retries_are_bounded() -> None:
    clock = Clock()
    script = Script(httpx.Response(503))
    assert (await send(policy(clock), script)).status_code == 503
    assert len(script.requests) == 3  # one try plus two retries


async def test_a_write_transport_failure_is_raised_not_retried() -> None:
    clock = Clock()
    script = Script(httpx.ConnectError("reset"), httpx.Response(201, json={}))
    with pytest.raises(httpx.ConnectError):
        await send(policy(clock), script, "POST")
    assert len(script.requests) == 1


async def test_the_per_job_request_budget_is_enforced_and_scoped_to_the_job() -> None:
    clock = Clock()
    script = Script(httpx.Response(200, json={}))
    with request_budget(3):
        with request_budget(100):  # nested: the job's (outer) budget still applies
            for _ in range(3):
                await send(policy(clock), script)
        assert requests_left() == 0
        with pytest.raises(GitHubRequestBudgetError):
            await send(policy(clock), script)
    assert requests_left() is None and len(script.requests) == 3
    await send(policy(clock), script)  # outside any job: unbounded


# ---- the live repository check: every edge case maps to one fixed code -------------------------


async def read(*answers: Any, cap: float = 0.0) -> tuple[Any, Script]:
    script = Script(*answers)
    client = GitHubRepositoryClient(
        credentials=single_owner("acme", pat_auth()),
        transport=httpx.MockTransport(script),
        policy=policy(Clock(), cap=cap),
    )
    try:
        return await client.read_repository(owner="acme", name="shop-service"), script
    except RepositoryAccessError as exc:
        return exc, script


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        (httpx.Response(401, json={"message": "Bad credentials"}), "github_credential_invalid"),
        (httpx.Response(403, json={"message": "Resource protected by organization SAML enforcement."}),
         "github_access_denied"),
        (httpx.Response(403, headers={"x-github-sso": "required; url=https://github.com/x"},
                        json={"message": "forbidden"}), "github_access_denied"),
        (httpx.Response(403, json={"message": "Resource not accessible by personal access token"}),
         "github_required_permission_missing"),
        (httpx.Response(404, json={"message": "Not Found"}), "repository_not_accessible"),
        (httpx.Response(410, json={"message": "Repository access blocked"}),
         "repository_not_accessible"),
        (httpx.Response(451, json={"message": "Unavailable for legal reasons"}),
         "repository_not_accessible"),
        (httpx.Response(422, json={"message": "Validation Failed"}), "provider_response_unexpected"),
        (httpx.Response(307, headers={"location": "https://api.github.com/repositories/9"}),
         "repository_identity_changed"),
        (httpx.Response(200, json=body(default_branch=None)), "repository_empty"),
        (httpx.Response(200, json=body(permissions={"pull": False})), "github_access_denied"),
        (httpx.Response(200, json=body(permissions=None)), "provider_response_unexpected"),
        (httpx.Response(200, json=body(id=True)), "provider_response_unexpected"),
        (httpx.Response(200, json=[body()]), "provider_response_unexpected"),
        (httpx.Response(200, content=b'{"id": 4242'), "provider_response_unexpected"),
        (httpx.Response(500), "github_unavailable"),
        (httpx.ConnectError("certificate verify failed"), "github_unavailable"),
        (limited(429, **{"retry-after": "120"}), "github_rate_limited"),
    ],
    ids=["401", "403-saml", "403-sso-header", "403-permission", "404", "410", "451", "422",
         "307", "empty", "no-pull", "no-permissions", "bool-id", "list-body", "truncated",
         "5xx", "tls", "rate-limited"],
)  # fmt: skip
async def test_every_edge_case_maps_to_a_fixed_code_and_never_leaks_the_token(
    answer: Any, code: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    error, _ = await read(answer)
    assert isinstance(error, RepositoryAccessError) and error.code == code
    assert FAKE_PAT not in str(error) + (error.advice or "") + caplog.text


async def test_a_rate_limited_check_carries_the_wait_and_the_reset_time() -> None:
    error, _ = await read(limited(429, **{"retry-after": "120"}))
    assert error.code == "github_rate_limited" and error.retryable
    assert error.retry_after_seconds == 120 and error.reset_at is not None


async def test_the_canonical_casing_and_fork_and_language_come_from_github() -> None:
    state, _ = await read(
        httpx.Response(200, json=body(full_name="ACME/Shop-Service", fork=True, language="python"))
    )
    assert (state.owner, state.name, state.fork) == ("ACME", "Shop-Service", True)
    assert state.provider_repository_id == "424242"


async def test_a_renamed_repository_is_refused_with_the_new_name_as_a_hint_only() -> None:
    error, script = await read(
        httpx.Response(301, headers={"location": "https://api.github.com/repositories/424242"}),
        httpx.Response(200, json=body(full_name="acme/new-name")),
    )
    assert error.code == "repository_identity_changed" and "acme/new-name" in (error.hint or "")
    assert [r.url.path for r in script.requests] == [
        "/repos/acme/shop-service",
        "/repositories/424242",
    ]


async def test_a_redirect_to_another_host_is_never_followed() -> None:
    error, script = await read(
        httpx.Response(301, headers={"location": "https://evil.example/repositories/1"})
    )
    assert error.code == "repository_identity_changed" and len(script.requests) == 1


async def test_an_oversized_body_is_unexpected_not_parsed() -> None:
    huge = json.dumps(body(description="x" * 3_000_000)).encode()
    error, _ = await read(httpx.Response(200, content=huge))
    assert isinstance(error, RepositoryAccessError) and error.code == "provider_response_unexpected"
