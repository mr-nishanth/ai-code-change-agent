"""An unknown delivery outcome and an unsaved failure report are retried by the job queue, never
dropped: the graph re-enters the failed step from its checkpoint, and when the job's attempts run
out the dead-job hook ends the attempt (and is listed again while its report cannot be saved)."""

import uuid
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.artifacts.errors import ArtifactStorageError
from ai_code_change_agent.application.errors import ArtifactIntegrityError
from ai_code_change_agent.application.git_providers.delivery import (
    DeliveryOutcome,
    DeliveryReceipt,
    DeliveryRequest,
)
from ai_code_change_agent.application.jobs.queue import Job, JobStatus
from ai_code_change_agent.application.jobs.worker import Worker
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.orchestration.dead_jobs import AttemptRecovery
from ai_code_change_agent.orchestration.intake import IntakeHandler
from ai_code_change_agent.orchestration.steps import (
    DELIVERY_UNKNOWN,
    FAILURE_REPORT_UNSAVED,
    CodeChangeSteps,
    DeliveryOutcomeUnknownError,
    FailureReportError,
)
from tests.support.workflow import RecordingPublisher, Rig, make_rig

S = AttemptStatus
KIND = "code_change.intake"


class RetryQueue:
    """One job, re-queued on a retryable failure while attempts remain, else DEAD."""

    def __init__(self, job: Job) -> None:
        self.ready: list[Job] = [job]
        self.failed: list[tuple[str, int | None]] = []
        self.completed: list[uuid.UUID] = []
        self.settled: list[bool] = []

    async def claim(self, owner: str, lease_seconds: int) -> Job | None:
        if not self.ready:
            return None
        job = self.ready.pop(0)
        return replace(job, attempts=job.attempts + 1)

    async def heartbeat(self, job_id: uuid.UUID, owner: str, lease_seconds: int) -> bool:
        return True

    async def complete(self, job_id: uuid.UUID, owner: str) -> bool:
        self.completed.append(job_id)
        return True

    def release(self, job_id: uuid.UUID, owner: str) -> None:
        return None

    async def fail(
        self, job_id: uuid.UUID, owner: str, code: str, *, retry_in_seconds: int | None
    ) -> JobStatus:
        self.failed.append((code, retry_in_seconds))
        if retry_in_seconds is None or self._attempts >= self._max:
            return JobStatus.DEAD
        self.ready.append(Job(job_id, KIND, {}, self._attempts, self._max))
        return JobStatus.QUEUED

    async def dead_settled(self, job_id: uuid.UUID, *, failed: bool = False) -> None:
        self.settled.append(failed)

    _attempts = 0
    _max = 3


def worker_for(rig: Rig, queue: RetryQueue, recovery: AttemptRecovery) -> Worker:
    async def handler(job: Job) -> None:
        queue._attempts = job.attempts
        await rig.runner.start(rig.attempt_id)  # what the intake job's _start runs

    async def on_dead(job: Job) -> None:
        await recovery.end_attempt(rig.attempt_id, job.last_error)

    return Worker(
        queue,  # type: ignore[arg-type]
        {KIND: handler},
        lease_seconds=60,
        heartbeat_seconds=30,
        on_dead={KIND: on_dead},
    )


def recovery_for(rig: Rig) -> AttemptRecovery:
    steps = CodeChangeSteps(rig.deps)
    return AttemptRecovery(
        changes=rig.deps.changes,
        report=steps.cleanup,
        complete=steps.report,
        delivered=steps.pull_request_created,
    )


class UnknownThenCreated(RecordingPublisher):
    """The first `unknown` publishes end with an unknown outcome (a write timeout), then the
    publisher's re-read finds (or creates) the pull request."""

    def __init__(self, unknown: int) -> None:
        super().__init__()
        self.unknown = unknown

    async def publish(self, request: DeliveryRequest) -> DeliveryReceipt:
        if len(self.requests) < self.unknown:
            self.requests.append(request)
            return DeliveryReceipt(
                DeliveryOutcome.DELIVERY_OUTCOME_UNKNOWN, failure_code="provider_timeout"
            )
        return await super().publish(request)


async def automatic_rig(tmp_path: Path, publisher: RecordingPublisher, **kw: Any) -> Rig:
    rig = await make_rig(tmp_path, approval_mode="automatic", **kw)
    rig.deps.publishers._publishers["github"] = publisher
    rig.publisher = publisher
    return rig


async def status(rig: Rig) -> Any:
    return await rig.deps.changes.get_attempt(rig.attempt_id)


async def test_an_unknown_delivery_outcome_retries_the_job_and_the_retry_reconciles(
    tmp_path: Path,
) -> None:
    rig = await automatic_rig(tmp_path, UnknownThenCreated(unknown=1))
    queue = RetryQueue(Job(uuid.uuid4(), KIND, {}, 0, 3))
    w = worker_for(rig, queue, recovery_for(rig))

    await w.run_once()
    (failure,) = queue.failed
    assert failure[0] == DELIVERY_UNKNOWN and failure[1] is not None  # retried, with backoff
    assert (await status(rig)).status is S.DELIVERING  # never ended as a success
    assert rig.reporter.reports == [] and queue.completed == []
    agent_runs = len(rig.agent.threads)

    await w.run_once()  # the retry re-enters deliver from its checkpoint
    assert (await status(rig)).status is S.COMPLETED
    assert len(rig.publisher.requests) == 2  # the second publish reconciled the first
    assert len(rig.agent.threads) == agent_runs  # nothing before deliver ran again
    ((_, text),) = rig.reporter.reports
    assert "Draft PR:" in text
    assert len(queue.completed) == 1 and queue.settled == []


async def test_an_unknown_delivery_outcome_on_every_try_ends_failed_by_the_dead_hook(
    tmp_path: Path,
) -> None:
    rig = await automatic_rig(tmp_path, UnknownThenCreated(unknown=99))
    queue = RetryQueue(Job(uuid.uuid4(), KIND, {}, 0, 3))
    w = worker_for(rig, queue, recovery_for(rig))
    while await w.run_once() is not None:
        pass
    assert [code for code, _ in queue.failed] == [DELIVERY_UNKNOWN] * 3
    assert len(rig.publisher.requests) == 3
    after = await status(rig)
    assert after.status is S.FAILED and after.failure_code == DELIVERY_UNKNOWN
    assert queue.settled == [False] and queue.completed == []
    ((_, text),) = rig.reporter.reports  # reported once, by the dead-job hook
    assert "may exist" in text and "at the delivery stage" in text
    assert "Retryable: yes" not in text and "file a new Story" in text


async def test_deliver_raises_the_retryable_error_and_leaves_the_attempt_delivering(
    tmp_path: Path,
) -> None:
    rig = await automatic_rig(tmp_path, UnknownThenCreated(unknown=1))
    with pytest.raises(DeliveryOutcomeUnknownError) as raised:
        await rig.runner.start(rig.attempt_id)
    assert raised.value.code == DELIVERY_UNKNOWN
    assert (await status(rig)).status is S.DELIVERING


class UnreachableJira:
    async def get_issue(self, issue_ref: str) -> Any:
        raise AssertionError("a resumed intake never reads Jira")


async def test_an_intake_retry_after_an_unknown_delivery_resumes_deliver_without_jira(
    tmp_path: Path,
) -> None:
    rig = await automatic_rig(tmp_path, UnknownThenCreated(unknown=1))
    with pytest.raises(DeliveryOutcomeUnknownError):
        await rig.runner.start(rig.attempt_id)  # the intake job's first run
    attempt = await status(rig)
    assert attempt.status is S.DELIVERING
    handler = IntakeHandler(
        changes=rig.deps.changes,
        jira=UnreachableJira(),  # type: ignore[arg-type]
        resolver=None,  # type: ignore[arg-type]
        start=rig.runner.start,
        repository_field_configured=False,
    )
    agent_runs = len(rig.agent.threads)
    await handler(
        Job(uuid.uuid4(), KIND, {"code_change_request_id": str(attempt.request_id)}, 2, 3)
    )
    assert (await status(rig)).status is S.COMPLETED
    assert len(rig.publisher.requests) == 2 and len(rig.agent.threads) == agent_runs
    ((_, text),) = rig.reporter.reports
    assert "Draft PR:" in text


class FailingReporter:
    """Storing the report fails `failures` times (DynamoDB down), then it is posted."""

    def __init__(self, failures: int) -> None:
        self.failures = failures
        self.reports: list[tuple[str, str]] = []

    async def report(self, issue_key: str, text: str, *, report_id: str | None = None) -> str:
        if self.failures:
            self.failures -= 1
            raise RuntimeError("store unavailable")
        self.reports.append((issue_key, text))
        return "POSTED"


def failing_validation(rig: Rig) -> None:
    rig.agent.edits = [{"app/greeting.py": b"x = 1\n", ".github/workflows/ci.yml": b"x"}]


async def test_an_unsaved_failure_report_retries_the_job_and_is_reported_once(
    tmp_path: Path,
) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic", max_repairs=0)
    failing_validation(rig)
    reporter = FailingReporter(failures=1)
    rig.deps.reporter = reporter
    queue = RetryQueue(Job(uuid.uuid4(), KIND, {}, 0, 3))
    w = worker_for(rig, queue, recovery_for(rig))

    await w.run_once()
    assert queue.failed == [(FAILURE_REPORT_UNSAVED, queue.failed[0][1])]
    assert queue.failed[0][1] is not None  # retried
    assert (await status(rig)).status is S.FAILED and reporter.reports == []
    agent_runs = len(rig.agent.threads)

    await w.run_once()  # the retry re-runs only the cleanup step
    ((_, text),) = reporter.reports
    assert "validation_failed" in text
    assert len(rig.agent.threads) == agent_runs
    assert len(queue.completed) == 1
    await CodeChangeSteps(rig.deps).cleanup(rig.attempt_id)  # settled: never posted twice
    assert len(reporter.reports) == 1


async def test_an_unreadable_failure_text_is_not_swallowed(tmp_path: Path) -> None:
    rig = await make_rig(tmp_path)
    rig.changes.force(rig.attempt_id, status=S.FAILED, failure_code="agent_error")
    steps = CodeChangeSteps(rig.deps)
    real = steps._failure_text

    async def unreadable(_: Any) -> str:
        raise RuntimeError("artifact store unavailable")

    steps._failure_text = unreadable  # type: ignore[method-assign,assignment]
    with pytest.raises(FailureReportError) as raised:
        await steps.cleanup(rig.attempt_id)
    assert raised.value.code == FAILURE_REPORT_UNSAVED and rig.reporter.reports == []
    steps._failure_text = real  # type: ignore[method-assign]
    await steps.cleanup(rig.attempt_id)
    ((_, text),) = rig.reporter.reports
    assert "Retryable: not automatically; an operator must investigate the temporary cause" in text


@pytest.mark.parametrize("cause", [None, ArtifactStorageError("s3_unavailable")])
async def test_a_permanently_unreadable_failure_detail_falls_back_to_a_minimal_report(
    tmp_path: Path, cause: Exception | None
) -> None:
    """A corrupt or missing artifact never reads back: the outcome is still reported, in fewer
    words. A storage outage underneath (wrapped the same way) is retried instead."""
    rig = await make_rig(tmp_path)
    rig.changes.force(rig.attempt_id, status=S.FAILED, failure_code="delivery_outcome_unknown")
    steps = CodeChangeSteps(rig.deps)

    async def corrupt(_: Any) -> str:
        raise ArtifactIntegrityError("artifact_hash_mismatch") from cause

    steps._failure_text = corrupt  # type: ignore[method-assign,assignment]
    if cause is not None:
        with pytest.raises(FailureReportError):
            await steps.cleanup(rig.attempt_id)
        assert rig.reporter.reports == []
        return
    await steps.cleanup(rig.attempt_id)
    ((_, text),) = rig.reporter.reports
    assert "Reason: delivery_outcome_unknown" in text and "may exist" in text
    assert "an operator must investigate" in text and "file a new Story" in text


async def test_a_dead_hook_whose_failure_report_cannot_be_saved_is_listed_again(
    tmp_path: Path,
) -> None:
    """The job's last attempt ends DEAD; the hook fails the attempt but cannot store its report,
    so it settles failed=True (listed again); the next run reports it once."""
    rig = await make_rig(tmp_path)
    rig.changes.force(rig.attempt_id, status=S.IMPLEMENTING)
    reporter = FailingReporter(failures=1)
    rig.deps.reporter = reporter
    queue = RetryQueue(Job(uuid.uuid4(), KIND, {}, 0, 1))
    w = worker_for(rig, queue, recovery_for(rig))
    dead = Job(uuid.uuid4(), KIND, {}, 1, 1, "job_attempts_exhausted")

    await w._dead(dead)
    assert queue.settled == [True]
    after = await status(rig)
    assert after.status is S.FAILED and after.failure_code == "job_attempts_exhausted"
    assert reporter.reports == []

    await w._dead(dead)  # listed again by dead_pending
    assert queue.settled == [True, False]
    assert len(reporter.reports) == 1
