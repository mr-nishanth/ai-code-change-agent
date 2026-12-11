"""The composition root on DynamoDB, SQS and S3 (no network: botocore Stubber only).

Settings point at the local emulator (explicit loopback endpoint, static `test`/`test`
credentials); nothing here sends a request. Against Floci see
`tests/integration/floci/test_composition_floci.py`."""

import subprocess
from pathlib import Path
from typing import Any

import pytest
from botocore.stub import Stubber  # type: ignore[import-untyped]
from langgraph.checkpoint.memory import MemorySaver

from ai_code_change_agent import composition
from ai_code_change_agent.application.webhooks.receive import ReceiveJiraWebhook
from ai_code_change_agent.composition import (
    app_table,
    build_artifact_service,
    build_change_service,
    build_job_queue,
    build_usage_store,
    build_webhook_service,
    note_manual_final_approval,
    require_tables,
    worker_app,
)
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.execution.s3_artifacts import S3ArtifactStore
from ai_code_change_agent.integrations.aws import AwsClients
from ai_code_change_agent.orchestration.intake import (
    CHILD,
    INTAKE,
    PARENT_REPORT,
    RESUME,
    ChildHandler,
    IntakeHandler,
    ResumeHandler,
)
from ai_code_change_agent.orchestration.revision import REVISE, ReviseHandler
from ai_code_change_agent.orchestration.steps import CodeChangeSteps
from ai_code_change_agent.persistence.dynamodb.job_queue import DynamoSqsJobQueue
from ai_code_change_agent.persistence.dynamodb.usage_store import DynamoUsageStore
from ai_code_change_agent.persistence.dynamodb.webhook_repository import DynamoWebhookRepository
from tests.support.fake_github import FAKE_PAT
from tests.support.jira import PROJECT, SECRET

ROOT = Path(__file__).resolve().parents[2]
LOCAL = "http://127.0.0.1:4566"
TABLE = "s2116-composition"
CHECKPOINTS = "s2116-composition-ckpt"
MAPPINGS_TABLE = "s2116-composition-mappings"
NOT_FOUND_TEXT = "Requested resource not found: Table: s2116-secret-name not found"


def floci_settings(**kw: object) -> Settings:
    base: dict[str, object] = {
        "app_env": "test",
        "APP_AWS_ENDPOINT_URL": LOCAL,
        "DYNAMODB_TABLE_NAME": TABLE,
        "DYNAMODB_CHECKPOINT_TABLE_NAME": "s2116-composition-ckpt",
        "DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME": MAPPINGS_TABLE,
        "SQS_JOB_QUEUE_NAME": "s2116-composition-jobs",
        "S3_BUCKET_NAME": "s2116-composition",
    }
    return Settings(_env_file=None, **(base | kw))  # type: ignore[arg-type]


def describe(status: str = "ACTIVE", name: str = TABLE) -> dict[str, Any]:
    return {"Table": {"TableName": name, "TableStatus": status}}


def stub_tables(stub: Stubber) -> None:
    """The three tables `require_tables` checks, in its order, all ACTIVE."""
    for name in (TABLE, CHECKPOINTS, MAPPINGS_TABLE):
        stub.add_response("describe_table", describe(name=name), {"TableName": name})


def test_without_the_local_endpoint_composition_cannot_even_get_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("APP_AWS_ENDPOINT_URL")
    with pytest.raises(ConfigurationError, match="APP_AWS_ENDPOINT_URL"):
        Settings(_env_file=None, app_env="development")


def test_every_builder_wires_dynamodb_sqs_and_s3_from_aws_clients() -> None:
    s = floci_settings()
    aws = AwsClients(s)
    assert app_table(s, aws).name == TABLE
    assert build_change_service(s, aws) is not None
    assert isinstance(build_usage_store(s, aws), DynamoUsageStore)
    queue = build_job_queue(s, aws)
    assert isinstance(queue, DynamoSqsJobQueue)
    assert queue._table._client is aws.dynamodb and queue._sqs is aws.sqs
    # the lease renewal (J4): its own bounded clients, a single attempt, the same table
    assert (
        queue._beat_table._client is aws.dynamodb_heartbeat and queue._beat_sqs is aws.sqs_heartbeat
    )
    assert queue._beat_table.name == TABLE and queue._beat_table.retry.attempts == 1
    artifacts = build_artifact_service(s, aws)
    assert isinstance(artifacts._store, S3ArtifactStore)
    for client in (aws.dynamodb, aws.sqs, aws.s3):
        assert client.meta.endpoint_url == LOCAL


def test_intake_builds_the_dynamodb_webhook_repository_and_no_sqs_or_s3_client() -> None:
    s = floci_settings(jira_webhook_secret=SECRET, jira_project_keys=PROJECT)
    aws = AwsClients(s)
    service = build_webhook_service(s, aws)
    assert isinstance(service, ReceiveJiraWebhook)
    repository = service._repository
    assert isinstance(repository, DynamoWebhookRepository)
    assert repository._table.name == TABLE
    created = set(vars(aws))
    assert "dynamodb" in created and "sqs" not in created and "s3" not in created


async def test_the_worker_refuses_to_start_without_its_tables() -> None:
    s = floci_settings()
    aws = AwsClients(s)
    with Stubber(aws.dynamodb) as stub:
        stub.add_response("describe_table", describe(), {"TableName": TABLE})
        stub.add_client_error("describe_table", "ResourceNotFoundException", NOT_FOUND_TEXT, 400)
        with pytest.raises(ConfigurationError) as refused:
            await require_tables(s, aws)
    assert "s2116-composition-ckpt" in str(refused.value)
    assert "ResourceNotFoundException" in str(refused.value)
    assert "s2116-secret-name" not in str(refused.value)
    with Stubber(aws.dynamodb) as stub:  # the repository mapping table is required too
        stub.add_response("describe_table", describe(), {"TableName": TABLE})
        stub.add_response("describe_table", describe(name=CHECKPOINTS), {"TableName": CHECKPOINTS})
        stub.add_client_error("describe_table", "ResourceNotFoundException", NOT_FOUND_TEXT, 400)
        with pytest.raises(ConfigurationError, match=MAPPINGS_TABLE):
            await require_tables(s, aws)
    with Stubber(aws.dynamodb) as stub:
        stub.add_response("describe_table", describe("DELETING"), {"TableName": TABLE})
        with pytest.raises(ConfigurationError, match="DELETING"):
            await require_tables(s, aws)


async def test_the_worker_fails_fast_on_missing_jira_or_github_configuration(
    tmp_path: Path,
) -> None:
    with pytest.raises(ConfigurationError, match="JIRA_BASE_URL"):
        async with worker_app(floci_settings()):
            pass  # pragma: no cover - never entered
    jira = {
        "jira_base_url": "https://x.atlassian.net",
        "jira_email": "a@b.c",
        "jira_api_token": "t",
    }
    with pytest.raises(ConfigurationError, match="APP_GITHUB_TOKEN is required"):
        async with worker_app(floci_settings(**jira)):
            pass  # pragma: no cover - never entered


async def test_the_worker_does_not_start_with_an_unpriced_fallback_model(tmp_path: Path) -> None:
    s = floci_settings(
        jira_base_url="https://jira.invalid",
        jira_email="a@b.c",
        jira_api_token="t",
        app_github_token=FAKE_PAT,
        approval_signing_key="composition-test-signing-key-32b!",
        workspace_root=str(tmp_path / "ws"),
        artifact_root=str(tmp_path / "artifacts"),
        workspace_image="img:1",
        llm_model="claude-haiku-5-5",
        llm_fallback_model="claude-unknown-1",
        anthropic_api_key="sk-test",
    )
    with pytest.raises(ConfigurationError, match="LLM_FALLBACK_MODEL claude-unknown-1"):
        async with worker_app(s):
            pytest.fail("the worker must not start")  # pragma: no cover


async def test_the_resume_handler_reports_through_the_cleanup_step_and_knows_the_coordinator(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The checkpoint_expired path reports via the workflow's own once-per-attempt report
    (CodeChangeSteps.cleanup) and finishes children through the same coordinator the child
    handler uses."""
    s = floci_settings(
        jira_base_url="https://jira.invalid",
        jira_email="a@b.c",
        jira_api_token="t",
        app_github_token=FAKE_PAT,
        git_commit_identity_name="Example Committer",
        git_commit_identity_email="committer@example.invalid",
        approval_signing_key="composition-test-signing-key-32b!",
        workspace_root=str(tmp_path / "ws"),
        artifact_root=str(tmp_path / "artifacts"),
        workspace_image="img:1",
        llm_provider="anthropic",
        llm_model="claude-test",
        anthropic_api_key="sk-test",
        agent_max_review_revisions=2,
    )
    aws = AwsClients(s)
    # the real checkpointer touches S3 on construction (lifecycle policy): no network here
    monkeypatch.setattr(composition, "dynamodb_checkpointer", lambda *_: MemorySaver())
    with Stubber(aws.dynamodb) as stub:
        stub_tables(stub)
        async with worker_app(s, aws) as app:
            handlers = app.worker._handlers
            on_dead = app.worker._on_dead
            stub.assert_no_pending_responses()
    intake = handlers[INTAKE]
    assert isinstance(intake, IntakeHandler)
    # every DEAD job ends what it left behind: a blocked request, a failed attempt or child
    assert set(on_dead) == {INTAKE, RESUME, CHILD, PARENT_REPORT, REVISE}
    assert on_dead[INTAKE] == intake.on_dead
    assert intake._coordinator is not None and intake._coordinator._reporter is intake._reporter
    recovery = intake._recovery
    assert on_dead[RESUME] == recovery.resume_dead and on_dead[CHILD] == recovery.child_dead
    (name, step), (reaper_name, _reaper) = app.worker._periodic
    assert name == "jira_report_retry" and step == intake._reporter.retry_due
    assert reaper_name == "workspace_reaper"  # every maintenance round, not only at start-up
    assert "DurableJiraReporter" in repr(intake._reporter)
    resume, child = handlers[RESUME], handlers[CHILD]
    assert isinstance(resume, ResumeHandler) and isinstance(child, ChildHandler)
    report = resume._report
    assert report is not None and getattr(report, "__func__", None) is CodeChangeSteps.cleanup
    assert isinstance(report.__self__, CodeChangeSteps)  # type: ignore[attr-defined]
    assert resume._coordinator is not None and resume._coordinator is child._coordinator
    assert resume._changes is app.changes
    # ADR-022: the revise job reaches a ReviseHandler built from Settings, sharing the reporter,
    # recovery and change service; its precheck runs right before every revision push
    revise = handlers[REVISE]
    assert isinstance(revise, ReviseHandler) and on_dead[REVISE] == revise.on_dead
    assert revise._max == 2
    # the comments reader is the Jira REST reader: reporter/assignee authorise (no account list)
    assert revise._comments is intake._jira  # type: ignore[comparison-overlap]
    assert revise._reporter is intake._reporter and revise._recovery is recovery
    assert revise._changes is app.changes
    deps = report.__self__._d  # type: ignore[attr-defined]
    assert deps.revision_check == revise.precheck and deps.revisions is revise._revisions
    assert deps.max_review_revisions == 2


def test_composition_ingress_and_cli_have_no_sql_left() -> None:
    result = subprocess.run(
        [  # noqa: S607
            "git", "grep", "-n", r"Postgres\|SqlAlchemy\|Sql[A-Z]", "--",
            "src/ai_code_change_agent/composition.py", "src/ai_code_change_agent/ingress",
            "src/ai_code_change_agent/cli",
        ],
        cwd=ROOT, capture_output=True, text=True, check=False, timeout=30,
    )  # fmt: skip
    assert result.returncode == 1 and result.stdout == "", result.stdout
    for path in ("composition.py", "ingress/intake.py", "ingress/lambda_handler.py"):
        text = (ROOT / "src" / "ai_code_change_agent" / path).read_text()
        for word in ("sqlalchemy", "DATABASE_URL", "database_url", "create_engine"):
            assert word not in text, (path, word)


def test_startup_warns_when_automatic_mode_cannot_approve_final(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("APP_AWS_ENDPOINT_URL", raising=False)
    events: list[str] = []

    class Log:
        def warning(self, event: str, **_kw: object) -> None:
            events.append(event)

    monkeypatch.setattr(composition, "_log", Log())
    forced = Settings(
        _env_file=None,
        app_env="production",
        llm_provider="bedrock",
        jira_webhook_secret="x",
        jira_project_keys="SHOP",
        workflow_approval_mode="automatic",
        app_github_token=FAKE_PAT,
    )
    note_manual_final_approval(forced)
    assert events == ["manual_final_approval_required"]
    events.clear()
    local = Settings(
        _env_file=None,
        app_env="test",
        APP_AWS_ENDPOINT_URL="http://127.0.0.1:4566",
        workflow_approval_mode="automatic",
        app_github_token=FAKE_PAT,
    )
    note_manual_final_approval(local)
    assert events == []


async def _worker_start(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reaper: Any) -> None:
    s = floci_settings(
        jira_base_url="https://jira.invalid",
        jira_email="a@b.c",
        jira_api_token="t",
        app_github_token=FAKE_PAT,
        git_commit_identity_name="Example Committer",
        git_commit_identity_email="committer@example.invalid",
        approval_signing_key="composition-test-signing-key-32b!",
        workspace_root=str(tmp_path / "ws"),
        artifact_root=str(tmp_path / "artifacts"),
        workspace_image="img:1",
        llm_provider="anthropic",
        llm_model="claude-test",
        anthropic_api_key="sk-test",
    )
    aws = AwsClients(s)
    monkeypatch.setattr(composition, "dynamodb_checkpointer", lambda *_: MemorySaver())
    real = composition.build_workspace_runtime

    def runtime(settings: Settings) -> Any:
        built = real(settings)
        monkeypatch.setattr(type(built), "reap_stale_workspaces", reaper)
        return built

    monkeypatch.setattr(composition, "build_workspace_runtime", runtime)
    with Stubber(aws.dynamodb) as stub:
        stub_tables(stub)
        async with worker_app(s, aws):
            stub.assert_no_pending_responses()


async def test_the_worker_reaps_stale_workspaces_once_at_startup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[object] = []

    async def reaper(self: object, *a: object) -> int:
        calls.append(self)
        return 0

    await _worker_start(tmp_path, monkeypatch, reaper)
    assert len(calls) == 1


async def test_the_worker_takes_its_branch_names_from_git_branch_format(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GIT_BRANCH_FORMAT", "KAN/{key}")
    built: list[Any] = []
    real = CodeChangeSteps

    def steps(deps: Any) -> Any:
        built.append(deps)
        return real(deps)

    async def reaper(self: object, *a: object) -> int:
        return 0

    monkeypatch.setattr(composition, "CodeChangeSteps", steps)
    await _worker_start(tmp_path, monkeypatch, reaper)
    assert [deps.branch_format for deps in built] == ["KAN/{key}"]


@pytest.mark.parametrize("error", [OSError("docker down"), TimeoutError()])
async def test_a_failing_workspace_reaper_does_not_abort_worker_startup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    calls: list[object] = []

    async def reaper(self: object, *a: object) -> int:
        calls.append(self)
        raise error

    await _worker_start(tmp_path, monkeypatch, reaper)  # starts and stops cleanly
    assert len(calls) == 1


def test_the_jira_reader_fetches_the_task_options_field_when_configured() -> None:
    from ai_code_change_agent.composition import build_jira_reader

    jira = {
        "jira_base_url": "https://x.atlassian.net",
        "jira_email": "a@b.c",
        "jira_api_token": "t",
    }
    plain = build_jira_reader(floci_settings(**jira))
    assert plain is not None and plain.field_ids == ()  # no repository field is read
    options = build_jira_reader(floci_settings(**jira, jira_options_field="customfield_10099"))
    assert options is not None and options.field_ids == ("customfield_10099",)
