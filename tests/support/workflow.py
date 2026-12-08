"""A full workflow rig on test doubles: real steps, real graph, real artifact store, real
validation engine (scripted docker client), scripted coding agent, recording publisher."""

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import MemorySaver

from ai_code_change_agent.agents.coding.agent import AgentRunUsage
from ai_code_change_agent.agents.coding.configuration import StoryContext
from ai_code_change_agent.agents.coding.schemas import ImplementationPlan, ImplementationReport
from ai_code_change_agent.application.artifacts.service import ArtifactService
from ai_code_change_agent.application.git_providers.baseline import (
    BaselineReaders,
    ProviderRepository,
    VerifiedBaseline,
)
from ai_code_change_agent.application.git_providers.delivery import (
    DeliveryOutcome,
    DeliveryPublishers,
    DeliveryReceipt,
    DeliveryRequest,
)
from ai_code_change_agent.application.jira.models import (
    JiraCustomField,
    JiraIssue,
    JiraProject,
    JiraRichText,
)
from ai_code_change_agent.application.repositories.profile_reader import (
    LoadedProfile,
    ProfileReader,
)
from ai_code_change_agent.application.workspaces.models import BaselineFile, WorkspaceHandle
from ai_code_change_agent.application.workspaces.target_baseline import TargetBaselineProvider
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.domain.repositories.target import RepositoryTarget
from ai_code_change_agent.execution import fs
from ai_code_change_agent.orchestration.langgraph.graph import build_graph
from ai_code_change_agent.orchestration.langgraph.runner import WorkflowRunner
from ai_code_change_agent.orchestration.steps import CodeChangeSteps, StepDependencies
from ai_code_change_agent.validation.engine import ValidationEngine
from tests.support.changes import MemoryChanges, python_profile
from tests.support.local_artifact_store import LocalFilesystemArtifactStore
from tests.unit.execution.fakes import make_runtime

BASE = "c" * 40
# The Story's authorised repository (what the live check at intake stores on the request).
TARGET = RepositoryTarget(
    provider="github",
    owner="acme",
    name="shop-service",
    provider_repository_id="424242",
    default_branch="main",
    resolved_at=datetime(2026, 1, 1, tzinfo=UTC),
)
STORY_TEXT = "Repository: acme/shop-service\nAcceptance criteria:\n- greet returns Goodbye"
FILES = {
    "app/greeting.py": b"def greet():\n    return 'Hello'\n",
    # the passing test the scripted launcher reports (result_frames.OTHER_TEST_FILE): it imports
    # the module the fake agent changes, as the source-coverage check requires
    "tests/test_existing.py": b"from app.greeting import greet\n\n\ndef test_existing():\n    assert greet()\n",
    "README.md": b"# Shop\n",
}
# the same repository without any test file (what pytest's "no tests ran" means)
UNTESTED_FILES = {p: c for p, c in FILES.items() if not p.startswith("tests/")}
PLAN = ImplementationPlan.model_validate(
    {
        "summary": "Return Goodbye",
        "acceptance_criteria": ["greet returns Goodbye"],
        "changes": [{"path": "app/greeting.py", "operation": "modify", "purpose": "new greeting"}],
        "tests": ["tests/test_greeting.py"],
    }
)
GOOD = b"def greet():\n    return 'Goodbye'\n"


class StubReader:
    def __init__(self, files: dict[str, bytes] | None = None) -> None:
        self.files = dict(FILES if files is None else files)
        self.pins = 0
        self.repositories: list[ProviderRepository] = []  # every repository pinned or read

    async def pin(self, repository: ProviderRepository) -> str:
        self.pins += 1
        self.repositories.append(repository)
        return BASE

    async def read(self, repository: ProviderRepository, commit_sha: str) -> VerifiedBaseline:
        self.repositories.append(repository)
        return VerifiedBaseline(
            commit_sha, tuple(BaselineFile(p, c) for p, c in sorted(self.files.items()))
        )


@dataclass
class FakeSandbox:
    work: Path
    writable: bool
    disk_limit_exceeded: bool = False
    id: str = "aica-sbx-00000000-000000000000"


class FakeSandboxes:
    def __init__(self) -> None:
        self.started: list[FakeSandbox] = []
        self.handles: list[WorkspaceHandle] = []
        self.stopped = 0

    async def start(
        self, handle: WorkspaceHandle, work: Path, *, writable: bool, toolchain: str = "python"
    ) -> FakeSandbox:
        sb = FakeSandbox(work, writable)
        self.started.append(sb)
        self.handles.append(handle)
        return sb

    async def stop(self, sandbox: Any) -> None:
        self.stopped += 1


class FakeAgent:
    """Implementation edits files through the host path, as the sandbox tools would."""

    plan_result: ImplementationPlan | None = None  # a test may override the plan

    def __init__(self) -> None:
        self.edits: list[dict[str, bytes]] = [{"app/greeting.py": GOOD}]
        self.feedback: list[str | None] = []
        self.threads: list[str] = []
        self.stories: list[StoryContext] = []  # the story each run received
        self.browsers: list[Any] = []  # the browser port each run received (None: no browser)
        # What each phase run reports as spent (CodingAgent.run_usage); None: nothing counted.
        self.usage_per_run: AgentRunUsage | None = None

    def run_usage(self, thread_id: str) -> AgentRunUsage | None:
        return self.usage_per_run

    async def plan(
        self,
        story: StoryContext,
        sandbox: Any,
        *,
        thread_id: str,
        checkpointer: Any = None,
        browser: Any = None,
    ) -> ImplementationPlan:
        assert not sandbox.writable and story.base_commit_sha == BASE
        self.threads.append(thread_id)
        self.stories.append(story)
        self.browsers.append(browser)
        return self.plan_result or PLAN

    async def implement(
        self,
        story: StoryContext,
        plan: ImplementationPlan,
        sandbox: Any,
        *,
        thread_id: str,
        feedback: str | None = None,
        checkpointer: Any = None,
        browser: Any = None,
    ) -> ImplementationReport:
        assert sandbox.writable
        self.threads.append(thread_id)
        self.stories.append(story)
        self.browsers.append(browser)
        self.feedback.append(feedback)
        edits = self.edits.pop(0) if len(self.edits) > 1 else self.edits[0]
        for path, data in edits.items():
            fs.write_file(
                sandbox.work, path, data, create=not fs.exists_regular(sandbox.work, path)
            )
        return ImplementationReport(
            outcome="implemented", summary="done", changed_files=sorted(edits)
        )


class FakeJira:
    async def get_issue(self, issue_ref: str) -> JiraIssue:
        return JiraIssue(
            id="10001",
            key="SHOP-1",
            summary="Say goodbye",
            description=JiraRichText(text=STORY_TEXT),
            project=JiraProject(key="SHOP"),
        )

    async def get_comments(self, issue_ref: str) -> Any:  # pragma: no cover - unused
        raise NotImplementedError


class NoRepositoryJira(FakeJira):
    """A Story whose repository field selects nothing (`repository_field_empty`); its
    description's 'Repository:' line is never a selection."""

    async def get_issue(self, issue_ref: str) -> JiraIssue:
        issue = await super().get_issue(issue_ref)
        text = "Repository: acme/shop-service\nAcceptance criteria:\n- greet returns Goodbye"
        empty = JiraCustomField(
            field_id="customfield_10067", kind="options", values=(), select_options=True
        )
        return issue.model_copy(
            update={"description": JiraRichText(text=text), "custom_fields": {"repository": empty}}
        )


class UnregisteredRepositoryJira(FakeJira):
    """A Story whose field option is not `owner/repo` (`repository_reference_invalid`)."""

    async def get_issue(self, issue_ref: str) -> JiraIssue:
        issue = await super().get_issue(issue_ref)
        bad = JiraCustomField(
            field_id="customfield_10067",
            kind="options",
            values=("not-registered",),
            select_options=True,
        )
        return issue.model_copy(
            update={
                "description": JiraRichText(text="Say goodbye"),
                "custom_fields": {"repository": bad},
            }
        )


class StaticProfiles(ProfileReader):
    """The rig's profile, by its version id (a test may pass its own)."""

    def __init__(self, version_id: uuid.UUID, document: dict[str, Any]) -> None:
        self._loaded = LoadedProfile(
            version_id,
            1,
            hashlib.sha256(repr(sorted(document.items())).encode()).hexdigest(),
            RepositoryProfile.model_validate(document),
        )

    async def get(self, version_id: uuid.UUID) -> LoadedProfile:
        if version_id != self._loaded.version_id:
            raise AssertionError("unexpected profile version")
        return self._loaded


class RecordingPublisher:
    def __init__(self) -> None:
        self.requests: list[DeliveryRequest] = []

    async def publish(self, request: DeliveryRequest) -> DeliveryReceipt:
        self.requests.append(request)
        return DeliveryReceipt(
            DeliveryOutcome.PULL_REQUEST_CREATED,
            branch=request.branch,
            commit_sha="e" * 40,
            pr_url="https://github.com/acme/shop-service/pull/7",
            pr_number=7,
            created=True,
        )


class FakeReporter:
    def __init__(self) -> None:
        self.reports: list[tuple[str, str]] = []

    async def report(self, issue_key: str, text: str, *, report_id: str | None = None) -> str:
        self.reports.append((issue_key, text))
        return "POSTED"


@dataclass
class Rig:
    changes: MemoryChanges
    runner: WorkflowRunner
    attempt_id: uuid.UUID
    agent: FakeAgent
    publisher: RecordingPublisher
    reporter: FakeReporter
    sandboxes: FakeSandboxes
    artifacts: ArtifactService
    deps: StepDependencies
    commands: list[list[str]] = field(default_factory=list)
    reader: Any = None  # the baseline reader (a StubReader unless the test passed its own)


async def make_rig(
    tmp_path: Path,
    *,
    profile: dict[str, Any] | None = None,
    delivery: bool = True,
    max_repairs: int = 1,
    approval_mode: str = "manual",
    manual_final_approval: bool = False,
    dependencies: Any = None,
    reader: Any = None,
) -> Rig:
    # The attempt carries the authorised target (as a live-resolved intake stores it) and every
    # step must work from it.
    reader = reader or StubReader()
    version_id = uuid.uuid5(TARGET.repository_id, "profile")
    changes = MemoryChanges()
    request = changes.add_request(
        repository_id=TARGET.repository_id, profile_version_id=version_id, target=TARGET
    )
    attempt = await changes.service(max_repairs=max_repairs).start_attempt(request.id)
    runtime, runner = make_runtime(tmp_path, dependency_root=tmp_path / "deps")
    artifacts = ArtifactService(
        LocalFilesystemArtifactStore(tmp_path / "artifacts", max_artifact_bytes=5_000_000),
        max_artifact_bytes=5_000_000,
        max_attempt_bytes=50_000_000,
    )
    agent, publisher, reporter, sandboxes = (
        FakeAgent(),
        RecordingPublisher(),
        FakeReporter(),
        FakeSandboxes(),
    )
    deps = StepDependencies(
        changes=changes.service(max_repairs=max_repairs),
        profiles=StaticProfiles(version_id, profile or python_profile()),
        baselines=TargetBaselineProvider(BaselineReaders({"github": reader})),
        runtime=runtime,
        sandboxes=sandboxes,
        agent=agent,
        engine=ValidationEngine(runtime),
        artifacts=artifacts,
        jira=FakeJira(),
        publishers=DeliveryPublishers({"github": publisher}),
        reporter=reporter,
        delivery_enabled=delivery,
        pr_create_enabled=delivery,
        max_repairs=max_repairs,
        approval_mode=approval_mode,
        manual_final_approval=manual_final_approval,
        dependencies=dependencies,
    )
    graph_runner = WorkflowRunner(build_graph(CodeChangeSteps(deps), MemorySaver()))
    return Rig(
        changes,
        graph_runner,
        attempt.id,
        agent,
        publisher,
        reporter,
        sandboxes,
        artifacts,
        deps,
        runner.calls,
        reader,
    )


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
