"""S2116 Task 18: the whole pipeline, locally and deterministically, on Floci and Docker.

Signed synthetic Jira webhook -> Lambda handler (API Gateway HTTP API v2 events) -> DynamoDB (delivery, request, job +
outbox) -> dispatcher relay -> SQS -> worker claim -> intake with fake Jira REST -> the Summary's
'[acme-shop-service]' keyword looked up in the mapping table, authorised live against the fake GitHub
and stored on the request and attempt -> workflow with a scripted tool-calling model (planning in a read-only
Docker sandbox) -> plan gate interrupt -> CLI approve -> resume job -> implementation in a writable
Docker sandbox on a real (local, bare) Git repository -> independent validation (pytest in the
execution image) -> final gate -> CLI approve -> delivery to the real GitHub publisher over FakeGitHub.

Reliability on the way, in the same run: a duplicate webhook is `duplicate`; a duplicate SQS message
is a no-op; the worker is SIGKILLed in the middle of the resume job (inside the implementation run,
sandbox running) and a restarted worker completes that same job once; the final resume message is
deleted out of band and the sweep re-sends it; the planning run's checkpoint is over 400 KB and is
offloaded to S3 and read back intact by a fresh saver. A second test sends poison messages to the DLQ.
A third runs a two-repository Story in manual approval mode: both children pause at their plan gates,
are approved through the CLI, finish through their RESUME jobs, and the parent completes with one
aggregated Jira comment (two repositories behind one fake PAT, `MultiHub`, each authorised by the
same live check).
Repository authorisation (simplified PAT resolution): a Story without a repository declaration and one
naming a repository the token cannot read are refused at intake with no attempt and no workspace; a grant
revoked between the final approval and publishing stops the attempt before any write; the fake PAT
never appears in a DynamoDB item, an S3 object, an SQS message or the captured logs.
A fourth (S2119) kills the intake job's only attempt and dead-letters its message: the sweep and the
claim record it DEAD, its on_dead hook blocks the request, and the durable Jira report survives
three 503s and a worker restart to be posted exactly once; a redriven DLQ message changes nothing.

Nothing reaches the network: Jira and GitHub are mock transports, the model is scripted, AWS is Floci
on a loopback endpoint with dummy credentials. DynamoDB request units are measured
(`ReturnConsumedCapacity=TOTAL`, `tests/e2e/capacity.py`) and printed (`-rP`)."""

import asyncio
import hashlib
import io
import json
import signal
import subprocess
import sys
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from ai_code_change_agent import composition
from ai_code_change_agent.application.jobs.queue import JobStatus
from ai_code_change_agent.application.multirepo.models import ChildStatus, ParentStatus
from ai_code_change_agent.cli.main import main as cli_main
from ai_code_change_agent.composition import (
    WorkerApp,
    app_table,
    build_change_service,
    worker_app,
)
from ai_code_change_agent.core.config import Settings, get_settings
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.ingress.lambda_handler import WebhookHandler
from ai_code_change_agent.integrations.aws import AwsClients
from ai_code_change_agent.integrations.jira.reporting import JiraOutcomeReporter
from ai_code_change_agent.orchestration.langgraph.checkpointer import (
    CHECKPOINT_S3_PREFIX,
)
from ai_code_change_agent.persistence.dynamodb.multirepo_store import DynamoMultiRepoStore
from ai_code_change_agent.persistence.dynamodb.usage_store import DynamoUsageStore
from tests.e2e import capacity
from tests.e2e.conftest import Resources, docker
from tests.e2e.world import (
    CHANGED,
    ISSUE_KEY,
    LEDGER_PROVIDER,
    PROJECT,
    REPO_FILES,
    REPO_ID,
    FakeJira,
    MultiHub,
    World,
    build_world,
    dump,
    implementation_script,
    install,
    make_settings,
    planning_script,
    seed_mappings,
    settings_document,
    tool_turn,
)
from tests.e2e.world import PLAN as PLAN_DOC
from tests.e2e.world import REPORT as REPORT_DOC
from tests.support import jira_rest
from tests.support.apigw import post
from tests.support.fake_github import FAKE_PAT, FakeGitHub, Fault
from tests.support.github_repos import commit
from tests.support.jira import body_bytes, headers
from tests.support.models import ScriptedChatModel

pytestmark = [pytest.mark.floci, pytest.mark.docker, pytest.mark.integration]
REPO = Path(__file__).resolve().parents[2]
OFFLOAD_THRESHOLD = 358_400  # DynamoDBSaver's per-payload limit (DM 9.2)


# ---- helpers ------------------------------------------------------------------------------------
async def until[T](fn: Callable[[], Awaitable[T]], what: str, limit: float = 120) -> T:
    deadline = time.monotonic() + limit
    while True:
        value = await fn()
        if value:
            return value
        if time.monotonic() > deadline:
            raise AssertionError(f"timed out after {limit:.0f}s waiting for {what}")
        await asyncio.sleep(0.25)


async def deliver_twice(settings: Settings, body: bytes) -> tuple[tuple[int, Any], ...]:
    """The signed webhook, delivered twice through a Lambda handler built from `settings`. The
    handler runs each invocation on its own event loop, so it is called off this one."""
    handler = WebhookHandler.from_settings(settings)
    try:
        first = await asyncio.to_thread(post, handler, body, headers(body))
        again = await asyncio.to_thread(post, handler, body, headers(body))
    finally:
        handler.close()
    return first, again


def scan(aws: AwsClients, table: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    kwargs: dict[str, Any] = {"TableName": table, "ConsistentRead": True}
    while True:
        page = aws.dynamodb.scan(**kwargs)
        items.extend(page.get("Items", []))
        if "LastEvaluatedKey" not in page:
            return items
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def depth(aws: AwsClients, url: str) -> int:
    names = ["ApproximateNumberOfMessages", "ApproximateNumberOfMessagesNotVisible",
             "ApproximateNumberOfMessagesDelayed"]  # fmt: skip
    attrs = aws.sqs.get_queue_attributes(QueueUrl=url, AttributeNames=names)["Attributes"]
    return sum(int(attrs.get(n, 0)) for n in names)


@dataclass
class Rig:
    res: Resources
    settings: Settings
    document: dict[str, Any]
    bare: Path
    world: World
    inspect: AwsClients  # built before the capacity counter: test reads are never counted
    tally: capacity.Tally
    attempts: list[uuid.UUID] = field(default_factory=list)

    def jobs(self) -> list[dict[str, Any]]:
        out = []
        for item in scan(self.inspect, self.res.table):
            if item["PK"]["S"].startswith("JOB#") and item["SK"]["S"] == "JOB":
                out.append(item)
        return out

    def job(self, kind: str, nth: int = 0) -> dict[str, Any]:
        found = sorted(
            (j for j in self.jobs() if j["kind"]["S"] == kind), key=lambda j: j["created_at"]["S"]
        )
        return found[nth]

    def job_by_id(self, job_id: str) -> dict[str, Any]:
        (item,) = [j for j in self.jobs() if j["id"]["S"] == job_id]
        return item

    def queues_empty(self) -> bool:
        return (
            depth(self.inspect, self.res.queue_url) == 0
            and depth(self.inspect, self.res.dlq_url) == 0
        )


@pytest.fixture
def rig(resources: Resources, monkeypatch: pytest.MonkeyPatch) -> Iterator[Rig]:
    document = settings_document(
        endpoint=resources.endpoint,
        table=resources.table,
        checkpoint_table=resources.checkpoint_table,
        mappings_table=resources.mappings_table,
        queue_name=resources.queue_name,
        bucket=resources.bucket,
        root=resources.root,
        key_path=resources.key_path,
        image=resources.image,
    )
    settings = make_settings(document)
    bare = resources.root / "remote.git"
    commit(bare, REPO_FILES)
    world = build_world(
        settings, bare, ScriptedChatModel(script=planning_script() + implementation_script())
    )
    install(world, monkeypatch.setattr)
    inspect = AwsClients(settings)
    asyncio.run(seed_mappings(settings, inspect, *MULTI_REPOSITORIES))
    tally = capacity.Tally(
        roles={
            resources.table: "app",
            resources.checkpoint_table: "checkpoints",
            resources.mappings_table: "mappings",
        }
    )
    capacity.install(monkeypatch, tally)
    # the operator CLI reads its Settings from the environment, like a shell would
    for name, value in {
        "APP_ENV": "test",
        "ACCA_AWS_ENDPOINT_URL": resources.endpoint,
        "ACCA_DYNAMODB_TABLE_NAME": resources.table,
        "ACCA_DYNAMODB_CHECKPOINT_TABLE_NAME": resources.checkpoint_table,
        "ACCA_DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME": resources.mappings_table,
        "ACCA_SQS_JOB_QUEUE_NAME": resources.queue_name,
        "ACCA_S3_BUCKET_NAME": resources.bucket,
        "APPROVAL_SIGNING_KEY": "e2e-approval-signing-key-32-bytes!",
    }.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    made = Rig(resources, settings, document, bare, world, inspect, tally)
    try:
        yield made
    finally:  # never leave a sandbox behind: it would make every later e2e run a skip
        for attempt_id in made.attempts:
            for name in sandboxes_of(attempt_id):
                docker("rm", "-f", name)


@pytest.fixture(autouse=True)
def _fresh_cli_settings() -> Iterator[None]:
    yield
    get_settings.cache_clear()


async def cli(*argv: str) -> str:
    """The real CLI entry point (it calls asyncio.run, so it runs in a thread)."""

    def run() -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = cli_main(list(argv), out=out, err_out=err)
        return code, out.getvalue(), err.getvalue()

    code, out, err = await asyncio.to_thread(run)
    assert code == 0, err
    return out


@asynccontextmanager
async def running_worker(settings: Settings) -> AsyncIterator[WorkerApp]:
    """One worker process (claim loop + dispatcher role), stopped cleanly on exit."""
    async with worker_app(settings) as app:
        stop = asyncio.Event()
        task = asyncio.create_task(app.worker.run(stop))
        try:
            yield app
        finally:
            stop.set()
            await asyncio.wait_for(task, 60)


def sandboxes_of(attempt_id: uuid.UUID) -> list[str]:
    return docker("ps", "-aq", "--filter", f"label=aica.attempt={attempt_id}").stdout.split()


# ---- the pipeline -------------------------------------------------------------------------------
def all_s3_objects(rig: Rig) -> list[bytes]:
    s3 = rig.inspect.s3
    pages = s3.get_paginator("list_objects_v2").paginate(Bucket=rig.res.bucket)
    return [
        s3.get_object(Bucket=rig.res.bucket, Key=o["Key"])["Body"].read()
        for p in pages
        for o in p.get("Contents", [])
    ]


def assert_token_never_stored(rig: Rig, *texts: str) -> None:
    """The PAT is in no DynamoDB item (application and checkpoint tables), no S3 object (artifacts,
    offloaded checkpoints) and none of the given texts (SQS bodies, captured logs)."""
    for table in (rig.res.table, rig.res.checkpoint_table):
        for item in scan(rig.inspect, table):
            assert FAKE_PAT not in json.dumps(item, default=str), table
    for blob in all_s3_objects(rig):
        assert FAKE_PAT.encode() not in blob
    for text in texts:
        assert FAKE_PAT not in text


TARGET_ITEM = {
    "provider": "github",
    "owner": "acme",
    "name": "shop-service",
    "provider_repository_id": str(REPO_ID),
    "default_branch": "main",
}


def stored_target(item: dict[str, Any]) -> dict[str, str]:
    """The authorised target map on a REQUEST or ATTEMPT item (without resolved_at)."""
    found = item["repository_target"]["M"]
    return {k: v["S"] for k, v in found.items() if k != "resolved_at"}


def change_items(rig: Rig, request_id: uuid.UUID) -> list[dict[str, Any]]:
    return [i for i in scan(rig.inspect, rig.res.table) if i["PK"]["S"] == f"REQ#{request_id}"]


async def test_the_whole_pipeline_survives_a_crash_a_lost_message_and_a_large_checkpoint(
    rig: Rig, capfd: pytest.CaptureFixture[str]
) -> None:
    started = time.monotonic()
    settings = rig.settings
    changes = build_change_service(settings, rig.inspect)
    sqs_bodies: list[str] = []

    # 1. Webhook -> Lambda handler -> one DynamoDB transaction (delivery, request, job + outbox entry).
    body = body_bytes(key=ISSUE_KEY, project=PROJECT, issue_id="10001", summary="Say goodbye")
    first, again = await deliver_twice(settings, body)
    assert first == (200, {"status": "accepted", "deliveryId": "delivery-0001"})
    assert again == (200, {"status": "duplicate", "deliveryId": "delivery-0001"})
    intake = rig.job("code_change.intake")
    assert len(rig.jobs()) == 1 and intake["GSI3PK"]["S"] == "DISPATCH"  # intake never calls SQS
    request_id = uuid.UUID(json.loads(intake["payload_json"]["S"])["code_change_request_id"])
    # a duplicate SQS message for the same job, before the relay sends the real one
    rig.inspect.sqs.send_message(
        QueueUrl=rig.res.queue_url, MessageBody=json.dumps({"job_id": intake["id"]["S"]})
    )

    # 2. Worker A: relay -> claim -> intake -> prepare -> plan (big checkpoint) -> plan gate.
    async def attempt_in(status: AttemptStatus) -> Any:
        listings = [
            a for a in await changes.recent_attempts(10) if a.attempt.request_id == request_id
        ]
        return listings[0].attempt if listings and listings[0].attempt.status is status else None

    async with running_worker(settings):
        attempt = await until(
            lambda: attempt_in(AttemptStatus.AWAITING_PLAN_APPROVAL), "the plan gate"
        )

        async def intake_done() -> bool:
            return (
                rig.job_by_id(intake["id"]["S"])["status"]["S"] == "SUCCEEDED"
                and rig.queues_empty()
            )

        await until(intake_done, "the intake job and both messages to finish")
    intake_item = rig.job_by_id(intake["id"]["S"])
    assert intake_item["attempts"]["N"] == "1"  # the duplicate message never started a second run
    assert len(rig.world.model.script) == 2  # planning consumed exactly its two turns
    assert attempt.plan_sha256 and attempt.base_commit_sha

    # the Story's repository was authorised live (one GET with the PAT) and its canonical target
    # stored on the request and the attempt before the workflow ran; the workspace baseline is
    # that repository's default branch head, read by its numeric id and archive
    hub = rig.world.hub
    assert hub.calls[0] == ("GET", "/repos/acme/shop-service")
    assert hub.calls.count(("GET", "/repos/acme/shop-service")) == 1
    request_item, attempt_item = (
        next(i for i in change_items(rig, request_id) if i["SK"]["S"] == sk)
        for sk in ("REQUEST", f"ATT#{attempt.id}")
    )
    assert stored_target(request_item) == stored_target(attempt_item) == TARGET_ITEM
    snapshot = (await changes.get_request(request_id)).resolution
    assert snapshot is not None and snapshot["keywords"] == ["acme-shop-service"]
    assert [r["repository"] for r in snapshot["repositories"]] == ["acme/shop-service"]
    assert attempt.target is not None and attempt.target.full_name == "acme/shop-service"
    assert attempt.repository_id == attempt.target.repository_id
    assert attempt.base_commit_sha == hub.ref("main")
    assert ("GET", f"/repositories/{REPO_ID}") in hub.calls
    assert hub.downloads and all(
        "/acme/shop-service/" in d.url.path and attempt.base_commit_sha in d.url.path
        for d in hub.downloads
    )
    assert all(
        p.startswith(("/repos/acme/shop-service", f"/repositories/{REPO_ID}")) for _, p in hub.calls
    )  # no other repository was ever touched
    by_id_before_crash = hub.calls.count(("GET", f"/repositories/{REPO_ID}"))

    # 3. CLI approve PLAN -> resume job (the CLI writes the job and sends it to SQS itself).
    shown = json.loads(await cli("changes", "show", str(attempt.id)))
    assert (
        shown["status"] == "AWAITING_PLAN_APPROVAL" and shown["plan_sha256"] == attempt.plan_sha256
    )
    await cli(
        "changes", "approve", str(attempt.id), "--gate", "PLAN", "--sha256", attempt.plan_sha256
    )
    resume_plan = rig.job("code_change.resume", 0)

    # 4. SIGKILL in the middle of the resume job: implementation run started, sandbox running.
    world_file = dump(rig.document, rig.bare, rig.res.root / "world.json")
    crashed = await asyncio.to_thread(
        subprocess.run,
        [sys.executable, "-m", "tests.e2e.crash_worker", str(world_file)],
        cwd=REPO, capture_output=True, text=True, timeout=180, check=False,
    )  # fmt: skip
    assert crashed.returncode == -signal.SIGKILL, crashed.stdout[-3000:]
    assert "model-called" in crashed.stdout
    held = rig.job_by_id(resume_plan["id"]["S"])
    assert (held["status"]["S"], held["attempts"]["N"]) == ("RUNNING", "1")
    assert (await changes.get_attempt(attempt.id)).status is AttemptStatus.IMPLEMENTING
    rig.attempts.append(attempt.id)  # teardown removes any sandbox of it, whatever happens
    orphans = sandboxes_of(attempt.id)
    assert len(orphans) == 1  # the dead worker's implementation sandbox is still running

    # 5. Worker B (a restart): the lease expires, the same job is reclaimed and completes once.
    async with running_worker(settings):
        attempt = await until(
            lambda: attempt_in(AttemptStatus.AWAITING_FINAL_APPROVAL), "the final gate", 180
        )

        async def resumed() -> bool:
            return bool(rig.job_by_id(resume_plan["id"]["S"])["status"]["S"] == "SUCCEEDED")

        await until(resumed, "the reclaimed resume job")
    done = rig.job_by_id(resume_plan["id"]["S"])
    assert (done["status"]["S"], done["attempts"]["N"]) == ("SUCCEEDED", "2")
    # the retried job kept the stored identity and re-authorised live (fresh GETs by id)
    assert attempt.target is not None and attempt.target.provider_repository_id == str(REPO_ID)
    assert hub.calls.count(("GET", f"/repositories/{REPO_ID}")) > by_id_before_crash
    assert hub.calls.count(("GET", "/repos/acme/shop-service")) == 1  # intake never re-ran
    assert sandboxes_of(attempt.id) == []  # crash recovery removed the orphan with its workspace
    assert rig.world.model.script == []
    assert attempt.manifest_sha256

    # 6. CLI approve FINAL, then the message is deleted out of band: the sweep must re-send it.
    await cli(
        "changes",
        "approve",
        str(attempt.id),
        "--gate",
        "FINAL",
        "--sha256",
        attempt.manifest_sha256,
    )
    resume_final = rig.job("code_change.resume", 1)
    got = rig.inspect.sqs.receive_message(
        QueueUrl=rig.res.queue_url, MaxNumberOfMessages=1, WaitTimeSeconds=5
    )["Messages"]
    assert json.loads(got[0]["Body"]) == {"job_id": resume_final["id"]["S"]}
    sqs_bodies.extend(m["Body"] for m in got)
    rig.inspect.sqs.delete_message(
        QueueUrl=rig.res.queue_url, ReceiptHandle=got[0]["ReceiptHandle"]
    )
    assert depth(rig.inspect, rig.res.queue_url) == 0
    assert rig.job_by_id(resume_final["id"]["S"])["GSI3PK"]["S"] == "SWEEP"

    async with running_worker(settings):
        attempt = await until(lambda: attempt_in(AttemptStatus.COMPLETED), "delivery", 120)

        async def settled() -> bool:
            jobs = rig.jobs()
            return all(j["status"]["S"] == "SUCCEEDED" for j in jobs) and rig.queues_empty()

        await until(settled, "every job SUCCEEDED and both queues empty")
    elapsed = time.monotonic() - started

    # ---- assertions -----------------------------------------------------------------------------
    jobs = rig.jobs()
    assert sorted(j["kind"]["S"] for j in jobs) == [
        "code_change.intake",
        *["code_change.resume"] * 2,
    ]
    assert all(j["status"]["S"] == JobStatus.SUCCEEDED.value for j in jobs)
    assert all("GSI3PK" not in j for j in jobs)  # terminal jobs leave the outbox index
    assert rig.queues_empty()
    assert [a.attempt.id for a in await changes.recent_attempts(10)] == [attempt.id]

    # delivery: exactly one draft PR whose commit holds the validated change
    assert len(hub.pulls) == 1
    (pr,) = hub.pulls.values()
    assert pr["draft"] is True and pr["base"]["ref"] == "main"
    head = hub.ref(pr["head"]["ref"])
    assert (
        head is not None and hub.git("show", f"{head}:app/greeting.py").encode() + b"\n" == CHANGED
    )
    assert hub.foreign_requests == [] and set(rig.world.jira.calls) == {
        f"/rest/api/3/issue/{ISSUE_KEY}"
    }

    # artifacts in S3: every blob re-hashes to its metadata, and the attempt's hashes are among them
    s3 = rig.inspect.s3
    prefix = f"artifacts/{request_id}/{attempt.id}/"
    keys = [o["Key"] for p in s3.get_paginator("list_objects_v2").paginate(Bucket=rig.res.bucket, Prefix=prefix) for o in p.get("Contents", [])]  # fmt: skip
    metas = [json.loads(s3.get_object(Bucket=rig.res.bucket, Key=k)["Body"].read()) for k in keys if k.endswith(".meta.json")]  # fmt: skip
    for meta in metas:
        blob = s3.get_object(Bucket=rig.res.bucket, Key=f"{prefix}{meta['id']}.blob")["Body"].read()
        assert hashlib.sha256(blob).hexdigest() == meta["sha256"] and len(blob) == meta["size"]
    kinds = {m["kind"] for m in metas}
    assert {
        "implementation_plan",
        "changeset",
        "validation_report",
        "delivery_manifest",
        "delivery_result",
    } <= kinds
    hashes = {m["sha256"] for m in metas}
    assert attempt.plan_sha256 in hashes and attempt.manifest_sha256 in hashes

    # checkpoints: only the parent workflow is persisted. Agent runs are built without a
    # checkpointer (screenshots must not persist), so no agent-thread checkpoint row exists.
    threads = await changes.agent_threads(attempt.id)
    planning = [t for t in threads if ":planning:" in t]
    implementation = [t for t in threads if ":implementation:" in t]
    assert len(planning) == 1 and len(implementation) == 2  # the crashed run and its re-run
    pks = {i["PK"]["S"] for i in scan(rig.inspect, rig.res.checkpoint_table)}
    assert f"CHECKPOINT_attempt:{attempt.id}" in pks
    assert not any(t in pk for t in threads for pk in pks)
    offloaded = [o for p in s3.get_paginator("list_objects_v2").paginate(Bucket=rig.res.bucket, Prefix=CHECKPOINT_S3_PREFIX) for o in p.get("Contents", [])]  # fmt: skip
    assert not any(t in o["Key"] for t in threads for o in offloaded)

    # usage ledger: one row per answered model call, provider "fake" (the killed call never answered)
    rows = await DynamoUsageStore(app_table(settings, rig.inspect)).rows(issue_keys=[ISSUE_KEY])
    assert len(rows) == 4 and {r.record.provider for r in rows} == {LEDGER_PROVIDER}

    summary = rig.tally.summary()
    print(
        f"\nE2E runtime {elapsed:.1f}s; sandboxes left by the SIGKILL: {len(orphans)} "
        "(removed by the restarted worker's crash recovery)"
    )
    print(json.dumps(summary, indent=2))
    print(rig.tally.table())
    assert summary["wru"] > 0 and summary["rru"] > 0
    assert elapsed < 600

    # the token never left the worker's memory: not stored, not queued, not logged
    logs = capfd.readouterr()
    assert "attempt_" in logs.out + logs.err or "job_" in logs.out + logs.err  # logs were captured
    assert_token_never_stored(rig, *sqs_bodies, logs.out, logs.err, crashed.stdout, crashed.stderr)


# ---- repository authorisation at intake: refusals ---------------------------------------------
async def refused_at_intake(rig: Rig, jira: FakeJira, code: str) -> uuid.UUID:
    """Webhook -> intake; the intake job ends DEAD with `code`, the request BLOCKED, and nothing
    else ran: no attempt, no workspace, no model call."""
    rig.world.jira.description = jira.description
    rig.world.jira.repositories = jira.repositories
    settings = rig.settings
    changes = build_change_service(settings, rig.inspect)
    body = body_bytes(key=ISSUE_KEY, project=PROJECT, issue_id="10001", summary="Say goodbye")
    first, _ = await deliver_twice(settings, body)
    assert first[1]["status"] == "accepted"
    intake = rig.job("code_change.intake")
    request_id = uuid.UUID(json.loads(intake["payload_json"]["S"])["code_change_request_id"])
    async with running_worker(settings):

        async def dead() -> bool:
            return bool(rig.job_by_id(intake["id"]["S"])["status"]["S"] == "DEAD")

        await until(dead, f"the intake job DEAD with {code}", 60)
    item = rig.job_by_id(intake["id"]["S"])
    assert (item["last_error"]["S"], item["attempts"]["N"]) == (code, "1")  # terminal, no retry
    request = await changes.get_request(request_id)
    assert request.status == "BLOCKED" and request.current_attempt_id is None
    assert request.target is None and request.repository_id is None
    assert await changes.recent_attempts(10) == []
    assert rig.world.hub.downloads == [] and rig.world.hub.writes() == []
    assert len(rig.world.model.script) == 4  # the model was never called
    assert not any("repository_target" in i for i in change_items(rig, request_id))
    assert_token_never_stored(rig)
    return request_id


async def test_a_story_without_a_declaration_is_refused_without_a_workspace(rig: Rig) -> None:
    no_line = FakeJira(
        description=("Change the greeting.", "Repository: acme/shop-service"), repositories=()
    )  # the description line is never a selection
    await refused_at_intake(rig, no_line, "repository_declaration_missing")
    assert rig.world.hub.calls == []  # nothing was looked up, nothing guessed


async def test_a_repository_the_token_cannot_read_is_refused_with_no_fallback(rig: Rig) -> None:
    rig.world.hub.accessible = set()  # not in the token's selected repositories: GitHub says 404
    await refused_at_intake(rig, FakeJira(), "repository_not_accessible")
    assert rig.world.hub.calls == [("GET", "/repos/acme/shop-service")]  # one check, no other repo


# ---- repository authorisation: a grant revoked before publishing ------------------------------
async def test_a_grant_revoked_before_publishing_stops_without_any_write(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Authorised at intake, planned, implemented and validated against the repository; the token's
    grant is then removed. The FINAL approval resumes delivery: the live re-check by id refuses,
    the attempt ends FAILED repository_operation_not_authorized and no write reaches GitHub."""
    settings = rig.settings
    changes = build_change_service(settings, rig.inspect)
    model = ScriptedChatModel(script=small_planning_script(1) + child_implementation_script(1))
    model.profile = {"max_input_tokens": settings.llm_context_tokens}
    hub = rig.world.hub
    install(World(settings, hub, rig.world.jira, model), monkeypatch.setattr)
    body = body_bytes(key=ISSUE_KEY, project=PROJECT, issue_id="10001", summary="Say goodbye")
    first, _ = await deliver_twice(settings, body)
    assert first[1]["status"] == "accepted"

    async def attempt_in(status: AttemptStatus) -> Any:
        listed = await changes.recent_attempts(10)
        return listed[0].attempt if listed and listed[0].attempt.status is status else None

    async with running_worker(settings):
        attempt = await until(lambda: attempt_in(AttemptStatus.AWAITING_PLAN_APPROVAL), "plan")
        rig.attempts.append(attempt.id)
        await cli("changes", "approve", str(attempt.id), "--gate", "PLAN",
                  "--sha256", attempt.plan_sha256)  # fmt: skip
        attempt = await until(
            lambda: attempt_in(AttemptStatus.AWAITING_FINAL_APPROVAL), "the final gate", 240
        )
        assert attempt.target is not None and attempt.target.full_name == "acme/shop-service"
        hub.accessible = set()  # the grant is removed between validation and publishing
        await cli("changes", "approve", str(attempt.id), "--gate", "FINAL",
                  "--sha256", attempt.manifest_sha256)  # fmt: skip
        attempt = await until(lambda: attempt_in(AttemptStatus.FAILED), "the refusal", 120)
    assert attempt.failure_code == "repository_operation_not_authorized"
    assert hub.writes() == [] and hub.pulls == {}  # no blob, tree, commit, branch or PR
    assert hub.calls.count(("GET", "/repos/acme/shop-service")) == 1  # only the intake check
    assert all(p.startswith(("/repos/acme/shop-service", f"/repositories/{REPO_ID}"))
               for _, p in hub.calls)  # fmt: skip
    assert_token_never_stored(rig)


# ---- GitHub rate limit at intake: rescheduled, then resolved once ------------------------------
async def test_a_rate_limited_repository_check_reschedules_the_intake_and_succeeds_once(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GitHub answers the intake's live check with 429 Retry-After. The wait is over the inline
    cap (0 here), so the worker frees its slot: the intake job is rescheduled through the queue's
    retry path (JobRetryableError github_rate_limited, delay >= the hint) and nothing is stored.
    The next delivery resolves the repository, and there is still one request, one attempt and one
    intake job (no duplicate processing)."""
    settings = rig.settings.model_copy(update={"github_rate_limit_inline_wait_seconds": 0})
    changes = build_change_service(settings, rig.inspect)
    model = ScriptedChatModel(script=small_planning_script(1))
    model.profile = {"max_input_tokens": settings.llm_context_tokens}
    hub = rig.world.hub
    install(World(settings, hub, rig.world.jira, model), monkeypatch.setattr)
    hub.faults.append(
        Fault("GET", r"^/repos/acme/shop-service$", status=429, headers={"retry-after": "2"},
              body={"message": "API rate limit exceeded"})
    )  # fmt: skip
    body = body_bytes(key=ISSUE_KEY, project=PROJECT, issue_id="10001", summary="Say goodbye")
    first, _ = await deliver_twice(settings, body)
    assert first[1]["status"] == "accepted"
    intake = rig.job("code_change.intake")
    request_id = uuid.UUID(json.loads(intake["payload_json"]["S"])["code_change_request_id"])

    async with running_worker(settings):

        async def rescheduled() -> bool:
            item = rig.job_by_id(intake["id"]["S"])
            return bool(item.get("last_error", {}).get("S") == "github_rate_limited")

        await until(rescheduled, "the intake rescheduled on the rate limit", 60)
        between = await changes.get_request(request_id)
        assert between.target is None and between.current_attempt_id is None  # nothing stored
        assert await changes.recent_attempts(10) == []

        async def planned() -> Any:
            listed = await changes.recent_attempts(10)
            ok = listed and listed[0].attempt.status is AttemptStatus.AWAITING_PLAN_APPROVAL
            return listed[0].attempt if ok else None

        attempt = await until(planned, "the retried intake resolved and planned", 180)
        rig.attempts.append(attempt.id)
    item = rig.job_by_id(intake["id"]["S"])
    assert (item["status"]["S"], item["attempts"]["N"]) == ("SUCCEEDED", "2")
    assert [j["id"]["S"] for j in rig.jobs() if j["kind"]["S"] == "code_change.intake"] == [
        intake["id"]["S"]
    ]
    assert len(await changes.recent_attempts(10)) == 1  # one attempt, no duplicate
    assert attempt.target is not None and attempt.target.full_name == "acme/shop-service"
    assert hub.calls.count(("GET", "/repos/acme/shop-service")) == 2  # limited, then resolved
    assert hub.writes() == []
    assert_token_never_stored(rig)


# ---- poison messages ----------------------------------------------------------------------------
@pytest.mark.parametrize("resources", [{"max_receive_count": 2}], indirect=True)
async def test_poison_messages_go_to_the_dlq_and_the_worker_keeps_running(rig: Rig) -> None:
    settings = rig.settings.model_copy(update={"job_lease_seconds": 2, "job_heartbeat_seconds": 1})
    sqs, url = rig.inspect.sqs, rig.res.queue_url
    sqs.send_message(QueueUrl=url, MessageBody="not a job message")
    sqs.send_message(QueueUrl=url, MessageBody=json.dumps({"job_id": str(uuid.uuid4())}))  # no job
    async with running_worker(settings) as app:

        async def dead_lettered() -> bool:
            return depth(rig.inspect, rig.res.dlq_url) == 2 and depth(rig.inspect, url) == 0

        await until(dead_lettered, "both poison messages in the DLQ", 60)
        assert app.worker is not None
    assert rig.jobs() == []  # nothing was created or run for them


# ---- multi-repository Story, manual approval ---------------------------------------------------
WEB_REPO_ID = 424243
MULTI_STORY = (
    "Change the greeting in both services.",
    "Repository: evil/decoy-repo",  # never read: the Summary selects the repositories
    "Acceptance criteria:",
    "- greet returns Goodbye",
)
# Two owners: acme (the rig's legacy token, bound to acme) and globex (its own token).
MULTI_REPOSITORIES = ("acme/shop-service", "globex/web-app")
GLOBEX_PAT = "github_pat_" + "GLOBEX0TEST0TOKEN" * 4


def small_planning_script(child: int) -> list[Any]:
    """Planning without the 450 KB read (the offload is covered by the pipeline test). Every turn
    has its own provider message id: the usage ledger is idempotent per message id."""
    return [
        tool_turn("read_file", {"file_path": "/workspace/app/greeting.py"}, 10 * child + 1),
        tool_turn("ImplementationPlan", PLAN_DOC, 10 * child + 2),
    ]


def child_implementation_script(child: int) -> list[Any]:
    edit = {
        "file_path": "/workspace/app/greeting.py",
        "old_string": "'Hello'",
        "new_string": "'Goodbye'",
    }
    return [
        tool_turn("edit_file", edit, 10 * child + 3),
        tool_turn("ImplementationReport", REPORT_DOC, 10 * child + 4),
    ]


@pytest.mark.parametrize("revoke_second", [False, True], ids=["both-owners", "owner-b-revoked"])
async def test_a_multi_repository_story_in_manual_mode_completes_its_parent_once(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, revoke_second: bool
) -> None:
    """A cross-owner Story (acme and globex, one token each): two children, each paused at its
    plan gate, approved through the CLI (plan, then final); each child reads and publishes with
    its own owner's token; the parent completes with one aggregated Jira comment (S2117 fix 1).
    With owner B's token revoked after A's PR: B fails, publishes nothing, and the parent never
    reports success."""
    started = time.monotonic()
    settings = rig.settings.model_copy(
        update={"github_pat_tokens": SecretStr(json.dumps({"globex": GLOBEX_PAT}))}
    )
    changes = build_change_service(settings, rig.inspect)
    # two repositories of two owners, each answering only its owner's token
    web_bare = rig.res.root / "web.git"
    commit(web_bare, REPO_FILES)
    web = FakeGitHub(
        web_bare, owner="globex", name="web-app", repo_id=WEB_REPO_ID, token=GLOBEX_PAT
    )
    shop = rig.world.hub
    jira = FakeJira(description=MULTI_STORY, repositories=MULTI_REPOSITORIES)
    model = ScriptedChatModel(
        script=small_planning_script(1)
        + small_planning_script(2)
        + child_implementation_script(1)
        + child_implementation_script(2)  # 2 children x 2 phases, run in this order
    )
    model.profile = {"max_input_tokens": settings.llm_context_tokens}
    world = World(settings, shop, jira, model, github=MultiHub(shop, web))
    install(world, monkeypatch.setattr)

    def reporter(s: Settings) -> JiraOutcomeReporter:
        return JiraOutcomeReporter(
            enabled=True,
            base_url=jira_rest.BASE_URL,
            authenticator=composition._jira_authenticator(s),
            transport=httpx.MockTransport(jira.handle),
        )

    monkeypatch.setattr(composition, "build_jira_reporter", reporter)

    # webhook (signed) -> one accepted delivery, the replay is a duplicate
    body = body_bytes(key=ISSUE_KEY, project=PROJECT, issue_id="10001", summary="Say goodbye")
    first, again = await deliver_twice(settings, body)
    assert first[1]["status"] == "accepted" and again[1]["status"] == "duplicate"
    intake = rig.job("code_change.intake")
    request_id = uuid.UUID(json.loads(intake["payload_json"]["S"])["code_change_request_id"])
    store = DynamoMultiRepoStore(app_table(settings, rig.inspect))

    async def tree() -> Any:
        found = await store.find_by_request(request_id)
        return found if found is not None else None

    async def status_of(attempt_id: uuid.UUID) -> AttemptStatus:
        return (await changes.get_attempt(attempt_id)).status

    async with running_worker(settings):
        # 1. intake -> parent + two children -> each child runs up to its plan gate
        async def both_at_plan() -> Any:
            found = await tree()
            if found is None or len(found[1]) != 2 or not all(c.attempt_id for c in found[1]):
                return None
            for c in found[1]:
                if await status_of(c.attempt_id) is not AttemptStatus.AWAITING_PLAN_APPROVAL:
                    return None
            return found

        parent, children = await until(both_at_plan, "both children at their plan gates", 300)
        rig.attempts.extend(c.attempt_id for c in children if c.attempt_id)

        async def children_jobs_done() -> bool:
            kids = [j for j in rig.jobs() if j["kind"]["S"] == "code_change.child"]
            return len(kids) == 2 and all(j["status"]["S"] == "SUCCEEDED" for j in kids)

        await until(children_jobs_done, "both CHILD jobs SUCCEEDED (children paused)")
        parent, children = await tree()
        assert parent.status is ParentStatus.RUNNING
        assert {c.status for c in children} == {ChildStatus.RUNNING}  # paused at their gates
        assert jira.comments == []

        # 2. approve each child through the CLI; the RESUME jobs finish it
        for n, child in enumerate(sorted(children, key=lambda c: c.position)):
            assert child.attempt_id is not None
            attempt = await changes.get_attempt(child.attempt_id)
            assert attempt.plan_sha256
            if n == 1 and revoke_second:
                assert len(shop.pulls) == 1  # A's PR exists, opened with acme's token
                web.token_valid = False  # owner B's token revoked after the preflight
                writes_before = len(web.writes())
                await cli("changes", "approve", str(attempt.id), "--gate", "PLAN",
                          "--sha256", attempt.plan_sha256)  # fmt: skip

                async def b_ended(aid: uuid.UUID = attempt.id) -> AttemptStatus | None:
                    status = await status_of(aid)
                    if status is AttemptStatus.AWAITING_FINAL_APPROVAL:
                        final = await changes.get_attempt(aid)
                        assert final.manifest_sha256
                        await cli("changes", "approve", str(aid), "--gate", "FINAL",
                                  "--sha256", final.manifest_sha256)  # fmt: skip
                        return None
                    return status if status is AttemptStatus.FAILED else None

                await until(b_ended, "child B FAILED after its owner's token was revoked", 240)
                assert len(web.writes()) == writes_before and web.pulls == {}
                continue
            await cli("changes", "approve", str(attempt.id), "--gate", "PLAN",
                      "--sha256", attempt.plan_sha256)  # fmt: skip

            async def at_final(aid: uuid.UUID = attempt.id) -> bool:
                return await status_of(aid) is AttemptStatus.AWAITING_FINAL_APPROVAL

            await until(at_final, f"child {n} at its final gate", 240)
            attempt = await changes.get_attempt(attempt.id)
            assert attempt.manifest_sha256
            await cli("changes", "approve", str(attempt.id), "--gate", "FINAL",
                      "--sha256", attempt.manifest_sha256)  # fmt: skip

            async def recorded(cid: uuid.UUID = child.id) -> bool:
                found = await store.child(cid)
                return found is not None and found.status is ChildStatus.COMPLETED

            await until(recorded, f"child {n} recorded COMPLETED by its RESUME job", 180)
            assert await status_of(attempt.id) is AttemptStatus.COMPLETED
            parent, _ = await tree()
            if n == 0:  # the other child still waits at its gate: the parent keeps running
                assert parent.status is ParentStatus.RUNNING and jira.comments == []

        expected = ParentStatus.PARTIALLY_COMPLETED if revoke_second else ParentStatus.COMPLETED

        async def parent_reported() -> Any:
            found = await tree()
            done = found[0].status is expected and found[0].jira_report == "SUCCEEDED"
            return found if done else None

        parent, children = await until(parent_reported, f"the parent {expected} and reported")
        if revoke_second:
            (comment,) = jira.comments
            text = json.dumps(comment)
            assert "Execution: COMPLETED" not in text and "web-app" in text
            assert len(shop.pulls) == 1 and web.pulls == {}
            by_key = {c.repository_key: c for c in children}
            assert by_key["acme/shop-service"].status is ChildStatus.COMPLETED
            assert by_key["globex/web-app"].status is ChildStatus.FAILED
            assert by_key["globex/web-app"].pr_url is None
            # every globex request carried globex's token, every acme request acme's
            assert {r.headers["Authorization"] for r in web.requests} == {f"Bearer {GLOBEX_PAT}"}
            assert {r.headers["Authorization"] for r in shop.requests} == {f"Bearer {FAKE_PAT}"}
            return

        async def settled() -> bool:
            jobs = rig.jobs()
            return all(j["status"]["S"] == "SUCCEEDED" for j in jobs) and rig.queues_empty()

        await until(settled, "every job SUCCEEDED and both queues empty")
    elapsed = time.monotonic() - started

    # ---- assertions -----------------------------------------------------------------------------
    assert parent.status is ParentStatus.COMPLETED
    assert {c.status for c in children} == {ChildStatus.COMPLETED}
    assert all(c.pr_url and c.branch for c in children)
    kinds = sorted(j["kind"]["S"] for j in rig.jobs())
    assert kinds == [
        *["code_change.child"] * 2,
        "code_change.intake",
        *["code_change.resume"] * 4,
    ]  # no parent_report retry job: the single report POST succeeded
    assert len(shop.pulls) == 1 and len(web.pulls) == 1  # one draft PR per repository
    # each owner's repository saw only its owner's token
    assert {r.headers["Authorization"] for r in web.requests} == {f"Bearer {GLOBEX_PAT}"}
    assert {r.headers["Authorization"] for r in shop.requests} == {f"Bearer {FAKE_PAT}"}
    for hub in (shop, web):
        (pr,) = hub.pulls.values()
        head = hub.ref(pr["head"]["ref"])
        assert pr["draft"] is True and head is not None
        assert hub.git("show", f"{head}:app/greeting.py").encode() + b"\n" == CHANGED
    (comment,) = jira.comments  # exactly one Jira comment: the parent's aggregated report
    text = json.dumps(comment)
    assert "Execution: COMPLETED" in text and "shop-service" in text and "web-app" in text
    assert f"aica-report-{parent.id}-r0" in text
    assert model.script == []  # 2 children x (planning + implementation), each consumed once
    rows = await DynamoUsageStore(app_table(settings, rig.inspect)).rows(issue_keys=[ISSUE_KEY])
    assert len(rows) == 8 and {r.record.provider for r in rows} == {LEDGER_PROVIDER}
    print(f"\nMulti-repository E2E runtime {elapsed:.1f}s; parent {parent.id} COMPLETED")
    assert elapsed < 900


# ---- exhausted job -> DLQ + sweep -> DEAD -> terminal request -> durable Jira report ----------
@pytest.mark.parametrize("resources", [{"max_receive_count": 2}], indirect=True)
async def test_a_crashed_last_attempt_ends_dead_terminal_and_reported_once_despite_jira_failures(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """S2119: the intake job's only attempt dies with its worker (claimed, then the process is
    gone) and its message is received once more without a claim, so SQS dead-letters it. The
    sweep re-sends a message for the job (RUNNING, lease expired), the claim finds the last
    attempt used and records it DEAD (lease_expired_attempts_exhausted); the dispatcher runs its
    on_dead hook: the request ends BLOCKED and Jira gets exactly one "could not start" comment.
    Jira answers 503 to the first three POSTs: the report stays PENDING through a worker restart
    and the next worker posts it once (it looks for its marker first). Redriving the DLQ message
    (twice) after that changes nothing."""
    from ai_code_change_agent.application.jira import reports as durable_reports
    from ai_code_change_agent.persistence.dynamodb.job_queue import EXHAUSTED, DynamoSqsJobQueue

    settings = rig.settings.model_copy(
        update={"job_max_attempts": 1, "jira_reporting_enabled": True}
    )
    jira = rig.world.jira
    jira.post_failures = [503, 503, 503]  # one whole delivery round fails

    def reporter(s: Settings) -> JiraOutcomeReporter:
        return JiraOutcomeReporter(
            enabled=True,
            base_url=jira_rest.BASE_URL,
            authenticator=composition._jira_authenticator(s),
            transport=httpx.MockTransport(jira.handle),
        )

    monkeypatch.setattr(composition, "build_jira_reporter", reporter)
    monkeypatch.setattr(durable_reports, "RETRY_BASE_SECONDS", 4.0)  # the next round in ~3-5 s
    changes = build_change_service(settings, rig.inspect)
    table = app_table(settings, rig.inspect)

    # 1. webhook -> request + intake job (outbox); a duplicate delivery is recognised
    body = body_bytes(key=ISSUE_KEY, project=PROJECT, issue_id="10001", summary="Say goodbye")
    first, again = await deliver_twice(settings, body)
    assert first[1]["status"] == "accepted" and again[1]["status"] == "duplicate"
    intake = rig.job("code_change.intake")
    job_id = intake["id"]["S"]
    assert intake["max_attempts"]["N"] == "1" and intake["GSI3PK"]["S"] == "DISPATCH"
    request_id = uuid.UUID(json.loads(intake["payload_json"]["S"])["code_change_request_id"])

    # 2. a worker relays and claims the job (its only attempt), then dies: nothing records it
    ghost = DynamoSqsJobQueue(table, rig.inspect.sqs, rig.res.queue_url, receive_wait_seconds=1)
    assert await ghost.dispatch_pending() == 1
    claimed = await ghost.claim("ghost-worker", 2)
    assert claimed is not None and str(claimed.id) == job_id and claimed.attempts == 1
    await asyncio.sleep(2.5)
    # another process receives the message and dies before its claim: receive count 2 of 2
    got = rig.inspect.sqs.receive_message(
        QueueUrl=rig.res.queue_url, MaxNumberOfMessages=1, WaitTimeSeconds=2, VisibilityTimeout=1
    )["Messages"]
    assert json.loads(got[0]["Body"]) == {"job_id": job_id}
    await asyncio.sleep(1.5)

    def report_item() -> dict[str, Any] | None:
        found = rig.inspect.dynamodb.get_item(
            TableName=rig.res.table,
            Key={"PK": {"S": f"JIRAREPORT#intake-{request_id}"}, "SK": {"S": "REPORT"}},
            ConsistentRead=True,
        )
        item: dict[str, Any] | None = found.get("Item")
        return item

    # 3. worker A: the message is dead-lettered, the sweep re-sends, the claim records DEAD,
    #    the hook blocks the request and the report's first round fails (503 x 3): PENDING
    async with running_worker(settings):

        async def pending_report() -> Any:
            item = report_item()
            failed_round = item and item["state"]["S"] == "PENDING" and "last_error" in item
            return item if failed_round else None  # stored first, then one round failed

        pending = await until(pending_report, "the Jira report PENDING after a failed round", 90)
    assert (pending["attempts"]["N"], pending["last_error"]["S"]) == ("1", "http_503")
    dead = rig.job_by_id(job_id)
    assert (dead["status"]["S"], dead["last_error"]["S"], dead["attempts"]["N"]) == (
        "DEAD", EXHAUSTED, "1",
    )  # fmt: skip
    assert "GSI3PK" not in dead  # its on_dead hook ran and was settled
    request = await changes.get_request(request_id)
    assert request.status == "BLOCKED" and request.current_attempt_id is None
    assert jira.comments == [] and jira.posts == 3
    await until(lambda: _true(depth(rig.inspect, rig.res.dlq_url) == 1), "the DLQ message", 30)
    shown = await cli("jobs", "dlq")
    assert f"job {job_id}: kind=code_change.intake status=DEAD attempts=1/1" in shown
    assert "state=PENDING" in await cli("reports", "list")

    # 4. worker B (a restart) picks the PENDING report up when it is due and posts it once
    async with running_worker(settings):

        async def posted() -> Any:
            item = report_item()
            return item if item and item["state"]["S"] == "POSTED" else None

        done = await until(posted, "the Jira report POSTED by the restarted worker", 60)

        # 5. the DLQ message is redriven (twice, a duplicate): a terminal job is never run again
        dlq = rig.inspect.sqs.receive_message(
            QueueUrl=rig.res.dlq_url, MaxNumberOfMessages=1, WaitTimeSeconds=2
        )["Messages"][0]
        assert json.loads(dlq["Body"]) == {"job_id": job_id}  # the DLQ keeps the job id
        for _ in range(2):
            rig.inspect.sqs.send_message(QueueUrl=rig.res.queue_url, MessageBody=dlq["Body"])
        rig.inspect.sqs.delete_message(QueueUrl=rig.res.dlq_url, ReceiptHandle=dlq["ReceiptHandle"])
        await until(lambda: _true(rig.queues_empty()), "both queues empty after the redrive", 30)
    assert done["attempts"]["N"] == "2" and "GSI3PK" not in done
    (comment,) = jira.comments  # exactly one Jira failure report
    text = json.dumps(comment)
    assert f"could not start {ISSUE_KEY}" in text and EXHAUSTED in text
    assert f"aica-report-intake-{request_id}" in text
    assert jira.posts == 4  # 3 failed POSTs, then one that succeeded; never a duplicate
    final = rig.job_by_id(job_id)
    assert (final["status"]["S"], final["attempts"]["N"]) == ("DEAD", "1")
    assert (await changes.get_request(request_id)).status == "BLOCKED"
    assert await changes.recent_attempts(10) == []  # nothing ever ran for it
    assert f"/rest/api/3/issue/{ISSUE_KEY}" not in jira.calls  # intake never ran again
    assert "state=POSTED" in await cli("reports", "list")


async def _true(value: bool) -> bool:
    return value
