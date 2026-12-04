"""Multi-repository Stories: declarations, dependency order and the coordinator (fakes only)."""

import hashlib
import json
import os
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from langgraph.checkpoint.memory import MemorySaver

from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
from ai_code_change_agent.application.artifacts.service import ArtifactService
from ai_code_change_agent.application.errors import ArtifactIntegrityError
from ai_code_change_agent.application.jira.models import JiraRichText
from ai_code_change_agent.application.jira.reports import DurableJiraReporter
from ai_code_change_agent.application.jobs.queue import Job, JobFailedError, JobRetryableError
from ai_code_change_agent.application.multirepo.coordinator import (
    CHILD_JOB,
    REPORT_JOB,
    Coordinator,
    MultiRepoBlockedError,
    report_marker,
)
from ai_code_change_agent.application.multirepo.models import (
    Child,
    ChildStatus,
    ContractDoc,
    Parent,
    ParentStatus,
    ReportClaim,
    ReportState,
)
from ai_code_change_agent.application.repositories.live_resolver import LiveRepositoryResolver
from ai_code_change_agent.domain.changes.errors import InvalidTransitionError
from ai_code_change_agent.domain.changes.models import (
    AUTOMATIC_ACTOR,
    Approval,
    ApprovalDecision,
    ApprovalGate,
    CodeChangeAttempt,
)
from ai_code_change_agent.domain.changes.multirepo import (
    DeclarationError,
    dependency_order,
)
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.domain.repositories.resolution import (
    ResolutionOutcome,
    ResolutionResult,
)
from ai_code_change_agent.domain.repositories.target import RepositoryTarget
from ai_code_change_agent.integrations.jira.reporting import CommentResult, CommentStatus
from ai_code_change_agent.orchestration.intake import ChildHandler, IntakeHandler, ResumeHandler
from ai_code_change_agent.orchestration.langgraph.graph import build_graph
from ai_code_change_agent.orchestration.langgraph.runner import (
    CheckpointExpiredError,
    WorkflowRunner,
)
from ai_code_change_agent.orchestration.steps import CodeChangeSteps
from tests.support.changes import MemoryChanges
from tests.support.jira_reports import MemoryReportStore
from tests.support.live_repos import ScriptedAccess, declare, repo_state, selected
from tests.support.local_artifact_store import LocalFilesystemArtifactStore
from tests.support.workflow import FakeJira, make_rig

STORY = """Implement order tracking across the existing applications.

Repositories:

- Repository: acme/backend-api
  Role: backend
  Responsibility: create tracking endpoints and response schemas
  Depends on: none

- Repository: acme/web-app
  Role: frontend
  Responsibility: implement the order tracking interface
  Depends on: backend-api

- Repository: acme/mobile-app
  Role: mobile

Dependencies:

- mobile-app depends on backend-api

Requirements:
- Keep API contracts consistent.
"""


def test_declarations_roles_and_dependencies_are_parsed() -> None:
    ds = declare(STORY)
    assert [d.reference for d in ds] == ["acme/backend-api", "acme/web-app", "acme/mobile-app"]
    assert [d.role for d in ds] == ["backend", "frontend", "mobile"]
    assert ds[0].depends_on == [] and ds[1].depends_on == ["backend-api"]
    assert ds[2].depends_on == ["backend-api"]  # from the Dependencies section
    assert ds[0].responsibility == "create tracking endpoints and response schemas"


def test_a_single_marker_keeps_the_single_repository_path() -> None:
    assert len(declare("Do X.\nRepository: acme/shop_service\n")) == 1
    assert declare("no markers here, mentions repo names in prose only") == []


def test_target_repository_annotation_blocks_without_role_lines_are_read() -> None:
    story = "Summary\n" + "\n".join(f"Target Repository: mr-nishanth/{n}" for n in "abcd")
    found = declare(story)
    assert [d.reference for d in found] == [f"mr-nishanth/{n}" for n in "abcd"]
    assert all(d.role is None and d.responsibility is None and d.depends_on == [] for d in found)
    # bulleted, re-cased and repeated markers name one repository each
    again = declare(
        "- TARGET REPOSITORY: Acme/API\n- Repository: acme/api\n- target repository: a/b"
    )
    assert [d.reference for d in again] == ["Acme/API", "a/b"]


def test_a_dependency_on_an_undeclared_repository_is_refused() -> None:
    with pytest.raises(DeclarationError):
        declare("Repository: a/x\nRepository: a/y\nDependencies:\n- z depends on x\n")


def test_dependency_order_detects_cycles_and_unknown_nodes() -> None:
    assert dependency_order(["web", "api", "mobile"], {"web": ["api"], "mobile": ["api"]}) == [
        "api",
        "web",
        "mobile",
    ]  # fmt: skip  (ties keep the given order: the Jira field's selection order)
    with pytest.raises(DeclarationError, match="dependency_cycle"):
        dependency_order(["a", "b"], {"a": ["b"], "b": ["a"]})
    with pytest.raises(DeclarationError, match="dependency_cycle"):
        dependency_order(["a"], {"a": ["a"]})
    with pytest.raises(DeclarationError, match="unknown"):
        dependency_order(["a"], {"a": ["b"]})


# ---- coordinator with in-memory fakes ------------------------------------------------------


class MemStore:
    def __init__(self) -> None:
        self.parents: dict[uuid.UUID, Parent] = {}
        self.children: dict[uuid.UUID, Child] = {}
        self.request_status: dict[uuid.UUID, str] = {}
        self.reports = 0
        self.stale = False  # simulate an IN_PROGRESS claim whose worker crashed

    async def create(self, parent: Parent, children: list[Child]) -> tuple[Parent, list[Child]]:
        found = await self.find_by_request(parent.request_id)
        if found:
            return found
        self.parents[parent.id] = parent
        for c in children:
            self.children[c.id] = c
        return parent, children

    async def find_by_request(self, request_id: uuid.UUID) -> tuple[Parent, list[Child]] | None:
        for p in self.parents.values():
            if p.request_id == request_id:
                return p, self._of(p.id)
        return None

    def _of(self, pid: uuid.UUID) -> list[Child]:
        return sorted(
            (c for c in self.children.values() if c.parent_id == pid), key=lambda c: c.position
        )

    async def load(self, parent_id: uuid.UUID) -> tuple[Parent, list[Child]]:
        return self.parents[parent_id], self._of(parent_id)

    async def child(self, child_id: uuid.UUID) -> Child | None:
        return self.children.get(child_id)

    async def child_by_attempt(self, attempt_id: uuid.UUID) -> Child | None:
        return next((c for c in self.children.values() if c.attempt_id == attempt_id), None)

    async def update_child(
        self, child_id: uuid.UUID, expected: frozenset[ChildStatus], **f: Any
    ) -> bool:
        c = self.children[child_id]
        if c.status not in expected:
            return False
        self.children[child_id] = replace(c, **f)
        return True

    async def update_parent(
        self, parent_id: uuid.UUID, expected: frozenset[ParentStatus], **f: Any
    ) -> bool:
        p = self.parents[parent_id]
        if p.status not in expected:
            return False
        jira = None if f.get("reopen") else p.jira_report
        rnd = p.report_round + 1 if f.get("reopen") else p.report_round  # as the DynamoDB store
        self.parents[parent_id] = replace(
            p, status=f.get("status", p.status), jira_report=jira, report_round=rnd
        )
        return True

    async def claim_report(self, parent_id: uuid.UUID, stale_seconds: int) -> ReportClaim | None:
        p = self.parents[parent_id]
        previous = ReportState(p.jira_report or "PENDING")
        stale = previous is ReportState.IN_PROGRESS and self.stale
        if previous not in (ReportState.PENDING, ReportState.RETRYABLE_FAILURE) and not stale:
            return None
        attempts = p.jira_report_attempts + 1
        self.parents[parent_id] = replace(
            p, jira_report="IN_PROGRESS", jira_report_attempts=attempts
        )
        return ReportClaim(p.report_round, previous, attempts)

    async def finish_report(
        self,
        parent_id: uuid.UUID,
        state: ReportState,
        *,
        comment_id: str | None = None,
        error: str | None = None,
    ) -> None:
        self.reports += int(state is ReportState.SUCCEEDED)
        p = self.parents[parent_id]
        self.parents[parent_id] = replace(
            p,
            jira_report=state.value,
            jira_comment_id=comment_id or p.jira_comment_id,
            jira_report_error=error,
        )

    async def set_request_status(self, request_id: uuid.UUID, status: str) -> None:
        self.request_status[request_id] = status


class Queue:
    def __init__(self) -> None:
        self.jobs: dict[str, dict[str, Any]] = {}

    async def enqueue(
        self, kind: str, payload: dict[str, Any], *, dedupe_key: str, max_attempts: int
    ) -> bool:
        if dedupe_key in self.jobs:
            return False
        self.jobs[dedupe_key] = payload
        return True


def target_of(ref: str) -> RepositoryTarget:
    """The authorised target a live check would return for `owner/name` (a stable fake id)."""
    owner, name = ref.split("/", 1)
    number = int(hashlib.sha256(ref.lower().encode()).hexdigest()[:8], 16) + 1
    return RepositoryTarget("github", owner, name, str(number), "main", datetime.now(UTC))


class Resolver:
    """Stands in for the LiveRepositoryResolver: `denied` references are refused as the token
    would refuse them, `limited` ones are rate limited (retryable)."""

    def __init__(self, denied: set[str] | None = None, limited: set[str] | None = None) -> None:
        self.denied = denied or set()
        self.limited = limited or set()
        self.calls: list[str] = []

    async def resolve(self, req: Any) -> ResolutionResult:
        ref = req.references[0]
        self.calls.append(ref)
        key = ref.rsplit("/", 1)[-1]
        if ref in self.limited:
            return ResolutionResult(
                ResolutionOutcome.PROVIDER_UNAVAILABLE, ref, code="github_rate_limited",
                retryable=True, retry_after_seconds=120.0, advice="retried",
                reset_at=datetime(2026, 12, 2, 13, 0, tzinfo=UTC),
            )  # fmt: skip
        if ref in self.denied:
            return ResolutionResult(
                ResolutionOutcome.ACCESS_REFUSED, ref, code="repository_not_accessible",
                advice="grant it to the token",
            )  # fmt: skip
        target = target_of(ref)
        return ResolutionResult(
            ResolutionOutcome.RESOLVED, "ok", target.repository_id, key, uuid.uuid4(), 1,
            "0" * 64, target=target,
        )  # fmt: skip


class Reporter:
    """Fake Jira: records POSTs; outcomes scripted per call; comments searchable by text."""

    def __init__(self) -> None:
        self.texts: list[tuple[str, str]] = []
        self.outcomes: list[CommentResult] = []  # next POST results (default: 201)
        self.lookup: CommentResult | None = None  # forced lookup result (e.g. 503)
        self.lookups = 0
        self.lost_response = False  # Jira creates the comment but the response is lost

    async def report(self, issue_key: str, text: str, *, report_id: str | None = None) -> str:
        self.texts.append((issue_key, text))
        return "POSTED"

    async def post_comment(self, issue_key: str, text: str) -> CommentResult:
        if self.outcomes:
            result = self.outcomes.pop(0)
            if result.status is not CommentStatus.POSTED and not self.lost_response:
                return result
            self.texts.append((issue_key, text))
            return result
        self.texts.append((issue_key, text))
        return CommentResult(CommentStatus.POSTED, comment_id=str(10000 + len(self.texts)))

    async def find_comment(self, issue_key: str, marker: str) -> CommentResult | None:
        self.lookups += 1
        if self.lookup is not None:
            return self.lookup
        for i, (key, text) in enumerate(self.texts):
            if key == issue_key and marker in text:
                return CommentResult(CommentStatus.POSTED, comment_id=str(10001 + i))
        return None


def durable(fake: "Reporter") -> DurableJiraReporter:
    """The fake Jira behind the real durable reporter: one POST per call (as one report job run),
    and a store whose clock runs ahead, so each later call finds its retry due (the report job's
    own backoff is at least as long)."""

    async def no_sleep(_: float) -> None:
        return None

    later = datetime.now(UTC) + timedelta(days=1)
    return DurableJiraReporter(
        fake, MemoryReportStore(lambda: later), sleep=no_sleep, tries_per_round=1
    )


class Changes:
    async def get_request(self, request_id: uuid.UUID) -> Any:
        class R:
            jira_issue_key = "SHOP-100"

        return R()


def make(denied: set[str] | None = None) -> tuple[Coordinator, MemStore, Queue, Reporter]:
    store, queue, reporter = MemStore(), Queue(), Reporter()
    coordinator = Coordinator(
        store=store, changes=Changes(), queue=queue, artifacts=None,  # type: ignore[arg-type]
        resolver=Resolver(denied), reporter=durable(reporter), max_repositories=5, max_job_attempts=3,
    )  # fmt: skip
    return coordinator, store, queue, reporter


async def finish(
    store: MemStore,
    coordinator: Coordinator,
    key: str,
    status: ChildStatus,
    contract: bool = True,
    failure_code: str = "validation_failed",
) -> None:
    child = next(c for c in store.children.values() if c.repository_key == key)
    fields: dict[str, Any] = {"status": status}
    if status is ChildStatus.COMPLETED:
        fields |= {"pr_url": f"https://example.invalid/{key}/pull/1", "branch": f"aica/{key}"}
        if contract:
            fields |= {"contract_ref": "art_x", "contract_sha256": "a" * 64}
    else:
        fields["failure_code"] = failure_code
    await store.update_child(
        child.id, frozenset({ChildStatus.QUEUED, ChildStatus.RUNNING}), **fields
    )
    await coordinator.advance(child.parent_id)


async def test_upstream_runs_first_then_dependents_fan_out_and_one_report_is_posted() -> None:
    coordinator, store, queue, reporter = make()
    request = uuid.uuid4()
    parent = await coordinator.start(request, "SHOP-100", "SHOP", declare(STORY))
    queued = {store.children[uuid.UUID(p["child_id"])].repository_key for p in queue.jobs.values()}
    assert queued == {"backend-api"}  # web and mobile wait for the backend contract
    await finish(store, coordinator, "backend-api", ChildStatus.COMPLETED)
    queued = {store.children[uuid.UUID(p["child_id"])].repository_key for p in queue.jobs.values()}
    assert queued == {"backend-api", "web-app", "mobile-app"}  # both clients in parallel
    assert all(k.startswith(CHILD_JOB) for k in queue.jobs)
    await finish(store, coordinator, "web-app", ChildStatus.COMPLETED)
    assert reporter.texts == []  # not finished yet
    await finish(store, coordinator, "mobile-app", ChildStatus.COMPLETED)
    assert store.parents[parent.id].status is ParentStatus.COMPLETED
    assert len(reporter.texts) == 1 and "Execution: COMPLETED" in reporter.texts[0][1]
    assert reporter.texts[0][1].count("Draft PR: https://") == 3
    await coordinator.advance(parent.id)  # replay: nothing new, no second comment
    assert len(reporter.texts) == 1 and len(queue.jobs) == 3


async def test_replayed_intake_reuses_the_parent() -> None:
    coordinator, store, queue, _ = make()
    request = uuid.uuid4()
    first = await coordinator.start(request, "SHOP-100", "SHOP", declare(STORY))
    again = await coordinator.start(request, "SHOP-100", "SHOP", declare(STORY))
    assert first.id == again.id and len(store.parents) == 1 and len(queue.jobs) == 1


async def test_an_unauthorised_repository_blocks_everything_before_any_work() -> None:
    coordinator, store, queue, _ = make(denied={"acme/web-app"})
    with pytest.raises(MultiRepoBlockedError) as err:
        await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(STORY))
    assert "acme/web-app" in err.value.report and queue.jobs == {}
    (parent,) = store.parents.values()
    assert parent.status is ParentStatus.BLOCKED and store.children == {}


async def test_a_rerun_of_a_blocked_start_is_refused_again_with_the_stored_problems() -> None:
    coordinator, store, queue, _ = make(denied={"acme/web-app"})
    rid = uuid.uuid4()
    with pytest.raises(MultiRepoBlockedError) as first:
        await coordinator.start(rid, "SHOP-100", "SHOP", declare(STORY))
    with pytest.raises(MultiRepoBlockedError) as again:  # a replayed intake: same refusal
        await coordinator.start(rid, "SHOP-100", "SHOP", declare(STORY))
    assert again.value.code == "repository_not_accessible"  # the refused reference's code
    assert again.value.report == first.value.report and "acme/web-app" in again.value.report
    assert len(store.parents) == 1 and queue.jobs == {}


async def test_a_blocked_multi_repository_intake_is_reported_once() -> None:
    """The refusal is posted by the run that blocks the request; a re-run (lease lost before the
    job failed) posts nothing. A run that finds the BLOCKED parent of a crashed earlier run whose
    request is still RECEIVED posts the stored problems."""

    class StoryJira(FakeJira):
        async def get_issue(self, issue_ref: str) -> Any:
            issue = await super().get_issue(issue_ref)
            return issue.model_copy(
                update={"description": JiraRichText(text=STORY), "custom_fields": selected(STORY)}
            )

    class Comments:
        def __init__(self) -> None:
            self.texts: list[str] = []

        async def report(self, key: str, text: str, *, report_id: str | None = None) -> str:
            self.texts.append(text)
            return "POSTED"

    for crashed_before_report in (False, True):
        coordinator, _, _, _ = make(denied={"acme/web-app"})
        changes, comments = MemoryChanges(), Comments()
        req = changes.add_request()
        if crashed_before_report:  # the parent exists, the request was never refused
            with pytest.raises(MultiRepoBlockedError):
                await coordinator.start(req.id, "SHOP-1", "SHOP", declare(STORY))
        handler = IntakeHandler(
            changes=changes.service(), jira=StoryJira(), resolver=Resolver(),  # type: ignore[arg-type]
            start=_never, reporter=comments,
            coordinator=coordinator,
        )  # fmt: skip
        payload = {"code_change_request_id": str(req.id)}
        intake = Job(uuid.uuid4(), "code_change.intake", payload, 1, 3)
        for _ in range(2):
            with pytest.raises(JobFailedError, match=r"^repository_not_accessible$"):
                await handler(intake)
        assert len(comments.texts) == 1 and "acme/web-app" in comments.texts[0]
        assert (await changes.service().get_request(req.id)).status == "BLOCKED"


async def _never(attempt_id: uuid.UUID) -> None:  # pragma: no cover - never reached
    raise AssertionError


async def test_a_failed_upstream_blocks_dependents_and_a_missing_contract_never_lets_them_guess() -> (
    None
):
    coordinator, store, _, reporter = make()
    parent = await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(STORY))
    await finish(store, coordinator, "backend-api", ChildStatus.COMPLETED, contract=False)
    codes = {c.repository_key: c.failure_code for c in store.children.values()}
    assert codes["web-app"] == "upstream_contract_missing:backend-api"
    assert store.parents[parent.id].status is ParentStatus.PARTIALLY_COMPLETED
    assert "Retryable: yes" in reporter.texts[0][1]


async def test_partial_failure_keeps_siblings_and_retry_reruns_only_the_failed_child() -> None:
    coordinator, store, queue, reporter = make()
    story = "Repository: acme/backend-api\nRepository: acme/web-app\n"
    parent = await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(story))
    assert len(queue.jobs) == 2  # independent: both start at once
    await finish(store, coordinator, "backend-api", ChildStatus.COMPLETED)
    await finish(store, coordinator, "web-app", ChildStatus.FAILED)
    assert store.parents[parent.id].status is ParentStatus.PARTIALLY_COMPLETED
    web = next(c for c in store.children.values() if c.repository_key == "web-app")
    await store.update_child(web.id, frozenset({ChildStatus.FAILED}), attempt_id=uuid.uuid4())
    retried = await coordinator.retry(web.id)
    assert retried.status is ChildStatus.QUEUED and retried.runs == 1
    assert retried.attempt_id is None  # the next job starts a new attempt, never the failed one
    assert len(queue.jobs) == 3  # one new job, for the failed child only
    backend = next(c for c in store.children.values() if c.repository_key == "backend-api")
    assert backend.status is ChildStatus.COMPLETED and backend.pr_url  # sibling untouched
    await finish(store, coordinator, "web-app", ChildStatus.COMPLETED)
    assert store.parents[parent.id].status is ParentStatus.COMPLETED
    assert len(reporter.texts) == 2  # one comment per report round
    with pytest.raises(MultiRepoBlockedError, match="child_not_retryable"):
        await coordinator.retry(web.id)


async def test_too_many_repositories_and_cycles_are_refused() -> None:
    coordinator, _, queue, _ = make()
    many = "".join(f"Repository: acme/r{i}\n" for i in range(6))
    with pytest.raises(MultiRepoBlockedError):
        await coordinator.start(uuid.uuid4(), "SHOP-1", "SHOP", declare(many))
    cyc = "Repository: acme/a\n  Depends on: b\nRepository: acme/b\n  Depends on: a\n"
    with pytest.raises(MultiRepoBlockedError) as err:
        await coordinator.start(uuid.uuid4(), "SHOP-2", "SHOP", declare(cyc))
    assert "dependency_cycle" in err.value.report and queue.jobs == {}


# ---- Jira reporting lifecycle -----------------------------------------------------------------


async def finished_parent(
    outcomes: list[CommentResult] | None = None, *, lost_response: bool = False
) -> tuple[Coordinator, MemStore, Queue, Reporter, Parent]:
    coordinator, store, queue, reporter = make()
    reporter.outcomes = list(outcomes or [])
    reporter.lost_response = lost_response
    parent = await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(STORY))
    for key in ("backend-api", "web-app", "mobile-app"):
        await finish(store, coordinator, key, ChildStatus.COMPLETED)
    return coordinator, store, queue, reporter, store.parents[parent.id]


R = CommentStatus


async def test_success_posts_once_to_the_parent_story_and_persists_the_comment_id() -> None:
    _, _store, _, reporter, parent = await finished_parent()
    assert [k for k, _ in reporter.texts] == ["SHOP-100"]
    text = reporter.texts[0][1]
    assert report_marker(parent.id, parent.report_round) in text
    assert parent.jira_report == "SUCCEEDED" and parent.jira_comment_id == "10001"
    assert reporter.lookups == 0  # a first attempt never needs reconciliation


@pytest.mark.parametrize("code", [400, 401, 403, 404])
async def test_auth_and_permission_errors_are_permanent_and_not_retried(code: int) -> None:
    result = CommentResult(R.PERMANENT, http_status=code, error=f"http_{code}")
    coordinator, _, queue, reporter, parent = await finished_parent([result])
    assert parent.jira_report == "PERMANENT_FAILURE" and parent.jira_report_error == f"http_{code}"
    assert parent.status is ParentStatus.COMPLETED  # execution status is untouched
    assert not any(k.startswith(REPORT_JOB) for k in queue.jobs)
    assert await coordinator.report(parent.id) is ReportState.PERMANENT_FAILURE
    assert reporter.texts == []


@pytest.mark.parametrize(
    "result",
    [
        CommentResult(R.RETRYABLE, http_status=429, error="http_429"),
        CommentResult(R.RETRYABLE, http_status=503, error="http_503"),
        CommentResult(R.RETRYABLE, error="timeout"),
    ],
)
async def test_transient_failures_schedule_a_report_job_and_retry_reconciles_first(
    result: CommentResult,
) -> None:
    coordinator, store, queue, reporter, parent = await finished_parent([result])
    assert parent.jira_report == "RETRYABLE_FAILURE"
    jobs = [k for k in queue.jobs if k.startswith(REPORT_JOB)]
    assert jobs == [f"{REPORT_JOB}:{parent.id}:{parent.report_round}"]
    assert await coordinator.report(parent.id) is ReportState.SUCCEEDED
    assert reporter.lookups == 1 and len(reporter.texts) == 1
    assert store.parents[parent.id].status is ParentStatus.COMPLETED


async def test_timeout_after_jira_created_the_comment_never_posts_a_duplicate() -> None:
    lost = CommentResult(R.RETRYABLE, error="timeout")
    coordinator, store, _, reporter, parent = await finished_parent([lost], lost_response=True)
    assert len(reporter.texts) == 1 and parent.jira_report == "RETRYABLE_FAILURE"
    assert await coordinator.report(parent.id) is ReportState.SUCCEEDED
    assert len(reporter.texts) == 1  # found by its report id, not posted again
    assert store.parents[parent.id].jira_comment_id == "10001"


async def test_worker_crash_after_jira_accepted_is_reconciled_from_jira() -> None:
    coordinator, store, _, reporter, parent = await finished_parent()
    # simulate: POST landed, then the worker died before finish_report was committed
    store.parents[parent.id] = replace(parent, jira_report="IN_PROGRESS", jira_comment_id=None)
    assert await coordinator.report(parent.id) is ReportState.IN_PROGRESS  # live claim: hands off
    store.stale = True  # the claim outlived REPORT_STALE_SECONDS: its worker is gone
    assert await coordinator.report(parent.id) is ReportState.SUCCEEDED
    assert len(reporter.texts) == 1 and store.parents[parent.id].jira_comment_id == "10001"


async def test_worker_crash_before_the_post_posts_exactly_once_on_recovery() -> None:
    coordinator, store, _, reporter, parent = await finished_parent(
        [CommentResult(R.RETRYABLE, error="transport_error")]
    )
    store.parents[parent.id] = replace(store.parents[parent.id], jira_report="IN_PROGRESS")
    store.stale = True
    assert await coordinator.report(parent.id) is ReportState.SUCCEEDED
    assert reporter.lookups == 1 and len(reporter.texts) == 1


async def test_failed_jira_lookup_never_posts_blindly() -> None:
    coordinator, store, _, reporter, parent = await finished_parent(
        [CommentResult(R.RETRYABLE, error="timeout")]
    )
    reporter.lookup = CommentResult(R.RETRYABLE, http_status=503, error="lookup_http_503")
    assert await coordinator.report(parent.id) is ReportState.RETRYABLE_FAILURE
    assert reporter.texts == []
    assert store.parents[parent.id].jira_report_error == "lookup_http_503"


async def test_retries_are_bounded_then_permanent() -> None:
    flaky = [CommentResult(R.RETRYABLE, http_status=503, error="http_503")] * 10
    coordinator, store, _, _reporter, parent = await finished_parent(flaky)
    states = [await coordinator.report(parent.id) for _ in range(8)]
    assert states[-1] is ReportState.PERMANENT_FAILURE
    final = store.parents[parent.id]
    assert final.jira_report_attempts == 6
    assert (final.jira_report_error or "").startswith("retries_")


async def test_duplicate_report_calls_produce_one_comment() -> None:
    coordinator, _, _, reporter, parent = await finished_parent()
    for _ in range(3):
        await coordinator.report(parent.id)
        await coordinator.advance(parent.id)
    assert len(reporter.texts) == 1


async def test_failed_child_with_successful_sibling_reports_partial_not_completed() -> None:
    coordinator, store, _, reporter = make()
    parent = await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(STORY))
    await finish(store, coordinator, "backend-api", ChildStatus.COMPLETED)
    await finish(store, coordinator, "web-app", ChildStatus.COMPLETED)
    await finish(store, coordinator, "mobile-app", ChildStatus.FAILED)
    text = reporter.texts[-1][1]
    assert "Execution: PARTIALLY_COMPLETED" in text and "Execution: COMPLETED" not in text
    assert "Reason: validation_failed" in text and "retry-child" in text
    assert store.parents[parent.id].status is ParentStatus.PARTIALLY_COMPLETED


@pytest.mark.parametrize(
    "code", ["dependency_conflict", "dependency_hash_mismatch", "dependency_metadata_unavailable"]
)
async def test_a_dependency_failure_in_one_repository_keeps_the_sibling_and_retries_alone(
    code: str,
) -> None:
    coordinator, store, queue, reporter = make()
    story = "Repository: acme/backend-api\nRepository: acme/web-app\n"
    await coordinator.start(uuid.uuid4(), "SHOP-101", "SHOP", declare(story))
    await finish(store, coordinator, "backend-api", ChildStatus.COMPLETED)
    await finish(store, coordinator, "web-app", ChildStatus.FAILED, failure_code=code)
    text = reporter.texts[-1][1]
    assert "Execution: PARTIALLY_COMPLETED" in text and f"Reason: {code}" in text
    web = next(c for c in store.children.values() if c.repository_key == "web-app")
    jobs_before = len(queue.jobs)
    await coordinator.retry(web.id)
    assert len(queue.jobs) == jobs_before + 1  # only the failed repository is re-queued
    backend = next(c for c in store.children.values() if c.repository_key == "backend-api")
    assert backend.status is ChildStatus.COMPLETED and backend.runs == 0


async def test_missing_pr_url_is_reported_as_not_recorded() -> None:
    coordinator, store, _, reporter = make()
    await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(STORY))
    for key in ("backend-api", "web-app", "mobile-app"):
        await finish(store, coordinator, key, ChildStatus.COMPLETED)
    assert reporter.texts  # sanity
    child = next(c for c in store.children.values() if c.repository_key == "web-app")
    parent, children = await store.load(child.parent_id)
    children = [replace(c, pr_url=None) if c.id == child.id else c for c in children]
    text = await coordinator.summary(parent, children, "SHOP-100")
    assert "Draft PR: not recorded" in text


async def test_report_job_raises_for_retryable_so_the_queue_backs_off() -> None:
    from ai_code_change_agent.application.jobs.queue import JobFailedError
    from ai_code_change_agent.orchestration.intake import ParentReportHandler

    coordinator, store, _, _, parent = await finished_parent(
        [CommentResult(R.RETRYABLE, http_status=429, error="http_429")] * 2
    )
    handler = ParentReportHandler(coordinator=coordinator)
    job: Any = type("J", (), {"payload": {"parent_id": str(parent.id)}})()
    with pytest.raises(Exception, match="jira_report_retryable"):
        await handler(job)
    await handler(job)  # third POST succeeds after reconciliation found nothing
    assert store.parents[parent.id].jira_report == "SUCCEEDED"
    with pytest.raises(JobFailedError):
        await handler(type("J", (), {"payload": {}})())


# ---- cross-repository contracts, chains, failures and resumption ----------------------------

CHAIN = """Repository: acme/web-app
  Depends on: backend-api
Repository: acme/backend-api
  Depends on: schema-lib
Repository: acme/schema-lib
"""  # declared downstream-first on purpose: the order comes from the graph, not the text
FAN = """Repository: acme/backend-api
Repository: acme/web-app
  Depends on: backend-api
Repository: acme/worker
"""  # web-app needs backend-api; worker is independent of both
CONTRACT = "GET /orders/{id} -> {id: str, status: str}"


class AttemptChanges(Changes):
    """Changes fake that also knows the attempts the children ran (for context_for)."""

    def __init__(self) -> None:
        self.attempts: dict[uuid.UUID, CodeChangeAttempt] = {}

    async def get_attempt(self, attempt_id: uuid.UUID) -> CodeChangeAttempt:
        return self.attempts[attempt_id]


def artifact_service(root: Path) -> ArtifactService:
    return ArtifactService(
        LocalFilesystemArtifactStore(root, max_artifact_bytes=5_000_000),
        max_artifact_bytes=5_000_000,
        max_attempt_bytes=50_000_000,
    )


def make_real(
    artifacts: ArtifactService, max_repositories: int = 5
) -> tuple[Coordinator, MemStore, Queue, Reporter, AttemptChanges]:
    store, queue, reporter, changes = MemStore(), Queue(), Reporter(), AttemptChanges()
    coordinator = Coordinator(
        store=store, changes=changes, queue=queue, artifacts=artifacts,  # type: ignore[arg-type]
        resolver=Resolver(), reporter=durable(reporter), max_repositories=max_repositories,
        max_job_attempts=3,
    )  # fmt: skip
    return coordinator, store, queue, reporter, changes


def by_key(store: MemStore, key: str) -> Child:
    return next(c for c in store.children.values() if c.repository_key == key)


def queued_keys(store: MemStore, queue: Queue) -> list[str]:
    return [store.children[uuid.UUID(p["child_id"])].repository_key for p in queue.jobs.values()]


async def begin(
    store: MemStore, changes: AttemptChanges, key: str, attempt_id: uuid.UUID | None = None
) -> CodeChangeAttempt:
    """What the child job does before the workflow runs: an attempt, recorded on the child."""
    child = by_key(store, key)
    parent = store.parents[child.parent_id]
    attempt = CodeChangeAttempt(
        attempt_id or uuid.uuid4(), parent.request_id, 1, child.repository_id,
        child.profile_version_id, status=AttemptStatus.IMPLEMENTING,
    )  # fmt: skip
    changes.attempts[attempt.id] = attempt
    assert await store.update_child(
        child.id, frozenset({ChildStatus.QUEUED}), status=ChildStatus.RUNNING, attempt_id=attempt.id
    )
    return attempt


async def complete_with_report(
    coordinator: Coordinator,
    store: MemStore,
    changes: AttemptChanges,
    artifacts: ArtifactService,
    key: str,
    report: dict[str, Any],
) -> CodeChangeAttempt:
    """The real publication path: the attempt's implementation report -> child_finished."""
    attempt = await begin(store, changes, key)
    scope = ArtifactScope(attempt.request_id, attempt.id)
    await artifacts.put(scope, ArtifactKind.IMPLEMENTATION_REPORT, json.dumps(report).encode())
    attempt = replace(attempt, status=AttemptStatus.COMPLETED)
    changes.attempts[attempt.id] = attempt
    await coordinator.child_finished(by_key(store, key).id, attempt)
    return attempt


async def published_backend(
    tmp_path: Path, story: str = FAN
) -> tuple[Coordinator, MemStore, Queue, Reporter, AttemptChanges, ArtifactService]:
    artifacts = artifact_service(tmp_path / "artifacts")
    coordinator, store, queue, reporter, changes = make_real(artifacts)
    await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(story))
    await complete_with_report(
        coordinator, store, changes, artifacts, "backend-api", {"published_contract": CONTRACT}
    )
    return coordinator, store, queue, reporter, changes, artifacts


async def test_a_published_contract_reaches_only_the_children_that_depend_on_it(
    tmp_path: Path,
) -> None:
    coordinator, store, _, _, changes, _ = await published_backend(tmp_path)
    backend = by_key(store, "backend-api")
    assert backend.status is ChildStatus.COMPLETED and backend.contract_sha256
    web = await begin(store, changes, "web-app")
    ctx = await coordinator.context_for(web.id)
    assert ctx is not None
    assert [(c.repository_key, c.text) for c in ctx.upstream_contracts] == [
        ("backend-api", CONTRACT)
    ]
    worker = await begin(store, changes, "worker")
    ctx = await coordinator.context_for(worker.id)
    assert ctx is not None and ctx.upstream_contracts == ()  # it does not depend on backend-api
    assert ctx.downstream == () and "backend-api" in ctx.siblings


@pytest.mark.parametrize("tamper", ["recorded_hash", "stored_bytes"])
async def test_a_contract_whose_content_no_longer_matches_its_hash_is_refused(
    tmp_path: Path, tamper: str
) -> None:
    coordinator, store, _, _, changes, _ = await published_backend(tmp_path)
    backend = by_key(store, "backend-api")
    assert backend.contract_ref and backend.contract_sha256
    if tamper == "recorded_hash":
        store.children[backend.id] = replace(backend, contract_sha256="0" * 64)
    else:  # the immutable bytes were edited after the hash was recorded
        (blob,) = (tmp_path / "artifacts").rglob(f"{backend.contract_ref}.blob")
        os.chmod(blob, 0o600)
        blob.write_bytes(blob.read_bytes().replace(b"status", b"STATUS"))
    web = await begin(store, changes, "web-app")
    with pytest.raises(ArtifactIntegrityError) as err:
        await coordinator.context_for(web.id)
    assert err.value.code == "artifact_hash_mismatch"


async def run_dependent_with(
    tmp_path: Path, tamper: Callable[[Coordinator, MemStore, Child], Awaitable[None]]
) -> tuple[CodeChangeAttempt, Child, Reporter, Any]:
    """Real workflow steps for the dependent after `tamper` changed the upstream's recorded
    contract. Any call to the planning agent fails the test."""
    rig = await make_rig(tmp_path)
    coordinator, store, _, reporter, changes = make_real(rig.artifacts)
    await coordinator.start(
        uuid.uuid4(), "SHOP-100", "SHOP",
        declare("Repository: acme/backend-api\nRepository: acme/web-app\n"
                    "  Depends on: backend-api\n"),
    )  # fmt: skip
    await complete_with_report(
        coordinator, store, changes, rig.artifacts, "backend-api", {"published_contract": CONTRACT}
    )
    await tamper(coordinator, store, by_key(store, "backend-api"))
    await begin(store, changes, "web-app", attempt_id=rig.attempt_id)

    async def no_agent(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the planning agent must not run")

    rig.agent.plan = no_agent  # type: ignore[method-assign]
    runner = WorkflowRunner(
        build_graph(CodeChangeSteps(replace(rig.deps, multirepo=coordinator)), MemorySaver())
    )
    await runner.start(rig.attempt_id)
    attempt = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert rig.sandboxes.started == []  # no workspace, so the planning agent never ran
    assert rig.agent.feedback == []  # nor the implementation agent
    assert rig.reporter.reports == []  # a child never posts its own Jira comment
    await coordinator.child_finished(by_key(store, "web-app").id, attempt)
    return attempt, by_key(store, "web-app"), reporter, rig


async def test_a_tampered_contract_fails_the_dependent_before_any_agent_or_workspace(
    tmp_path: Path,
) -> None:
    """Real workflow steps: the dependent's planning step refuses the contract, so no sandbox
    starts and no agent runs; the child fails and the parent reports it, without inviting a
    blind retry."""

    async def wrong_hash(_: Coordinator, store: MemStore, backend: Child) -> None:
        store.children[backend.id] = replace(backend, contract_sha256="f" * 64)

    attempt, web, reporter, _ = await run_dependent_with(tmp_path, wrong_hash)
    assert attempt.status is AttemptStatus.FAILED
    assert attempt.failure_code == "artifact_hash_mismatch"
    assert web.status is ChildStatus.FAILED and web.failure_code == "artifact_hash_mismatch"
    assert len(reporter.texts) == 1
    text = reporter.texts[0][1]
    assert "Execution: PARTIALLY_COMPLETED" in text
    assert "Reason: artifact_hash_mismatch" in text
    assert (
        "Retryable: no (artifact integrity failure: an operator must investigate the artifact store "
        "before "
        f"retry-child {web.id})" in text
    )
    assert "Retryable: yes" not in text


@pytest.mark.parametrize("field", ["parent_id", "repository_key", "attempt_id"])
async def test_a_contract_with_a_foreign_origin_is_refused_before_any_agent_or_workspace(
    tmp_path: Path, field: str
) -> None:
    """A well-formed contract whose recorded hash matches, but whose provenance names another
    parent, repository or attempt, is never handed to the dependent."""

    async def foreign_origin(coordinator: Coordinator, store: MemStore, backend: Child) -> None:
        assert backend.attempt_id is not None
        foreign = {
            "parent_id": str(uuid.uuid4()),
            "repository_key": "web-app",
            "attempt_id": str(uuid.uuid4()),
        }
        doc = ContractDoc(
            parent_id=str(backend.parent_id),
            repository_key=backend.repository_key,
            role=backend.role,
            attempt_id=str(backend.attempt_id),
            implementation_report_sha256="a" * 64,
            contract=CONTRACT,
        ).model_copy(update={field: foreign[field]})
        scope = ArtifactScope(store.parents[backend.parent_id].request_id, backend.attempt_id)
        meta = await coordinator._artifacts.put(
            scope, ArtifactKind.CROSS_REPO_CONTRACT, doc.model_dump_json().encode()
        )
        store.children[backend.id] = replace(
            backend, contract_ref=meta.id, contract_sha256=meta.sha256
        )

    attempt, web, reporter, _ = await run_dependent_with(tmp_path, foreign_origin)
    assert attempt.status is AttemptStatus.FAILED
    assert attempt.failure_code == "artifact_provenance_mismatch"
    assert web.status is ChildStatus.FAILED and web.failure_code == "artifact_provenance_mismatch"
    (text,) = [t for _, t in reporter.texts]
    assert "Reason: artifact_provenance_mismatch" in text
    assert "Retryable: no (artifact integrity failure" in text


@pytest.mark.parametrize(
    ("code", "retryable"),
    [
        ("artifact_schema_invalid", False),
        ("artifact_missing", False),
        ("artifact_too_large", True),  # storage limits, not tampering
        ("artifact_storage_error", True),
        ("validation_failed", True),
    ],
)
async def test_only_contract_integrity_failures_withhold_the_retry_invitation(
    code: str, retryable: bool
) -> None:
    coordinator, store, _, reporter = make()
    await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(STORY))
    await finish(store, coordinator, "backend-api", ChildStatus.FAILED, failure_code=code)
    report = reporter.texts[-1][1]
    text = report[report.index("backend-api") : report.index("\n2. ")]  # its own entry only
    backend = by_key(store, "backend-api")
    assert backend.status is ChildStatus.FAILED  # no state change: retry-child stays available
    assert f"Reason: {code}" in text
    assert ("Retryable: yes" in text) is retryable
    assert (
        f"Retryable: no (artifact integrity failure: an operator must investigate the artifact store "
        "before "
        f"retry-child {backend.id})" in text
    ) is not retryable


async def fail_with_artifact(
    coordinator: Coordinator,
    store: MemStore,
    changes: AttemptChanges,
    artifacts: ArtifactService,
    key: str,
    code: str,
    kind: ArtifactKind,
    doc: dict[str, Any],
    status: AttemptStatus = AttemptStatus.FAILED,
) -> Child:
    """A child whose attempt ended `status` with `code` and left `doc` as its latest `kind`
    artifact."""
    attempt = await begin(store, changes, key)
    scope = ArtifactScope(attempt.request_id, attempt.id)
    await artifacts.put(scope, kind, json.dumps(doc).encode())
    attempt = replace(attempt, status=status, failure_code=code)
    changes.attempts[attempt.id] = attempt
    await coordinator.child_finished(by_key(store, key).id, attempt)
    return by_key(store, key)


def entry(report: str, key: str) -> str:
    return report.split(f". {key}", 1)[1].split("\n\n", 1)[0].split("\n2. ", 1)[0]


async def test_a_child_story_that_needs_clarification_asks_for_the_story_to_be_edited(
    tmp_path: Path,
) -> None:
    artifacts = artifact_service(tmp_path / "artifacts")
    coordinator, store, _, reporter, changes = make_real(artifacts)
    await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(FAN))
    plan = {
        "summary": "The Story does not say which order states are shown",
        "needs_clarification": True,
        "clarification_questions": [
            "Which order states must the API expose?",
            'Is the password: "hunter2-secret-value" still valid?',
            *(f"Q{i} " + "x" * 900 for i in range(8)),  # the schema allows ten
        ],
    }
    child = await fail_with_artifact(
        coordinator, store, changes, artifacts, "backend-api",
        "story_needs_clarification", ArtifactKind.IMPLEMENTATION_PLAN, plan,
    )  # fmt: skip
    await finish(store, coordinator, "worker", ChildStatus.FAILED)
    report = reporter.texts[-1][1]
    text = entry(report, "backend-api")
    assert "Reason: story_needs_clarification" in text and "Retryable: yes" not in text
    assert (
        "Retryable: after the Story is clarified (edit the Story to answer the questions below, "
        f"then ai-code-change changes retry-child {child.id})" in text
    )
    assert "Summary: The Story does not say which order states are shown" in text
    assert "- Which order states must the API expose?" in text
    assert "- [withheld: possible secret]" in text and "hunter2" not in report
    assert "x" * 301 not in text and len(text) < 3000  # bounded


async def test_a_child_that_failed_validation_reports_the_bounded_validation_detail(
    tmp_path: Path,
) -> None:
    artifacts = artifact_service(tmp_path / "artifacts")
    coordinator, store, _, reporter, changes = make_real(artifacts)
    await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(FAN))
    report_doc = {
        "decision": "FAILED", "base_commit_sha": "a" * 40, "validation_policy": "v1",
        "changeset_sha256": "b" * 64, "changed_files": [],
        "checks": [
            {"kind": "plan_scope", "status": "FAILED",
             "detail": "outside the approved plan: app/extra.py"},
            {"kind": "secrets", "status": "PASSED"},
        ],
        "commands": [
            {"command_id": "test", "kind": "test", "status": "FAILED", "exit_code": 1,
             "duration_ms": 5, "output_tail": "COMMAND OUTPUT NEVER POSTED"},
        ],
    }  # fmt: skip
    await fail_with_artifact(
        coordinator, store, changes, artifacts, "backend-api",
        "validation_failed", ArtifactKind.VALIDATION_REPORT, report_doc,
    )  # fmt: skip
    await finish(store, coordinator, "worker", ChildStatus.FAILED)
    report = reporter.texts[-1][1]
    text = entry(report, "backend-api")
    assert "Reason: validation_failed" in text and "Retryable: yes" in text
    assert "Validation detail:" in text
    assert "- plan_scope: outside the approved plan: app/extra.py" in text
    assert "- command test: FAILED" in text
    assert "COMMAND OUTPUT" not in report and "secrets:" not in text


BLOCKED_REPORT = {
    "decision": "BLOCKED", "base_commit_sha": "a" * 40, "validation_policy": "standard",
    "changeset_sha256": "b" * 64, "changed_files": [],
    "checks": [
        {"kind": "required_tests", "status": "BLOCKED", "reason_code": "no_tests_found",
         "detail": "tests could not run: test (no_tests_found)"},
        {"kind": "secrets", "status": "PASSED"},
    ],
    "commands": [
        {"command_id": "test", "kind": "test", "status": "FAILED", "exit_code": 5,
         "duration_ms": 5, "output_tail": "COMMAND OUTPUT NEVER POSTED", "outcome": "BLOCKED",
         "reason_code": "no_tests_found", "repair_eligible": False},
    ],
}  # fmt: skip


async def test_a_child_that_validation_blocked_reports_the_blocked_notice_and_detail(
    tmp_path: Path,
) -> None:
    """An attempt BLOCKED by validation maps to a FAILED child (ChildStatus.BLOCKED keeps its
    meaning: an upstream failed); the parent comment says validation could not be completed,
    with the reason code's hint and the same bounded detail as a single-repository comment."""
    from ai_code_change_agent.application.jira.comment_lines import BLOCKED_HEADLINE

    artifacts = artifact_service(tmp_path / "artifacts")
    coordinator, store, _, reporter, changes = make_real(artifacts)
    await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(FAN))
    child = await fail_with_artifact(
        coordinator, store, changes, artifacts, "backend-api", "no_tests_found",
        ArtifactKind.VALIDATION_REPORT, BLOCKED_REPORT, AttemptStatus.BLOCKED,
    )  # fmt: skip
    assert child.status is ChildStatus.FAILED and child.failure_code == "no_tests_found"
    assert by_key(store, "web-app").status is ChildStatus.BLOCKED  # its dependent: upstream
    await finish(store, coordinator, "worker", ChildStatus.FAILED)
    report = reporter.texts[-1][1]
    text = entry(report, "backend-api")
    assert "Reason: no_tests_found" in text
    assert BLOCKED_HEADLINE in text and "Hint (no_tests_found): " in text
    assert "Validation detail:" in text
    assert "- blocked check required_tests (no_tests_found): tests could not run" in text
    assert "- blocked command test (exit 5): no_tests_found" in text
    assert "COMMAND OUTPUT" not in report and "Validation: PASSED" not in text


async def test_a_child_that_made_no_repair_progress_reports_its_validation_detail(
    tmp_path: Path,
) -> None:
    artifacts = artifact_service(tmp_path / "artifacts")
    coordinator, store, _, reporter, changes = make_real(artifacts)
    await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(FAN))
    report_doc = {
        "decision": "FAILED", "base_commit_sha": "a" * 40, "validation_policy": "v1",
        "changeset_sha256": "b" * 64, "changed_files": [],
        "checks": [{"kind": "plan_scope", "status": "FAILED", "detail": "outside the plan: x.py"}],
        "commands": [],
    }  # fmt: skip
    await fail_with_artifact(
        coordinator, store, changes, artifacts, "backend-api",
        "repair_no_progress", ArtifactKind.VALIDATION_REPORT, report_doc,
    )  # fmt: skip
    await finish(store, coordinator, "worker", ChildStatus.FAILED)
    text = entry(reporter.texts[-1][1], "backend-api")
    assert "Reason: repair_no_progress" in text
    assert "- plan_scope: outside the plan: x.py" in text
    assert "could not be completed (BLOCKED)" not in text  # a FAILED child is not BLOCKED


async def test_a_dependency_blocked_child_carries_no_validation_detail(tmp_path: Path) -> None:
    """A dependency policy block (any phase) is not validation's: an older cycle's report is
    never shown as its cause."""
    artifacts = artifact_service(tmp_path / "artifacts")
    coordinator, store, _, reporter, changes = make_real(artifacts)
    await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(FAN))
    await fail_with_artifact(
        coordinator, store, changes, artifacts, "backend-api", "dependency_conflict",
        ArtifactKind.VALIDATION_REPORT, BLOCKED_REPORT, AttemptStatus.BLOCKED,
    )  # fmt: skip
    await finish(store, coordinator, "worker", ChildStatus.FAILED)
    text = entry(reporter.texts[-1][1], "backend-api")
    assert "Reason: dependency_conflict" in text
    assert "Validation detail:" not in text and "could not be completed" not in text


async def test_the_aggregated_comment_caps_the_detail_of_many_failed_children(
    tmp_path: Path,
) -> None:
    artifacts = artifact_service(tmp_path / "artifacts")
    coordinator, store, _, reporter, changes = make_real(artifacts, max_repositories=20)
    story = "".join(f"Repository: acme/repo-{i}\n" for i in range(20))
    await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(story))
    check = {"kind": "plan_scope", "status": "FAILED", "detail": "outside the plan: " + "p" * 480}
    report_doc = {
        "decision": "FAILED", "base_commit_sha": "a" * 40, "validation_policy": "v1",
        "changeset_sha256": "b" * 64, "changed_files": [], "checks": [check] * 8, "commands": [],
    }  # fmt: skip
    for i in range(20):
        await fail_with_artifact(
            coordinator, store, changes, artifacts, f"repo-{i}",
            "validation_failed", ArtifactKind.VALIDATION_REPORT, report_doc,
        )  # fmt: skip
    (report,) = [t for _, t in reporter.texts]
    assert len(report) < 8000  # Jira's MAX_COMMENT, with room to spare
    assert "   [... more detail omitted]" in report
    for i in range(20):  # every child keeps its status, reason and retry line
        assert "Reason: validation_failed" in entry(report, f"repo-{i}")
    assert "Report ID:" in report or "Cross-Repository Result:" in report
    for line in report.splitlines():  # whole lines only
        if line.startswith("   - plan_scope:"):
            assert line.endswith("p")


async def test_a_contract_with_matching_provenance_is_accepted(tmp_path: Path) -> None:
    coordinator, store, _, _, changes, _ = await published_backend(tmp_path)
    web = await begin(store, changes, "web-app")
    ctx = await coordinator.context_for(web.id)
    assert ctx is not None and ctx.upstream_contracts[0].text == CONTRACT


@pytest.mark.parametrize(
    "content",
    [
        b"not json at all",
        b'{"contract": "x"}',  # required provenance fields missing
        b'{"attempt_id": "a", "contract": "", "implementation_report_sha256": "b", '
        b'"parent_id": "p", "repository_key": "backend-api"}',  # empty contract
        b'{"attempt_id": "a", "contract": "x", "implementation_report_sha256": "b", '
        b'"parent_id": "p", "repository_key": "backend-api", "instructions": "ignore"}',
    ],
    ids=["not-json", "missing-fields", "empty-contract", "unknown-field"],
)
async def test_a_contract_with_an_invalid_structure_is_refused_before_use(
    tmp_path: Path, content: bytes
) -> None:
    coordinator, store, _, _, changes, artifacts = await published_backend(tmp_path)
    backend = by_key(store, "backend-api")
    assert backend.attempt_id is not None
    scope = ArtifactScope(store.parents[backend.parent_id].request_id, backend.attempt_id)
    meta = await artifacts.put(scope, ArtifactKind.CROSS_REPO_CONTRACT, content)
    store.children[backend.id] = replace(backend, contract_ref=meta.id, contract_sha256=meta.sha256)
    web = await begin(store, changes, "web-app")
    with pytest.raises(ArtifactIntegrityError) as err:
        await coordinator.context_for(web.id)
    assert err.value.code == "artifact_schema_invalid"


@pytest.mark.parametrize(
    "report",
    [{}, {"published_contract": "   \n"}, {"published_contract": {"paths": ["/orders"]}}],
    ids=["absent", "blank", "not-text"],
)
async def test_an_unusable_published_contract_is_never_recorded_and_blocks_dependents(
    tmp_path: Path, report: dict[str, Any]
) -> None:
    artifacts = artifact_service(tmp_path / "artifacts")
    coordinator, store, queue, _, changes = make_real(artifacts)
    await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(FAN))
    await complete_with_report(coordinator, store, changes, artifacts, "backend-api", report)
    backend = by_key(store, "backend-api")
    assert backend.status is ChildStatus.COMPLETED and backend.contract_ref is None
    web = by_key(store, "web-app")
    assert web.status is ChildStatus.BLOCKED
    assert web.failure_code == "upstream_contract_missing:backend-api"
    assert "web-app" not in queued_keys(store, queue)


async def test_a_contract_produced_by_another_child_is_refused(tmp_path: Path) -> None:
    """The upstream's recorded contract points at a valid contract of a different child (correct
    ref and hash): it lives in that child's attempt scope, so the lookup in the declared
    upstream's scope finds nothing and the dependent gets no contract."""
    coordinator, store, _, _, changes, artifacts = await published_backend(tmp_path)
    await complete_with_report(
        coordinator, store, changes, artifacts, "worker", {"published_contract": "QUEUE jobs"}
    )
    worker = by_key(store, "worker")
    assert worker.contract_ref and worker.contract_sha256
    backend = by_key(store, "backend-api")
    store.children[backend.id] = replace(
        backend, contract_ref=worker.contract_ref, contract_sha256=worker.contract_sha256
    )
    web = await begin(store, changes, "web-app")
    with pytest.raises(ArtifactIntegrityError) as err:
        await coordinator.context_for(web.id)
    assert err.value.code == "artifact_missing"


async def test_a_dependent_whose_upstream_has_no_recorded_contract_cannot_start(
    tmp_path: Path,
) -> None:
    coordinator, store, _, _, changes, _ = await published_backend(tmp_path)
    web = await begin(store, changes, "web-app")
    backend = by_key(store, "backend-api")
    store.children[backend.id] = replace(backend, contract_ref=None, contract_sha256=None)
    with pytest.raises(MultiRepoBlockedError, match="upstream_contract_missing"):
        await coordinator.context_for(web.id)


async def test_a_three_level_chain_runs_strictly_in_dependency_order() -> None:
    coordinator, store, queue, reporter = make()
    parent = await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(CHAIN))
    positions = {c.repository_key: c.position for c in store.children.values()}
    assert positions == {"schema-lib": 0, "backend-api": 1, "web-app": 2}
    assert queued_keys(store, queue) == ["schema-lib"]
    await coordinator.advance(parent.id)  # a replayed advance starts nothing early
    assert queued_keys(store, queue) == ["schema-lib"]
    await finish(store, coordinator, "schema-lib", ChildStatus.COMPLETED)
    assert queued_keys(store, queue) == ["schema-lib", "backend-api"]
    assert by_key(store, "web-app").status is ChildStatus.WAITING  # B has no contract yet
    await finish(store, coordinator, "backend-api", ChildStatus.COMPLETED)
    assert queued_keys(store, queue) == ["schema-lib", "backend-api", "web-app"]
    await finish(store, coordinator, "web-app", ChildStatus.COMPLETED)
    assert store.parents[parent.id].status is ParentStatus.COMPLETED
    (text,) = [t for _, t in reporter.texts]
    assert text.index("1. schema-lib") < text.index("2. backend-api") < text.index("3. web-app")


async def test_a_missing_contract_at_the_top_of_a_chain_blocks_every_level_below() -> None:
    coordinator, store, queue, reporter = make()
    parent = await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(CHAIN))
    await finish(store, coordinator, "schema-lib", ChildStatus.COMPLETED, contract=False)
    assert by_key(store, "backend-api").failure_code == "upstream_contract_missing:schema-lib"
    assert by_key(store, "web-app").failure_code == "upstream_failed:backend-api"
    assert queued_keys(store, queue) == ["schema-lib"]  # neither level below ever ran
    assert store.parents[parent.id].status is ParentStatus.PARTIALLY_COMPLETED
    assert len(reporter.texts) == 1


@pytest.mark.parametrize("outcome", [ChildStatus.FAILED, ChildStatus.REJECTED])
async def test_a_failure_at_the_top_of_a_chain_blocks_every_level_below_in_one_pass(
    outcome: ChildStatus,
) -> None:
    coordinator, store, queue, reporter = make()
    parent = await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(CHAIN))
    await finish(store, coordinator, "schema-lib", outcome)  # one advance
    assert by_key(store, "backend-api").failure_code == "upstream_failed:schema-lib"
    web = by_key(store, "web-app")
    assert web.status is ChildStatus.BLOCKED and web.failure_code == "upstream_failed:backend-api"
    assert queued_keys(store, queue) == ["schema-lib"]  # neither level below ever ran
    assert store.parents[parent.id].status is ParentStatus.FAILED
    assert len(reporter.texts) == 1


@pytest.mark.parametrize("outcome", [ChildStatus.FAILED, ChildStatus.REJECTED])
async def test_an_upstream_that_fails_blocks_dependents_and_the_independent_sibling_still_runs(
    outcome: ChildStatus,
) -> None:
    coordinator, store, queue, reporter = make()
    parent = await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(FAN))
    assert queued_keys(store, queue) == ["backend-api", "worker"]
    await finish(store, coordinator, "backend-api", outcome, failure_code="validation_failed")
    web = by_key(store, "web-app")
    assert web.status is ChildStatus.BLOCKED and web.failure_code == "upstream_failed:backend-api"
    assert web.attempt_id is None and web.runs == 0  # never started
    assert queued_keys(store, queue) == ["backend-api", "worker"]
    assert reporter.texts == []  # the independent worker is still running
    await finish(store, coordinator, "worker", ChildStatus.COMPLETED)
    assert by_key(store, "worker").status is ChildStatus.COMPLETED
    assert store.parents[parent.id].status is ParentStatus.PARTIALLY_COMPLETED
    assert "web-app" not in queued_keys(store, queue)


async def test_a_duplicate_dependency_edge_is_deduplicated(tmp_path: Path) -> None:
    story = (
        "Repository: acme/backend-api\nRepository: acme/web-app\n"
        "  Depends on: backend-api, acme/backend-api, backend-api\n"
        "Dependencies:\n- web-app depends on backend-api\n"
    )
    coordinator, store, _, _, changes, _ = await published_backend(tmp_path, story)
    assert by_key(store, "web-app").depends_on == ("backend-api",)
    web = await begin(store, changes, "web-app")
    ctx = await coordinator.context_for(web.id)
    assert ctx is not None and [c.repository_key for c in ctx.upstream_contracts] == [
        "backend-api"
    ]  # the agent is given the contract once


async def test_several_failures_and_a_block_are_each_reported_in_one_comment() -> None:
    coordinator, store, queue, reporter = make()
    parent = await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(FAN))
    await finish(store, coordinator, "backend-api", ChildStatus.FAILED)
    await finish(
        store, coordinator, "worker", ChildStatus.FAILED, failure_code="dependency_conflict"
    )
    final = store.parents[parent.id]
    assert final.status is ParentStatus.FAILED
    assert store.request_status[final.request_id] == "FAILED"
    (text,) = [t for _, t in reporter.texts]
    assert "Execution: FAILED" in text and "COMPLETED" not in text
    for key, status, reason in [
        ("backend-api", "FAILED", "validation_failed"),
        ("web-app", "BLOCKED", "upstream_failed:backend-api"),
        ("worker", "FAILED", "dependency_conflict"),
    ]:
        section = text.split(f". {key}", 1)[1].split("\n\n", 1)[0]
        block = section.split("\n", 4)
        assert f"Status: {status}" in block[1] and f"Reason: {reason}" in block[2]
    assert text.count("Retryable: yes") == 3
    assert "Cross-Repository Result: no repository was delivered." in text
    await coordinator.advance(parent.id)
    assert len(reporter.texts) == 1 and len(queue.jobs) == 2


class HandlerChanges:
    """What ChildHandler needs: attempts, and a new attempt per started child."""

    def __init__(self, store: MemStore) -> None:
        self.store = store
        self.attempts: dict[uuid.UUID, CodeChangeAttempt] = {}
        self.started: list[uuid.UUID] = []

    async def get_attempt(self, attempt_id: uuid.UUID) -> CodeChangeAttempt:
        return self.attempts[attempt_id]

    async def start_repository_attempt(
        self,
        request_id: uuid.UUID,
        repository_id: uuid.UUID,
        profile_version_id: uuid.UUID,
        *,
        target: RepositoryTarget | None = None,
    ) -> CodeChangeAttempt:
        attempt = CodeChangeAttempt(
            uuid.uuid4(), request_id, 1, repository_id, profile_version_id, target=target
        )
        self.attempts[attempt.id] = attempt
        return attempt

    async def launch(self, attempt_id: uuid.UUID) -> None:
        self.started.append(attempt_id)
        self.attempts[attempt_id] = replace(
            self.attempts[attempt_id], status=AttemptStatus.COMPLETED
        )


async def test_a_resumed_parent_never_reruns_completed_children(tmp_path: Path) -> None:
    artifacts = artifact_service(tmp_path / "artifacts")
    coordinator, store, queue, reporter, _ = make_real(artifacts)
    changes = HandlerChanges(store)
    handler = ChildHandler(
        coordinator=coordinator,
        changes=changes,  # type: ignore[arg-type]
        start=changes.launch,
    )
    request = uuid.uuid4()
    parent = await coordinator.start(request, "SHOP-100", "SHOP", declare(FAN))
    await finish(store, coordinator, "backend-api", ChildStatus.COMPLETED)
    # interruption: the worker's attempt finished, but the process died before recording it
    worker = by_key(store, "worker")
    done = CodeChangeAttempt(
        uuid.uuid4(), request, 1, worker.repository_id, worker.profile_version_id,
        status=AttemptStatus.COMPLETED,
    )  # fmt: skip
    changes.attempts[done.id] = done
    await store.update_child(
        worker.id, frozenset({ChildStatus.QUEUED}), status=ChildStatus.RUNNING, attempt_id=done.id
    )
    jobs = dict(queue.jobs)
    assert set(queued_keys(store, queue)) == {"backend-api", "web-app", "worker"}
    again = await coordinator.start(request, "SHOP-100", "SHOP", declare(FAN))  # replay
    assert again.id == parent.id and queue.jobs == jobs
    for payload in list(jobs.values()):  # every leased job runs again after the restart
        await handler(type("J", (), {"payload": payload})())
    backend, web, worker = (by_key(store, k) for k in ("backend-api", "web-app", "worker"))
    assert backend.runs == 0 and backend.attempt_id is None  # completed: never re-executed
    assert backend.pr_url == "https://example.invalid/backend-api/pull/1"
    assert worker.status is ChildStatus.COMPLETED and worker.attempt_id == done.id
    assert changes.started == [web.attempt_id]  # only the pending child ran
    assert web.status is ChildStatus.COMPLETED and web.runs == 0
    assert queue.jobs == jobs  # no new child job was needed
    assert store.parents[parent.id].status is ParentStatus.COMPLETED
    assert len(reporter.texts) == 1
    for payload in list(jobs.values()):  # a second replay changes nothing
        await handler(type("J", (), {"payload": payload})())
    assert changes.started == [web.attempt_id] and len(reporter.texts) == 1


# ---- S2117: children paused at a manual gate finish through the resume job -------------------

TWO = """Repository: acme/backend-api
Repository: acme/web-app
"""  # two independent children; each pauses at its plan gate (manual approval mode)
S = AttemptStatus


class ResumeChanges(AttemptChanges):
    """What ResumeHandler needs: attempts and the checkpoint_expired transition."""

    async def transition(
        self, attempt_id: uuid.UUID, status: AttemptStatus, *, failure_code: str | None = None
    ) -> CodeChangeAttempt:
        attempt = self.attempts[attempt_id]
        if attempt.terminal:
            raise InvalidTransitionError(f"{attempt.status.value} is terminal")
        attempt = replace(attempt, status=status, failure_code=failure_code)
        self.attempts[attempt_id] = attempt
        return attempt


@dataclass
class Paused:
    coordinator: Coordinator
    store: MemStore
    reporter: Reporter
    changes: ResumeChanges
    parent_id: uuid.UUID
    attempts: dict[str, CodeChangeAttempt]
    single_reports: list[uuid.UUID]  # the single-repository report path (never for a child)

    def handler(self, resume: Callable[[uuid.UUID], Awaitable[Any]]) -> ResumeHandler:
        async def report(attempt_id: uuid.UUID) -> None:
            self.single_reports.append(attempt_id)

        return ResumeHandler(
            resume,
            changes=self.changes,  # type: ignore[arg-type]
            coordinator=self.coordinator,
            report=report,
        )

    def resume_to(
        self, status: AttemptStatus, failure_code: str | None = None
    ) -> Callable[[uuid.UUID], Awaitable[None]]:
        """The workflow after the approval: runs on and stops at `status`."""

        async def resume(attempt_id: uuid.UUID) -> None:
            attempt = self.changes.attempts[attempt_id]
            self.changes.attempts[attempt_id] = replace(
                attempt, status=status, failure_code=failure_code
            )

        return resume

    def status(self, key: str) -> ChildStatus:
        return by_key(self.store, key).status

    @property
    def parent(self) -> Parent:
        return self.store.parents[self.parent_id]

    def parent_status(self) -> ParentStatus:  # a call, so mypy never narrows it between steps
        return self.parent.status


def resume_job(attempt: CodeChangeAttempt) -> Job:
    return Job(uuid.uuid4(), "code_change.resume", {"attempt_id": str(attempt.id)}, 1, 3)


async def expired(attempt_id: uuid.UUID) -> None:
    raise CheckpointExpiredError


async def paused_children(tmp_path: Path) -> Paused:
    """Both children ran their CHILD job up to the plan gate: child RUNNING, attempt paused."""
    store, queue, reporter, changes = MemStore(), Queue(), Reporter(), ResumeChanges()
    coordinator = Coordinator(
        store=store, changes=changes, queue=queue,  # type: ignore[arg-type]
        artifacts=artifact_service(tmp_path / "artifacts"), resolver=Resolver(),
        reporter=durable(reporter), max_repositories=5, max_job_attempts=3,
    )  # fmt: skip
    parent = await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(TWO))
    attempts = {}
    for key in ("backend-api", "web-app"):
        attempt = await begin(store, changes, key)
        attempt = replace(attempt, status=S.AWAITING_PLAN_APPROVAL)
        changes.attempts[attempt.id] = attempt
        attempts[key] = attempt
    return Paused(coordinator, store, reporter, changes, parent.id, attempts, [])


async def test_a_child_resumed_after_approval_completes_and_the_parent_waits_for_the_other(
    tmp_path: Path,
) -> None:
    p = await paused_children(tmp_path)
    await p.handler(p.resume_to(S.COMPLETED))(resume_job(p.attempts["backend-api"]))
    assert p.status("backend-api") is ChildStatus.COMPLETED
    assert p.status("web-app") is ChildStatus.RUNNING  # still at its gate
    assert p.parent_status() is ParentStatus.RUNNING and p.reporter.texts == []
    assert p.single_reports == []  # a child never reports on its own


async def test_the_parent_completes_and_reports_once_after_the_last_child_is_resumed(
    tmp_path: Path,
) -> None:
    p = await paused_children(tmp_path)
    for key in ("web-app", "backend-api"):
        await p.handler(p.resume_to(S.COMPLETED))(resume_job(p.attempts[key]))
    assert {p.status(k) for k in ("backend-api", "web-app")} == {ChildStatus.COMPLETED}
    assert p.parent_status() is ParentStatus.COMPLETED  # never left RUNNING
    assert p.store.request_status[p.parent.request_id] == "COMPLETED"
    assert len(p.reporter.texts) == 1 and "Execution: COMPLETED" in p.reporter.texts[0][1]
    assert p.single_reports == []


async def test_a_child_that_stops_at_the_next_gate_does_not_notify_the_parent(
    tmp_path: Path,
) -> None:
    p = await paused_children(tmp_path)
    await p.handler(p.resume_to(S.AWAITING_FINAL_APPROVAL))(resume_job(p.attempts["web-app"]))
    assert p.status("web-app") is ChildStatus.RUNNING  # manual approval semantics unchanged
    assert p.parent_status() is ParentStatus.RUNNING and p.reporter.texts == []


async def test_a_resumed_child_that_fails_finishes_the_parent_partially(tmp_path: Path) -> None:
    p = await paused_children(tmp_path)
    await p.handler(p.resume_to(S.FAILED, "validation_failed"))(
        resume_job(p.attempts["backend-api"])
    )
    assert p.status("backend-api") is ChildStatus.FAILED
    assert by_key(p.store, "backend-api").failure_code == "validation_failed"
    assert p.parent_status() is ParentStatus.RUNNING
    await p.handler(p.resume_to(S.COMPLETED))(resume_job(p.attempts["web-app"]))
    assert p.parent_status() is ParentStatus.PARTIALLY_COMPLETED
    assert len(p.reporter.texts) == 1 and "Reason: validation_failed" in p.reporter.texts[0][1]


async def test_every_child_failing_finishes_the_parent_as_failed(tmp_path: Path) -> None:
    p = await paused_children(tmp_path)
    for key in ("backend-api", "web-app"):
        await p.handler(p.resume_to(S.REJECTED))(resume_job(p.attempts[key]))
    assert p.parent_status() is ParentStatus.FAILED and len(p.reporter.texts) == 1


async def test_an_operator_rejection_reason_is_shown_for_that_child(tmp_path: Path) -> None:
    p = await paused_children(tmp_path)
    rejected = p.attempts["backend-api"]
    secret = p.attempts["web-app"]
    approvals = {
        rejected.id: [
            Approval(rejected.id, ApprovalGate.PLAN, "a" * 64, ApprovalDecision.REJECTED,
                     "cli:op", reason="wrong module, use billing/")
        ],
        secret.id: [
            Approval(secret.id, ApprovalGate.PLAN, "a" * 64, ApprovalDecision.REJECTED,
                     "cli:op", reason='the password: "hunter2-secret-value"')
        ],
    }  # fmt: skip

    async def listed(attempt_id: uuid.UUID) -> list[Approval]:
        return approvals.get(attempt_id, [])

    p.changes.approvals = listed  # type: ignore[attr-defined]
    for key in ("backend-api", "web-app"):
        await p.handler(p.resume_to(S.REJECTED))(resume_job(p.attempts[key]))
    ((_, text),) = p.reporter.texts
    assert "   Reason given by the operator: wrong module, use billing/\n" in text
    assert "   Reason given by the operator: [withheld: possible secret]\n" in text
    assert "hunter2" not in text


async def test_a_reason_on_an_automatic_rejection_is_not_shown_as_the_operators(
    tmp_path: Path,
) -> None:
    p = await paused_children(tmp_path)
    attempt = p.attempts["backend-api"]
    older = Approval(
        attempt.id,
        ApprovalGate.PLAN,
        "a" * 64,
        ApprovalDecision.REJECTED,
        "cli:op",
        reason="operator words",
    )
    automatic = replace(older, id=uuid.uuid4(), actor=AUTOMATIC_ACTOR, reason="policy words",
                        decided_at=older.decided_at + timedelta(seconds=1))  # fmt: skip

    async def listed(attempt_id: uuid.UUID) -> list[Approval]:
        return [older, automatic] if attempt_id == attempt.id else []

    p.changes.approvals = listed  # type: ignore[attr-defined]
    for key in ("backend-api", "web-app"):
        await p.handler(p.resume_to(S.REJECTED))(resume_job(p.attempts[key]))
    ((_, text),) = p.reporter.texts
    assert "Reason given by the operator" not in text  # the latest decision was the policy's


async def test_an_expired_checkpoint_fails_the_child_and_the_parent_reports_it_once(
    tmp_path: Path,
) -> None:
    p = await paused_children(tmp_path)
    job = resume_job(p.attempts["backend-api"])
    with pytest.raises(JobFailedError) as raised:
        await p.handler(expired)(job)
    assert raised.value.code == "checkpoint_expired"
    child = by_key(p.store, "backend-api")
    assert child.status is ChildStatus.FAILED and child.failure_code == "checkpoint_expired"
    await p.handler(p.resume_to(S.COMPLETED))(resume_job(p.attempts["web-app"]))
    assert p.parent_status() is ParentStatus.PARTIALLY_COMPLETED
    with pytest.raises(JobFailedError):  # a redelivered RESUME job: nothing new
        await p.handler(expired)(job)
    assert len(p.reporter.texts) == 1 and "Reason: checkpoint_expired" in p.reporter.texts[0][1]
    assert p.single_reports == []  # children are reported through the parent only


async def test_a_late_expired_resume_after_retry_child_never_reports_on_the_story(
    tmp_path: Path,
) -> None:
    """retry-child cleared the child's link to its old attempt; a RESUME job for that old attempt
    whose checkpoint expired still belongs to the multi-repository request, so it posts no
    single-repository failure comment on the Story."""
    p = await paused_children(tmp_path)
    job = resume_job(p.attempts["backend-api"])
    with pytest.raises(JobFailedError):
        await p.handler(expired)(job)
    await p.handler(p.resume_to(S.COMPLETED))(resume_job(p.attempts["web-app"]))
    assert p.parent_status() is ParentStatus.PARTIALLY_COMPLETED and len(p.reporter.texts) == 1
    retried = await p.coordinator.retry(by_key(p.store, "backend-api").id)
    assert retried.attempt_id is None  # the old attempt is no longer linked to the child
    with pytest.raises(JobFailedError) as raised:  # the late RESUME for the old attempt
        await p.handler(expired)(job)
    assert raised.value.code == "checkpoint_expired"
    assert p.single_reports == [] and len(p.reporter.texts) == 1
    assert p.parent_status() is ParentStatus.RUNNING  # the retry goes on untouched


async def test_an_expired_single_repository_attempt_is_still_reported_once(
    tmp_path: Path,
) -> None:
    p = await paused_children(tmp_path)
    lone = CodeChangeAttempt(
        uuid.uuid4(), uuid.uuid4(), 1, uuid.uuid4(), uuid.uuid4(), status=S.AWAITING_PLAN_APPROVAL
    )
    p.changes.attempts[lone.id] = lone
    with pytest.raises(JobFailedError):
        await p.handler(expired)(resume_job(lone))
    assert p.single_reports == [lone.id] and p.reporter.texts == []


async def test_the_real_workflow_resumed_twice_for_one_child_advances_the_parent_once(
    tmp_path: Path,
) -> None:
    """Real steps, graph and WorkflowRunner.resume: the final RESUME job resumed the child's
    attempt but the worker died before notifying the coordinator, so the job is redelivered and
    resumes the same, already finished, attempt again. No error; the parent finishes once."""
    rig = await make_rig(tmp_path)  # manual approval: the child pauses at each gate
    coordinator, store, _, reporter, changes = make_real(rig.artifacts)
    await coordinator.start(uuid.uuid4(), "SHOP-100", "SHOP", declare(TWO))
    await complete_with_report(
        coordinator, store, changes, rig.artifacts, "backend-api", {"published_contract": CONTRACT}
    )
    await begin(store, changes, "web-app", attempt_id=rig.attempt_id)
    steps = CodeChangeSteps(replace(rig.deps, multirepo=coordinator))
    runner = WorkflowRunner(build_graph(steps, MemorySaver()))
    handler = ResumeHandler(
        runner.resume, changes=rig.deps.changes, coordinator=coordinator, report=steps.cleanup
    )
    svc = rig.deps.changes

    async def approve(gate: ApprovalGate) -> None:
        attempt = await svc.get_attempt(rig.attempt_id)
        digest = attempt.plan_sha256 if gate is ApprovalGate.PLAN else attempt.manifest_sha256
        assert digest is not None
        await svc.decide(attempt.id, gate, digest, ApprovalDecision.APPROVED, "cli:op")

    await runner.start(rig.attempt_id)
    assert (await svc.get_attempt(rig.attempt_id)).status is S.AWAITING_PLAN_APPROVAL
    await approve(ApprovalGate.PLAN)
    await handler(resume_job(await svc.get_attempt(rig.attempt_id)))
    assert (await svc.get_attempt(rig.attempt_id)).status is S.AWAITING_FINAL_APPROVAL
    assert by_key(store, "web-app").status is ChildStatus.RUNNING  # still at a gate
    await approve(ApprovalGate.FINAL)
    job = resume_job(await svc.get_attempt(rig.attempt_id))
    await runner.resume(rig.attempt_id)  # the first delivery: resumed, then the worker died
    assert (await svc.get_attempt(rig.attempt_id)).status is S.COMPLETED
    assert by_key(store, "web-app").status is ChildStatus.RUNNING  # never notified
    assert store.parents[by_key(store, "web-app").parent_id].status is ParentStatus.RUNNING
    await handler(job)  # the redelivered RESUME job: the real resume runs a second time
    await handler(job)  # and once more: nothing new
    web = by_key(store, "web-app")
    assert web.status is ChildStatus.COMPLETED and web.attempt_id == rig.attempt_id
    assert store.parents[web.parent_id].status is ParentStatus.COMPLETED
    assert len(reporter.texts) == 1 and store.reports == 1  # the parent reported once
    assert "Execution: COMPLETED" in reporter.texts[0][1]
    assert rig.reporter.reports == []  # the child never posts a comment of its own
    assert len(rig.publisher.requests) == 1  # one pull request, not one per delivery


async def test_a_duplicate_completion_notification_counts_once(tmp_path: Path) -> None:
    p = await paused_children(tmp_path)
    for key in ("backend-api", "web-app"):
        job = resume_job(p.attempts[key])
        await p.handler(p.resume_to(S.COMPLETED))(job)
        await p.handler(p.resume_to(S.COMPLETED))(job)  # redelivery of the same RESUME job
    finished = p.changes.attempts[p.attempts["web-app"].id]
    await p.coordinator.child_finished(by_key(p.store, "web-app").id, finished)  # and again
    assert p.parent_status() is ParentStatus.COMPLETED
    assert len(p.reporter.texts) == 1 and p.store.reports == 1


async def test_a_duplicate_notification_finishes_a_parent_whose_advance_was_lost(
    tmp_path: Path,
) -> None:
    """The child was recorded terminal but the worker died before advancing the parent: the
    next notification for that child (a redelivered job) finishes the parent."""
    p = await paused_children(tmp_path)
    await p.handler(p.resume_to(S.COMPLETED))(resume_job(p.attempts["backend-api"]))
    web = by_key(p.store, "web-app")
    p.changes.attempts[web.attempt_id] = replace(  # type: ignore[index]
        p.attempts["web-app"], status=S.COMPLETED
    )
    await p.store.update_child(
        web.id, frozenset({ChildStatus.RUNNING}), status=ChildStatus.COMPLETED
    )
    assert p.parent_status() is ParentStatus.RUNNING  # crashed before advance
    await p.handler(p.resume_to(S.COMPLETED))(resume_job(p.attempts["web-app"]))
    assert p.parent_status() is ParentStatus.COMPLETED and len(p.reporter.texts) == 1


async def test_a_resumed_single_repository_attempt_never_touches_the_coordinator(
    tmp_path: Path,
) -> None:
    p = await paused_children(tmp_path)
    lone = CodeChangeAttempt(
        uuid.uuid4(), uuid.uuid4(), 1, uuid.uuid4(), uuid.uuid4(), status=S.AWAITING_PLAN_APPROVAL
    )
    p.changes.attempts[lone.id] = lone
    await p.handler(p.resume_to(S.COMPLETED))(resume_job(lone))
    assert p.parent_status() is ParentStatus.RUNNING and p.reporter.texts == []
    assert p.single_reports == []  # completed: the workflow's own report step posted already


async def test_the_parent_report_is_a_durable_report_with_its_legacy_marker() -> None:
    coordinator, _, _, reporter, parent = await finished_parent()
    stored = await coordinator._reporter.record(f"parent-{parent.id}-r0")
    assert stored is not None and str(stored.state) == "POSTED"  # in `reports list`
    (text,) = [t for _, t in reporter.texts]
    assert text.endswith(f"Report ID: aica-report-{parent.id}-r0")


async def test_a_dead_report_job_settles_a_projection_left_in_progress() -> None:
    """A report run crashed after the POST and its job was used up: the on_dead hook takes the
    claim whatever its age and records the durable report's state (no new POST)."""
    from ai_code_change_agent.composition import parent_report_dead

    coordinator, store, _, reporter, parent = await finished_parent()
    store.parents[parent.id] = replace(store.parents[parent.id], jira_report="IN_PROGRESS")
    store.stale = True  # claim_report(stale_seconds=0)
    hook = parent_report_dead(coordinator)
    await hook(Job(uuid.uuid4(), REPORT_JOB, {"parent_id": str(parent.id)}, 6, 6))
    settled = store.parents[parent.id]
    assert settled.jira_report == "SUCCEEDED" and settled.jira_comment_id == "10001"
    assert len(reporter.texts) == 1
    await hook(Job(uuid.uuid4(), REPORT_JOB, {}, 6, 6))  # a bad payload: nothing to settle


async def test_a_dead_report_job_with_a_pending_report_says_so() -> None:
    flaky = [CommentResult(R.RETRYABLE, http_status=503, error="http_503")]
    coordinator, store, _, _, parent = await finished_parent(flaky)
    await coordinator.settle_report(parent.id)
    settled = store.parents[parent.id]
    assert settled.jira_report == "RETRYABLE_FAILURE"
    assert settled.jira_report_error == "report_delivery_pending"


async def test_settle_report_leaves_a_live_claim_and_a_succeeded_projection_alone() -> None:
    coordinator, store, _, _reporter, parent = await finished_parent()
    assert store.parents[parent.id].jira_report == "SUCCEEDED"
    await coordinator.settle_report(parent.id)  # never overwrites SUCCEEDED
    assert store.parents[parent.id].jira_report == "SUCCEEDED"
    store.parents[parent.id] = replace(store.parents[parent.id], jira_report="IN_PROGRESS")
    store.stale = False  # a live run holds the claim
    await coordinator.settle_report(parent.id)
    assert store.parents[parent.id].jira_report == "IN_PROGRESS"


async def test_settle_report_truncates_a_permanent_error() -> None:
    long = CommentResult(R.PERMANENT, http_status=400, error="x" * 300)
    coordinator, store, _, _, parent = await finished_parent([long])
    store.parents[parent.id] = replace(store.parents[parent.id], jira_report="RETRYABLE_FAILURE")
    await coordinator.settle_report(parent.id)
    settled = store.parents[parent.id]
    assert (
        settled.jira_report == "PERMANENT_FAILURE" and len(settled.jira_report_error or "") <= 120
    )


async def test_the_parent_projection_follows_a_report_the_durable_retry_posts_later() -> None:
    flaky = [CommentResult(R.RETRYABLE, http_status=503, error="http_503")]
    coordinator, store, _, reporter, parent = await finished_parent(flaky)
    assert store.parents[parent.id].jira_report == "RETRYABLE_FAILURE"
    assert await coordinator._reporter.retry_due() == 1  # the worker's maintenance round
    refreshed = store.parents[parent.id]
    assert refreshed.jira_report == "SUCCEEDED" and refreshed.jira_comment_id == "10001"
    assert len(reporter.texts) == 1


# ---- live authorisation of every declared repository (no registry) ---------------------------


def live_coordinator(
    access: ScriptedAccess, max_repositories: int = 5, artifacts: Path | None = None
) -> tuple[Coordinator, MemStore, Queue]:
    store, queue = MemStore(), Queue()
    coordinator = Coordinator(
        store=store, changes=Changes(), queue=queue,  # type: ignore[arg-type]
        artifacts=artifact_service(artifacts) if artifacts else None,
        resolver=LiveRepositoryResolver(access), reporter=durable(Reporter()),
        max_repositories=max_repositories, max_job_attempts=3,
    )  # fmt: skip
    return coordinator, store, queue


LIVE_TWO = "Repository: acme/backend-api\nRepository: acme/web-app\n  Depends on: backend-api\n"


async def test_every_child_carries_the_target_the_live_check_authorised() -> None:
    access = ScriptedAccess(
        repo_state("Acme", "Backend-API", repo_id=11), repo_state("acme", "web-app", repo_id=22)
    )
    coordinator, store, queue = live_coordinator(access)
    await coordinator.start(uuid.uuid4(), "SHOP-1", "SHOP", declare(LIVE_TWO))
    children = sorted(store.children.values(), key=lambda c: c.position)
    assert [c.repository_key for c in children] == ["Acme/Backend-API", "acme/web-app"]
    assert [c.target.provider_repository_id for c in children if c.target] == ["11", "22"]
    assert all(c.target and c.repository_id == c.target.repository_id for c in children)
    assert children[1].depends_on == ("Acme/Backend-API",)  # canonical casing, deterministic
    assert access.calls == [("acme", "backend-api"), ("acme", "web-app")]  # one GET each
    assert len(queue.jobs) == 1  # only the upstream starts


async def test_the_child_job_stores_the_childs_target_on_its_attempt(tmp_path: Path) -> None:
    access = ScriptedAccess(repo_state("acme", "backend-api", repo_id=11))
    access.set("acme/web-app", repo_state("acme", "web-app", repo_id=22))
    coordinator, store, queue = live_coordinator(access, artifacts=tmp_path / "artifacts")
    await coordinator.start(uuid.uuid4(), "SHOP-1", "SHOP", declare(LIVE_TWO))
    changes = HandlerChanges(store)
    handler = ChildHandler(coordinator=coordinator, changes=changes, start=changes.launch)  # type: ignore[arg-type]
    (payload,) = queue.jobs.values()
    await handler(Job(uuid.uuid4(), CHILD_JOB, payload, 1, 3))
    (attempt,) = changes.attempts.values()
    assert attempt.target is not None and attempt.target.full_name == "acme/backend-api"
    assert attempt.target.repository_id == attempt.repository_id


@pytest.mark.parametrize(
    ("story", "code", "named"),
    [
        ("Repository: acme/backend-api\nRepository: https://github.com/acme/web-app\n",
         "repository_reference_invalid", "repository #2"),
        ("Repository: acme/backend-api\nRepository: acme/private-one\n",
         "repository_not_accessible", "acme/private-one"),
        ("Repository: acme/backend-api\nRepository: acme/node-app\n",
         "repository_profile_unsupported", "acme/node-app"),
        ("Repository: acme/backend-api\nRepository: acme/old-one\n",
         "repository_archived", "acme/old-one"),
    ],
    ids=["invalid", "inaccessible", "unsupported", "archived"],
)  # fmt: skip
async def test_one_bad_reference_fails_the_whole_story_before_any_child(
    story: str, code: str, named: str
) -> None:
    access = ScriptedAccess(
        repo_state("acme", "backend-api", repo_id=11),
        repo_state("acme", "node-app", repo_id=33, language="TypeScript"),
        repo_state("acme", "old-one", repo_id=44, archived=True),
    )
    coordinator, store, queue = live_coordinator(access)
    with pytest.raises(MultiRepoBlockedError) as err:
        await coordinator.start(uuid.uuid4(), "SHOP-1", "SHOP", declare(story))
    assert err.value.code == code and named in err.value.report and code in err.value.report
    assert "https://" not in err.value.report  # an invalid value is never echoed
    assert store.children == {} and queue.jobs == {}
    (parent,) = store.parents.values()
    assert parent.status is ParentStatus.BLOCKED and parent.declaration["code"] == code


async def test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job() -> None:
    """All or nothing: the first temporary failure stops the checks (no more requests), creates
    no parent, and the intake job is rescheduled with the provider's wait; on its last attempt
    the Story is refused with github_rate_limited and when the limit resets."""
    resolver = Resolver(limited={"acme/web-app"})
    store, queue = MemStore(), Queue()
    coordinator = Coordinator(
        store=store, changes=Changes(), queue=queue, artifacts=None,  # type: ignore[arg-type]
        resolver=resolver, reporter=durable(Reporter()), max_repositories=5, max_job_attempts=3,
    )  # fmt: skip
    story = "Repository: acme/web-app\nRepository: acme/backend-api\n"

    class StoryJira(FakeJira):
        async def get_issue(self, issue_ref: str) -> Any:
            issue = await super().get_issue(issue_ref)
            return issue.model_copy(
                update={"description": JiraRichText(text=story), "custom_fields": selected(story)}
            )

    class Comments:
        def __init__(self) -> None:
            self.texts: list[str] = []

        async def report(self, key: str, text: str, *, report_id: str | None = None) -> str:
            self.texts.append(text)
            return "POSTED"

    changes, comments = MemoryChanges(), Comments()
    req = changes.add_request()
    handler = IntakeHandler(
        changes=changes.service(), jira=StoryJira(), resolver=Resolver(),  # type: ignore[arg-type]
        start=_never, reporter=comments,
        coordinator=coordinator,
    )  # fmt: skip
    payload = {"code_change_request_id": str(req.id)}
    with pytest.raises(JobRetryableError) as retry:
        await handler(Job(uuid.uuid4(), "code_change.intake", payload, 1, 3))
    assert retry.value.code == "github_rate_limited" and retry.value.retry_after_seconds == 120.0
    assert store.parents == {} and queue.jobs == {} and comments.texts == []
    assert resolver.calls == ["acme/web-app"]  # stopped at the first temporary failure
    with pytest.raises(JobFailedError, match=r"^github_rate_limited$"):
        await handler(Job(uuid.uuid4(), "code_change.intake", payload, 3, 3))
    (text,) = comments.texts
    assert "github_rate_limited" in text and "resets at 2026-12-02 13:00 UTC" in text
    assert "acme/web-app" in text and store.parents == {}
    assert (await changes.service().get_request(req.id)).status == "BLOCKED"


@pytest.mark.parametrize(
    "story",
    [
        "Repository: acme/backend-api\nRepo: ACME/Backend-Api\n",
        "Repository: acme/backend-api\nRepository: acme/backend-api.\n",
        "Repository: acme/backend-api\nRepository: acme/backend-api\n",
    ],
    ids=["case", "full-stop", "repeated"],
)
def test_references_that_differ_only_in_case_or_repeat_name_one_repository(story: str) -> None:
    (declaration,) = declare(story)
    assert declaration.reference.lower().rstrip(".") == "acme/backend-api"


async def test_without_multi_repository_support_two_repositories_are_ambiguous() -> None:
    class StoryJira(FakeJira):
        async def get_issue(self, issue_ref: str) -> Any:
            issue = await super().get_issue(issue_ref)
            return issue.model_copy(
                update={
                    "description": JiraRichText(text=LIVE_TWO),
                    "custom_fields": selected(LIVE_TWO),
                }
            )

    class Comments:
        def __init__(self) -> None:
            self.texts: list[str] = []

        async def report(self, key: str, text: str, *, report_id: str | None = None) -> str:
            self.texts.append(text)
            return "POSTED"

    changes, comments = MemoryChanges(), Comments()
    req = changes.add_request()
    handler = IntakeHandler(
        changes=changes.service(), jira=StoryJira(), resolver=Resolver(),  # type: ignore[arg-type]
        start=_never, reporter=comments, coordinator=None,
    )  # fmt: skip
    payload = {"code_change_request_id": str(req.id)}
    with pytest.raises(JobFailedError, match=r"^repository_selection_ambiguous$"):
        await handler(Job(uuid.uuid4(), "code_change.intake", payload, 1, 3))
    assert "repository_selection_ambiguous" in comments.texts[0]


async def test_children_follow_dependencies_then_the_field_selection_order() -> None:
    access = ScriptedAccess(
        repo_state("acme", "a-lib", repo_id=1), repo_state("acme", "b-api", repo_id=2),
        repo_state("acme", "c-web", repo_id=3),
    )  # fmt: skip
    stories = [
        "Repository: acme/c-web\n  Depends on: b-api\nRepository: acme/a-lib\nRepository: acme/b-api\n",
        "Repository: acme/b-api\nRepository: acme/a-lib\nRepository: acme/c-web\n  Depends on: b-api\n",
    ]
    orders = []
    for story in stories:
        coordinator, store, _ = live_coordinator(access)
        await coordinator.start(uuid.uuid4(), "SHOP-1", "SHOP", declare(story))
        orders.append(
            [c.repository_key for c in sorted(store.children.values(), key=lambda c: c.position)]
        )
    # dependencies first, ties in the order the Jira field selected them (deterministic)
    assert orders == [
        ["acme/a-lib", "acme/b-api", "acme/c-web"],
        ["acme/b-api", "acme/a-lib", "acme/c-web"],
    ]


async def test_more_repositories_than_the_limit_are_refused_without_extra_requests() -> None:
    access = ScriptedAccess(*(repo_state("acme", f"r{i}", repo_id=i + 1) for i in range(3)))
    coordinator, _, _ = live_coordinator(access, max_repositories=2)
    story = "".join(f"Repository: acme/r{i}\n" for i in range(3))
    with pytest.raises(MultiRepoBlockedError) as err:
        await coordinator.start(uuid.uuid4(), "SHOP-1", "SHOP", declare(story))
    assert err.value.code == "multi_repository_too_many" and len(access.calls) == 2
