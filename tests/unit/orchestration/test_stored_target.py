"""Single-repository runs work from the authorised target stored on the attempt, never from a
placeholder profile key, the Story text after intake or anything the agent produced.
Access is re-checked by the baseline reader and the publisher; a refusal stops the attempt
safely (terminal, actionable Jira text, no write), a rate limit or outage is retried."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.agents.coding.browser_tools import build_browser_tools
from ai_code_change_agent.agents.coding.prompts import implementation_task, planning_task
from ai_code_change_agent.agents.coding.tools import build_reference_tool, build_search_tool
from ai_code_change_agent.application.delivery.errors import DeliveryError
from ai_code_change_agent.application.errors import ArtifactIntegrityError
from ai_code_change_agent.application.git_providers.baseline import (
    ProviderRepository,
    VerifiedBaseline,
)
from ai_code_change_agent.application.git_providers.delivery import (
    DeliveryOutcome,
    DeliveryReceipt,
    DeliveryRequest,
    DeliveryTarget,
)
from ai_code_change_agent.application.git_providers.ports import RepositoryAccessError
from ai_code_change_agent.application.jira.models import JiraIssue, JiraRichText
from ai_code_change_agent.application.workspaces.errors import BaselineError
from ai_code_change_agent.domain.changes.models import ApprovalDecision, ApprovalGate
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.domain.repositories.templates import BUILTIN_PROFILE_KEY
from ai_code_change_agent.orchestration.steps import CodeChangeSteps, TransientStepError
from ai_code_change_agent.orchestration.transient import transient_cause
from tests.support import workflow
from tests.support.workflow import TARGET, FakeJira, StubReader, make_rig

S = AttemptStatus
TARGET_REPOSITORY = ProviderRepository("github", "424242", "acme", "shop-service", "main")
TARGET_DELIVERY = DeliveryTarget(
    TARGET.repository_id, "github", "424242", "acme", "shop-service", "main"
)


class EditedStoryJira(FakeJira):
    """The Story was edited after authorisation to name another repository."""

    async def get_issue(self, issue_ref: str) -> JiraIssue:
        issue = await super().get_issue(issue_ref)
        text = "Repository: evil/other-service\nRepo: acme/elsewhere\n- greet returns Goodbye"
        return issue.model_copy(update={"description": JiraRichText(text=text)})


class RevocableReader(StubReader):
    """Answers like GitHub once the token's grant for the repository is removed."""

    def __init__(self, *, revoked: bool = False) -> None:
        super().__init__()
        self.revoked = revoked

    async def pin(self, repository: ProviderRepository) -> str:
        if self.revoked:
            raise BaselineError("repository_operation_not_authorized")
        return await super().pin(repository)

    async def read(self, repository: ProviderRepository, commit_sha: str) -> VerifiedBaseline:
        if self.revoked:
            raise BaselineError("repository_operation_not_authorized")
        return await super().read(repository, commit_sha)


class RefusingPublisher:
    """A publisher whose Git host refused a write or rate-limited it."""

    def __init__(self, code: str, operation: str | None = None, *, branch: bool = True) -> None:
        self.code, self.operation, self.branch = code, operation, branch
        self.requests: list[DeliveryRequest] = []

    async def publish(self, request: DeliveryRequest) -> DeliveryReceipt:
        self.requests.append(request)
        return DeliveryReceipt(
            DeliveryOutcome.GITHUB_BRANCH_PUBLISHED
            if self.branch
            else DeliveryOutcome.DELIVERY_FAILED,
            branch=request.branch if self.branch else None,
            failure_code=self.code,
            failure_operation=self.operation,
        )


async def run(rig: Any) -> AttemptStatus:
    await rig.runner.start(rig.attempt_id)
    return AttemptStatus((await rig.deps.changes.get_attempt(rig.attempt_id)).status)


async def test_every_step_uses_the_stored_target_and_nothing_else(tmp_path: Path) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    rig.deps.jira = EditedStoryJira()  # edited after intake: never re-read for the target
    assert await run(rig) is S.COMPLETED
    attempt = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert attempt.target == TARGET and attempt.repository_id == TARGET.repository_id
    # the workspace baseline (pin and every read) and the publish target are the stored target
    assert rig.reader.repositories and set(rig.reader.repositories) == {TARGET_REPOSITORY}
    (request,) = rig.publisher.requests
    assert request.target == TARGET_DELIVERY
    # the agent is told the authorised owner/name (a label), never a profile placeholder
    labels = {story.repository_key for story in rig.agent.stories}
    assert labels == {"acme/shop-service"}
    ((_, text),) = rig.reporter.reports
    assert "Repository: acme/shop-service\n" in text
    assert BUILTIN_PROFILE_KEY not in text and "evil" not in text and "elsewhere" not in text


async def test_an_attempt_without_a_stored_target_fails_closed(tmp_path: Path) -> None:
    """No stored target (no fallback to anything else): the attempt stops before any baseline
    read, with a fixed code, and nothing is published."""
    rig = await make_rig(tmp_path, approval_mode="automatic")
    state = rig.changes.state
    state.attempts[rig.attempt_id] = replace(state.attempts[rig.attempt_id], target=None)
    assert await run(rig) in (S.BLOCKED, S.FAILED)
    attempt = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert attempt.failure_code == "repository_target_missing"
    assert rig.reader.repositories == [] and rig.publisher.requests == []
    assert rig.sandboxes.started == []


async def test_the_agent_and_its_tools_cannot_name_a_repository(tmp_path: Path) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    assert await run(rig) is S.COMPLETED
    story = rig.agent.stories[0]
    for task in (planning_task(story), implementation_task(story, workflow.PLAN)):
        assert "Repository: acme/shop-service at commit" in task
        assert BUILTIN_PROFILE_KEY not in task

    class Hosts:
        allowed_hosts = ("docs.python.org",)

    tools = [
        build_search_tool(Hosts(), max_calls=1),  # type: ignore[arg-type]
        build_reference_tool(Hosts(), max_calls=1),  # type: ignore[arg-type]
        *build_browser_tools(
            object(),  # type: ignore[arg-type]
            target_urls=["https://shop.example.test/"],
            max_calls=1,
            navigation_timeout_ms=1,
            action_timeout_ms=1,
        ),
    ]
    assert tools
    for tool in tools:  # no tool argument can carry a repository, owner, branch or remote
        for arg in tool.args:
            assert not any(
                word in arg.lower() for word in ("repo", "owner", "target", "branch", "remote")
            ), (tool.name, arg)
    # the publish target is built from the attempt, not from the agent's plan or report
    (request,) = rig.publisher.requests
    assert request.target == TARGET_DELIVERY


async def test_a_grant_revoked_before_the_baseline_stops_without_a_workspace(
    tmp_path: Path,
) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic", reader=RevocableReader(revoked=True))
    assert await run(rig) is S.FAILED
    attempt = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert attempt.failure_code == "repository_operation_not_authorized"
    assert rig.sandboxes.started == [] and rig.publisher.requests == [] and rig.agent.stories == []
    ((_, text),) = rig.reporter.reports
    assert "Repository: acme/shop-service\n" in text and BUILTIN_PROFILE_KEY not in text
    assert "repository authorisation stage" in text and "Only select repositories" in text
    assert "Retryable: no, fix the cause first" in text


async def test_a_grant_revoked_before_publishing_reaches_no_publisher(tmp_path: Path) -> None:
    reader = RevocableReader()
    rig = await make_rig(
        tmp_path, approval_mode="automatic", manual_final_approval=True, reader=reader
    )
    assert await run(rig) is S.AWAITING_FINAL_APPROVAL
    attempt = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert attempt.manifest_sha256
    reader.revoked = True  # removed from the token's selected repositories meanwhile
    await rig.deps.changes.decide(
        attempt.id,
        ApprovalGate.FINAL,
        attempt.manifest_sha256,
        ApprovalDecision.APPROVED,
        "cli:operator",
    )
    await rig.runner.resume(rig.attempt_id)
    attempt = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert attempt.status is S.FAILED
    assert attempt.failure_code == "repository_operation_not_authorized"
    assert rig.publisher.requests == []  # no push, no pull request
    ((_, text),) = rig.reporter.reports
    assert "No pull request was created" in text


@pytest.mark.parametrize(
    ("operation", "line"),
    [
        ("pull_requests", "Missing token permission: Pull requests: Read and write"),
        ("contents", "Missing token permission: Contents: Read and write"),
    ],
)
async def test_a_missing_write_permission_is_terminal_and_names_the_permission(
    tmp_path: Path, operation: str, line: str
) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    refusing = RefusingPublisher(
        "github_required_permission_missing", operation, branch=operation == "pull_requests"
    )
    rig.deps.publishers.register("github", refusing)
    assert await run(rig) is S.FAILED  # never continued as if the write had succeeded
    attempt = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert attempt.failure_code == "github_required_permission_missing"
    assert len(refusing.requests) == 1
    ((_, text),) = rig.reporter.reports
    assert line in text and "Repository: acme/shop-service\n" in text
    assert "at the delivery stage" in text and "Retryable: no, fix the cause first" in text


async def test_a_rate_limited_publish_is_retried_not_failed(tmp_path: Path) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    rig.deps.publishers.register("github", RefusingPublisher("github_rate_limited", branch=False))
    with pytest.raises(TransientStepError):
        await run(rig)
    attempt = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert attempt.status is S.DELIVERING and rig.reporter.reports == []


@pytest.mark.parametrize(
    ("error", "retried"),
    [
        (BaselineError("github_rate_limited"), True),
        (DeliveryError("github_unavailable"), True),
        (BaselineError("provider_rate_limited"), True),
        (RepositoryAccessError("github_rate_limited", retryable=True), True),
        (RepositoryAccessError("github_unavailable", retryable=True), True),
        (RepositoryAccessError("github_authentication_failed"), False),
        (RepositoryAccessError("github_access_denied"), False),
        (RepositoryAccessError("github_repository_inaccessible"), False),
        (RepositoryAccessError("github_access_denied", retryable=True), False),
        (BaselineError("repository_operation_not_authorized"), False),
        (DeliveryError("github_required_permission_missing", operation="contents"), False),
        (DeliveryError("github_token_invalid"), False),
        (BaselineError("repository_profile_unsupported"), False),
        (BaselineError("repository_identity_changed"), False),
    ],
)
def test_only_rate_limits_and_outages_of_the_git_host_are_retried(
    error: Exception, retried: bool
) -> None:
    assert (transient_cause(error) is not None) is retried


async def test_a_target_that_is_not_the_attempts_repository_is_refused() -> None:
    from ai_code_change_agent.application.git_providers.baseline import BaselineReaders
    from ai_code_change_agent.application.workspaces.target_baseline import (
        TargetBaselineProvider,
    )

    reader = StubReader()
    provider = TargetBaselineProvider(BaselineReaders({"github": reader}))
    sha = await provider.pin(
        repository_id=TARGET.repository_id, profile_version_id=TARGET.repository_id, target=TARGET
    )
    assert sha == workflow.BASE and reader.repositories == [TARGET_REPOSITORY]
    other = TARGET.__class__(**{**TARGET.__dict__, "provider_repository_id": "1"})
    with pytest.raises(BaselineError, match="target_identity_invalid"):
        await provider.pin(
            repository_id=TARGET.repository_id,
            profile_version_id=TARGET.repository_id,
            target=other,
        )
    unknown = TARGET.__class__(**{**TARGET.__dict__, "provider": "gitlab"})
    with pytest.raises(BaselineError, match="baseline_provider_unavailable"):  # no fallback
        await provider.read(
            repository_id=unknown.repository_id,
            profile_version_id=TARGET.repository_id,
            base_commit_sha=workflow.BASE,
            target=unknown,
        )
    assert reader.repositories == [TARGET_REPOSITORY]


# ---- a branch left behind is named in the Jira comment --------------------------------------


@pytest.mark.parametrize(
    "code",
    ["pull_request_rejected", "repository_operation_not_authorized", "github_token_invalid"],
)
async def test_a_failure_after_the_branch_was_pushed_names_the_branch(
    tmp_path: Path, code: str
) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    refusing = RefusingPublisher(code, branch=True)
    rig.deps.publishers.register("github", refusing)
    assert await run(rig) is S.FAILED
    ((_, text),) = rig.reporter.reports
    branch = refusing.requests[0].branch
    assert f"branch {branch} was pushed and may remain" in text
    assert "delete it or open the pull request by hand" in text
    assert "No pull request was created by this attempt." not in text


async def test_a_branch_pushed_by_an_earlier_delivery_run_is_still_named(tmp_path: Path) -> None:
    """An earlier run pushed the branch and failed transiently; the later run failed before it
    reached the ref (branch=None): the report must name the branch of the earlier result."""
    from ai_code_change_agent.application.artifacts.hashing import canonical_json
    from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
    from ai_code_change_agent.orchestration.steps import DeliveryResultDoc

    rig = await make_rig(tmp_path, approval_mode="automatic")
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    earlier = DeliveryResultDoc(outcome="GITHUB_BRANCH_PUBLISHED", branch="acca/earlier-run")
    await rig.artifacts.put(
        ArtifactScope(att.request_id, att.id), ArtifactKind.DELIVERY_RESULT, canonical_json(earlier)
    )
    rig.deps.publishers.register(
        "github", RefusingPublisher("repository_operation_not_authorized", branch=False)
    )
    assert await run(rig) is S.FAILED
    ((_, text),) = rig.reporter.reports
    assert "branch acca/earlier-run was pushed and may remain" in text
    assert "No pull request was created by this attempt." not in text


async def test_a_failure_before_any_branch_still_says_no_branch_exists(tmp_path: Path) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    rig.deps.publishers.register(
        "github", RefusingPublisher("repository_operation_not_authorized", branch=False)
    )
    assert await run(rig) is S.FAILED
    ((_, text),) = rig.reporter.reports
    assert "No pull request was created by this attempt." in text and "may remain" not in text


async def test_the_minimal_report_also_names_the_branch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def unreadable(self: Any, a: Any) -> str:
        raise ArtifactIntegrityError("artifact_hash_mismatch")

    monkeypatch.setattr(CodeChangeSteps, "_failure_text", unreadable)
    rig = await make_rig(tmp_path, approval_mode="automatic")
    refusing = RefusingPublisher("pull_request_rejected", branch=True)
    rig.deps.publishers.register("github", refusing)
    assert await run(rig) is S.FAILED
    ((_, text),) = rig.reporter.reports
    assert "The detailed report could not be read" in text
    assert f"branch {refusing.requests[0].branch} was pushed and may remain" in text
