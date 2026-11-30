"""B3: a temporary infrastructure failure inside a workflow step retries the job (the attempt keeps
its status and the graph re-enters the step from its checkpoint); a permanent one still fails the
attempt at once. When the job's attempts run out the dead-job hook ends the attempt FAILED."""

import uuid
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import anthropic
import httpx2  # the HTTP client of the anthropic SDK
import pytest
from botocore.exceptions import (  # type: ignore[import-untyped]
    ClientError,
    ParamValidationError,
    ReadTimeoutError,
)

from ai_code_change_agent.agents.coding.agent import AgentRunError
from ai_code_change_agent.application.artifacts.errors import (
    ArtifactNotFoundError,
    ArtifactStorageError,
)
from ai_code_change_agent.application.artifacts.models import ArtifactKind
from ai_code_change_agent.application.delivery.errors import DeliveryError
from ai_code_change_agent.application.errors import ArtifactIntegrityError
from ai_code_change_agent.application.git_providers.delivery import (
    DeliveryOutcome,
    DeliveryReceipt,
    DeliveryRequest,
)
from ai_code_change_agent.application.jira.errors import (
    JiraAuthenticationError,
    JiraRateLimitError,
    JiraServiceUnavailableError,
    JiraTimeoutError,
)
from ai_code_change_agent.application.jobs.queue import Job
from ai_code_change_agent.application.workspaces.errors import BaselineError
from ai_code_change_agent.domain.changes.models import CodeChangeAttempt
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.domain.webhooks.models import PersistenceError
from ai_code_change_agent.execution.s3_artifacts import S3StorageError, _mapped
from ai_code_change_agent.integrations.aws.s3 import _unavailable
from ai_code_change_agent.orchestration.dead_jobs import DEAD_JOB_CODE
from ai_code_change_agent.orchestration.steps import TransientStepError, _minimal_failure_text
from ai_code_change_agent.orchestration.transient import transient_cause
from ai_code_change_agent.persistence.dynamodb.errors import (
    classify,
    terminal_error,
    transport_error,
)
from tests.support.retry_queue import KIND, RetryQueue, recovery_for, worker_for
from tests.support.workflow import RecordingPublisher, Rig, make_rig

S = AttemptStatus
_REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


# ----- real exceptions, built the way their adapters build them ---------------------------------
def client_error(code: str, status: int, operation: str = "Op") -> ClientError:
    return ClientError(
        {"Error": {"Code": code, "Message": "m"}, "ResponseMetadata": {"HTTPStatusCode": status}},
        operation,
    )


def dynamodb(code: str, status: int) -> BaseException:
    return terminal_error(classify(client_error(code, status, "TransactWriteItems")))


def s3(code: str, status: int) -> BaseException:
    def call() -> None:
        _unavailable(client_error(code, status, "PutObject"))

    try:
        _mapped(call)
    except ArtifactStorageError as exc:
        return exc
    raise AssertionError("not mapped")  # pragma: no cover


def anthropic_status(cls: type[anthropic.APIStatusError], status: int) -> BaseException:
    return cls("m", response=httpx2.Response(status, request=_REQUEST), body=None)


def agent_error(cause: BaseException) -> AgentRunError:
    """What `CodingAgent._run` raises for a provider failure."""
    try:
        raise AgentRunError(f"agent_error_{type(cause).__name__.lower()}"[:64]) from cause
    except AgentRunError as exc:
        return exc


def wrapped(outer: Exception, cause: BaseException) -> Exception:
    try:
        raise outer from cause
    except Exception as exc:
        return exc


TRANSIENT: dict[str, Callable[[], BaseException]] = {
    "dynamodb_throttle": lambda: dynamodb("ThrottlingException", 400),
    "dynamodb_provisioned": lambda: dynamodb("ProvisionedThroughputExceededException", 400),
    "dynamodb_500": lambda: dynamodb("InternalServerError", 500),
    "dynamodb_503": lambda: dynamodb("ServiceUnavailable", 503),
    "dynamodb_read_timeout": lambda: transport_error(ReadTimeoutError(endpoint_url="http://x")),
    "s3_500": lambda: s3("InternalError", 500),
    "s3_503_slowdown": lambda: s3("SlowDown", 503),
    "s3_outage_under_verified_read": lambda: wrapped(
        ArtifactIntegrityError("artifact_hash_mismatch"), s3("ServiceUnavailable", 503)
    ),
    "jira_429": lambda: JiraRateLimitError(status_code=429, retry_after_seconds=30),
    "jira_503": lambda: JiraServiceUnavailableError(
        "server_error", status_code=503, retryable=True
    ),
    "jira_timeout": lambda: JiraTimeoutError(),
    "model_timeout": lambda: agent_error(anthropic.APITimeoutError(request=_REQUEST)),
    "model_connection": lambda: agent_error(anthropic.APIConnectionError(request=_REQUEST)),
    "model_rate_limited": lambda: agent_error(anthropic_status(anthropic.RateLimitError, 429)),
    "model_overloaded": lambda: agent_error(anthropic_status(anthropic.OverloadedError, 529)),
    "model_500": lambda: agent_error(anthropic_status(anthropic.InternalServerError, 500)),
    "bedrock_throttled": lambda: agent_error(client_error("ThrottlingException", 429, "Converse")),
    "bedrock_unavailable": lambda: agent_error(
        client_error("ServiceUnavailableException", 503, "Converse")
    ),
    "github_5xx": lambda: BaselineError("provider_unavailable"),
    "github_timeout": lambda: BaselineError("provider_timeout"),
    "github_rate_limited": lambda: DeliveryError("provider_rate_limited"),
}

PERMANENT: dict[str, Callable[[], BaseException]] = {
    "value_error": lambda: ValueError("bad"),
    "runtime_error": lambda: RuntimeError("unknown"),
    "dynamodb_validation": lambda: dynamodb("ValidationException", 400),
    "dynamodb_bad_parameter": lambda: transport_error(ParamValidationError(report="r")),
    "dynamodb_document_too_large": lambda: PersistenceError("document_too_large"),
    "s3_access_denied": lambda: s3("AccessDenied", 403),
    "s3_no_such_bucket": lambda: s3("NoSuchBucket", 404),
    "artifact_integrity": lambda: ArtifactIntegrityError("artifact_hash_mismatch"),
    "artifact_missing": lambda: wrapped(
        ArtifactIntegrityError("artifact_missing"), ArtifactNotFoundError()
    ),
    "plain_storage_error": lambda: ArtifactStorageError(),
    "jira_auth": lambda: JiraAuthenticationError(status_code=401),
    "jira_501": lambda: JiraServiceUnavailableError(
        "server_error", status_code=501, retryable=False
    ),
    "model_auth": lambda: agent_error(anthropic_status(anthropic.AuthenticationError, 401)),
    "model_bad_request": lambda: agent_error(anthropic_status(anthropic.BadRequestError, 400)),
    "bedrock_access_denied": lambda: agent_error(
        client_error("AccessDeniedException", 403, "Converse")
    ),
    "agent_run_timeout": lambda: AgentRunError("agent_run_timeout"),  # the phase's own budget
    "agent_output_invalid": lambda: AgentRunError("agent_output_invalid"),
    "github_baseline_mismatch": lambda: BaselineError("baseline_mismatch"),
    "github_auth": lambda: DeliveryError("installation_auth_failed"),
    "github_unexpected_status": lambda: DeliveryError("provider_response_unexpected"),
    "github_baseline_unexpected_status": lambda: BaselineError("provider_response_unexpected"),
}


@pytest.mark.parametrize("name", sorted(TRANSIENT))
def test_temporary_infrastructure_failures_are_transient(name: str) -> None:
    assert transient_cause(TRANSIENT[name]()) is not None


@pytest.mark.parametrize("name", sorted(PERMANENT))
def test_other_failures_stay_permanent(name: str) -> None:
    assert transient_cause(PERMANENT[name]()) is None


def test_s3_storage_errors_keep_the_aws_code_and_their_transience() -> None:
    error = s3("SlowDown", 503)
    assert isinstance(error, S3StorageError) and error.aws_code == "SlowDown" and error.transient
    assert str(dynamodb("ThrottlingException", 400)) == "ThrottlingException"


# ----- per step: transient -> the job retries; permanent -> FAILED ------------------------------
def fail_once(
    obj: Any, name: str, exc: BaseException, when: Callable[..., bool] = lambda *a, **k: True
) -> None:
    """`obj.name` raises `exc` on its first matching call only."""
    real = getattr(obj, name)
    pending = [exc]

    async def failing(*args: Any, **kwargs: Any) -> Any:
        if pending and when(*args, **kwargs):
            raise pending.pop()
        return await real(*args, **kwargs)

    setattr(obj, name, failing)


class FailingOncePublisher(RecordingPublisher):
    def __init__(self, code: str) -> None:
        super().__init__()
        self.code: str | None = code

    async def publish(self, request: DeliveryRequest) -> DeliveryReceipt:
        if self.code is not None:
            code, self.code = self.code, None
            self.requests.append(request)
            return DeliveryReceipt(DeliveryOutcome.DELIVERY_FAILED, failure_code=code)
        return await super().publish(request)


def _kind_is(kind: ArtifactKind) -> Callable[..., bool]:
    return lambda scope, k, content: k is kind


def at_prepare(rig: Rig, exc: BaseException) -> None:
    fail_once(rig.deps.baselines, "pin", exc)


def at_plan_jira(rig: Rig, exc: BaseException) -> None:
    fail_once(rig.deps.jira, "get_issue", exc)


def at_plan_model(rig: Rig, exc: BaseException) -> None:
    fail_once(rig.agent, "plan", exc)


def at_implement_model(rig: Rig, exc: BaseException) -> None:
    fail_once(rig.agent, "implement", exc)


def at_implement_store(rig: Rig, exc: BaseException) -> None:
    fail_once(rig.deps.artifacts, "put", exc, _kind_is(ArtifactKind.CHANGESET))


def at_validate_store(rig: Rig, exc: BaseException) -> None:
    fail_once(rig.deps.artifacts, "put", exc, _kind_is(ArtifactKind.VALIDATION_REPORT))


def at_validate_dynamodb(rig: Rig, exc: BaseException) -> None:
    fail_once(rig.deps.changes, "record_manifest", exc)


def at_deliver_github_read(rig: Rig, exc: BaseException) -> None:
    rig.publisher.code = getattr(exc, "code", "provider_unavailable")  # type: ignore[attr-defined]


STEPS: dict[str, tuple[Callable[[Rig, BaseException], None], S]] = {
    "prepare": (at_prepare, S.PREPARING),
    "plan_jira": (at_plan_jira, S.PLANNING),
    "plan_model": (at_plan_model, S.PLANNING),
    "implement_model": (at_implement_model, S.IMPLEMENTING),
    "implement_store": (at_implement_store, S.IMPLEMENTING),
    "validate_store": (at_validate_store, S.VALIDATING),
    "validate_dynamodb": (at_validate_dynamodb, S.VALIDATING),
    "deliver_github_read": (at_deliver_github_read, S.DELIVERING),
}
CASES = [  # (step, transient failure, permanent failure, the permanent failure code)
    ("prepare", "dynamodb_throttle", "value_error", "valueerror"),
    ("plan_jira", "jira_429", "jira_auth", "jira_authentication_failed"),
    ("plan_model", "model_overloaded", "model_auth", "agent_error_authenticationerror"),
    ("implement_model", "model_timeout", "agent_run_timeout", "agent_run_timeout"),
    ("implement_store", "s3_500", "s3_access_denied", "artifact_storage_error"),
    ("validate_store", "s3_503_slowdown", "artifact_integrity", "artifact_hash_mismatch"),
    ("validate_dynamodb", "dynamodb_503", "dynamodb_validation", "persistenceerror"),
    ("deliver_github_read", "github_5xx", "github_auth", "installation_auth_failed"),
]


async def rig_for(tmp_path: Path) -> Rig:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    publisher = FailingOncePublisher("unused")
    publisher.code = None
    rig.deps.publishers._publishers["github"] = publisher
    rig.publisher = publisher
    return rig


async def status(rig: Rig) -> Any:
    return await rig.deps.changes.get_attempt(rig.attempt_id)


@pytest.mark.parametrize(("step", "transient", "permanent", "code"), CASES)
async def test_a_transient_step_failure_raises_retryable_and_the_rerun_resumes_the_step(
    tmp_path: Path, step: str, transient: str, permanent: str, code: str
) -> None:
    rig = await rig_for(tmp_path)
    install, waiting = STEPS[step]
    install(rig, TRANSIENT[transient]())
    with pytest.raises(TransientStepError):
        await rig.runner.start(rig.attempt_id)
    after = await status(rig)
    assert after.status is waiting and after.failure_code is None  # not ended
    assert rig.reporter.reports == []

    await rig.runner.start(rig.attempt_id)  # the job's retry: same thread, same attempt
    assert (await status(rig)).status is S.COMPLETED
    ((_, text),) = rig.reporter.reports
    assert "Draft PR:" in text


@pytest.mark.parametrize(("step", "transient", "permanent", "code"), CASES)
async def test_a_permanent_step_failure_still_fails_the_attempt(
    tmp_path: Path, step: str, transient: str, permanent: str, code: str
) -> None:
    rig = await rig_for(tmp_path)
    install, _ = STEPS[step]
    install(rig, PERMANENT[permanent]())
    await rig.runner.start(rig.attempt_id)  # no exception: the attempt ended
    after = await status(rig)
    assert after.status is S.FAILED and after.failure_code == code
    assert len(rig.reporter.reports) == 1


async def test_a_jira_rate_limit_hint_and_code_reach_the_job(tmp_path: Path) -> None:
    rig = await rig_for(tmp_path)
    at_plan_jira(rig, TRANSIENT["jira_429"]())
    with pytest.raises(TransientStepError) as raised:
        await rig.runner.start(rig.attempt_id)
    assert raised.value.code == "jira_rate_limited"
    assert raised.value.retry_after_seconds == 30


async def test_a_dynamodb_failure_names_its_aws_code(tmp_path: Path) -> None:
    rig = await rig_for(tmp_path)
    at_prepare(rig, TRANSIENT["dynamodb_throttle"]())
    with pytest.raises(TransientStepError) as raised:
        await rig.runner.start(rig.attempt_id)
    assert raised.value.code == "persistence:ThrottlingException"


# ----- the job: retried with backoff, then success; or exhausted, then FAILED --------------------
async def test_a_transient_step_failure_is_retried_by_the_worker_and_the_retry_succeeds(
    tmp_path: Path,
) -> None:
    rig = await rig_for(tmp_path)
    at_plan_jira(rig, TRANSIENT["jira_429"]())
    queue = RetryQueue(Job(uuid.uuid4(), KIND, {}, 0, 3))
    w = worker_for(rig, queue, recovery_for(rig))

    await w.run_once()
    ((code, delay),) = queue.failed
    assert code == "jira_rate_limited" and delay is not None and delay >= 30  # the hint
    assert (await status(rig)).status is S.PLANNING and queue.completed == []

    await w.run_once()
    assert (await status(rig)).status is S.COMPLETED
    assert len(queue.completed) == 1 and queue.settled == []
    assert len(rig.agent.threads) == 2  # one plan and one implementation run in total


async def test_a_transient_failure_on_every_try_ends_failed_by_the_dead_hook(
    tmp_path: Path,
) -> None:
    rig = await rig_for(tmp_path)

    async def overloaded(*args: Any, **kwargs: Any) -> Any:
        raise TRANSIENT["model_overloaded"]()

    rig.agent.implement = overloaded  # type: ignore[method-assign]
    queue = RetryQueue(Job(uuid.uuid4(), KIND, {}, 0, 3))
    w = worker_for(rig, queue, recovery_for(rig))
    while await w.run_once() is not None:
        pass
    assert [c for c, _ in queue.failed] == ["agent_error_overloadederror"] * 3
    after = await status(rig)
    assert after.status is S.FAILED and after.failure_code == DEAD_JOB_CODE
    assert queue.settled == [False] and queue.completed == []
    ((_, text),) = rig.reporter.reports  # reported once, by the dead-job hook
    assert "Reason: job_attempts_exhausted" in text and "No pull request" in text
    assert "automatic retries were exhausted on a temporary cause" in text
    assert "check the services" in text and "file a new Story" in text
    assert "fix the cause first" not in text


async def test_an_unexpected_github_status_fails_the_attempt_at_once_with_its_code(
    tmp_path: Path,
) -> None:
    """A definite answer such as a non-rate-limit 403 on a read is not an outage: no retry."""
    rig = await rig_for(tmp_path)
    rig.publisher.code = "provider_response_unexpected"  # type: ignore[attr-defined]
    await rig.runner.start(rig.attempt_id)  # no TransientStepError: the attempt ended
    after = await status(rig)
    assert after.status is S.FAILED and after.failure_code == "provider_response_unexpected"
    assert len(rig.publisher.requests) == 1 and len(rig.reporter.reports) == 1


def test_the_minimal_report_of_an_exhausted_attempt_names_a_temporary_cause() -> None:
    attempt = CodeChangeAttempt(
        id=uuid.uuid4(), request_id=uuid.uuid4(), number=1, repository_id=uuid.uuid4(),
        profile_version_id=uuid.uuid4(), status=S.FAILED, failure_code=DEAD_JOB_CODE,
    )  # fmt: skip
    text = _minimal_failure_text(attempt, "SHOP-1")
    assert "automatic retries were exhausted" in text and "fix the cause first" not in text
    failed = _minimal_failure_text(replace(attempt, failure_code="valueerror"), "SHOP-1")
    assert "fix the cause first" in failed


async def test_validation_retries_a_rate_limited_baseline_fetch_in_step(tmp_path: Path) -> None:
    """GitHub reports a rate limit as provider_rate_limited: validation's in-step baseline retry
    waits it out instead of failing or spending a job retry."""
    rig = await rig_for(tmp_path)
    rig.deps.infra_retry_delays = (0.0, 0.0)
    real = rig.deps.engine.validate

    async def validate(data: Any) -> Any:
        fail_once(rig.deps.baselines, "baseline_for", BaselineError("provider_rate_limited"))
        return await real(data)

    rig.deps.engine.validate = validate  # type: ignore[method-assign]
    await rig.runner.start(rig.attempt_id)  # one run: no job retry needed
    assert (await status(rig)).status is S.COMPLETED
