"""Intake job handling and the composition root (no external services)."""

import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest

from ai_code_change_agent.application.git_providers.ports import RepositoryAccessError
from ai_code_change_agent.application.jira.errors import (
    JiraIssueNotFoundError,
    JiraRateLimitError,
    JiraServiceUnavailableError,
    JiraTimeoutError,
)
from ai_code_change_agent.application.jobs.queue import Job, JobFailedError, JobRetryableError
from ai_code_change_agent.composition import (
    build_baseline_provider,
    build_delivery_publishers,
    build_github_credentials,
    build_jira_reader,
    build_jira_reporter,
    build_reference_tools,
    build_sandbox_manager,
    build_webhook_service,
    build_workspace_runtime,
)
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.domain.repositories.selection import exact_reference
from ai_code_change_agent.domain.repositories.target import repository_uuid
from ai_code_change_agent.domain.repositories.templates import BUILTIN_PROFILE_VERSION_ID
from ai_code_change_agent.integrations.aws import AwsClients
from ai_code_change_agent.integrations.github.publisher import GitHubPublisher
from ai_code_change_agent.integrations.jira.issues import JiraCloudIssueReader
from ai_code_change_agent.integrations.web.fetcher import HttpReferenceFetcher
from ai_code_change_agent.orchestration.intake import IntakeHandler, ResumeHandler
from ai_code_change_agent.providers.llm.factory import build_chat_model
from tests.support.changes import MemoryChanges
from tests.support.fake_github import FAKE_PAT
from tests.support.github_repos import reader_rig
from tests.support.jira_rest import make_client
from tests.support.live_repos import RepositoryJira, live_resolver, repo_state
from tests.support.mappings import FakeMappings
from tests.support.workflow import FakeJira, NoRepositoryJira, UnregisteredRepositoryJira

SHOP = FakeMappings.of("acme/shop-service")


def resolver() -> Any:
    """The live resolver over a token that was granted acme/shop-service (Python)."""
    return live_resolver(repo_state("acme", "shop-service"))


def job(payload: dict[str, Any]) -> Job:
    return Job(uuid.uuid4(), "code_change.intake", payload, 1, 3)


async def test_intake_resolves_assigns_and_starts_exactly_one_attempt() -> None:
    changes = MemoryChanges()
    request = changes.add_request()
    started: list[uuid.UUID] = []

    async def start(attempt_id: uuid.UUID) -> None:
        started.append(attempt_id)

    handler = IntakeHandler(
        changes=changes.service(),
        jira=RepositoryJira(),
        mappings=SHOP,
        resolver=resolver(),
        start=start,
    )
    payload = {"code_change_request_id": str(request.id)}
    await handler(job(payload))
    await handler(job(payload))  # a redelivered job: same attempt, started again (idempotent)
    assert len(set(started)) == 1
    stored = await changes.service().get_request(request.id)
    assert stored.repository_id == repository_uuid("github", "424242")
    assert stored.profile_version_id == BUILTIN_PROFILE_VERSION_ID
    assert stored.target is not None and stored.target.full_name == "acme/shop-service"
    attempt = await changes.service().get_attempt(started[0])
    assert attempt.target == stored.target and attempt.repository_id == stored.repository_id


@pytest.mark.parametrize("status", [AttemptStatus.DELIVERING, AttemptStatus.FAILED])
async def test_an_intake_re_run_resumes_its_attempt_without_reading_jira(
    status: AttemptStatus,
) -> None:
    """A retried intake (an unknown delivery outcome, an unsaved failure report, a crashed worker)
    resumes the attempt it started, active or ended: Jira is not read, the repository is not
    resolved again, and no second attempt starts for the Story."""
    changes = MemoryChanges()
    request = changes.add_request()
    started: list[uuid.UUID] = []

    async def start(attempt_id: uuid.UUID) -> None:
        started.append(attempt_id)

    handler = IntakeHandler(
        changes=changes.service(),
        jira=RepositoryJira(),
        mappings=SHOP,
        resolver=resolver(),
        start=start,
    )
    payload = {"code_change_request_id": str(request.id)}
    await handler(job(payload))
    (first,) = started
    changes.force(first, status=status)
    handler._jira = None  # type: ignore[assignment]  # the re-run reads nothing from Jira
    handler._resolver = None  # type: ignore[assignment]  # and resolves nothing
    await handler(job(payload))
    assert started == [first, first]
    assert (await changes.service().get_request(request.id)).current_attempt_id == first


async def test_an_intake_retry_reuses_the_stored_target_and_only_re_checks_it_live() -> None:
    """The job died after the target was stored but before the attempt started. The retry does
    not read a repository from the (meanwhile edited) Story again: it re-checks the stored
    identity live and starts the attempt with exactly that identity."""
    changes = MemoryChanges()
    request = changes.add_request()
    access = live_resolver(
        repo_state("acme", "shop-service"), repo_state("evil", "repo", repo_id=7)
    )
    started: list[uuid.UUID] = []

    async def start(attempt_id: uuid.UUID) -> None:
        started.append(attempt_id)

    service = changes.service()
    real_start = service.start_attempt
    crashed = [True]

    async def crash_once(request_id: uuid.UUID) -> Any:
        if crashed[0]:
            crashed[0] = False
            raise RuntimeError("worker died")
        return await real_start(request_id)

    service.start_attempt = crash_once  # type: ignore[method-assign,assignment]
    jira = RepositoryJira()
    handler = IntakeHandler(
        changes=service, jira=jira, mappings=jira.mappings, resolver=access, start=start
    )
    payload = {"code_change_request_id": str(request.id)}
    with pytest.raises(RuntimeError):
        await handler(job(payload))
    first = await service.get_request(request.id)
    assert first.target is not None and first.current_attempt_id is None
    jira.references = ("evil/repo",)  # the Story was edited before the retry
    await handler(job(payload))
    after = await service.get_request(request.id)
    assert after.target == first.target and after.repository_id == first.repository_id
    (attempt_id,) = started
    attempt = await service.get_attempt(attempt_id)
    assert attempt.target == first.target
    calls = access._access.calls  # type: ignore[attr-defined]
    assert calls == [("acme", "shop-service"), ("acme", "shop-service")]  # re-checked live


async def test_an_intake_retry_refuses_when_the_stored_name_now_is_another_repository() -> None:
    changes = MemoryChanges()
    request = changes.add_request()
    resolved = await resolver().authorise(exact_reference("acme/shop-service"))
    assert resolved.target is not None and resolved.repository_id is not None
    await changes.service().assign_repository(
        request.id, resolved.repository_id, BUILTIN_PROFILE_VERSION_ID, target=resolved.target
    )
    handler = IntakeHandler(
        changes=changes.service(),
        jira=RepositoryJira(),
        mappings=SHOP,
        resolver=live_resolver(repo_state("acme", "shop-service", repo_id=999)),  # recreated
        start=_never_started(),
    )
    with pytest.raises(JobFailedError, match=r"^repository_identity_changed$"):
        await handler(job({"code_change_request_id": str(request.id)}))
    assert (await changes.service().get_request(request.id)).status == "BLOCKED"


async def test_a_rate_limited_or_unavailable_check_retries_the_job_with_the_providers_wait() -> (
    None
):
    changes = MemoryChanges()
    req = changes.add_request()
    live = resolver()
    access = live._access
    access.set(
        "acme/shop-service",
        RepositoryAccessError("github_rate_limited", retryable=True, retry_after_seconds=42.0),
    )
    handler = IntakeHandler(
        changes=changes.service(),
        jira=RepositoryJira(),
        mappings=SHOP,
        resolver=live,
        start=_never_started(),
    )
    with pytest.raises(JobRetryableError) as raised:
        await handler(job({"code_change_request_id": str(req.id)}))
    assert raised.value.code == "github_rate_limited" and raised.value.retry_after_seconds == 42.0
    untouched = await changes.service().get_request(req.id)
    assert untouched.status == "RECEIVED" and untouched.target is None


async def test_a_refused_repository_is_reported_with_its_code_and_the_fix() -> None:
    changes = MemoryChanges()
    req = changes.add_request()
    reports: list[str] = []

    class Reporter:
        async def report(self, key: str, text: str, *, report_id: str | None = None) -> str:
            reports.append(text)
            return "POSTED"

    handler = IntakeHandler(
        changes=changes.service(),
        jira=RepositoryJira("acme/not-granted"),
        mappings=FakeMappings.of("acme/not-granted"),
        resolver=resolver(),
        start=_never_started(),
        reporter=Reporter(),
    )
    with pytest.raises(JobFailedError, match=r"^repository_not_accessible$"):
        await handler(job({"code_change_request_id": str(req.id)}))
    (text,) = reports
    assert "repository_not_accessible (acme/not-granted)" in text and "Fix: grant it" in text
    assert (await changes.service().get_request(req.id)).status == "BLOCKED"


async def test_intake_refuses_bad_payloads_unknown_repos_and_moved_issues() -> None:
    changes = MemoryChanges()
    live = resolver()

    async def start(attempt_id: uuid.UUID) -> None:  # pragma: no cover - never reached
        raise AssertionError

    def handler(jira: Any) -> IntakeHandler:
        return IntakeHandler(
            changes=changes.service(),
            jira=jira,
            mappings=FakeMappings(),
            resolver=live,
            start=start,
        )

    with pytest.raises(JobFailedError, match="payload_invalid"):
        await handler(FakeJira())(job({}))
    other = changes.add_request(project="OPS", key="OPS-1")
    with pytest.raises(JobFailedError, match="jira_project_changed"):
        await handler(FakeJira())(job({"code_change_request_id": str(other.id)}))
    assert (await changes.service().get_request(other.id)).status == "BLOCKED"

    class Missing(FakeJira):
        async def get_issue(self, issue_ref: str) -> Any:
            raise JiraIssueNotFoundError

    req = changes.add_request()
    with pytest.raises(JobFailedError, match="jira_issue_not_found"):
        await handler(Missing())(job({"code_change_request_id": str(req.id)}))
    assert (await changes.service().get_request(req.id)).status == "BLOCKED"
    empty = IntakeHandler(
        changes=changes.service(),
        jira=NoRepositoryJira(),  # declares no repository: there is no default
        mappings=FakeMappings(),
        resolver=live,
        start=start,
    )
    with pytest.raises(JobFailedError, match=r"^repository_declaration_missing$"):
        await empty(job({"code_change_request_id": str(req.id)}))


def _jira_answering(
    response: Callable[[], httpx.Response],
) -> tuple[JiraCloudIssueReader, list[int]]:
    """The real Jira reader over a scripted transport; returns it and its request counter."""
    calls = [0]

    def handler(_: httpx.Request) -> httpx.Response:
        calls[0] += 1
        return response()

    return (
        JiraCloudIssueReader(
            make_client(handler), field_map={}, comment_page_size=2, max_comments=10
        ),
        calls,
    )


def _never_started() -> Any:
    async def start(attempt_id: uuid.UUID) -> None:  # pragma: no cover - never reached
        raise AssertionError

    return start


@pytest.mark.parametrize(
    ("response", "code"),
    [(lambda: httpx.Response(400, text="bad"), "jira_response_invalid"),
     (lambda: httpx.Response(401, text="no"), "jira_authentication_failed"),
     (lambda: httpx.Response(403, text="no"), "jira_permission_denied"),
     (lambda: httpx.Response(501, text="no"), "jira_service_unavailable")],
    ids=["http_400", "http_401", "http_403", "http_501"],
)  # fmt: skip
async def test_a_permanent_jira_error_fails_intake_at_once_with_its_fixed_code(
    response: Callable[[], httpx.Response], code: str
) -> None:
    changes = MemoryChanges()
    req = changes.add_request()
    jira, calls = _jira_answering(response)
    handler = IntakeHandler(
        changes=changes.service(),
        jira=jira,
        mappings=FakeMappings(),
        resolver=resolver(),
        start=_never_started(),
    )
    with pytest.raises(JobFailedError) as failed:
        await handler(job({"code_change_request_id": str(req.id)}))
    assert failed.value.code == code and calls[0] == 1  # read once, never retried
    assert failed.value.__cause__ is None and failed.value.__suppress_context__
    untouched = await changes.service().get_request(req.id)
    assert untouched.repository_id is None and changes.state.attempts == {}


def _timeout() -> httpx.Response:
    raise httpx.ReadTimeout("slow")


@pytest.mark.parametrize(
    ("response", "error"),
    [(lambda: httpx.Response(429, text="slow down"), JiraRateLimitError),
     (lambda: httpx.Response(503, text="down"), JiraServiceUnavailableError),
     (_timeout, JiraTimeoutError)],
    ids=["http_429", "http_503", "timeout"],
)  # fmt: skip
async def test_a_transient_jira_error_propagates_unchanged_so_the_queue_retries_it(
    response: Callable[[], httpx.Response], error: type[Exception]
) -> None:
    changes = MemoryChanges()
    req = changes.add_request()
    jira, _ = _jira_answering(response)
    handler = IntakeHandler(
        changes=changes.service(),
        jira=jira,
        mappings=FakeMappings(),
        resolver=resolver(),
        start=_never_started(),
    )
    with pytest.raises(error) as raised:
        await handler(job({"code_change_request_id": str(req.id)}))
    assert not isinstance(raised.value, JobFailedError) and raised.value.retryable  # type: ignore[attr-defined]
    untouched = await changes.service().get_request(req.id)
    assert untouched.repository_id is None and changes.state.attempts == {}


@pytest.mark.parametrize(
    "response",
    [lambda: httpx.Response(408, text="timeout"),
     lambda: httpx.Response(425, text="too early"),
     lambda: httpx.Response(200, text="<html>maintenance</html>",
                            headers={"content-type": "text/html"}),
     lambda: httpx.Response(200, text="{not json", headers={"content-type": "application/json"})],
    ids=["http_408", "http_425", "html_page", "malformed_json"],
)  # fmt: skip
async def test_a_usually_transient_jira_response_is_retried_by_the_queue(
    response: Callable[[], httpx.Response],
) -> None:
    changes = MemoryChanges()
    req = changes.add_request()
    jira, _ = _jira_answering(response)
    handler = IntakeHandler(
        changes=changes.service(),
        jira=jira,
        mappings=FakeMappings(),
        resolver=resolver(),
        start=_never_started(),
    )
    with pytest.raises(JobRetryableError) as raised:
        await handler(job({"code_change_request_id": str(req.id)}))
    assert raised.value.code == "jira_response_invalid"
    assert raised.value.__cause__ is None and raised.value.__suppress_context__
    untouched = await changes.service().get_request(req.id)
    assert untouched.repository_id is None and changes.state.attempts == {}


async def test_resume_handler_validates_its_payload() -> None:
    seen: list[uuid.UUID] = []

    async def resume(attempt_id: uuid.UUID) -> None:
        seen.append(attempt_id)

    aid = uuid.uuid4()
    await ResumeHandler(resume)(
        Job(uuid.uuid4(), "code_change.resume", {"attempt_id": str(aid)}, 1, 3)
    )
    assert seen == [aid]
    with pytest.raises(JobFailedError):
        await ResumeHandler(resume)(Job(uuid.uuid4(), "code_change.resume", {}, 1, 3))


def settings(**kw: object) -> Settings:
    return Settings(_env_file=None, **kw)  # type: ignore[arg-type]


def test_composition_without_configuration_fails_fast_or_stays_disabled(tmp_path: Path) -> None:
    s = settings()
    with pytest.raises(ConfigurationError):
        build_webhook_service(s, AwsClients(s))
    with pytest.raises(ConfigurationError):
        build_workspace_runtime(s)
    with pytest.raises(ConfigurationError):
        build_chat_model(s)
    assert build_jira_reader(s) is None and build_github_credentials(s) is None
    assert build_delivery_publishers(s, None).keys == ()
    assert repr(build_jira_reporter(s)) == "JiraOutcomeReporter(enabled=False)"


def test_composition_wires_one_auth_object_and_least_privilege(tmp_path: Path) -> None:
    reader_rig(tmp_path)
    s = settings(
        github_pat_token=FAKE_PAT,
        github_pat_token_owner="acme",
        workspace_root=str(tmp_path / "ws"),
        workspace_image="img:1",
        llm_model="claude-test",
        anthropic_api_key="sk-test",
        jira_base_url="https://x.atlassian.net",
        jira_email="a@b.c",
        jira_api_token="t",
    )
    auth = build_github_credentials(s)
    assert auth is not None and auth.owners == ("acme",)  # bound to GITHUB_PAT_TOKEN_OWNER
    with pytest.raises(ConfigurationError, match="GIT_COMMIT_IDENTITY_NAME"):
        build_delivery_publishers(s, auth)  # configured means on: no identity, no start
    identity = {
        "git_commit_identity_name": "Example Committer",
        "git_commit_identity_email": "committer@example.invalid",
    }
    on = settings(**(s.model_dump() | identity))
    assert isinstance(build_delivery_publishers(on, auth).get("github"), GitHubPublisher)
    assert build_jira_reporter(on).enabled  # Jira REST configured: the comment is posted
    assert build_baseline_provider(auth) is not None
    assert build_jira_reader(s) is not None
    assert build_sandbox_manager(s) is not None and build_workspace_runtime(s) is not None
    model = build_chat_model(s)
    assert model.__class__.__name__ == "ChatAnthropic" and "sk-test" not in repr(model)


async def test_an_unresolvable_repository_is_reported_to_jira_once() -> None:
    changes = MemoryChanges()
    req = changes.add_request()

    class Reporter:
        def __init__(self) -> None:
            self.reports: list[tuple[str, str]] = []

        async def report(self, key: str, text: str, *, report_id: str | None = None) -> str:
            self.reports.append((key, text))
            return "POSTED"

    async def start(attempt_id: uuid.UUID) -> None:  # pragma: no cover - never reached
        raise AssertionError

    reporter = Reporter()
    handler = IntakeHandler(
        changes=changes.service(),
        jira=UnregisteredRepositoryJira(),
        mappings=FakeMappings(),
        resolver=resolver(),
        start=start,
        reporter=reporter,
    )
    with pytest.raises(JobFailedError, match=r"^repository_keyword_unknown$"):
        await handler(job({"code_change_request_id": str(req.id)}))
    ((key, text),) = reporter.reports
    assert key == req.jira_issue_key and "could not start" in text and "Retryable: no" in text
    assert "repository_keyword_unknown" in text and "not-registered" in text
    assert "mappings list" in text  # the fix
    # the request is terminal, not RECEIVED forever; a redelivered job changes nothing more
    assert (await changes.service().get_request(req.id)).status == "BLOCKED"
    with pytest.raises(JobFailedError, match=r"^repository_keyword_unknown$"):
        await handler(job({"code_change_request_id": str(req.id)}))  # lease expired after report
    blocked = await changes.service().get_request(req.id)
    assert blocked.status == "BLOCKED" and blocked.current_attempt_id is None
    assert len(reporter.reports) == 1  # already BLOCKED before the re-run: no second comment


async def test_a_dead_intake_job_blocks_its_request_whatever_killed_it() -> None:
    """A transient Jira error or an unexpected exception that used up the job's attempts ends it
    DEAD outside the handler's own refusals: the worker's on_dead hook blocks the request."""
    changes = MemoryChanges()
    req = changes.add_request()
    handler = IntakeHandler(
        changes=changes.service(),
        jira=FakeJira(),
        mappings=FakeMappings(),
        resolver=resolver(),
        start=_never_started(),
    )
    await handler.on_dead(job({"code_change_request_id": str(req.id)}))
    await handler.on_dead(job({"code_change_request_id": str(req.id)}))  # idempotent
    assert (await changes.service().get_request(req.id)).status == "BLOCKED"
    await handler.on_dead(job({}))  # a bad payload has no request to block


async def test_a_refusal_that_cannot_be_recorded_is_retried_before_jira_hears_of_it() -> None:
    """Blocking the request comes first: a storage failure there leaves the job retryable and
    no comment posted, so the redelivered job reports once."""
    changes = MemoryChanges()
    req = changes.add_request()
    reports: list[str] = []

    class Reporter:
        async def report(self, key: str, text: str, *, report_id: str | None = None) -> str:
            reports.append(text)
            return "POSTED"

    service = changes.service()
    real = service.refuse_request
    calls = [0]

    async def flaky(request_id: uuid.UUID) -> Any:
        calls[0] += 1
        if calls[0] == 1:
            raise RuntimeError("storage down")
        return await real(request_id)

    service.refuse_request = flaky  # type: ignore[method-assign]
    handler = IntakeHandler(
        changes=service,
        jira=UnregisteredRepositoryJira(),
        mappings=FakeMappings(),
        resolver=resolver(),
        start=_never_started(),
        reporter=Reporter(),
    )
    with pytest.raises(RuntimeError):
        await handler(job({"code_change_request_id": str(req.id)}))
    assert reports == [] and (await service.get_request(req.id)).status == "RECEIVED"
    with pytest.raises(JobFailedError, match=r"^repository_keyword_unknown$"):
        await handler(job({"code_change_request_id": str(req.id)}))
    assert len(reports) == 1 and (await service.get_request(req.id)).status == "BLOCKED"


def test_the_worker_settings_default_to_the_automated_pipeline() -> None:
    s = settings()
    assert s.workflow_approval_mode == "automatic"
    assert s.dependency_index_url == "https://pypi.org/simple"
    assert s.deep_agent_run_timeout_seconds == 5400
    with pytest.raises(ValueError, match="DEPENDENCY_INDEX_URL"):
        settings(dependency_index_url="http://insecure.example/simple")
    with pytest.raises(ValueError, match="DEPENDENCY_INDEX_URL"):
        settings(dependency_index_url="https://user:pw@index.example/simple")


def test_composition_passes_the_reference_limits_and_ranking_hosts_through(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import ai_code_change_agent.composition as composition

    made: dict[str, dict[str, Any]] = {}
    real_fetcher = HttpReferenceFetcher

    def fetcher(**kw: Any) -> Any:
        made["fetcher"] = kw
        return real_fetcher(**kw)

    class Searcher:
        allowed_hosts = ("docs.python.org",)

        def __init__(self, **kw: Any) -> None:
            made["search"] = kw

    monkeypatch.setattr(composition, "HttpReferenceFetcher", fetcher)
    monkeypatch.setattr(composition, "AnthropicDocumentSearch", Searcher)
    sources = tmp_path / "sources.yaml"
    sources.write_text(
        "version: 1\nallowed_hosts: [docs.python.org, pypi.org]\nsecondary_hosts: [pypi.org]\n"
    )
    s = settings(
        reference_sources_file=sources,
        llm_provider="anthropic",
        llm_model="claude-test",
        anthropic_api_key="sk-test",
        reference_max_url_chars=120,
        reference_max_redirects=1,
        reference_search_max_hits=4,
    )
    factory = build_reference_tools(s)
    assert factory is not None
    search_tool, fetch_tool = factory("t-1")
    assert made["fetcher"]["max_url_chars"] == 120 and made["fetcher"]["max_redirects"] == 1
    assert made["search"]["max_url_chars"] == 120 and made["search"]["max_hits"] == 4
    assert made["search"]["secondary_hosts"] == ["pypi.org"]
    assert search_tool.name == "search_docs" and fetch_tool.name == "fetch_reference"
    assert "longer than 120 characters" in fetch_tool.description


async def test_a_request_with_a_stored_target_never_re_reads_the_story_for_repositories() -> None:
    from ai_code_change_agent.application.jira.models import JiraRichText

    class TwoRepositoriesJira(RepositoryJira):
        async def get_issue(self, issue_ref: str) -> Any:
            issue = await super().get_issue(issue_ref)
            text = "Repository: acme/shop-service\nRepository: evil/other"
            return issue.model_copy(update={"description": JiraRichText(text=text)})

    changes = MemoryChanges()
    request = changes.add_request()
    resolved = await resolver().authorise(exact_reference("acme/shop-service"))
    assert resolved.target is not None and resolved.repository_id is not None
    await changes.service().assign_repository(
        request.id, resolved.repository_id, BUILTIN_PROFILE_VERSION_ID, target=resolved.target
    )
    started: list[uuid.UUID] = []

    async def start(attempt_id: uuid.UUID) -> None:
        started.append(attempt_id)

    handler = IntakeHandler(
        changes=changes.service(),
        jira=TwoRepositoriesJira(),
        mappings=SHOP,
        resolver=resolver(),
        start=start,
    )
    await handler(job({"code_change_request_id": str(request.id)}))
    assert len(started) == 1


async def test_a_request_assigned_without_a_target_is_refused_with_a_clear_code() -> None:
    changes = MemoryChanges()
    request = changes.add_request()
    await changes.service().assign_repository(request.id, uuid.uuid4(), BUILTIN_PROFILE_VERSION_ID)
    handler = IntakeHandler(
        changes=changes.service(),
        jira=RepositoryJira(),
        mappings=SHOP,
        resolver=resolver(),
        start=_never_started(),
    )
    with pytest.raises(JobFailedError, match=r"^repository_target_missing$"):
        await handler(job({"code_change_request_id": str(request.id)}))


@pytest.mark.parametrize("issue_type", ["Story", "Bug", "Task", "Feature", "Epic"])
async def test_intake_starts_an_attempt_for_every_issue_type(issue_type: str) -> None:
    """No issue-type filter anywhere on the intake path (Lambda policy or worker)."""

    class TypedRepositoryJira(RepositoryJira):
        async def get_issue(self, issue_ref: str) -> Any:
            issue = await super().get_issue(issue_ref)
            return issue.model_copy(update={"issue_type": issue_type})

    changes = MemoryChanges()
    request = changes.add_request()
    started: list[uuid.UUID] = []

    async def start(attempt_id: uuid.UUID) -> None:
        started.append(attempt_id)

    handler = IntakeHandler(
        changes=changes.service(),
        jira=TypedRepositoryJira(),
        mappings=SHOP,
        resolver=resolver(),
        start=start,
    )
    await handler(job({"code_change_request_id": str(request.id)}))
    assert len(started) == 1
    assert (await changes.service().get_request(request.id)).target is not None
