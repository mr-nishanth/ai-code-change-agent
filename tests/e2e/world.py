"""The local end-to-end world: everything the real composition talks to outside DynamoDB, SQS, S3
and Docker, replaced by deterministic fakes (no network, no real model).

`install` swaps exactly these composition builders, so `worker_app` itself (tables check, checkpointer,
job queue, coordinator, steps, graph, handlers, worker) runs unchanged:

- `build_jira_reader`: the real `JiraCloudIssueReader` over a mock transport serving one synthetic Story;
- `build_baseline_provider` / `build_delivery_publishers` / `build_live_repository_resolver`: the
  real GitHub reader, publisher and live repository check over `FakeGitHub` (a real bare Git
  repository on disk);
- the repository mapping table is real (Floci): the Story's Summary declares keywords that
  `seed_mappings` put there;
- `build_chat_model`: a scripted tool-calling model; its ledger rows carry provider `fake`
  (`UsageTracker`), so they can never be mistaken for spend;
- `build_job_queue`: the real `DynamoSqsJobQueue`, with a 1 s long poll and a 2 s sweep grace so the
  tests do not wait minutes.

The same `install` runs in the SIGKILL subprocess (`tests/e2e/crash_worker.py`)."""

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from langchain_core.messages import AIMessage

from ai_code_change_agent import composition
from ai_code_change_agent.application.costs.usage import UsageTracker
from ai_code_change_agent.application.git_providers.baseline import BaselineReaders
from ai_code_change_agent.application.git_providers.delivery import DeliveryPublishers
from ai_code_change_agent.application.repositories.live_resolver import LiveRepositoryResolver
from ai_code_change_agent.application.workspaces.target_baseline import TargetBaselineProvider
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.domain.repositories.mapping import RepositoryMapping
from ai_code_change_agent.integrations.aws import AwsClients
from ai_code_change_agent.integrations.github.baseline import GitHubBaselineReader
from ai_code_change_agent.integrations.github.publisher import GitHubPublisher
from ai_code_change_agent.integrations.github.repositories import GitHubRepositoryClient
from ai_code_change_agent.integrations.jira.issues import JiraCloudIssueReader
from ai_code_change_agent.integrations.jira.reporting import JiraOutcomeReporter
from ai_code_change_agent.persistence.dynamodb.job_queue import DynamoSqsJobQueue
from tests.support import jira_rest
from tests.support.fake_github import DOWNLOAD_HOST, FAKE_PAT, FakeGitHub
from tests.support.jira import EVENT, SECRET
from tests.support.mappings import keyword_for, summary_for
from tests.support.models import ScriptedChatModel

IMAGE_DEFAULT = "ai-code-change-agent/execution-python:0.3.0"
ISSUE_KEY = "SHOP-1"
PROJECT = "SHOP"
REPO_ID = 424242
LEDGER_PROVIDER = "fake"
MODEL = "fake-scripted"
REPO_FILES: dict[str, bytes] = {
    "README.md": b"# Shop service\n",
    "app/__init__.py": b"",
    "app/greeting.py": b"def greet():\n    return 'Hello'\n",
    "tests/test_greeting.py": (
        b"from app.greeting import greet\n\n\ndef test_greet():\n    assert greet() == 'Goodbye'\n"
    ),
}
CHANGED = b"def greet():\n    return 'Goodbye'\n"
PLAN: dict[str, Any] = {
    "summary": "Return Goodbye",
    "acceptance_criteria": ["greet returns Goodbye"],
    "changes": [{"path": "app/greeting.py", "operation": "modify", "purpose": "new greeting"}],
    "tests": ["tests/test_greeting.py"],
}
REPORT: dict[str, Any] = {
    "outcome": "implemented",
    "summary": "greet returns Goodbye",
    "changed_files": ["app/greeting.py"],
}
# Over DynamoDBSaver's 358,400-byte payload threshold once serialised: the planning run's first
# model turn carries it, so the agent's checkpoint must be offloaded to S3 (pseudo-random hex, not
# compressible). Generated, never read from anywhere.
BIG_BYTES = 450_000
BIG = "".join(hashlib.sha256(str(i).encode()).hexdigest() for i in range(BIG_BYTES // 64 + 1))[
    :BIG_BYTES
]
# Fast worker timings for tests (model_copy skips validation on purpose: production minimums are
# 30 s lease and 10 s sweep, which would make the crash and sweep tests wait minutes).
FAST: dict[str, Any] = {
    "job_lease_seconds": 10,
    "job_heartbeat_seconds": 2,
    "job_relay_seconds": 0.5,
    "job_sweep_seconds": 1.0,
}


def settings_document(
    *,
    endpoint: str,
    table: str,
    checkpoint_table: str,
    mappings_table: str,
    queue_name: str,
    bucket: str,
    root: Path,
    key_path: Path,
    image: str,
) -> dict[str, Any]:
    """JSON-safe Settings input (the crash subprocess rebuilds the same Settings from it)."""
    return {
        "app_env": "test",
        "log_json": True,
        "ACCA_AWS_ENDPOINT_URL": endpoint,
        "ACCA_DYNAMODB_TABLE_NAME": table,
        "ACCA_DYNAMODB_CHECKPOINT_TABLE_NAME": checkpoint_table,
        "ACCA_DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME": mappings_table,
        "ACCA_SQS_JOB_QUEUE_NAME": queue_name,
        "ACCA_S3_BUCKET_NAME": bucket,
        "jira_webhook_secret": SECRET,
        "jira_webhook_event": EVENT,
        "jira_project_keys": PROJECT,
        "jira_base_url": jira_rest.BASE_URL,
        "jira_email": jira_rest.EMAIL,
        "jira_api_token": jira_rest.TOKEN,
        "github_pat_token": FAKE_PAT,
        "github_pat_token_owner": "acme",  # bound to one owner: no GET /user discovery
        "git_commit_identity_name": "Example Committer",
        "git_commit_identity_email": "committer@example.invalid",
        "approval_signing_key": "e2e-approval-signing-key-32-bytes!",
        "workspace_root": str(root / "workspaces"),
        "artifact_root": str(root / "artifacts"),
        "workspace_image": image,
        "workflow_approval_mode": "manual",
        "llm_provider": "anthropic",
        "llm_model": MODEL,
        # The scripted model is unpriced and the context window is inflated so a checkpoint
        # offloads to S3. The worst-case reservation would exceed the 1.00 USD campaign default.
        "llm_campaign_budget_usd": "1000",
        "llm_campaign_id": "e2e-synthetic",
        "anthropic_api_key": "sk-test-never-used",
        "llm_context_tokens": 2_000_000,
        "reference_search_enabled": False,
        "max_concurrent_jobs": 1,
    }


def make_settings(document: dict[str, Any], fast: dict[str, Any] | None = None) -> Settings:
    # never the checkout's .env: the crash subprocess runs from the repository root
    settings = Settings(_env_file=None, **document)
    return settings.model_copy(update=FAST if fast is None else fast)


def reply(message: AIMessage, n: int) -> AIMessage:
    """A scripted turn with provider-style usage, so the ledger records it."""
    message.response_metadata = {"id": f"msg_fake_{n:04d}", "model": MODEL}
    message.usage_metadata = {
        "input_tokens": 100 + n,
        "output_tokens": 10 + n,
        "total_tokens": 110 + 2 * n,
    }
    return message


def tool_turn(name: str, args: dict[str, Any], n: int, content: str = "") -> AIMessage:
    return reply(
        AIMessage(content=content, tool_calls=[{"name": name, "args": args, "id": f"call_{n}"}]), n
    )


def planning_script() -> list[AIMessage]:
    return [
        tool_turn("read_file", {"file_path": "/workspace/app/greeting.py"}, 1, content=BIG),
        tool_turn("ImplementationPlan", PLAN, 2),
    ]


def implementation_script() -> list[AIMessage]:
    return [
        tool_turn(
            "edit_file",
            {
                "file_path": "/workspace/app/greeting.py",
                "old_string": "'Hello'",
                "new_string": "'Goodbye'",
            },
            3,
        ),
        tool_turn("ImplementationReport", REPORT, 4),
    ]


# The Story's Summary declares acme/shop-service through its mapped keyword (FakeJira.repositories);
# the description's decoy line is never read. The intake authorises the mapped repository live
# (GET /repos/acme/shop-service on the fake GitHub with acme's token) and stores the target.
DESCRIPTION = (
    "Change the greeting.",
    "Repository: evil/decoy-repo",
    "Acceptance criteria:",
    "- greet returns Goodbye",
)


REPORTER_ACCOUNT = "acc-reporting-bot"  # the reporting account (/myself)


@dataclass
class FakeJira:
    """Serves one synthetic Story through the real Jira client (mock transport) and records the
    comments posted to it."""

    calls: list[str] = field(default_factory=list)
    description: tuple[str, ...] = DESCRIPTION
    # what the Summary declares: set explicitly, never derived from the description (the worker
    # never reads the description for a repository)
    repositories: tuple[str, ...] = ("acme/shop-service",)
    comments: list[dict[str, Any]] = field(default_factory=list)
    post_failures: list[int] = field(default_factory=list)  # statuses for the next POSTs
    posts: int = 0
    issue_failures: list[int] = field(default_factory=list)  # statuses for the next issue GETs

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request.url.path)
        comments_path = f"/rest/api/3/issue/{ISSUE_KEY}/comment"
        if request.method == "POST" and request.url.path == comments_path:
            self.posts += 1
            if self.post_failures:
                return jira_rest.json_response({}, status=self.post_failures.pop(0))
            self.comments.append(json.loads(request.read())["body"])
            return jira_rest.json_response({"id": str(10000 + len(self.comments))}, status=201)
        if request.method == "GET" and request.url.path == "/rest/api/3/myself":
            return jira_rest.json_response({"accountId": REPORTER_ACCOUNT})
        if request.method == "GET" and request.url.path == comments_path:  # newest first
            listed = [
                {"id": str(10001 + i), "author": {"accountId": REPORTER_ACCOUNT}, "body": c}
                for i, c in enumerate(self.comments)
            ]
            return jira_rest.json_response({"comments": listed[::-1]})
        if request.url.path == f"/rest/api/3/issue/{ISSUE_KEY}" and self.issue_failures:
            return jira_rest.json_response({}, status=self.issue_failures.pop(0))
        if request.url.path == f"/rest/api/3/issue/{ISSUE_KEY}":
            return jira_rest.json_response(
                jira_rest.issue_payload(
                    ISSUE_KEY,
                    "10001",
                    summary=summary_for(*self.repositories),
                    description=jira_rest.adf(*self.description),
                    project={"id": "100", "key": PROJECT, "name": "Shop"},
                )
            )
        return jira_rest.json_response({"errorMessages": ["not found"]}, status=404)


class MultiHub:
    """Several `FakeGitHub` repositories (each with its own owner and token) over one transport:
    each request goes to the repository it names (path or repository id)."""

    def __init__(self, *hubs: FakeGitHub) -> None:
        self.hubs = hubs

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def handle(self, request: httpx.Request) -> httpx.Response:
        return self._target(request).handle(request)

    def _target(self, request: httpx.Request) -> FakeGitHub:
        path = request.url.path
        names = {h.name: h for h in self.hubs}
        ids = {h.repo_id: h for h in self.hubs}
        if request.url.host == DOWNLOAD_HOST:  # /<owner>/<name>/legacy.tar.gz/<sha>
            return names.get(path.split("/")[2], self.hubs[0])
        if hit := re.fullmatch(r"/repos/[^/]+/([^/]+)(?:/.*)?", path):
            return names.get(hit.group(1), self.hubs[0])
        if hit := re.fullmatch(r"/repositories/(\d+)", path):
            return ids.get(int(hit.group(1)), self.hubs[0])
        return self.hubs[0]


@dataclass
class World:
    settings: Settings
    hub: FakeGitHub
    jira: FakeJira
    model: ScriptedChatModel
    github: MultiHub | None = None  # several repositories; else `hub` serves the only one


def build_world(settings: Settings, bare: Path, model: ScriptedChatModel) -> World:
    hub = FakeGitHub(bare, repo_id=REPO_ID)
    model.profile = {"max_input_tokens": settings.llm_context_tokens}
    return World(settings, hub, FakeJira(), model)


def install(world: World, setattr_: Callable[[Any, str, Any], None]) -> None:
    """Swap the composition builders listed in the module docstring (pytest's monkeypatch.setattr in
    tests, builtin setattr in the crash subprocess)."""
    hub: FakeGitHub | MultiHub = world.github or world.hub

    def jira_reader(settings: Settings) -> JiraCloudIssueReader:
        return JiraCloudIssueReader(
            jira_rest.make_client(world.jira.handle),
            field_map={},
            comment_page_size=settings.jira_comment_page_size,
            max_comments=settings.jira_max_comments,
        )

    def baselines(auth: Any, policy: Any = None) -> TargetBaselineProvider:
        reader = GitHubBaselineReader(credentials=auth, transport=hub.transport(), policy=policy)
        return TargetBaselineProvider(BaselineReaders({"github": reader}))

    def live_resolver(
        auth: Any, settings: Settings | None = None, policy: Any = None
    ) -> LiveRepositoryResolver:
        # the intake's live repository check reaches the fake GitHub, never api.github.com; the
        # worker's one shared request policy (rate limits, retries, budget) still applies
        client = GitHubRepositoryClient(credentials=auth, transport=hub.transport(), policy=policy)
        return LiveRepositoryResolver(client)

    def publishers(settings: Settings, auth: Any, policy: Any = None) -> DeliveryPublishers:
        assert auth is not None
        publisher = GitHubPublisher(
            credentials=auth,
            identity=composition.commit_identity(settings),
            transport=hub.transport(),
            policy=policy,
        )
        return DeliveryPublishers({"github": publisher})

    def job_queue(settings: Settings, aws: Any) -> DynamoSqsJobQueue:
        return DynamoSqsJobQueue(
            composition.app_table(settings, aws),
            aws.sqs,
            aws.queue_url,
            receive_wait_seconds=1,
            sweep_grace_seconds=2,
        )

    def usage_tracker(*args: Any, **kwargs: Any) -> UsageTracker:
        return UsageTracker(*args, **{**kwargs, "provider": LEDGER_PROVIDER})

    def jira_reporter(settings: Settings) -> JiraOutcomeReporter:
        # comments reach the fake Jira, never the network
        return JiraOutcomeReporter(
            enabled=True,
            base_url=jira_rest.BASE_URL,
            authenticator=composition._jira_authenticator(settings),
            transport=httpx.MockTransport(world.jira.handle),
        )

    setattr_(composition, "build_jira_reader", jira_reader)
    setattr_(composition, "build_jira_reporter", jira_reporter)
    setattr_(composition, "build_baseline_provider", baselines)
    setattr_(composition, "build_delivery_publishers", publishers)
    setattr_(composition, "build_live_repository_resolver", live_resolver)
    setattr_(composition, "build_chat_model", lambda _settings: world.model)
    setattr_(composition, "build_job_queue", job_queue)
    setattr_(composition, "UsageTracker", usage_tracker)


async def seed_mappings(settings: Settings, aws: AwsClients, *repositories: str) -> None:
    """The operator's mapping table: one keyword per repository."""
    store = composition.build_repository_mappings(settings, aws)
    for repository in repositories:
        keyword = keyword_for(repository)
        await store.create(
            RepositoryMapping(keyword, repository, f"The {keyword} code", "Service", True)
        )


def dump(document: dict[str, Any], bare: Path, path: Path) -> Path:
    path.write_text(json.dumps({"settings": document, "bare": str(bare)}))
    return path
