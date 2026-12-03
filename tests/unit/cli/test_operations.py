"""Operator CLI wiring on DynamoDB, SQS and S3 (unit level; Floci scenarios live in
`tests/integration/floci/test_cli_dynamo.py`)."""

import argparse
import asyncio
import contextlib
import io
import json
import logging
import sys
import uuid
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import structlog

from ai_code_change_agent.application.costs.pricing import PriceTable
from ai_code_change_agent.application.costs.report import CostRow
from ai_code_change_agent.application.costs.service import CostReporter
from ai_code_change_agent.application.multirepo.coordinator import MultiRepoBlockedError
from ai_code_change_agent.cli import main as cli_main
from ai_code_change_agent.cli import operations
from ai_code_change_agent.cli import operations as cli_operations
from ai_code_change_agent.cli.stores import CliStores
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.logging import REDACTED, get_logger
from ai_code_change_agent.domain.changes.models import ApprovalDecision, ApprovalGate
from ai_code_change_agent.domain.webhooks.models import PersistenceError
from ai_code_change_agent.execution.s3_artifacts import S3ArtifactStore
from ai_code_change_agent.orchestration.intake import RESUME
from ai_code_change_agent.persistence.dynamodb.job_queue import DynamoSqsJobQueue
from ai_code_change_agent.persistence.dynamodb.usage_store import DynamoUsageStore

CLI_SRC = Path(operations.__file__).parent


def local(**env: object) -> Settings:
    return Settings.model_validate(
        {"app_env": "test", "ACCA_AWS_ENDPOINT_URL": "http://127.0.0.1:4566", **env}
    )


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = cli_main.main(list(argv), out=out, err_out=err)
    return code, out.getvalue(), err.getvalue()


class FakeQueue:
    def __init__(self) -> None:
        self.jobs: list[tuple[str, dict[str, Any], str, int]] = []

    async def enqueue(
        self, kind: str, payload: dict[str, Any], *, dedupe_key: str, max_attempts: int
    ) -> bool:
        self.jobs.append((kind, payload, dedupe_key, max_attempts))
        return True


class _Sts:
    def __init__(self, arn: str | None = None) -> None:
        self.arn = arn

    def get_caller_identity(self) -> dict[str, str]:
        if self.arn is None:
            raise RuntimeError("sts unavailable")
        return {"Arn": self.arn}


class FakeChanges:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.decided: list[tuple[uuid.UUID, ApprovalGate, str, ApprovalDecision, str]] = []
        self.reasons: list[str | None] = []
        self.identities: list[tuple[str | None, bool]] = []

    async def decide(
        self,
        aid: uuid.UUID,
        gate: ApprovalGate,
        sha: str,
        decision: ApprovalDecision,
        actor: str,
        *,
        reason: str | None = None,
        caller_identity: str | None = None,
        actor_verified: bool = False,
    ) -> tuple[Any, Any]:
        if self.error is not None:
            raise self.error
        self.decided.append((aid, gate, sha, decision, actor))
        self.reasons.append(reason)
        self.identities.append((caller_identity, actor_verified))
        status = SimpleNamespace(value="PLAN_APPROVED")
        return SimpleNamespace(id=uuid.UUID(int=7)), SimpleNamespace(id=aid, status=status)


class FakeStores:
    def __init__(self, changes: FakeChanges, coordinator: Any = None) -> None:
        self.settings = local(job_max_attempts=4)
        self.aws = SimpleNamespace(sts=_Sts())
        self.changes = changes
        self.queue = FakeQueue()
        self._coordinator = coordinator

    def job_queue(self) -> FakeQueue:
        return self.queue

    def coordinator(self) -> Any:
        return self._coordinator


def use(monkeypatch: pytest.MonkeyPatch, stores: FakeStores) -> None:
    monkeypatch.setattr(operations, "CliStores", lambda _settings: stores)


@pytest.mark.parametrize(("command", "decision"), [("approve", "APPROVED"), ("reject", "REJECTED")])
def test_a_decision_wakes_the_workflow_through_the_dynamodb_job_queue(
    monkeypatch: pytest.MonkeyPatch, command: str, decision: str
) -> None:
    stores = FakeStores(FakeChanges())
    use(monkeypatch, stores)
    aid = uuid.uuid4()
    code, out, err = run("changes", command, str(aid), "--gate", "FINAL", "--sha256", "f" * 64)
    assert code == 0 and err == ""
    assert out == f"{decision} FINAL for attempt {aid}; status PLAN_APPROVED\n"
    (_, gate, sha, made, actor) = stores.changes.decided[0]
    assert (gate, sha, made.value) == (ApprovalGate.FINAL, "f" * 64, decision)
    assert actor.startswith("cli:")
    identity, verified = stores.changes.identities[0]
    assert identity == f"unverified:{actor.removeprefix('cli:')}" and verified is False
    assert stores.queue.jobs == [
        (RESUME, {"attempt_id": str(aid)}, f"{RESUME}:{aid}:{uuid.UUID(int=7)}", 4)
    ]


_CALLER_ARN = "arn:aws:iam::123456789012:user/ops"


@pytest.mark.parametrize(("command", "decision"), [("approve", "APPROVED"), ("reject", "REJECTED")])
def test_sts_get_caller_identity_is_stored_beside_the_os_user(
    monkeypatch: pytest.MonkeyPatch, command: str, decision: str
) -> None:
    stores = FakeStores(FakeChanges())
    stores.aws.sts = _Sts(_CALLER_ARN)
    use(monkeypatch, stores)
    aid = uuid.uuid4()
    code, out, err = run("changes", command, str(aid), "--gate", "PLAN", "--sha256", "a" * 64)
    assert code == 0 and err == "" and out.startswith(f"{decision} PLAN")
    actor = stores.changes.decided[0][4]
    assert actor.startswith("cli:")
    assert stores.changes.identities == [(_CALLER_ARN, True)]


@pytest.mark.parametrize("app_env", ["development", "test"])
def test_sts_failure_in_development_or_test_records_unverified_and_continues(
    monkeypatch: pytest.MonkeyPatch, app_env: str
) -> None:
    stores = FakeStores(FakeChanges())
    stores.settings = Settings.model_validate(
        {
            "app_env": app_env,
            "ACCA_AWS_ENDPOINT_URL": "http://127.0.0.1:4566",
            "job_max_attempts": 4,
        }
    )
    use(monkeypatch, stores)
    code, _, err = run(
        "changes", "approve", str(uuid.uuid4()), "--gate", "FINAL", "--sha256", "b" * 64
    )
    assert code == 0 and err == ""
    identity, verified = stores.changes.identities[0]
    assert identity is not None and identity.startswith("unverified:") and verified is False


@pytest.mark.parametrize("app_env", ["staging", "production"])
def test_sts_failure_outside_development_and_test_refuses_the_approval(
    monkeypatch: pytest.MonkeyPatch, app_env: str
) -> None:
    monkeypatch.delenv("ACCA_AWS_ENDPOINT_URL", raising=False)
    stores = FakeStores(FakeChanges())
    stores.settings = Settings(
        _env_file=None,
        app_env=app_env,
        llm_provider="bedrock",
        jira_webhook_secret="x",
        jira_project_keys="SHOP",
        job_max_attempts=4,
    )
    use(monkeypatch, stores)
    for command in ("approve", "reject"):
        stores.changes.decided.clear()
        stores.changes.identities.clear()
        code, out, err = run(
            "changes", command, str(uuid.uuid4()), "--gate", "FINAL", "--sha256", "c" * 64
        )
        assert code == 1 and out == ""
        assert "STS GetCallerIdentity failed" in err
        assert stores.changes.decided == [] and stores.changes.identities == []


def test_a_rejection_records_the_operator_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    stores = FakeStores(FakeChanges())
    use(monkeypatch, stores)
    aid = str(uuid.uuid4())
    sha = "f" * 64
    assert run("changes", "reject", aid, "--gate", "PLAN", "--sha256", sha)[0] == 0
    code, _, err = run(
        "changes", "reject", aid, "--gate", "PLAN", "--sha256", sha, "--reason", "  wrong module  "
    )
    assert (code, err) == (0, "")
    assert stores.changes.reasons == [None, "wrong module"]  # optional; surrounding space dropped


@pytest.mark.parametrize(
    "reason",
    ["", "   ", "two\nlines", "tab\there", "x" * 501, "c1\x85control", "bidi\u202eoverride",
     "zero\u200bwidth", "isolate\u2066x", "line\u2028separator", "para\u2029separator",
     "mark\u200fx"],
)  # fmt: skip
def test_a_reason_that_is_empty_multi_line_or_too_long_is_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], reason: str
) -> None:
    stores = FakeStores(FakeChanges())
    use(monkeypatch, stores)
    code, out, _ = run(
        "changes", "reject", str(uuid.uuid4()), "--gate", "PLAN", "--sha256", "f" * 64,
        "--reason", reason,
    )  # fmt: skip
    assert code == 2 and out == "" and "argument --reason" in capsys.readouterr().err  # argparse
    assert stores.changes.decided == [] and stores.queue.jobs == []


def test_a_reason_that_looks_like_a_secret_is_never_stored(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    stores = FakeStores(FakeChanges())
    use(monkeypatch, stores)
    code, _, _ = run(
        "changes", "reject", str(uuid.uuid4()), "--gate", "PLAN", "--sha256", "f" * 64,
        "--reason", 'the password: "hunter2-secret-value"',
    )  # fmt: skip
    err = capsys.readouterr().err
    assert code == 2 and "looks like a secret" in err and "hunter2" not in err
    assert stores.changes.decided == []


def test_approve_takes_no_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    stores = FakeStores(FakeChanges())
    use(monkeypatch, stores)
    code, _, _ = run(
        "changes", "approve", str(uuid.uuid4()), "--gate", "PLAN", "--sha256", "f" * 64,
        "--reason", "fine",
    )  # fmt: skip
    assert code == 2 and stores.changes.decided == []


def test_a_refused_decision_enqueues_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    from ai_code_change_agent.domain.changes.errors import StaleApprovalError

    stores = FakeStores(FakeChanges(StaleApprovalError("artifact_changed")))
    use(monkeypatch, stores)
    code, _, err = run("changes", "approve", str(uuid.uuid4()), "--gate", "PLAN", "--sha256", "a")
    assert code == 1 and "artifact_changed" in err
    assert stores.queue.jobs == []


def test_storage_failures_print_only_the_error_code(monkeypatch: pytest.MonkeyPatch) -> None:
    use(monkeypatch, FakeStores(FakeChanges(PersistenceError("ResourceNotFoundException"))))
    code, out, err = run("changes", "approve", str(uuid.uuid4()), "--gate", "PLAN", "--sha256", "a")
    assert (code, out, err) == (1, "", "error: storage: ResourceNotFoundException\n")


def test_retry_child_goes_through_the_coordinator(monkeypatch: pytest.MonkeyPatch) -> None:
    child_id = uuid.uuid4()

    class Coordinator:
        async def retry(self, cid: uuid.UUID) -> Any:
            if cid != child_id:
                raise MultiRepoBlockedError("child_not_found", str(cid))
            return SimpleNamespace(
                id=cid, repository_key="shop-api", status=SimpleNamespace(value="WAITING")
            )

    use(monkeypatch, FakeStores(FakeChanges(), Coordinator()))
    assert run("changes", "retry-child", str(child_id)) == (
        0,
        f"child {child_id} (shop-api) is WAITING\n",
        "",
    )
    code, _, err = run("changes", "retry-child", str(uuid.uuid4()))
    assert code == 1 and err == "error: child_not_found\n"


def test_storage_failures_exit_1_with_the_code_only(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(args: Any, out: Any) -> int:
        raise PersistenceError("ThrottlingException")

    monkeypatch.setattr(cli_operations, "run", broken)
    out, err = io.StringIO(), io.StringIO()
    code = cli_main.main(["worker"], out=out, err_out=err)
    assert (code, err.getvalue()) == (1, "error: storage: ThrottlingException\n")


def test_there_is_no_repositories_command() -> None:
    err = io.StringIO()
    assert cli_main.main(["repositories", "list"], out=io.StringIO(), err_out=err) == 2


def test_stores_are_dynamodb_sqs_and_s3_adapters_from_settings() -> None:
    settings = local(
        ACCA_DYNAMODB_TABLE_NAME="s2116-cli-unit",
        ACCA_SQS_JOB_QUEUE_NAME="s2116-cli-jobs",
        ACCA_S3_BUCKET_NAME="s2116-cli-bucket",
    )
    stores = CliStores(settings)  # builds clients only: no AWS call
    assert stores.table.name == "s2116-cli-unit"
    assert stores.aws.endpoint_url == "http://127.0.0.1:4566"
    assert isinstance(stores.usage, DynamoUsageStore)
    queue = stores.job_queue()
    assert isinstance(queue, DynamoSqsJobQueue)
    assert queue._queue_url == stores.aws.queue_url  # resolved by name on first send
    artifact_store = stores.artifacts()._store
    assert isinstance(artifact_store, S3ArtifactStore)
    assert artifact_store._bucket == "s2116-cli-bucket"
    coordinator = stores.coordinator()
    assert isinstance(coordinator._queue, DynamoSqsJobQueue)
    assert coordinator._store.__class__.__name__ == "DynamoMultiRepoStore"


def test_the_cli_has_no_sql_database_code() -> None:
    for path in CLI_SRC.glob("*.py"):
        text = path.read_text()
        for word in ("Postgres", "SqlAlchemy", "sqlalchemy", "create_engine", "DATABASE_URL"):
            assert word not in text, (path.name, word)


def test_the_worker_writes_its_output_line_by_line(monkeypatch: pytest.MonkeyPatch) -> None:
    """A worker redirected to a log file must not hold lines in a block buffer until exit
    (observed: empty log files unless PYTHONUNBUFFERED=1)."""
    out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    assert not out.line_buffering
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    ran: list[bool] = []

    async def worker(once: bool) -> None:
        ran.append(once)

    monkeypatch.setattr(operations, "_worker", worker)
    assert operations.run(argparse.Namespace(area="worker", once=True), out) == 0
    assert ran == [True] and out.line_buffering and err.line_buffering


def test_the_worker_configures_redacting_logs_before_it_runs(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    structlog.reset_defaults()  # what a fresh process has: no redaction processor
    settings = local().model_copy(update={"log_level": "INFO", "log_json": True})
    monkeypatch.setattr(operations, "get_settings", lambda: settings)

    class Worker:
        async def run_once(self) -> None:
            get_logger("worker").info("job_started", api_token="abc123secret", job="j1")

    class Costs:
        async def print_session_summary(self) -> None:
            return None

    @contextlib.asynccontextmanager
    async def worker_app(_settings: Settings) -> AsyncIterator[Any]:
        yield SimpleNamespace(worker=Worker(), costs=Costs())

    monkeypatch.setattr(operations, "worker_app", worker_app)
    asyncio.run(operations._worker(once=True))
    out = capsys.readouterr().out
    line = json.loads(next(ln for ln in out.splitlines() if "job_started" in ln))
    assert line["api_token"] == REDACTED and line["job"] == "j1"
    assert "abc123secret" not in out


@pytest.mark.parametrize("first", ["SIGINT", "SIGTERM"])
def test_sigint_and_sigterm_stop_the_worker_and_a_second_signal_forces_it(
    monkeypatch: pytest.MonkeyPatch, first: str
) -> None:
    """Both signals stop claiming (stop); a second one sets force, which cancels a running job at
    once instead of after the shutdown grace. The worker returns: nothing waits for minutes."""
    import os
    import signal

    seen: dict[str, bool] = {}
    monkeypatch.setattr(operations, "get_settings", lambda: local())
    armed: list[float] = []

    class Timer:  # the real one would end the test process after the deadline
        def __init__(self, seconds: float, *_: Any) -> None:
            armed.append(seconds)
            self.daemon = False

        def start(self) -> None:
            pass

    monkeypatch.setattr("ai_code_change_agent.cli.operations.threading.Timer", Timer)

    class Worker:
        async def run(self, stop: asyncio.Event, force: asyncio.Event) -> None:
            os.kill(os.getpid(), getattr(signal, first))
            await asyncio.wait_for(stop.wait(), 5)
            seen["stopped"] = True
            os.kill(os.getpid(), signal.SIGTERM if first == "SIGINT" else signal.SIGINT)
            await asyncio.wait_for(force.wait(), 5)
            seen["forced"] = True

    class Costs:
        async def print_session_summary(self) -> None:
            seen["summary"] = True

    @contextlib.asynccontextmanager
    async def worker_app(_settings: Settings) -> AsyncIterator[Any]:
        yield SimpleNamespace(worker=Worker(), costs=Costs())

    monkeypatch.setattr(operations, "worker_app", worker_app)
    asyncio.run(operations._worker(once=False))
    assert seen == {"stopped": True, "forced": True, "summary": True}
    assert armed == [operations.SHUTDOWN_DEADLINE_SECONDS]  # armed by the first signal only


class _ExecutorCostQuery:
    """Cost reads go through the loop's default executor, as the Dynamo usage store does."""

    def __init__(self) -> None:
        self.calls = 0

    async def rows(
        self,
        *,
        attempt_ids: Sequence[uuid.UUID] | None = None,
        issue_keys: Sequence[str] | None = None,
        session_id: uuid.UUID | None = None,
    ) -> list[CostRow]:
        del attempt_ids, issue_keys, session_id
        self.calls += 1
        await asyncio.get_running_loop().run_in_executor(None, lambda: None)
        return []


def test_the_session_cost_summary_runs_before_the_worker_executor_shuts_down(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Shutdown used to close the default executor, then query session cost on it.
    That raised RuntimeError and was logged as session_cost_summary_failed."""
    monkeypatch.setattr(operations, "get_settings", lambda: local())
    query = _ExecutorCostQuery()
    written: list[str] = []

    async def status(_attempt: uuid.UUID) -> tuple[str, bool]:
        return "COMPLETED", True

    costs = CostReporter(
        query,
        PriceTable(),
        provider="anthropic",
        primary_model="claude-haiku",
        session_id=uuid.uuid4(),
        status_of=status,
        write=written.append,
    )

    class Worker:
        async def run(self, stop: asyncio.Event, _force: asyncio.Event) -> None:
            stop.set()

    @contextlib.asynccontextmanager
    async def worker_app(_settings: Settings) -> AsyncIterator[Any]:
        yield SimpleNamespace(worker=Worker(), costs=costs)

    monkeypatch.setattr(operations, "worker_app", worker_app)
    with caplog.at_level(logging.WARNING, logger="ai_code_change_agent.application.costs.service"):
        asyncio.run(operations._worker(once=False))
    assert query.calls == 1
    assert written and "EXECUTION SESSION COST SUMMARY" in written[0]
    assert "session_cost_summary_failed" not in caplog.text


def test_a_third_signal_or_the_deadline_exits_the_process_at_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A worker stuck in a blocking call (asyncio.run would wait up to 300 s for its executor
    threads) still ends: the first signal arms a hard deadline, the third exits immediately."""
    import signal

    exits: list[int] = []
    timers: list[Any] = []

    class Timer:
        def __init__(self, seconds: float, fn: Any, args: tuple[Any, ...]) -> None:
            self.seconds, self.fn, self.args, self.daemon = seconds, fn, args, False
            timers.append(self)

        def start(self) -> None:
            pass

    monkeypatch.setattr("ai_code_change_agent.cli.operations.threading.Timer", Timer)
    monkeypatch.setattr("ai_code_change_agent.cli.operations.os._exit", exits.append)
    stop, force = asyncio.Event(), asyncio.Event()
    signals = operations._Signals(stop, force)
    signals.received(signal.SIGTERM)
    assert stop.is_set() and not force.is_set() and exits == []
    (timer,) = timers
    assert timer.daemon and timer.seconds == operations.SHUTDOWN_DEADLINE_SECONDS
    signals.received(signal.SIGINT)
    assert force.is_set() and exits == []
    signals.received(signal.SIGINT)
    assert exits == [130]
    timer.fn(*timer.args)  # the deadline fires the same way
    assert exits == [130, 130]


def test_reports_requeue_goes_through_the_store_and_says_when_it_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[str] = []

    class Reports:
        async def requeue(self, report_id: str) -> bool:
            asked.append(report_id)
            return report_id == "attempt-ok"

    monkeypatch.setattr(operations, "CliStores", lambda _s: SimpleNamespace(reports=Reports))
    code, out, _ = run("reports", "requeue", "attempt-ok")
    assert (
        code == 0
        and out == "report attempt-ok requeued; the worker posts it on its next relay tick\n"
    )
    code, out, _ = run("reports", "requeue", "attempt-posted")
    assert code == 0 and out.startswith("report attempt-posted not requeued")
    assert asked == ["attempt-ok", "attempt-posted"]


def test_jobs_dlq_peeks_without_receiving_for_real_and_names_every_kind_of_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    known, unknown = uuid.uuid4(), uuid.uuid4()
    calls: list[dict[str, Any]] = []

    class Sqs:
        def get_queue_attributes(self, **kw: Any) -> dict[str, Any]:
            return {"Attributes": {"ApproximateNumberOfMessages": "3"}}

        def receive_message(self, **kw: Any) -> dict[str, Any]:
            calls.append(kw)
            bodies = [json.dumps({"job_id": str(known)}), json.dumps({"job_id": str(unknown)}), "x"]
            return {"Messages": [{"Body": b} for b in bodies]}

    class Table:
        async def get(self, key: Any) -> Any:
            if str(known) not in key.pk:
                return None
            return {
                "kind": "k.test", "status": "DEAD", "attempts": 3, "max_attempts": 3,
                "last_error": "boom",
            }  # fmt: skip

    stores = SimpleNamespace(
        dlq_url=lambda: "http://dlq", aws=SimpleNamespace(sqs=Sqs()), table=Table()
    )
    monkeypatch.setattr(operations, "CliStores", lambda _s: stores)
    code, out, _ = run("jobs", "dlq", "--max", "3")
    assert code == 0
    assert "dlq messages: 3" in out
    assert f"job {known}: kind=k.test status=DEAD attempts=3/3 last_error=boom" in out
    assert f"job {unknown}: unknown (no job item)" in out
    assert "message: not a job message (poison)" in out
    assert calls[0]["VisibilityTimeout"] == 0 and calls[0]["MaxNumberOfMessages"] == 3
