"""The live repository check: GitHubRepositoryClient.read_repository behind the LiveRepositoryResolver,
against a mocked GitHub (httpx.MockTransport). No network, a fake PAT."""

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from ai_code_change_agent.application.repositories.live_resolver import LiveRepositoryResolver
from ai_code_change_agent.application.repositories.profile_reader import ProfileReader
from ai_code_change_agent.domain.repositories.resolution import (
    ResolutionOutcome,
    ResolutionRequest,
    ResolutionResult,
)
from ai_code_change_agent.domain.repositories.target import repository_uuid
from ai_code_change_agent.domain.repositories.templates import (
    BUILTIN_PROFILE_SHA256,
    BUILTIN_PROFILE_VERSION_ID,
)
from ai_code_change_agent.integrations.github.http import GitHubRequestPolicy
from ai_code_change_agent.integrations.github.repositories import (
    GitHubRepositoryClient,
    retry_after_seconds,
)
from tests.support.fake_github import FAKE_PAT, pat_auth

NOW = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)


def body(**over: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": 424242,
        "full_name": "Acme/Shop-Service",
        "default_branch": "main",
        "archived": False,
        "disabled": False,
        "language": "Python",
        "permissions": {"admin": True, "push": True, "pull": True},
    }
    data.update(over)
    return data


Answer = Callable[[httpx.Request], httpx.Response]


def rig(answer: Answer) -> tuple[LiveRepositoryResolver, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return answer(request)

    client = GitHubRepositoryClient(
        auth=pat_auth(), transport=httpx.MockTransport(handler), policy=no_wait_policy()
    )
    return LiveRepositoryResolver(client, clock=lambda: NOW), seen


async def _no_sleep(_: float) -> None:
    return None


def no_wait_policy() -> GitHubRequestPolicy:
    """No inline waits (every rate limit reschedules the job), no real sleeps, no jitter."""
    return GitHubRequestPolicy(inline_wait_cap_seconds=0, sleep=_no_sleep, rand=lambda: 0.0)


async def resolve(answer: Answer, reference: str = "acme/shop-service") -> ResolutionResult:
    resolver, _ = rig(answer)
    return await resolver.resolve(ResolutionRequest("SHOP-1", "SHOP", (reference,)))


async def test_a_granted_python_repository_resolves_to_its_canonical_target() -> None:
    resolver, seen = rig(lambda _: httpx.Response(200, json=body()))
    result = await resolver.resolve(ResolutionRequest("SHOP-1", "SHOP", ("acme/shop-service",)))
    assert result.resolved and result.target is not None
    target = result.target
    assert (target.provider, target.owner, target.name) == ("github", "Acme", "Shop-Service")
    assert (target.provider_repository_id, target.default_branch) == ("424242", "main")
    assert target.resolved_at == NOW
    assert result.repository_id == repository_uuid("github", "424242") == target.repository_id
    assert result.profile_version_id == BUILTIN_PROFILE_VERSION_ID
    assert result.profile_sha256 == BUILTIN_PROFILE_SHA256
    (request,) = seen
    assert request.method == "GET" and request.url.path == "/repos/acme/shop-service"
    assert request.url.host == "api.github.com"
    assert request.headers["authorization"] == f"Bearer {FAKE_PAT}"
    assert FAKE_PAT not in repr(result) and FAKE_PAT not in str(target)


async def test_an_empty_repository_without_a_language_is_accepted() -> None:
    assert (await resolve(lambda _: httpx.Response(200, json=body(language=None)))).resolved


def _timeout(_: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("slow")


def _connect(_: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("down")


LIMIT = {"x-ratelimit-remaining": "0", "retry-after": "30"}


@pytest.mark.parametrize(
    ("answer", "code", "outcome", "retryable"),
    [
        (lambda _: httpx.Response(401, json={"message": "Bad credentials"}),
         "github_authentication_failed", ResolutionOutcome.ACCESS_REFUSED, False),
        (lambda _: httpx.Response(403, json={"message": "Resource not accessible"}),
         "github_access_denied", ResolutionOutcome.ACCESS_REFUSED, False),
        (lambda _: httpx.Response(403, headers=LIMIT, json={"message": "rate limit"}),
         "github_rate_limited", ResolutionOutcome.PROVIDER_UNAVAILABLE, True),
        (lambda _: httpx.Response(429, headers={"retry-after": "7"}),
         "github_rate_limited", ResolutionOutcome.PROVIDER_UNAVAILABLE, True),
        (lambda _: httpx.Response(404, json={"message": "Not Found"}),
         "github_repository_inaccessible", ResolutionOutcome.ACCESS_REFUSED, False),
        (lambda _: httpx.Response(301, headers={"location": "https://api.github.com/x"}),
         "repository_identity_changed", ResolutionOutcome.ACCESS_REFUSED, False),
        (lambda _: httpx.Response(500), "github_unavailable",
         ResolutionOutcome.PROVIDER_UNAVAILABLE, True),
        (lambda _: httpx.Response(503), "github_unavailable",
         ResolutionOutcome.PROVIDER_UNAVAILABLE, True),
        (_timeout, "github_unavailable", ResolutionOutcome.PROVIDER_UNAVAILABLE, True),
        (_connect, "github_unavailable", ResolutionOutcome.PROVIDER_UNAVAILABLE, True),
        (lambda _: httpx.Response(200, text="<html>maintenance</html>"),
         "provider_response_unexpected", ResolutionOutcome.ACCESS_REFUSED, False),
        (lambda _: httpx.Response(200, json=body(full_name="other/shop-service")),
         "repository_identity_changed", ResolutionOutcome.ACCESS_REFUSED, False),
        (lambda _: httpx.Response(200, json=body(archived=True)),
         "repository_archived", ResolutionOutcome.PROFILE_UNSUPPORTED, False),
        (lambda _: httpx.Response(200, json=body(disabled=True)),
         "repository_disabled", ResolutionOutcome.PROFILE_UNSUPPORTED, False),
        (lambda _: httpx.Response(200, json=body(language="JavaScript")),
         "repository_profile_unsupported", ResolutionOutcome.PROFILE_UNSUPPORTED, False),
    ],
    ids=["401", "403", "403_rate_limit", "429", "404", "301_renamed", "500", "503", "timeout",
         "connect_error", "html_body", "other_identity", "archived", "disabled", "non_python"],
)  # fmt: skip
async def test_the_status_matrix_maps_to_fixed_codes_and_never_leaks_the_token(
    answer: Answer,
    code: str,
    outcome: ResolutionOutcome,
    retryable: bool,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    result = await resolve(answer)
    assert not result.resolved and result.target is None and result.repository_id is None
    assert (result.failure_code, result.outcome, result.retryable) == (code, outcome, retryable)
    assert result.advice  # always says what to fix
    for text in (repr(result), result.advice or "", result.detail, caplog.text):
        assert FAKE_PAT not in text and "Bearer" not in text


async def test_a_rate_limit_carries_the_providers_wait() -> None:
    result = await resolve(lambda _: httpx.Response(429, headers={"retry-after": "7"}))
    assert result.retry_after_seconds == 7.0
    reset = httpx.Response(
        403,
        headers={
            "x-ratelimit-remaining": "0",
            "x-ratelimit-reset": "1700000060",
            "date": "Tue, 14 Nov 2023 22:13:20 GMT",  # 1700000000
        },
    )
    assert retry_after_seconds(reset) == 60.0
    assert retry_after_seconds(httpx.Response(429, headers={"retry-after": "99999"})) == 900.0
    assert retry_after_seconds(httpx.Response(429)) is None


@pytest.mark.parametrize("reference", ["acme/..", "acme/shop.git", "https://github.com/a/b"])
async def test_an_invalid_reference_never_reaches_github(reference: str) -> None:
    resolver, seen = rig(lambda _: httpx.Response(200, json=body()))
    result = await resolver.resolve(ResolutionRequest("SHOP-1", "SHOP", (reference,)))
    assert result.failure_code == "repository_reference_invalid" and seen == []


async def test_no_or_several_references_never_reach_github() -> None:
    resolver, seen = rig(lambda _: httpx.Response(200, json=body()))
    none = await resolver.resolve(ResolutionRequest("SHOP-1", "SHOP", ()))
    two = await resolver.resolve(ResolutionRequest("SHOP-1", "SHOP", ("acme/a", "acme/b")))
    assert none.failure_code == "repository_selection_required"
    assert two.failure_code == "repository_selection_ambiguous" and two.detail == "acme/a, acme/b"
    assert seen == []


async def test_the_adapter_itself_refuses_dot_segments_without_a_request() -> None:
    seen: list[httpx.Request] = []
    client = GitHubRepositoryClient(
        auth=pat_auth(),
        transport=httpx.MockTransport(lambda r: seen.append(r) or httpx.Response(200)),  # type: ignore[func-returns-value]
    )
    from ai_code_change_agent.application.git_providers.ports import RepositoryAccessError

    with pytest.raises(RepositoryAccessError) as raised:
        await client.read_repository(owner="..", name="x")
    assert raised.value.code == "github_repository_inaccessible" and seen == []
    assert str(raised.value) == "github_repository_inaccessible"


async def test_a_recheck_reads_the_stored_name_again() -> None:
    resolver, seen = rig(lambda _: httpx.Response(200, json=body()))
    first = await resolver.resolve(ResolutionRequest("SHOP-1", "SHOP", ("acme/shop-service",)))
    assert first.target is not None
    again = await resolver.recheck(first.target)
    assert again.target is not None and again.target.same_repository(first.target)
    assert [r.url.path for r in seen] == ["/repos/acme/shop-service", "/repos/Acme/Shop-Service"]


async def test_the_builtin_profile_is_read_without_the_registry() -> None:
    def no_registry() -> Any:
        raise AssertionError("the registry is never opened for the built-in profile")

    loaded = await ProfileReader(no_registry).get(BUILTIN_PROFILE_VERSION_ID)
    assert loaded.sha256 == BUILTIN_PROFILE_SHA256 and loaded.profile.toolchains == ("python",)
    assert [c.argv for c in loaded.profile.commands] == [("python", "-m", "pytest", "-q")]


def test_a_malformed_retry_after_is_ignored_not_raised() -> None:
    for bad in ("²", "٣", "1.5", "-3", "99999999999", "abc"):
        response = httpx.Response(429, headers=[(b"retry-after", bad.encode())])
        assert retry_after_seconds(response) is None
    odd = httpx.Response(
        403,
        headers=[(b"x-ratelimit-reset", "²".encode()), (b"date", b"x")],
    )
    assert retry_after_seconds(odd) is None


async def test_a_superscript_retry_after_is_a_rate_limit_not_an_exception() -> None:
    result = await resolve(lambda _: httpx.Response(429, headers=[(b"retry-after", "²".encode())]))
    assert result.code == "github_rate_limited"


@pytest.mark.parametrize(
    "over",
    [
        {"id": True},
        {"id": 1.5},
        {"id": "7"},
        {"id": 0},
        {"default_branch": "a..b"},
        {"default_branch": "-x"},
        {"default_branch": "x.lock"},
        {"default_branch": "a@{b"},
    ],
)
async def test_a_malformed_provider_id_or_branch_is_unexpected(over: dict[str, Any]) -> None:
    result = await resolve(lambda _: httpx.Response(200, json=body(**over)))
    assert result.code == "provider_response_unexpected" and not result.retryable


async def test_a_stale_builtin_profile_id_is_actionable() -> None:
    from ai_code_change_agent.application.errors import WorkflowPreconditionError

    class Store:
        async def get_profile_version_by_id(self, _: Any) -> None:
            return None

    class Uow:
        store = Store()

        async def __aenter__(self) -> "Uow":
            return self

        async def __aexit__(self, *_: Any) -> None:
            return None

    import uuid

    with pytest.raises(WorkflowPreconditionError) as raised:
        await ProfileReader(lambda: Uow()).get(uuid.uuid4())  # type: ignore[arg-type,return-value]
    assert raised.value.code == "default_profile_changed_rerun_the_story"
