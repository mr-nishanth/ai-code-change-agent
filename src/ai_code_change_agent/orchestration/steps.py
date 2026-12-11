"""The workflow steps: application services the graph nodes call. Each step reloads its inputs
from the database and the artifact store, persists its outcome as an attempt transition, and is
safe to call again after a crash (it does nothing when the attempt is past its stage).

Workspaces never outlive a step: a sandbox is started for one phase and destroyed in `finally`.
"""

import asyncio
import hashlib
import re
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Collection, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from ai_code_change_agent.agents.coding.configuration import (
    MultiRepoBrief,
    StoryAttachment,
    StoryAttachmentNote,
    StoryContext,
)
from ai_code_change_agent.agents.coding.schemas import ImplementationPlan, ImplementationReport
from ai_code_change_agent.application.artifacts.errors import (
    ArtifactNotFoundError,
    ArtifactStorageError,
)
from ai_code_change_agent.application.artifacts.hashing import (
    canonical_json,
    load_verified,
    store_model,
)
from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
from ai_code_change_agent.application.artifacts.ports import ScopedArtifacts
from ai_code_change_agent.application.artifacts.redaction import find_secrets
from ai_code_change_agent.application.attachments.report import attachment_report_section
from ai_code_change_agent.application.browser.evidence import BrowserEvidenceContext
from ai_code_change_agent.application.changes.service import CodeChangeService
from ai_code_change_agent.application.delivery.errors import (
    OPERATION_NOT_AUTHORIZED,
    PERMISSION_OPERATIONS,
    REQUIRED_PERMISSION_MISSING,
)
from ai_code_change_agent.application.delivery.manifest import DeliveryManifest
from ai_code_change_agent.application.delivery.naming import commit_message
from ai_code_change_agent.application.delivery.pull_request import (
    build_pull_request,
    tests_not_run_line,
)
from ai_code_change_agent.application.dependencies.ports import DependencyBundle, DependencyPreparer
from ai_code_change_agent.application.dependencies.python import (
    PythonDependencyToolchain,
    inventory_summary,
)
from ai_code_change_agent.application.dependencies.toolchain import DependencyToolchain
from ai_code_change_agent.application.errors import (
    ArtifactIntegrityError,
    WorkflowPreconditionError,
)
from ai_code_change_agent.application.git_providers.baseline import VerifiedBaseline
from ai_code_change_agent.application.git_providers.delivery import (
    BaselineEntry,
    DeliveryOutcome,
    DeliveryPublishers,
    DeliveryRequest,
    DeliveryTarget,
)
from ai_code_change_agent.application.jira.comment_lines import (
    BLOCKED_HINTS,
    NO_EXECUTION_IMAGE,
    PLANNING_BLOCKS,
    blocked_by_validation,
    blocked_notice,
    branch_exists_line,
    clarification_detail,
    evidence_summary,
    safe_line,
    safe_prose,
    shorten,
    validation_detail,
)
from ai_code_change_agent.application.jira.ports import JiraIssueReader
from ai_code_change_agent.application.jira.story import story_of
from ai_code_change_agent.application.jira.task_options import (
    TASK_OPTION_UNRECOGNISED,
    TaskOptionError,
    TaskOptions,
    parse_task_options,
)
from ai_code_change_agent.application.jobs.queue import (
    JobFailedError,
    JobRetryableError,
    current_claim,
)
from ai_code_change_agent.application.repositories.profile_reader import ProfileReader
from ai_code_change_agent.application.revisions.ports import RevisionConflictError
from ai_code_change_agent.application.workspaces.errors import (
    WORKSPACE_LIMIT_HINTS,
    WorkspaceLimitError,
)
from ai_code_change_agent.application.workspaces.models import (
    TreeEntry,
    TreeManifest,
    WorkspaceHandle,
    WorkspaceSpec,
)
from ai_code_change_agent.application.workspaces.paths import (
    is_protected,
    plan_test_path,
    validate_relative_path,
)
from ai_code_change_agent.application.workspaces.target_baseline import TargetBaselineProvider
from ai_code_change_agent.core.logging import bind_log_context, get_logger
from ai_code_change_agent.domain.changes.errors import InvalidTransitionError
from ai_code_change_agent.domain.changes.models import (
    AUTOMATIC_ACTOR,
    REASON_MAX,
    ApprovalDecision,
    ApprovalGate,
    CodeChangeAttempt,
    TaskOption,
)
from ai_code_change_agent.domain.changes.revisions import RevisionStatus
from ai_code_change_agent.domain.changes.states import TERMINAL, AttemptStatus
from ai_code_change_agent.domain.dependencies.inventory import (
    InventoryNotice,
    RepositoryInventory,
    compact_inventory,
)
from ai_code_change_agent.domain.dependencies.manifests import (
    CategorizedDependencies,
    ManifestDiscoveryResult,
)
from ai_code_change_agent.domain.dependencies.policy import (
    DependencyFailureCode,
    DependencyPolicyError,
    DependencyRequest,
    Unobtainable,
    unobtainable,
)
from ai_code_change_agent.domain.repositories.branch import branch_name
from ai_code_change_agent.domain.repositories.command_policy import CommandKind
from ai_code_change_agent.domain.repositories.mapping import (
    MappedRepository,
    RepositoryResolution,
)
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.domain.repositories.toolchains import single_toolchain
from ai_code_change_agent.domain.webhooks.models import PersistenceError
from ai_code_change_agent.orchestration.browser import browser_for_phase, with_browser_targets
from ai_code_change_agent.orchestration.langgraph.ports import (
    GateState,
    StepResult,
    checked_thread_id,
)
from ai_code_change_agent.orchestration.repair import (
    REPAIR_NO_PROGRESS,
    RepairCycle,
    is_actionable,
    no_progress,
    repair_evidence,
    repair_feedback,
)
from ai_code_change_agent.orchestration.transient import GITHUB_TRANSIENT_CODES, transient_cause
from ai_code_change_agent.validation.classification import ReasonCode
from ai_code_change_agent.validation.decision import blocking_reason
from ai_code_change_agent.validation.eligibility import (
    REFUSAL_CODES,
    TESTS_REQUESTED_NOT_RUN,
    VALIDATION_NOT_PASSED,
    delivery_refusals,
)
from ai_code_change_agent.validation.engine import ValidationEngine, ValidationInput
from ai_code_change_agent.validation.git_inspector import (
    changed_paths,
    changeset,
    expected_manifest,
)
from ai_code_change_agent.validation.rules import TAMPER_RISK
from ai_code_change_agent.validation.schemas import (
    ChangesetDocument,
    CheckKind,
    CheckStatus,
    Decision,
    ValidationReport,
)
from ai_code_change_agent.validation.task_options_rules import is_test_path, plan_violations

S = AttemptStatus
_log = get_logger("workflow")


async def tear_down(sandboxes: Any, runtime: Any, handle: Any, sandbox: Any) -> None:
    """Stop the sandbox and destroy the workspace, shielded: a second cancellation (a worker
    shutdown) must not abandon a running container. The workspace goes even if the stop fails."""

    async def steps() -> None:
        try:
            if sandbox is not None:
                await sandboxes.stop(sandbox)
        finally:
            await runtime.destroy(handle)

    task = asyncio.ensure_future(steps())
    _TEARDOWNS.add(task)  # a strong reference: a cancelled caller must not orphan it
    task.add_done_callback(_teardown_done)
    await asyncio.shield(task)


_TEARDOWNS: set[asyncio.Future[None]] = set()


def _teardown_done(task: asyncio.Future[None]) -> None:
    _TEARDOWNS.discard(task)
    if not task.cancelled() and task.exception() is not None:
        _log.error("sandbox_teardown_failed", error=type(task.exception()).__name__)


async def drain_teardowns(wait_seconds: float) -> bool:
    """Wait for teardowns a cancellation cut off from their caller (the worker shutdown calls
    this before the loop closes). False: some did not finish in time (the startup reapers
    remove what is left)."""
    pending = {t for t in _TEARDOWNS if not t.done()}
    if not pending:
        return True
    _, still = await asyncio.wait(pending, timeout=wait_seconds)
    return not still


def _single_repository(resolution: Mapping[str, Any] | None) -> MappedRepository | None:
    """The mapped repository of a single-repository snapshot (never read from the live table)."""
    if resolution is None:
        return None
    repositories = RepositoryResolution.from_document(resolution).repositories
    return repositories[0] if len(repositories) == 1 else None


class SandboxStarter(Protocol):
    async def start(
        self, handle: WorkspaceHandle, work: Path, *, writable: bool, toolchain: str = "python"
    ) -> Any: ...
    async def stop(self, sandbox: Any) -> None: ...


class Runtime(Protocol):  # the parts of DockerWorkspaceRuntime the steps use
    async def create(self, spec: WorkspaceSpec, baseline: Any) -> WorkspaceHandle: ...
    async def manifest(self, handle: WorkspaceHandle, tree: Any = "work") -> TreeManifest: ...
    async def read_file(
        self, handle: WorkspaceHandle, path: str, *, tree: Any = "work", max_bytes: int = 262_144
    ) -> bytes: ...
    async def destroy(self, handle: WorkspaceHandle) -> Any: ...
    async def destroy_attempt_workspaces(self, attempt_id: uuid.UUID) -> int: ...
    def tree_path(self, handle: WorkspaceHandle, tree: Any = "work") -> Path: ...
    def watch(
        self, handle: WorkspaceHandle, sandbox: Any = None
    ) -> AbstractAsyncContextManager[Any]: ...


class Agent(Protocol):
    async def plan(
        self,
        story: StoryContext,
        sandbox: Any,
        *,
        thread_id: str,
        browser: Any = None,
    ) -> ImplementationPlan: ...
    async def implement(
        self,
        story: StoryContext,
        plan: ImplementationPlan,
        sandbox: Any,
        *,
        thread_id: str,
        feedback: str | None = None,
        browser: Any = None,
    ) -> ImplementationReport: ...


class Reporter(Protocol):
    async def report(self, issue_key: str, text: str, *, report_id: str | None = None) -> Any: ...


class DependencyLockDoc(BaseModel):
    key: str
    lock_sha256: str
    packages: list[dict[str, Any]]
    sources: list[str] = Field(default_factory=list)
    categories: dict[str, list[str]] = Field(default_factory=dict)


class SerializedDependencyRequest(BaseModel):
    name: str
    specifiers: list[str] = Field(default_factory=list)
    extras: list[str] = Field(default_factory=list)
    hashes: list[str] = Field(default_factory=list)

    def to_request(self) -> DependencyRequest:
        return DependencyRequest(
            name=self.name,
            specifiers=tuple(self.specifiers),
            extras=tuple(self.extras),
            hashes=tuple(self.hashes),
        )

    @classmethod
    def from_request(cls, req: DependencyRequest) -> "SerializedDependencyRequest":
        return cls(
            name=req.name,
            specifiers=list(req.specifiers),
            extras=list(req.extras),
            hashes=list(req.hashes),
        )


# The repository inventory is informational: it is stored cut to this size, never refused.
MAX_STORED_INVENTORY_CHARS = 64_000


class RepositoryDependenciesDoc(BaseModel):
    source_kind: Literal["uv.lock", "pyproject.toml", "requirements.txt", "none"] = "none"
    sources: list[str] = Field(default_factory=list)
    requires_python: str | None = None
    runtime: list[SerializedDependencyRequest] = Field(default_factory=list)
    test_dev: list[SerializedDependencyRequest] = Field(default_factory=list)
    optional: dict[str, list[SerializedDependencyRequest]] = Field(default_factory=dict)
    build_system: list[str] = Field(default_factory=list)
    provisioned: list[SerializedDependencyRequest] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)  # fixed selection warning codes
    inventory: RepositoryInventory = Field(default_factory=RepositoryInventory)

    @classmethod
    def from_result(cls, res: ManifestDiscoveryResult) -> "RepositoryDependenciesDoc":
        return cls(
            source_kind=res.source_kind,
            sources=list(res.sources),
            requires_python=res.requires_python,
            runtime=[SerializedDependencyRequest.from_request(r) for r in res.categories.runtime],
            test_dev=[SerializedDependencyRequest.from_request(r) for r in res.categories.test_dev],
            optional={
                k: [SerializedDependencyRequest.from_request(r) for r in v]
                for k, v in res.categories.optional.items()
            },
            build_system=list(res.build_system),
            provisioned=[SerializedDependencyRequest.from_request(r) for r in res.provisioned],
            warnings=list(res.warnings),
            inventory=_storable_inventory(res.inventory),
        )

    def to_result(self) -> ManifestDiscoveryResult:
        return ManifestDiscoveryResult(
            source_kind=self.source_kind,
            sources=tuple(self.sources),
            requires_python=self.requires_python,
            categories=CategorizedDependencies(
                runtime=tuple(r.to_request() for r in self.runtime),
                test_dev=tuple(r.to_request() for r in self.test_dev),
                optional={k: tuple(r.to_request() for r in v) for k, v in self.optional.items()},
            ),
            build_system=tuple(self.build_system),
            provisioned=tuple(r.to_request() for r in self.provisioned),
            warnings=tuple(self.warnings),
            inventory=self.inventory,
        )


def _storable_inventory(inventory: RepositoryInventory) -> RepositoryInventory:
    """The inventory as it is stored: bounded, and withheld whole should the artifact scanner
    see a secret in it (the artifact is refuse-on-secret: it must never fail an attempt)."""
    compacted = compact_inventory(inventory, MAX_STORED_INVENTORY_CHARS)
    probe = canonical_json(RepositoryDependenciesDoc(inventory=compacted))
    if find_secrets(probe.decode("ascii")):
        _log.warning("repository_inventory_withheld")
        return RepositoryInventory(warnings=(InventoryNotice("inventory_withheld"),))
    return compacted


def _discovery_summary(found: ManifestDiscoveryResult) -> dict[str, Any]:
    """Counts and fixed codes only, for the one log line of a discovery."""
    return {
        "source_kind": found.source_kind,
        "provisioned": len(found.provisioned),
        **inventory_summary(found.inventory, found.warnings),
    }


class DependencyUnavailableDoc(BaseModel):
    dependency: Unobtainable


class AutomaticDecisionDoc(BaseModel):
    gate: str
    decision: str
    artifact_sha256: str
    reasons: list[str]


class JiraReportDoc(BaseModel):
    status: str
    outcome: str


# Codes of transient infrastructure failures (Git host or network), never code defects.
INFRA_CODES = frozenset(
    {"provider_unavailable", "rate_limited", "provider_rate_limited", "provider_timeout"}
)
# Validation could not run the checks at all (Docker gone, a container that never started, an
# execution image missing, the sandbox or workspace runtime failing): the attempt ends BLOCKED
# validation_infrastructure_unavailable, never spent on a repair run. A command timeout is
# deliberately absent: it is the profile's per-command budget, most often exceeded by the change
# itself (a hang, or a call blocking under --network none), so it stays a repairable failure.
VALIDATION_INFRA_CODES = INFRA_CODES | {
    "docker_unavailable",
    "container_start_failed",
    "execution_image_missing",
    "execution_image_outdated",  # the image predates platform test result capture
    "workspace_runtime_failed",
    "sandbox_start_failed",
}
VALIDATION_INFRASTRUCTURE_UNAVAILABLE = "validation_infrastructure_unavailable"
EXECUTION_IMAGE_OUTDATED = "execution_image_outdated"
_CLASSIFICATION_CODES = frozenset(c.value for c in ReasonCode)
VALIDATION_COMMAND_NOT_FOUND = "validation_command_not_found"
# A policy failure of dependency preparation (domain.dependencies.policy, `dependency_*`) at any
# working phase ends the attempt BLOCKED: the repository cannot be prepared offline, nothing the
# change did. A temporary cause is still a job retry first (transient.py), as before.
DEPENDENCY_PREFIX = "dependency_"
_TRANSIENT = (  # failure codes of a temporary cause (the comment names an operator's check)
    "timeout",
    "unavailable",
    "rate_limited",
    "agent_error",
    "agent_output",
    "connection",
    "outcome",
)
_NEW_STORY = (
    "This attempt has ended and this issue will not start another, even if it is edited or "
    "moved; once the cause is resolved, file a new issue"
)
_FIX_FIRST = "no, fix the cause first. " + _NEW_STORY
# Rate-limit codes of the GitHub adapters: a job that ran out of retries on one of them ends the
# attempt with GITHUB_RATE_LIMITED (dead_jobs.AttemptRecovery), so the report says so.
GITHUB_RATE_LIMITED = "github_rate_limited"
RATE_LIMIT_CODES = frozenset({GITHUB_RATE_LIMITED, "provider_rate_limited"})
GITHUB_REQUEST_BUDGET_EXCEEDED = "github_request_budget_exceeded"
# Dependency preparation failures with a known operator remedy (execution/docker/dependencies.py).
_CODE_ADVICE = {
    "attachments_exceed_request_limit": (
        "no, fix the cause first: the issue's attachments make the model request larger than the "
        "provider accepts; remove or shrink attachments (or lower "
        "JIRA_ATTACHMENT_MAX_TOTAL_BYTES). " + _NEW_STORY
    ),
    "dependency_tls_certificate_error": (
        "no, fix the cause first: the package index certificate is not trusted (TLS inspection); "
        "set CORPORATE_CA_FILE to the corporate root PEM. " + _NEW_STORY
    ),
    "dependency_network_error": (
        "no, fix the cause first: the package index was not reachable; check the proxy and "
        "network. " + _NEW_STORY
    ),
    "dependency_manifest_conflict": (
        "no, fix the cause first: the repository has both uv.lock and poetry.lock while "
        "pyproject.toml configures Poetry; keep the lockfile of the package manager the "
        "repository uses and remove the other. " + _NEW_STORY
    ),
}
_OPERATOR_REVALIDATE = (
    "no, an operator must check the worker version and re-run the issue on a current worker: a "
    "validation report without verified platform test evidence bound to this attempt (one written "
    "before evidence capture, or altered) is never deliverable. " + _NEW_STORY
)
_CODE_ADVICE.update(
    {
        "execution_image_outdated": (
            "no, fix the cause first: the execution image predates platform test result capture; "
            "an operator must rebuild it (make image-build) and point WORKSPACE_IMAGE at it. "
            + _NEW_STORY
        ),
        "baseline_collection_failed": (
            "no, fix the cause first: the platform's baseline test collection did not complete (a "
            "timeout, the container or a workspace limit); an operator should check the worker "
            "host and the profile's test timeout. " + _NEW_STORY
        ),
        **dict.fromkeys(REFUSAL_CODES - {VALIDATION_NOT_PASSED}, _OPERATOR_REVALIDATE),
        TASK_OPTION_UNRECOGNISED: (
            "no, fix the cause first: correct the issue's task-options field (only the listed "
            "options are accepted). " + _NEW_STORY
        ),
        TESTS_REQUESTED_NOT_RUN: _OPERATOR_REVALIDATE,
    }
)
# Git host refusals after the Story's repository was authorised (terminal; retrying cannot help).
_PAT = "ACCA's GitHub token (APP_GITHUB_TOKEN)"
_CODE_ADVICE.update(
    {
        REQUIRED_PERMISSION_MISSING: (
            f"no, fix the cause first: GitHub refused a write because {_PAT} lacks the permission "
            "named above for this repository; give the token access to this repository with that "
            "permission (write access is never probed with a test branch or pull request). "
            + _NEW_STORY
        ),
        OPERATION_NOT_AUTHORIZED: (
            f"no, fix the cause first: GitHub no longer lets {_PAT} access this repository (the "
            "grant was removed, the token revoked or the repository deleted); give the token "
            "access to this repository again (fine-grained: add it under 'Only select "
            "repositories'). " + _NEW_STORY
        ),
        "github_token_invalid": (
            f"no, fix the cause first: GitHub rejected {_PAT} (expired, revoked or mistyped); an "
            "operator must issue a new token. " + _NEW_STORY
        ),
        "github_credential_invalid": (
            f"no, fix the cause first: GitHub rejected {_PAT} (expired, revoked or mistyped); an "
            "operator must issue a new token. " + _NEW_STORY
        ),
        "github_not_configured": (
            "no, fix the cause first: ACCA has no GitHub token; an operator must set "
            "APP_GITHUB_TOKEN. " + _NEW_STORY
        ),
        "github_push_permission_missing": (
            "no, fix the cause first: GitHub reports no write permission on this repository for "
            "the token's user; give the token access to this repository with write permission. "
            + _NEW_STORY
        ),
        "repository_identity_changed": (
            "no, fix the cause first: the repository was renamed, transferred or replaced after "
            "it was authorised; ACCA never follows it to another name. " + _NEW_STORY
        ),
        "repository_archived": (
            "no, fix the cause first: the repository was archived after it was authorised; "
            "unarchive it. " + _NEW_STORY
        ),
        "repository_disabled": (
            "no, fix the cause first: GitHub disabled the repository after it was authorised. "
            + _NEW_STORY
        ),
        "repository_empty": (
            "no, fix the cause first: the repository is empty (no commit on its default branch); "
            "push an initial commit. " + _NEW_STORY
        ),
        "github_access_denied": (
            f"no, fix the cause first: GitHub refused {_PAT} for this repository; when the "
            "organisation enforces SAML single sign-on or approves fine-grained tokens, an "
            "organisation owner must approve the token (or its owner authorise it for SSO). "
            + _NEW_STORY
        ),
        "repository_not_accessible": (
            f"no, fix the cause first: the repository is gone or not granted to {_PAT}. "
            + _NEW_STORY
        ),
        GITHUB_RATE_LIMITED: (
            f"not automatically: GitHub's API rate limit for {_PAT} stayed exhausted through every "
            "automatic retry (JOB_MAX_ATTEMPTS). The primary limit resets within an hour of being "
            "reached (GitHub's x-ratelimit-reset); fewer concurrent issues, or a lower "
            "GITHUB_MAX_REQUESTS_PER_JOB, keep the token within its quota. " + _NEW_STORY
        ),
        GITHUB_REQUEST_BUDGET_EXCEEDED: (
            "no, an operator must check why this job sent so many GitHub requests "
            "(GITHUB_MAX_REQUESTS_PER_JOB) before raising the limit. " + _NEW_STORY
        ),
        "provider_response_unexpected": (
            "no, an operator must check the network path to api.github.com: GitHub (or a proxy) "
            "answered with a response ACCA cannot use (an unexpected status, an HTML page or a "
            "truncated or changed body). " + _NEW_STORY
        ),
        **{
            code: f"no, fix the cause first: {hint}. " + _NEW_STORY
            for code, hint in WORKSPACE_LIMIT_HINTS.items()
        },
        REPAIR_NO_PROGRESS: (
            "no, the agent's correction produced the same change and the same validation failure "
            "again, so further repair cycles would repeat it; fix the cause first (the issue's "
            "requirements, the repository profile or the tests). " + _NEW_STORY
        ),
        "agent_tool_call_limit": (
            "no, the agent used its tool-call budget for one phase run "
            "(AGENT_MAX_TOOL_CALLS_PER_RUN) without finishing; an operator must check why before "
            "raising it. " + _NEW_STORY
        ),
        "agent_recursion_limit": (
            "no, the agent reached its step limit for one phase run (DEEP_AGENT_RECURSION_LIMIT) "
            "without finishing; an operator must check why before raising it. " + _NEW_STORY
        ),
        "profile_toolchain_missing": (
            "no, the repository profile names no toolchain, so no execution image can run it; an "
            "operator must fix the profile. " + _NEW_STORY
        ),
    }
)

_PERMISSION_LINES = {
    "contents": (
        "Missing token permission: Contents: Read and write (writing the branch and commit)"
    ),
    "pull_requests": (
        "Missing token permission: Pull requests: Read and write (opening the draft pull request)"
    ),
}
# A dead job ended the attempt (dead_jobs.DEAD_JOB_CODE): its automatic retries ran out.
JOB_ATTEMPTS_EXHAUSTED = "job_attempts_exhausted"
_EXHAUSTED_ADVICE = (
    "not automatically; its automatic retries were exhausted on a temporary cause. An operator "
    "should check the services it depends on (GitHub, Jira, the model provider, AWS). " + _NEW_STORY
)
PR_HEAD_CHANGED = "pr_head_changed"  # a revision found the pull request moved (ADR-022)
BRANCH_CONFLICT = "branch_conflict"  # the delivery branch name is taken by other commits
# a revision attempt that ended before any agent ran gave its reservation back (ADR-022)
SLOT_UNUSED_LINE = "No revision slot was used."
# a revision attempt without the comment/pull request re-check wired never runs or pushes
REVISION_CHECK_UNAVAILABLE = "revision_check_unavailable"
# a revision whose tests cannot run, on a pull request whose body says they passed
REVISION_TESTS_NOT_RUNNABLE = "revision_tests_not_runnable"
IMPLEMENTATION_BLOCKED = "implementation_blocked"  # the agent reported blocked and changed nothing
DELIVERY_UNKNOWN = "delivery_outcome_unknown"  # a dead job left the attempt in DELIVERING
FAILURE_REPORT_UNSAVED = "failure_report_unsaved"
_STAGES = (
    ("github_required_permission", "delivery"),
    ("github", "repository access"),
    ("dependency", "dependency preparation"),
    ("agent", "agent"),
    ("validation", "validation"),
    ("repair", "validation"),
    ("delivery", "delivery"),
    ("publish", "delivery"),
    ("repository", "repository authorisation"),
    ("story", "planning"),
)


class DeliveryOutcomeUnknownError(JobRetryableError):
    """The publisher could not tell whether its writes reached the Git host (a write timeout, a
    transport error or a 5xx on a POST, or an unreadable re-read). The attempt stays DELIVERING and
    the job is retried: the graph re-enters `deliver` from its last checkpoint and the publisher
    re-reads the branch and pull request before any write, so the retry reconciles. When the job's
    attempts run out its dead-job hook ends the attempt FAILED with `delivery_outcome_unknown`
    (`AttemptRecovery.end_attempt`), which is reported once."""

    def __init__(self) -> None:
        super().__init__(DELIVERY_UNKNOWN)


class FailureReportError(JobRetryableError):
    """The failure report of a terminal attempt could not be built or stored. Nothing else would
    ever deliver it, so the job (or the dead-job hook, which is then listed again) runs once more;
    the report is keyed by the attempt, so a re-run never posts twice."""

    def __init__(self) -> None:
        super().__init__(FAILURE_REPORT_UNSAVED)


class TransientStepError(JobRetryableError):
    """A step failed for a temporary infrastructure cause (`orchestration.transient`): the attempt
    keeps its status and the job is retried with backoff; the graph re-enters the step from its
    last checkpoint. A step's writes before the failure are safe to repeat (artifacts are new
    immutable objects, the latest wins; plan and manifest are re-recorded while their status
    holds; the publisher reconciles the branch and pull request before any write). Rate-limit
    hints (`retry_after_seconds`) are passed on to the worker's backoff."""

    def __init__(self, code: str, *, retry_after_seconds: float | None = None) -> None:
        super().__init__(code[:64])
        self.retry_after_seconds = retry_after_seconds


class DeliveryResultDoc(BaseModel):
    outcome: str
    # The pull request's branch and head commit after a successful delivery (ADR-022; additive):
    # the durable pointer is on the attempt, these let a dead-job recovery restore it.
    pr_branch: str | None = None
    pr_head_sha: str | None = None
    pr_url: str | None = None
    pr_number: int | None = None
    created: bool | None = None  # the PR: created by this run (True) or an existing one reused
    commit_sha: str | None = None
    failure_code: str | None = None
    failure_operation: str | None = None  # "contents" / "pull_requests" for a missing permission
    branch: str | None = None  # the branch that exists on the host after a failed delivery


@dataclass
class StepDependencies:
    changes: CodeChangeService
    profiles: ProfileReader
    baselines: TargetBaselineProvider
    runtime: Runtime
    sandboxes: SandboxStarter
    agent: Agent
    engine: ValidationEngine
    artifacts: ScopedArtifacts
    jira: JiraIssueReader
    publishers: DeliveryPublishers
    reporter: Reporter
    max_repairs: int = 1  # AGENT_MAX_REPAIR_CYCLES - 1: repair cycles after the first one
    toolchains: frozenset[str] = frozenset({"python"})  # families with an execution image
    max_changed_file_bytes: int = 1024 * 1024
    dependencies: DependencyPreparer | None = None
    # toolchain family -> dependency handling (composition derives it from its adapter mapping);
    # None: the Python toolchain over `dependencies`, max_dependency_packages and the index URL
    dependency_toolchains: Mapping[str, DependencyToolchain] | None = None
    approval_mode: str = "manual"  # composition passes WORKFLOW_APPROVAL_MODE (default automatic)
    # Staging/production with GitHub configured: FINAL ignores policy:automatic, PLAN unchanged.
    manual_final_approval: bool = False
    max_dependency_packages: int = 60
    dependency_index_url: str = "https://pypi.org/simple"  # the only index a manifest may name
    multirepo: Any = None  # Coordinator: child context and parent-level Jira reporting
    infra_retry_delays: tuple[float, ...] = (2.0, 8.0)  # transient Git host failures
    attachments: Any = None  # AttachmentCollector: validated Story attachments for the agent
    # RevisionStore (ADR-022): the review feedback of a revision attempt and its record's status.
    revisions: Any = None
    max_review_revisions: int = 3  # AGENT_MAX_REVIEW_REVISIONS, named in the revision report
    # ReviseHandler.precheck: re-checks a revision's comment author and pull request state right
    # before its push (a gate may have held it for days); returns a refusal code or None.
    revision_check: Any = None
    browser: Any = None  # BrowserProvider (S2138): None = browser disabled, never started
    branch_format: str | None = None  # GIT_BRANCH_FORMAT; None: the default branch names


def dependency_preparation(profile: RepositoryProfile, toolchains: frozenset[str]) -> str | None:
    """None when the sandbox can run this repository offline; otherwise the BLOCKED reason.
    Network access is never enabled to work around it."""
    if single_toolchain(profile, toolchains) is None:  # exactly one, with an execution adapter
        return NO_EXECUTION_IMAGE
    if any(c.network != "none" or c.kind is CommandKind.INSTALL for c in profile.commands):
        return "dependency_preparation_requires_network"
    return None


def needs_packages(options: Collection[TaskOption] | None) -> bool:
    """Whether the attempt needs the repository's packages: only to run tests. Without "Add
    tests" the changed files are only compiled and the browser opens an already running website,
    so no dependency is discovered, downloaded, mounted or required."""
    return TaskOption.ADD_TESTS in (options or ())


# A token starts at a boundary (never inside ../x, .github/x, /abs/x, a\x or ~/x, so an unsafe
# path is dropped whole, not read from its tail); only an explicit leading ./ is stripped.
_PATH_TOKEN = re.compile(
    r"(?<![\w./~\\-])(?:\./)?([A-Za-z0-9_][A-Za-z0-9_./-]*\.[A-Za-z0-9]{1,10})"
)
# Whole verb forms that ask for a change, third person included ("Updates src/a.py"); word
# boundaries keep fixture and address out.
_CHANGE_WORDS = re.compile(
    r"\b(?:updat(?:e|es|ed|ing)|modif(?:y|ies|ied|ying)|chang(?:e|es|ed|ing)|edit(?:s|ed|ing)?"
    r"|extend(?:s|ed|ing)?|adjust(?:s|ed|ing)?|fix(?:es|ed|ing)?|add(?:s|ed|ing)?"
    r"|refactor(?:s|ed|ing)?|rewr(?:ite|ites|itten|iting|ote)|replac(?:e|es|ed|ing)"
    r"|renam(?:e|es|ed|ing)|amend(?:s|ed|ing)?|cover(?:s|ed|ing)?|creat(?:e|es|ed|ing))\b",
    re.IGNORECASE,
)
# Any of these makes the item ambiguous, so it adds nothing (a missed file only fails validation).
_NEGATION = re.compile(
    r"\b(?:no|not|never|without|unchanged|untouched|avoid(?:s|ed|ing)?|keep(?:s|ing)?|kept"
    r"|preserv(?:e|es|ed|ing)|leav(?:e|es|ing)|remain(?:s|ed|ing)?|stay(?:s|ed|ing)?|as[- ]is"
    r"|read[- ]only|do not|must not|should not)\b|n't\b",
    re.IGNORECASE,
)
_NEW_TEST_FILE = re.compile(r"(?:[\w.-]+/)*(?:test_[\w.-]*|[\w.-]*_test)\.py")
_TEST_MODULE = re.compile(r"(?:[\w.-]+/)*(?:test_[\w.-]*|[\w.-]*_test|conftest)\.py")


def complete_plan_scope(
    plan: ImplementationPlan, existing: frozenset[str], *, tests_frozen: bool = False
) -> ImplementationPlan:
    """Deterministic plan consistency at plan acceptance: a file the plan itself says must change
    but leaves out of `changes` is added to them, so the approved scope matches the plan's own
    words (independent validation enforces `changes` and exact `tests` entries only). Sources:
    paths in `findings`, `todo` and `tests` items that say the file changes (a whole change verb
    and no negation). Only safe, unprotected paths; an existing file is modified (from `tests`
    only a test module or conftest.py), a new file only when `tests` names a test module; never a
    deletion. tests_frozen (no "Add tests" task option): never adds a test file, whatever the
    plan's words. The policy gate and validation then treat the added entries like any other."""
    planned = {c.path for c in plan.changes} | set(plan.tests)
    added: list[dict[str, str]] = []

    def add(path: str, operation: str, field: str) -> None:
        if tests_frozen and is_test_path(path):
            return
        if path not in planned and len(plan.changes) + len(added) < 100:
            planned.add(path)
            purpose = f"added by the platform: the plan's {field} names this file as changing"
            added.append({"path": path, "operation": operation, "purpose": purpose})

    def paths(text: str) -> list[str]:
        found = []
        for token in _PATH_TOKEN.findall(text):
            try:
                path = validate_relative_path(token.rstrip("."))
            except Exception:  # noqa: S112 - not a repository path
                continue
            if not is_protected(path):
                found.append(path)
        return found

    def asks_change(item: str) -> bool:
        return bool(_CHANGE_WORDS.search(item)) and not _NEGATION.search(item)

    for field in ("findings", "todo"):
        for item in getattr(plan, field):
            if asks_change(item):
                for path in paths(item):
                    if path in existing:
                        add(path, "modify", field)
    for item in plan.tests:  # an entry that starts with a test-module path plans that file
        lead = plan_test_path(item)
        if lead and lead != item.strip() and _TEST_MODULE.fullmatch(lead):
            if lead in existing:
                add(lead, "modify", "tests")
            elif _NEW_TEST_FILE.fullmatch(lead):
                add(lead, "create", "tests")
    for item in filter(asks_change, plan.tests):
        for path in paths(item):
            if path in existing:
                if _TEST_MODULE.fullmatch(path):
                    add(path, "modify", "tests")
            elif _NEW_TEST_FILE.fullmatch(path):
                add(path, "create", "tests")
    if not added:
        return plan
    data = plan.model_dump()
    data["changes"] = [*data["changes"], *added]
    return ImplementationPlan.model_validate(data)


def _code(exc: BaseException) -> str:
    code = getattr(exc, "code", None)
    return str(code) if isinstance(code, str) and code else type(exc).__name__.lower()[:64]


def _transient_code(exc: BaseException, cause: BaseException) -> str:
    """The job's failure code for a temporary step failure: the error's fixed code, or for a
    DynamoDB error (which has none) its AWS error code, e.g. `persistence:ThrottlingException`."""
    if isinstance(cause, PersistenceError) and not isinstance(getattr(exc, "code", None), str):
        return f"persistence:{(cause.aws_code or 'unknown')[:48]}"
    return _code(exc)


class CodeChangeSteps:
    def __init__(self, deps: StepDependencies) -> None:
        self._d = deps

    # ----- helpers ---------------------------------------------------------------------------
    @staticmethod
    def _scope(a: CodeChangeAttempt) -> ArtifactScope:
        return ArtifactScope(a.request_id, a.id)

    async def _attempt(self, attempt_id: uuid.UUID) -> CodeChangeAttempt:
        bind_log_context(attempt_id=str(attempt_id))  # every later line of this job carries it
        return await self._d.changes.get_attempt(attempt_id)

    async def _fail(self, attempt_id: uuid.UUID, code: str) -> StepResult:
        """End the attempt FAILED with `code`; a dependency policy code ends it BLOCKED."""
        if code.startswith(DEPENDENCY_PREFIX):
            return await self._block(attempt_id, code)
        return await self._end(attempt_id, S.FAILED, code)

    async def _block(self, attempt_id: uuid.UUID, code: str) -> StepResult:
        """End the attempt BLOCKED with `code`: it could not be prepared or validated, which is
        never a verdict on the change. No repair cycle; repair count and evidence unchanged."""
        return await self._end(attempt_id, S.BLOCKED, code)

    async def _end(self, attempt_id: uuid.UUID, target: S, code: str) -> StepResult:
        try:
            a = await self._d.changes.transition(attempt_id, target, failure_code=code[:64])
        except InvalidTransitionError:
            a = await self._attempt(attempt_id)
            if target is S.BLOCKED and not a.terminal:  # BLOCKED is not open from this state
                return await self._end(attempt_id, S.FAILED, code)
        _log.warning(
            "attempt_blocked" if target is S.BLOCKED else "attempt_failed",
            attempt_id=str(attempt_id),
            code=code,
        )
        return StepResult(a.status.value, failure_code=code)

    async def _fail_unless_transient(self, attempt_id: uuid.UUID, exc: Exception) -> StepResult:
        """A step's catch-all: a retryable error propagates (the job is retried), as does a
        temporary infrastructure failure, as `TransientStepError`; anything else fails the
        attempt with the error's fixed code, as before."""
        if isinstance(exc, JobRetryableError):
            # Deliberate: a step that raises a retryable error (an unknown delivery outcome, or
            # one of these) asks for a job retry, never for a FAILED attempt; a new retryable
            # error raised inside a step is retried too, so raise it only for a temporary cause.
            raise exc
        cause = transient_cause(exc)
        if cause is None:
            return await self._fail(attempt_id, _code(exc))
        code = _transient_code(exc, cause)
        _log.warning("step_transient_failure", attempt_id=str(attempt_id), code=code)
        hint = getattr(cause, "retry_after_seconds", None)
        raise TransientStepError(
            code, retry_after_seconds=hint if isinstance(hint, int | float) else None
        ) from exc

    async def _agent_thread(self, attempt_id: uuid.UUID, thread_id: str) -> str:
        """The checked thread id of a new agent run, indexed under the attempt (L3). Best effort:
        the pipeline never reads the index, so a failure is logged, never fatal."""
        thread_id = checked_thread_id(thread_id)
        try:
            await self._d.changes.record_agent_thread(attempt_id, thread_id)
        except Exception as exc:
            _log.warning("agent_thread_not_indexed", attempt_id=str(attempt_id), code=_code(exc))
        return thread_id

    async def _record_usage(self, attempt_id: uuid.UUID, thread_id: str) -> None:
        """Add the finished (or failed) phase run's model and tool calls to the attempt's durable
        counters. Best effort, like the thread index: a lost count never fails a phase whose
        work is done (the run's cost is in the usage ledger either way)."""
        usage_of = getattr(self._d.agent, "run_usage", None)
        usage = usage_of(thread_id) if callable(usage_of) else None
        if usage is None or (usage.model_calls == 0 and usage.tool_calls == 0):
            return
        try:
            await self._d.changes.record_agent_usage(
                attempt_id, usage.model_calls, usage.tool_calls
            )
        except Exception as exc:
            _log.warning("agent_usage_not_recorded", attempt_id=str(attempt_id), code=_code(exc))

    async def _previous_summary(self, a: CodeChangeAttempt) -> str | None:
        """The agent's own summary of the cycle that just failed validation (best effort)."""
        try:
            latest = await self._latest_optional(a, ArtifactKind.IMPLEMENTATION_REPORT)
            if latest is None:
                return None
            report = await load_verified(
                self._d.artifacts, self._scope(a), latest[0], latest[1], ImplementationReport
            )
        except Exception as exc:
            _log.warning("previous_summary_unavailable", attempt_id=str(a.id), code=_code(exc))
            return None
        return report.summary

    def _evidence(self, a: CodeChangeAttempt, story: StoryContext) -> BrowserEvidenceContext:
        """Where this phase run's browser screenshots are stored: this attempt's artifacts."""
        return BrowserEvidenceContext(self._scope(a), story.issue_key, "")

    async def _task_options(self, a: CodeChangeAttempt, issue: Any, record: bool) -> TaskOptions:
        """The attempt's task options: its snapshot when recorded (never Jira again); else, at
        the first agent run (`record`: planning), parsed from the Story's options field and
        recorded once. Raises TaskOptionError for an unknown value. An attempt from before
        snapshots, past planning, has none (its plan ran without options)."""
        if a.task_options is not None or not record:
            return TaskOptions.of_snapshot(a.task_options)
        options = parse_task_options(issue)
        await self._d.changes.record_task_options(a.id, options.codes)
        return options

    async def _story(self, a: CodeChangeAttempt, *, record_options: bool = False) -> StoryContext:
        request = await self._d.changes.get_request(a.request_id)
        issue = await self._d.jira.get_issue(request.jira_issue_key)
        story = story_of(issue)
        options = await self._task_options(a, issue, record_options)
        attachments: tuple[StoryAttachment, ...] = ()
        unavailable: tuple[StoryAttachmentNote, ...] = ()
        if self._d.attachments is not None:
            bundle = await self._d.attachments.collect(issue, self._scope(a))
            attachments = tuple(
                StoryAttachment(i.attachment_id, i.name, i.mime_type, i.size, i.sha256, i.content)
                for i in bundle.inputs
            )
            unavailable = tuple(
                StoryAttachmentNote(n.attachment_id, n.name, n.mime_type, n.reason)
                for n in bundle.notes
            )
        profile = await self._d.profiles.get(a.profile_version_id)
        assert a.base_commit_sha is not None  # noqa: S101 - pinned before planning
        feedback = await self._review_feedback(a)
        brief = None
        if self._d.multirepo is not None:
            ctx = await self._d.multirepo.context_for(a.id)
            if ctx is not None:
                brief = MultiRepoBrief(
                    role=ctx.role,
                    responsibility=ctx.responsibility,
                    downstream=ctx.downstream,
                    upstream_contracts=tuple(
                        (c.repository_key, c.sha256, c.text) for c in ctx.upstream_contracts
                    ),
                    unvalidated_upstreams=tuple(
                        c.repository_key for c in ctx.upstream_contracts if not c.validated
                    ),
                    sibling_parts=ctx.sibling_parts,
                )
        mapped = _single_repository(request.resolution) if brief is None else None
        return with_browser_targets(
            StoryContext(
                issue_key=request.jira_issue_key,  # regex-validated, unlike the key Jira returned
                summary=story.summary,
                description=story.description,
                acceptance_criteria=story.acceptance_criteria,
                environment=story.environment,
                repository_role=mapped.role if mapped else None,
                repository_description=mapped.description if mapped else None,
                # the authorised target's canonical owner/name (a label only: the agent cannot
                # choose or change the repository); the profile key without a stored target
                repository_key=a.target.full_name if a.target else profile.repository_key,
                base_commit_sha=a.base_commit_sha,
                validation_commands=tuple(" ".join(c.argv) for c in profile.commands),
                multi_repo=brief,
                attachments=attachments,
                unavailable_attachments=unavailable,
                on_attachments_rejected=self._attachment_rejection_recorder(a)
                if attachments
                else None,
                review_feedback=feedback,
                revision_number=a.revision_number,
                task_options=options.codes,
            ),
            self._d.browser,
        )

    async def _review_feedback(self, a: CodeChangeAttempt) -> str | None:
        """A revision attempt's review feedback: the authoritative comment text the revision
        handler stored on the revision record (untrusted data). None for any other attempt."""
        if a.revision_id is None:
            return None
        store = self._d.revisions
        revision = await store.get(a.request_id, a.revision_id) if store is not None else None
        if revision is None or not revision.feedback:
            raise WorkflowPreconditionError("revision_feedback_missing")
        return str(revision.feedback)

    async def _revision_status(self, a: CodeChangeAttempt, status: RevisionStatus) -> None:
        """Mirror a revision attempt's progress on its revision record (idempotent, conditional).
        Best effort: the revision handler re-syncs the final status from the attempt."""
        if a.revision_id is None or self._d.revisions is None:
            return
        try:
            await self._d.revisions.transition(a.request_id, a.revision_id, status)
        except RevisionConflictError as exc:
            current = exc.current.value if exc.current else None
            _log.info("revision_status_unchanged", attempt_id=str(a.id), status=status.value,
                      current=current)  # fmt: skip
        except Exception as exc:
            _log.warning("revision_status_not_recorded", attempt_id=str(a.id),
                         status=status.value, code=_code(exc))  # fmt: skip

    async def _revision_final(self, a: CodeChangeAttempt) -> None:
        """End a terminal revision attempt's record (best effort, like `_revision_status`; the
        revision handler re-syncs it). A reservation no agent used is released first; when the
        release fails the record is left non-terminal, so a later sync releases and ends it."""
        if a.revision_id is None or not a.terminal or self._d.revisions is None:
            return
        try:
            await end_revision_record(self._d.revisions, a)
        except RevisionConflictError as exc:
            current = exc.current.value if exc.current else None
            _log.info("revision_status_unchanged", attempt_id=str(a.id),
                      status=revision_outcome(a).value, current=current)  # fmt: skip
        except Exception as exc:
            _log.warning("revision_status_not_recorded", attempt_id=str(a.id),
                         status=revision_outcome(a).value, code=_code(exc))  # fmt: skip

    async def _revision_agent_start(self, a: CodeChangeAttempt) -> None:
        """Immediately before every agent run of a revision attempt (ADR-022): re-check the
        comment and the pull request (`revision_check`), then consume the revision's slot
        (`start_slot`). A refusal ends the attempt with its code before any model call; a
        temporary Jira/GitHub failure retries the job; a lost reservation never starts the
        agent. Any other attempt: no-op."""
        if a.revision_id is None:
            return
        if self._d.revision_check is None:  # never run a revision unchecked: fail closed
            raise WorkflowPreconditionError(REVISION_CHECK_UNAVAILABLE)
        try:
            refused = await self._d.revision_check(a)
        except JobFailedError as exc:
            raise WorkflowPreconditionError(exc.code) from None
        if refused:
            _log.warning("revision_agent_refused", attempt_id=str(a.id), code=refused)
            raise WorkflowPreconditionError(refused)
        store = self._d.revisions
        if store is None or not await store.start_slot(a.request_id, a.revision_id):
            raise WorkflowPreconditionError("revision_reservation_lost")

    def _attachment_rejection_recorder(
        self, a: CodeChangeAttempt
    ) -> Callable[[tuple[StoryAttachment, ...]], Awaitable[None]] | None:
        """Moves attachments the model provider refused into the manifest's skipped notes, so the
        delivered Jira report names them (the report reads only the manifest)."""
        collector = self._d.attachments
        if collector is None:
            return None
        scope = self._scope(a)

        async def record(dropped: tuple[StoryAttachment, ...]) -> None:
            await collector.record_rejected(scope, (d.attachment_id for d in dropped))

        return record

    @asynccontextmanager
    async def _workspace(
        self, a: CodeChangeAttempt, *, writable: bool, dependency_dir: str | None = None
    ) -> AsyncIterator[Any]:
        assert a.base_commit_sha is not None  # noqa: S101
        source = await self._d.baselines.baseline_for(  # the authorised target, re-checked live
            repository_id=a.repository_id,
            base_commit_sha=a.base_commit_sha,
            target=a.target,
        )
        spec = WorkspaceSpec(
            a.request_id,
            a.id,
            a.repository_id,
            a.profile_version_id,
            a.base_commit_sha,
            dependency_dir,
        )
        await self._d.runtime.destroy_attempt_workspaces(a.id)  # crash recovery (same attempt)
        handle = await self._d.runtime.create(spec, source)
        profile = await self._d.profiles.get(a.profile_version_id)
        if not profile.toolchains:  # never a silent default execution image
            raise WorkflowPreconditionError("profile_toolchain_missing")
        toolchain = single_toolchain(profile, self._d.toolchains)
        if toolchain is None:  # prepare blocked it; never another toolchain's image
            raise WorkflowPreconditionError(NO_EXECUTION_IMAGE)
        sandbox = None
        try:
            sandbox = await self._d.sandboxes.start(
                handle,
                self._d.runtime.tree_path(handle, "work"),
                writable=writable,
                toolchain=toolchain,  # the Python execution image
            )
            # The workspace limits are monitored for the sandbox's whole life; a breach kills its
            # containers and aborts the phase running under `monitor.guard`.
            async with self._d.runtime.watch(handle, sandbox) as monitor:
                yield handle, sandbox, monitor
        finally:
            await tear_down(self._d.sandboxes, self._d.runtime, handle, sandbox)

    async def _latest_optional(
        self, a: CodeChangeAttempt, kind: ArtifactKind
    ) -> tuple[str, str] | None:
        metas = [m for m in await self._d.artifacts.list(self._scope(a)) if m.kind is kind]
        if not metas:
            return None
        latest = max(metas, key=lambda m: (m.created_at, m.id))
        return latest.id, latest.sha256

    async def _latest(self, a: CodeChangeAttempt, kind: ArtifactKind) -> tuple[str, str]:
        latest = await self._latest_optional(a, kind)
        if latest is None:
            raise InvalidTransitionError(f"{kind.value}_missing")
        return latest

    async def _unobtainable(self, a: CodeChangeAttempt) -> Unobtainable | None:
        """Recorded once planning or implementation found the attempt's packages cannot be
        obtained; from then on it never prepares them and runs no test."""
        latest = await self._latest_optional(a, ArtifactKind.DEPENDENCY_UNAVAILABLE)
        if latest is None:
            return None
        doc = await load_verified(
            self._d.artifacts, self._scope(a), latest[0], latest[1], DependencyUnavailableDoc
        )
        return doc.dependency

    async def _record_unobtainable(
        self,
        a: CodeChangeAttempt,
        error: DependencyPolicyError,
        declared: Collection[str] = (),
    ) -> Unobtainable:
        """Record an allow-listed failure (`unobtainable`); any other is raised again. A package
        the index does not have is tolerated only when the repository declares it (`declared`): a
        name only the plan asks for may be invented or injected."""
        found = unobtainable(error)
        if found is None or (found.absent and found.package not in declared):
            raise error
        _log.warning(
            "tests_not_run_dependencies_unobtainable",
            attempt_id=str(a.id),
            code=found.code,
            package=found.package,
        )
        await store_model(
            self._d.artifacts,
            self._scope(a),
            ArtifactKind.DEPENDENCY_UNAVAILABLE,
            DependencyUnavailableDoc(dependency=found),
        )
        return found

    async def _discovered(self, a: CodeChangeAttempt) -> ManifestDiscoveryResult:
        latest = await self._latest_optional(a, ArtifactKind.REPOSITORY_DEPENDENCIES)
        if latest is None or not needs_packages(a.task_options):
            return ManifestDiscoveryResult()
        doc = await load_verified(
            self._d.artifacts, self._scope(a), latest[0], latest[1], RepositoryDependenciesDoc
        )
        return doc.to_result()

    # ----- steps -----------------------------------------------------------------------------
    async def prepare(self, attempt_id: uuid.UUID) -> StepResult:
        a = await self._attempt(attempt_id)
        if a.status is S.PENDING:
            a = await self._d.changes.transition(attempt_id, S.PREPARING)
        if a.status is not S.PREPARING:
            return StepResult(a.status.value)
        try:
            profile = await self._d.profiles.get(a.profile_version_id)
            blocked = dependency_preparation(profile, self._d.toolchains)
            if blocked:
                a = await self._d.changes.transition(attempt_id, S.BLOCKED, failure_code=blocked)
                return StepResult(a.status.value, failure_code=blocked)
            if a.base_commit_sha is None:
                sha = await self._d.baselines.pin(
                    repository_id=a.repository_id,
                    target=a.target,
                )
                await self._d.changes.pin_baseline(attempt_id, sha)
            a = await self._d.changes.transition(attempt_id, S.PLANNING)
            return StepResult(a.status.value)
        except Exception as exc:
            return await self._fail_unless_transient(attempt_id, exc)

    async def plan(self, attempt_id: uuid.UUID) -> StepResult:
        a = await self._attempt(attempt_id)
        if a.status is not S.PLANNING:
            return StepResult(a.status.value)
        try:
            try:  # the task options are snapshotted here, before the first agent run
                story = await self._story(a, record_options=True)
            except TaskOptionError as exc:
                return await self._block(attempt_id, exc.code)
            async with self._workspace(a, writable=False) as (handle, sandbox, monitor):
                baseline_tree = self._d.runtime.tree_path(handle, "baseline")
                needed = needs_packages(story.task_options)
                discovered = ManifestDiscoveryResult()
                missing = await self._unobtainable(a) if needed else None
                if needed and missing is None:
                    toolchain = await self._dependency_toolchain(a)
                    try:
                        discovered = await toolchain.discover(baseline_tree)
                    except DependencyPolicyError as exc:
                        missing = await self._record_unobtainable(a, exc)
                    else:
                        _log.info(
                            "repository_dependencies_discovered", **_discovery_summary(discovered)
                        )
                if missing is not None:
                    story = replace(story, packages_unavailable=missing.text())
                if discovered.provisioned:
                    story = replace(
                        story,
                        repository_dependencies=tuple(
                            r.requirement() for r in discovered.provisioned
                        ),
                    )
                # one fresh browser session for this run, only for a Story naming a website
                async with browser_for_phase(self._d.browser, story, self._evidence(a, story)) as (
                    run_story,
                    browser,
                ):
                    await self._revision_agent_start(a)
                    thread_id = await self._agent_thread(  # fresh per run
                        a.id, f"attempt:{a.id}:planning:{uuid.uuid4().hex[:8]}"
                    )
                    try:
                        plan = await monitor.guard(
                            self._d.agent.plan(
                                run_story, sandbox, thread_id=thread_id, browser=browser
                            )
                        )
                    finally:
                        await self._record_usage(a.id, thread_id)
                breach = monitor.breach or getattr(sandbox, "breach", None)
                if breach is not None:  # never a successful plan after a breach
                    raise breach.error()
                if not plan.needs_clarification:
                    baseline = await self._d.runtime.manifest(handle, "baseline")
                    frozen = TaskOption.ADD_TESTS not in story.task_options
                    plan = complete_plan_scope(plan, baseline.paths, tests_frozen=frozen)
            if needed:
                await store_model(
                    self._d.artifacts,
                    self._scope(a),
                    ArtifactKind.REPOSITORY_DEPENDENCIES,
                    RepositoryDependenciesDoc.from_result(discovered),
                )
            stored = await store_model(
                self._d.artifacts, self._scope(a), ArtifactKind.IMPLEMENTATION_PLAN, plan
            )
            if plan.needs_clarification:  # never approved or implemented, in either mode
                return await self._fail(attempt_id, "story_needs_clarification")
            await self._d.changes.record_plan(attempt_id, stored.ref, stored.sha256)
            a = await self._d.changes.transition(attempt_id, S.AWAITING_PLAN_APPROVAL)
            return StepResult(a.status.value)
        except Exception as exc:
            return await self._fail_unless_transient(attempt_id, exc)

    async def gate(self, attempt_id: uuid.UUID, gate: str) -> GateState:
        a = await self._attempt(attempt_id)
        if a.status is S.REJECTED:
            return GateState.REJECTED
        approval = a.valid_approval(ApprovalGate(gate), await self._d.changes.approvals(attempt_id))
        if approval is not None and not self._automatic_final_blocked(gate, approval.actor):
            return GateState.APPROVED
        if a.status in TERMINAL:
            return GateState.REJECTED
        waiting = S.AWAITING_PLAN_APPROVAL if gate == "PLAN" else S.AWAITING_FINAL_APPROVAL
        if (
            self._d.approval_mode == "automatic"
            and a.status is waiting
            and not (gate == "FINAL" and self._d.manual_final_approval)
        ):
            return await self._decide_automatically(a, ApprovalGate(gate))
        return GateState.PENDING

    def _automatic_final_blocked(self, gate: str, actor: str) -> bool:
        """A policy:automatic FINAL decision does not open a pull request when delivery
        outside development/test requires a person."""
        return gate == "FINAL" and self._d.manual_final_approval and actor == AUTOMATIC_ACTOR

    async def _final_publish_blocked(self, a: CodeChangeAttempt) -> bool:
        if not self._d.manual_final_approval:
            return False
        approval = a.valid_approval(ApprovalGate.FINAL, await self._d.changes.approvals(a.id))
        return approval is None or approval.actor == AUTOMATIC_ACTOR

    async def _decide_automatically(self, a: CodeChangeAttempt, gate: ApprovalGate) -> GateState:
        """Deterministic policy instead of a person: the decision is recorded exactly like an
        operator's (bound to the artifact hash, actor policy:automatic) with its reasons."""
        artifact = a.plan_sha256 if gate is ApprovalGate.PLAN else a.manifest_sha256
        assert artifact is not None  # noqa: S101 - set before the attempt waits at this gate
        reasons = await (
            self._plan_policy(a) if gate is ApprovalGate.PLAN else self._final_policy(a)
        )
        decision = ApprovalDecision.REJECTED if reasons else ApprovalDecision.APPROVED
        await store_model(
            self._d.artifacts,
            self._scope(a),
            ArtifactKind.AUTOMATIC_DECISION,
            AutomaticDecisionDoc(
                gate=gate.value, decision=decision.value, artifact_sha256=artifact, reasons=reasons
            ),
        )
        await self._d.changes.decide(a.id, gate, artifact, decision, AUTOMATIC_ACTOR)
        _log.info("automatic_decision", attempt_id=str(a.id), gate=gate.value, reasons=reasons)
        return GateState.REJECTED if reasons else GateState.APPROVED

    async def _plan_policy(self, a: CodeChangeAttempt) -> list[str]:
        assert a.plan_ref and a.plan_sha256  # noqa: S101
        plan = await load_verified(
            self._d.artifacts, self._scope(a), a.plan_ref, a.plan_sha256, ImplementationPlan
        )
        discovered = await self._discovered(a)
        profile = await self._d.profiles.get(a.profile_version_id)
        reasons: list[str] = []
        try:
            self._toolchain_of(profile).merge(discovered, plan.dependencies)
        except DependencyPolicyError as exc:
            reasons.append(exc.code)
        if len(plan.changes) > profile.limits.max_files_changed:
            reasons.append("plan_exceeds_changed_file_limit")
        for change in plan.changes:
            try:
                path = validate_relative_path(change.path)
            except Exception:
                reasons.append("plan_path_invalid")
                continue
            if is_protected(path):
                reasons.append(f"plan_touches_protected_path:{path[:120]}")
        options = TaskOptions.of_snapshot(a.task_options)
        if options.add_tests and not any(c.kind is CommandKind.TEST for c in profile.commands):
            reasons.append("profile_defines_no_test_command")
        planned = ((c.path, c.operation) for c in plan.changes)
        for violation in plan_violations(options, planned):  # test files stay untouched
            reasons.append(f"plan_violates_task_option:{violation.path[:120]}")
        return reasons

    async def _final_policy(self, a: CodeChangeAttempt) -> list[str]:
        assert a.manifest_ref and a.manifest_sha256  # noqa: S101
        scope = self._scope(a)
        manifest = await load_verified(
            self._d.artifacts, scope, a.manifest_ref, a.manifest_sha256, DeliveryManifest
        )
        report = await load_verified(
            self._d.artifacts,
            scope,
            manifest.validation_report_ref,
            manifest.validation_report_sha256,
            ValidationReport,
        )
        reasons: list[str] = []
        # a report that ran no test (NOT_VALIDATED) is judged by the eligibility branch alone
        if not report.passed and not report.tests_not_run:
            reasons.append("independent_validation_not_passed")
        if manifest.plan_sha256 != a.plan_sha256:
            reasons.append("manifest_plan_mismatch")
        tests = [c for c in report.commands if c.kind == "test"]
        # every test command executed and passed: its outcome, not only its exit status (a run
        # that exited 0 but executed nothing is BLOCKED no_tests_executed)
        executed = tests and all(c.outcome is CheckStatus.PASSED for c in tests)
        if not report.tests_not_run and not executed:
            reasons.append("tests_not_executed_and_passed")
        doc = await load_verified(
            self._d.artifacts, scope, manifest.changeset_ref, manifest.changeset_sha256,
            ChangesetDocument,
        )  # fmt: skip
        refusals = delivery_refusals(
            report,
            attempt_id=a.id,
            changes=doc.changes(),
            base_commit_sha=manifest.base_commit_sha,
            profile=await self._d.profiles.get(a.profile_version_id),
            task_options=TaskOptions.of_snapshot(a.task_options),
        )
        reasons += [r for r in refusals if r != VALIDATION_NOT_PASSED]  # already stated above
        return reasons

    async def _bundle(
        self, a: CodeChangeAttempt, plan: ImplementationPlan, discovered: ManifestDiscoveryResult
    ) -> DependencyBundle | None:
        if not needs_packages(a.task_options):
            return None
        toolchain = await self._dependency_toolchain(a)
        return await toolchain.bundle(toolchain.merge(discovered, plan.dependencies))

    async def _dependency_toolchain(self, a: CodeChangeAttempt) -> DependencyToolchain:
        return self._toolchain_of(await self._d.profiles.get(a.profile_version_id))

    def _toolchain_of(self, profile: RepositoryProfile) -> DependencyToolchain:
        """The dependency toolchain of the profile's toolchain (prepare BLOCKED any other)."""
        toolchains = self._d.dependency_toolchains
        if toolchains is None:
            toolchains = {
                "python": PythonDependencyToolchain(
                    max_packages=self._d.max_dependency_packages,
                    index_url=self._d.dependency_index_url,
                    preparer=self._d.dependencies,
                )
            }
        family = single_toolchain(profile, toolchains)
        found = toolchains.get(family) if family is not None else None
        if found is None:  # never another toolchain's dependency handling
            raise WorkflowPreconditionError(NO_EXECUTION_IMAGE)
        return found

    async def implement(self, attempt_id: uuid.UUID, feedback: str | None) -> StepResult:
        a = await self._attempt(attempt_id)
        if a.status is S.AWAITING_PLAN_APPROVAL:
            a = await self._d.changes.transition(attempt_id, S.IMPLEMENTING)  # re-checks approval
        if a.status is not S.IMPLEMENTING:
            return StepResult(a.status.value)
        await self._revision_status(a, RevisionStatus.REVISION_RUNNING)
        try:
            assert a.plan_ref and a.plan_sha256 and a.base_commit_sha  # noqa: S101
            plan = await load_verified(
                self._d.artifacts, self._scope(a), a.plan_ref, a.plan_sha256, ImplementationPlan
            )
            discovered = await self._discovered(a)
            story = await self._story(a)
            missing = await self._unobtainable(a)
            bundle = None
            if missing is None:
                try:
                    bundle = await self._bundle(a, plan, discovered)
                except DependencyPolicyError as exc:
                    # never after an earlier cycle worked with a bundle
                    if await self._latest_optional(a, ArtifactKind.DEPENDENCY_LOCK) is not None:
                        raise
                    declared = {r.name for r in discovered.provisioned}
                    missing = await self._record_unobtainable(a, exc, declared)
            if missing is not None:
                story = replace(story, packages_unavailable=missing.text())
            if bundle is not None:
                await store_model(
                    self._d.artifacts,
                    self._scope(a),
                    ArtifactKind.DEPENDENCY_LOCK,
                    DependencyLockDoc(
                        key=bundle.key,
                        lock_sha256=bundle.lock_sha256,
                        packages=[p.__dict__ for p in bundle.packages],
                        sources=list(discovered.sources),
                        categories={
                            "runtime": [r.requirement() for r in discovered.categories.runtime],
                            "test_dev": [r.requirement() for r in discovered.categories.test_dev],
                            "plan": list(plan.dependencies),
                        },
                    ),
                )
            elif (
                needs_packages(a.task_options)
                and missing is None
                and await self._latest_optional(a, ArtifactKind.DEPENDENCY_LOCK) is not None
            ):
                raise DependencyPolicyError(DependencyFailureCode.BUNDLE_CHANGED)
            async with self._workspace(
                a, writable=True, dependency_dir=bundle.site_dir if bundle else None
            ) as (handle, sandbox, monitor):
                async with browser_for_phase(self._d.browser, story, self._evidence(a, story)) as (
                    run_story,
                    browser,
                ):
                    await self._revision_agent_start(a)
                    thread_id = await self._agent_thread(  # a re-run starts clean
                        a.id,
                        f"attempt:{a.id}:implementation:{a.repair_count}:{uuid.uuid4().hex[:8]}",
                    )
                    try:
                        report = await monitor.guard(
                            self._d.agent.implement(
                                run_story,
                                plan,
                                sandbox,
                                feedback=feedback,
                                thread_id=thread_id,
                                browser=browser,
                            )
                        )
                    finally:
                        await self._record_usage(a.id, thread_id)
                breach = monitor.breach or getattr(sandbox, "breach", None)
                if breach is not None:  # never a successful phase after a breach
                    raise breach.error()
                if sandbox.disk_limit_exceeded:
                    raise WorkspaceLimitError
                ops = changed_paths(
                    await self._d.runtime.manifest(handle, "baseline"),
                    await self._d.runtime.manifest(handle, "work"),
                )
                contents = {
                    p: await self._d.runtime.read_file(
                        handle, p, tree="work", max_bytes=self._d.max_changed_file_bytes
                    )
                    for p, op in ops.items()
                    if op.value != "delete"
                }
                changes = changeset(ops, contents)
            if report.outcome == "blocked" and not changes:
                # the agent says it could not do the work and nothing changed: no validation run;
                # its summary is kept so the failure report can state why
                await store_model(
                    self._d.artifacts,
                    self._scope(a),
                    ArtifactKind.IMPLEMENTATION_REPORT,
                    report,
                )
                return await self._fail(attempt_id, IMPLEMENTATION_BLOCKED)
            scope = self._scope(a)
            await store_model(self._d.artifacts, scope, ArtifactKind.IMPLEMENTATION_REPORT, report)
            await store_model(
                self._d.artifacts,
                scope,
                ArtifactKind.CHANGESET,
                ChangesetDocument.of(a.base_commit_sha, changes),
            )
            a = await self._d.changes.transition(attempt_id, S.VALIDATING)
            return StepResult(a.status.value)
        except Exception as exc:
            return await self._fail_unless_transient(attempt_id, exc)

    async def validate(self, attempt_id: uuid.UUID) -> StepResult:
        a = await self._attempt(attempt_id)
        if a.status is not S.VALIDATING:
            return StepResult(a.status.value)
        await self._revision_status(a, RevisionStatus.REVISION_VALIDATING)
        try:
            assert a.plan_ref and a.plan_sha256 and a.base_commit_sha  # noqa: S101
            scope = self._scope(a)
            plan = await load_verified(
                self._d.artifacts, scope, a.plan_ref, a.plan_sha256, ImplementationPlan
            )
            cs_ref, cs_sha = await self._latest(a, ArtifactKind.CHANGESET)
            doc = await load_verified(self._d.artifacts, scope, cs_ref, cs_sha, ChangesetDocument)
            changes = doc.changes()
            profile = await self._d.profiles.get(a.profile_version_id)
            commit = a.base_commit_sha
            options = TaskOptions.of_snapshot(a.task_options)  # never Jira again
            discovered = await self._discovered(a)
            missing = await self._unobtainable(a)
            # the same verified bundle as implementation (cache hit)
            bundle = None if missing else await self._bundle(a, plan, discovered)
            if bundle is not None:  # validation must use exactly what the agent worked with
                lock_ref, lock_sha = await self._latest(a, ArtifactKind.DEPENDENCY_LOCK)
                used = await load_verified(
                    self._d.artifacts, scope, lock_ref, lock_sha, DependencyLockDoc
                )
                if used.lock_sha256 != bundle.lock_sha256:
                    raise DependencyPolicyError(DependencyFailureCode.BUNDLE_CHANGED)
            elif (
                needs_packages(a.task_options)
                and missing is None
                and await self._latest_optional(a, ArtifactKind.DEPENDENCY_LOCK) is not None
            ):
                raise DependencyPolicyError(DependencyFailureCode.BUNDLE_CHANGED)

            async def fresh_baseline() -> Any:
                # Transient Git host failures (5xx, 429, timeouts) are retried with backoff here,
                # so they never reach the agent as a "code defect" (no repair run is spent).
                for delay in (*self._d.infra_retry_delays, None):
                    try:
                        return await self._d.baselines.baseline_for(
                            repository_id=a.repository_id,
                            base_commit_sha=commit,
                            target=a.target,
                        )
                    except Exception as exc:
                        if delay is None or _code(exc) not in INFRA_CODES:
                            raise
                        _log.warning(
                            "validation_baseline_retry", attempt_id=str(a.id), code=_code(exc)
                        )
                        await asyncio.sleep(delay)
                raise AssertionError("unreachable")  # pragma: no cover

            # crash recovery: a validation run of this attempt that died left its workspace behind
            await self._d.runtime.destroy_attempt_workspaces(a.id)
            report = await self._d.engine.validate(
                ValidationInput(
                    request_id=a.request_id,
                    attempt_id=a.id,
                    repository_id=a.repository_id,
                    profile_version_id=a.profile_version_id,
                    base_commit_sha=commit,
                    profile=profile,
                    plan=plan,
                    changes=changes,
                    baseline=fresh_baseline,
                    validation_policy=profile.validation_policy,
                    dependency_dir=bundle.site_dir if bundle else None,
                    task_options=options,
                    unobtainable=missing,
                )
            )
            stored = await store_model(
                self._d.artifacts, scope, ArtifactKind.VALIDATION_REPORT, report
            )
            if not report.passed and not report.tests_not_run:
                return await self._not_passed(a, report, cs_sha)
            if a.is_revision and report.unobtainable and await self._pull_request_tested(a):
                return await self._block(a.id, REVISION_TESTS_NOT_RUNNABLE)
            claim = current_claim()
            refusals = delivery_refusals(  # without tests: the explicit no-tests branch
                report,
                attempt_id=a.id,
                changes=changes,
                base_commit_sha=commit,
                profile=profile,
                job_id=str(claim.job_id) if claim else None,
                task_options=options,
            )
            if refusals:  # the engine's own report must be deliverable before any manifest
                _log.error(
                    "validation_report_not_deliverable", attempt_id=str(a.id), codes=refusals
                )
                return await self._block(a.id, refusals[0])
            manifest = await self._manifest(
                a, cs_ref, cs_sha, stored.ref, stored.sha256, changes, not report.tests_not_run
            )
            m = await store_model(
                self._d.artifacts, scope, ArtifactKind.DELIVERY_MANIFEST, manifest
            )
            await self._d.changes.record_manifest(attempt_id, m.ref, m.sha256)
            a = await self._d.changes.transition(attempt_id, S.AWAITING_FINAL_APPROVAL)
            return StepResult(a.status.value)
        except Exception as exc:
            return await self._fail_unless_transient(attempt_id, exc)

    async def _pull_request_tested(self, a: CodeChangeAttempt) -> bool:
        """Whether the attempt that opened a revision's pull request, and so wrote its body,
        passed its tests. True when that cannot be established (fail closed)."""
        first = a
        while first.parent_attempt_id is not None:
            first = await self._attempt(first.parent_attempt_id)
        if not (first.manifest_ref and first.manifest_sha256):
            return True
        scope = self._scope(first)
        manifest = await load_verified(
            self._d.artifacts, scope, first.manifest_ref, first.manifest_sha256, DeliveryManifest
        )
        report = await load_verified(
            self._d.artifacts,
            scope,
            manifest.validation_report_ref,
            manifest.validation_report_sha256,
            ValidationReport,
        )
        return report.passed

    async def _not_passed(
        self, a: CodeChangeAttempt, report: ValidationReport, changeset_sha256: str
    ) -> StepResult:
        """Route a report that did not pass. Validation that could not prove anything ends the
        attempt BLOCKED with a reason code: no repair run, the repair count and evidence untouched,
        no manifest. Only a FAILED report reaches the bounded repair loop.

        Precedence: a tamper risk (a person must review the change, whatever else failed); a
        BLOCKED source-coverage check (no passing test imports a changed source file, or the change
        has a technology the platform cannot validate: not repaired, even when lint failed); a stale
        execution image (its own code: rebuilding is the remedy, not waiting); then, as before,
        infrastructure (in a mandatory check's detail
        or reason code, or a command's runtime reason) wins over a command that failed in the
        same run, so no repair is spent on broken Docker; then a workspace limit (a command's
        reason, or a BLOCKED check such as low host disk when the fresh workspace was created);
        then a missing executable; then any other BLOCKED decision with its first blocking reason
        code. Static findings never co-occur with these (the engine skips every command when a
        static check fails)."""
        checks = [
            c
            for c in report.checks
            if c.mandatory and c.status in (CheckStatus.FAILED, CheckStatus.BLOCKED)
        ]
        blocked = {c.reason_code for c in checks if c.status is CheckStatus.BLOCKED}
        reasons = {c.reason for c in report.commands if c.reason}
        details = {c.detail or "" for c in checks} | {c.reason_code or "" for c in checks}
        if TAMPER_RISK in blocked:  # a person must review it: never a repair cycle first (F7)
            return await self._block(a.id, TAMPER_RISK)
        coverage = next(
            (
                c.reason_code
                for c in checks
                if c.kind is CheckKind.SOURCE_COVERAGE and c.status is CheckStatus.BLOCKED
            ),
            None,
        )
        if coverage:  # untested source or an unvalidatable technology: never a repair cycle
            return await self._block(a.id, coverage)
        if EXECUTION_IMAGE_OUTDATED in details | reasons:  # permanent until rebuilt (F8)
            return await self._block(a.id, EXECUTION_IMAGE_OUTDATED)
        if details & VALIDATION_INFRA_CODES or reasons & VALIDATION_INFRA_CODES:
            return await self._block(a.id, VALIDATION_INFRASTRUCTURE_UNAVAILABLE)
        limit = next((c for c in WORKSPACE_LIMIT_HINTS if c in reasons | blocked), None)
        if limit is not None:  # the run was stopped, not judged
            return await self._block(a.id, limit)
        if "command_not_found" in reasons:  # the agent cannot install tools in the sandbox
            return await self._block(a.id, VALIDATION_COMMAND_NOT_FOUND)
        if report.decision is Decision.BLOCKED:
            return await self._block(a.id, blocking_reason(report.checks))
        return await self._repair_or_fail(a, report, changeset_sha256)

    async def _repair_or_fail(
        self, a: CodeChangeAttempt, report: ValidationReport, changeset_sha256: str
    ) -> StepResult:
        """A code failure: another implementation cycle with repair feedback while the budget
        (AGENT_MAX_REPAIR_CYCLES, the first cycle included) lasts and the agent makes progress;
        otherwise FAILED. Never a pass: the attempt only reaches the final gate through a passed
        validation report."""
        if not is_actionable(report):
            # nothing the agent could act on (no failed check, no failed command): no cycle
            return await self._fail(a.id, "validation_failed")
        if a.repair_count >= self._d.max_repairs:
            _log.warning("repair_budget_exhausted", attempt_id=str(a.id), cycles=a.repair_count + 1)
            return await self._fail(a.id, "validation_failed")
        cycle = RepairCycle(failed_cycle=a.repair_count + 1, max_cycles=self._d.max_repairs + 1)
        evidence = repair_evidence(report, changeset_sha256, cycle)
        if no_progress(
            a.repair_fingerprint, a.repair_changeset_sha256, evidence.fingerprint, changeset_sha256
        ):
            # the repair produced the same changeset and the same failure: another cycle would
            # repeat it (no blind loop)
            _log.warning(
                REPAIR_NO_PROGRESS,
                attempt_id=str(a.id),
                cycle=cycle.failed_cycle,
                fingerprint=evidence.fingerprint[:16],
            )
            return await self._fail(a.id, REPAIR_NO_PROGRESS)
        feedback = repair_feedback(
            report,
            cycle,
            previous_summary=await self._previous_summary(a),
            previous_fingerprint=a.repair_fingerprint,
        )
        a = await self._d.changes.transition(a.id, S.IMPLEMENTING, repair=evidence)
        _log.info(
            "repair_cycle_started",
            attempt_id=str(a.id),
            cycle=cycle.next_cycle,
            max_cycles=cycle.max_cycles,
            fingerprint=evidence.fingerprint[:16],
            note=evidence.note,
        )
        return StepResult(a.status.value, feedback=feedback)

    async def _manifest(
        self,
        a: CodeChangeAttempt,
        cs_ref: str,
        cs_sha: str,
        report_ref: str,
        report_sha: str,
        changes: Any,
        tests_run: bool,
    ) -> DeliveryManifest:
        assert a.base_commit_sha and a.plan_sha256  # noqa: S101
        request = await self._d.changes.get_request(a.request_id)
        baseline = await self._d.baselines.read(
            repository_id=a.repository_id,
            base_commit_sha=a.base_commit_sha,
            target=a.target,
        )
        result_hash = expected_manifest(_tree(baseline), changes).tree_hash
        return DeliveryManifest(
            issue_key=request.jira_issue_key,
            request_id=str(a.request_id),
            attempt_id=str(a.id),
            attempt_number=a.number,
            repository_id=str(a.repository_id),
            base_commit_sha=a.base_commit_sha,
            plan_sha256=a.plan_sha256,
            changeset_ref=cs_ref,
            changeset_sha256=cs_sha,
            validation_report_ref=report_ref,
            validation_report_sha256=report_sha,
            result_tree_hash=result_hash,
            # a revision adds its commit to the pull request's own branch (ADR-022)
            branch=a.pr_branch
            if a.is_revision and a.pr_branch
            else branch_name(
                request.jira_issue_key,
                a.id,
                a.number,
                cs_sha,
                branch_format=self._d.branch_format,
            ),
            commit_message=commit_message(
                issue_key=request.jira_issue_key,
                attempt_number=a.number,
                base_commit_sha=a.base_commit_sha,
                plan_sha256=a.plan_sha256,
                changeset_sha256=cs_sha,
                validation_report_sha256=report_sha,
                revision_number=a.revision_number,
                tests_run=tests_run,
            ),
            commit_time=datetime.now(UTC).replace(microsecond=0),
        )

    async def deliver(self, attempt_id: uuid.UUID) -> StepResult:
        a = await self._attempt(attempt_id)
        if a.status is S.AWAITING_FINAL_APPROVAL:
            if await self._final_publish_blocked(a):
                return StepResult(a.status.value)  # no GitHub write until a person approves
            a = await self._d.changes.transition(attempt_id, S.DELIVERING)  # re-checks approval
        if a.status is not S.DELIVERING:
            return StepResult(a.status.value)
        if await self._final_publish_blocked(a):
            return await self._fail(attempt_id, "manual_final_approval_required")
        try:
            return await self._publish(a)
        except DeliveryOutcomeUnknownError:
            raise  # the job is retried; the attempt stays DELIVERING
        except Exception as exc:
            return await self._fail_unless_transient(attempt_id, exc)

    async def _publish(self, a: CodeChangeAttempt) -> StepResult:
        assert a.manifest_ref and a.manifest_sha256  # noqa: S101
        scope = self._scope(a)
        manifest = await load_verified(
            self._d.artifacts, scope, a.manifest_ref, a.manifest_sha256, DeliveryManifest
        )
        report = await load_verified(
            self._d.artifacts,
            scope,
            manifest.validation_report_ref,
            manifest.validation_report_sha256,
            ValidationReport,
        )
        if not (report.passed or report.tests_not_run):
            # Delivery only from a passed report, whatever approved the manifest (a revision
            # builds no pull request body, so nothing else would check it): no GitHub write.
            return await self._fail(a.id, "validation_not_passed")
        doc = await load_verified(
            self._d.artifacts,
            scope,
            manifest.changeset_ref,
            manifest.changeset_sha256,
            ChangesetDocument,
        )
        # the shared eligibility rule: verified platform evidence bound to this attempt and this
        # changeset, a consistent report (also for revisions and multi-repository children)
        refusals = delivery_refusals(
            report,
            attempt_id=a.id,
            changes=doc.changes(),
            base_commit_sha=manifest.base_commit_sha,
            profile=await self._d.profiles.get(a.profile_version_id),
            task_options=TaskOptions.of_snapshot(a.task_options),
        )
        if refusals:
            # DELIVERING cannot end BLOCKED; the report names the remedy and the branch an earlier
            # worker version may already have written (_delivery_started_line)
            _log.error("delivery_refused", attempt_id=str(a.id), codes=refusals)
            return await self._fail(a.id, refusals[0])
        target = await self._delivery_target(a)
        if target is None:
            return await self._fail(a.id, "repository_not_authorised")
        baseline = await self._d.baselines.read(  # re-verified (and repository access re-checked)
            repository_id=a.repository_id,
            base_commit_sha=manifest.base_commit_sha,
            target=a.target,
        )
        publisher = self._d.publishers.get(target.git_provider)
        if publisher is None:
            return await self._fail(a.id, "publisher_unavailable")  # never another provider's
        await self._d.changes.authorize_delivery(a.id, a.manifest_sha256)
        delivery = DeliveryRequest(
            target=target,
            base_commit_sha=manifest.base_commit_sha,
            baseline_tree_hash=baseline.tree_hash,
            result_tree_hash=manifest.result_tree_hash,
            branch=manifest.branch,
            issue_key=manifest.issue_key,
            changes=doc.changes(),
            commit_message=manifest.commit_message,
            commit_time=manifest.commit_time,
            manifest_sha256=a.manifest_sha256,
            baseline=tuple(
                BaselineEntry(f.path, f.executable, hashlib.sha256(f.content).hexdigest())
                for f in baseline.files
            ),
            pull_request=None if a.is_revision else build_pull_request(manifest, report),
        )
        if a.is_revision:
            # ADR-022: a fast-forward of the recorded pull request's branch from the head this
            # revision started at; never a new branch or pull request, never a force.
            update = getattr(publisher, "update_existing_branch", None)
            if update is None or a.pr_number is None or a.pr_branch != manifest.branch:
                return await self._fail(a.id, "publisher_unavailable")
            if self._d.revision_check is None:  # never push a revision unchecked: fail closed
                return await self._fail(a.id, REVISION_CHECK_UNAVAILABLE)
            refused = await self._d.revision_check(a)
            if refused:
                _log.warning("revision_push_refused", attempt_id=str(a.id), code=refused)
                return await self._fail(a.id, refused)  # nothing written to GitHub
            receipt = await update(delivery, pr_number=a.pr_number)
        else:
            # The publisher re-checks the repository live before its first write and again right
            # before the pull request is created (integrations/github/publisher.py).
            receipt = await publisher.publish(delivery)
        delivered = receipt.outcome in (
            DeliveryOutcome.PULL_REQUEST_CREATED,
            DeliveryOutcome.PULL_REQUEST_UPDATED,
        )
        await store_model(
            self._d.artifacts,
            scope,
            ArtifactKind.DELIVERY_RESULT,
            DeliveryResultDoc(
                outcome=receipt.outcome.value,
                pr_url=receipt.pr_url,
                pr_number=receipt.pr_number,
                created=receipt.created if receipt.pr_url else None,
                commit_sha=receipt.commit_sha,
                failure_code=receipt.failure_code,
                failure_operation=_operation(receipt.failure_operation),
                branch=receipt.branch if receipt.failure_code else None,
                pr_branch=receipt.branch if delivered else None,
                pr_head_sha=(receipt.pr_head_sha or receipt.commit_sha) if delivered else None,
            ),
        )
        if delivered:
            await self._record_pointer(a, receipt.pr_number, receipt.pr_url, receipt.branch,
                                       receipt.pr_head_sha or receipt.commit_sha)  # fmt: skip
            a = await self._d.changes.transition(a.id, S.REPORTING)
            return StepResult(a.status.value)
        if receipt.outcome is DeliveryOutcome.DELIVERY_OUTCOME_UNKNOWN:
            _log.warning("delivery_outcome_unknown", attempt_id=str(a.id),
                         code=receipt.failure_code)  # fmt: skip
            raise DeliveryOutcomeUnknownError
        if receipt.failure_code in GITHUB_TRANSIENT_CODES:
            # a read, a GitHub outage or a rate limit failed for a temporary cause (writes
            # that may have happened are UNKNOWN above): the retry reconciles from the re-reads
            _log.warning("step_transient_failure", attempt_id=str(a.id),
                         code=receipt.failure_code)  # fmt: skip
            raise TransientStepError(
                receipt.failure_code, retry_after_seconds=receipt.retry_after_seconds
            )
        return await self._fail(a.id, receipt.failure_code or "delivery_failed")

    async def report(self, attempt_id: uuid.UUID) -> StepResult:
        a = await self._attempt(attempt_id)
        if a.status is not S.REPORTING:
            return StepResult(a.status.value)
        request = await self._d.changes.get_request(a.request_id)
        scope = self._scope(a)
        ref, sha = await self._latest(a, ArtifactKind.DELIVERY_RESULT)
        result = await load_verified(self._d.artifacts, scope, ref, sha, DeliveryResultDoc)
        assert a.manifest_ref and a.manifest_sha256 and a.plan_ref and a.plan_sha256  # noqa: S101
        manifest = await load_verified(
            self._d.artifacts, scope, a.manifest_ref, a.manifest_sha256, DeliveryManifest
        )
        validation = await load_verified(
            self._d.artifacts,
            scope,
            manifest.validation_report_ref,
            manifest.validation_report_sha256,
            ValidationReport,
        )
        plan = await load_verified(
            self._d.artifacts, scope, a.plan_ref, a.plan_sha256, ImplementationPlan
        )
        # each command's outcome (PASSED, or why not), never the bare exit status: a command that
        # exited 0 without executing anything must not read as PASSED
        commands = (
            ", ".join(
                f"{c.command_id} {c.outcome.value}"
                + (f" ({c.reason_code})" if c.outcome is not CheckStatus.PASSED else "")
                + (f" ({summary})" if (summary := evidence_summary(c)) else "")
                for c in validation.commands
            )
            or "none"
        )
        outcome, commands = _validation_outcome(validation, request.jira_issue_key, commands)
        if a.pr_number is None and result.pr_number and result.pr_url and result.pr_head_sha:
            # a dead-job recovery reached here without the pointer: restore it from the result
            branch = result.pr_branch or manifest.branch
            await self._record_pointer(
                a, result.pr_number, result.pr_url, branch, result.pr_head_sha
            )
            a = await self._attempt(attempt_id)
        if a.is_revision:
            text = (
                f"AI Code Change Agent updated draft pull request {result.pr_url} for "
                f"{request.jira_issue_key} with review feedback (revision {a.revision_number} of "
                f"at most {self._d.max_review_revisions}).\n"
                f"Repository: {await self._repository_name(a)}\n"
                f"Branch: {manifest.branch} (fast-forwarded; no force push, no new pull request)\n"
                f"New commit: {result.commit_sha}\n"
                f"Summary: {safe_prose(plan.summary, 600)}\n"
                f"Tests and checks run by independent validation: {commands}\n"
                f"Validation outcome: {outcome}. Attempt {a.number} ({a.id}).\n"
                "Review and merge are human decisions."
            )
            if await self._report_pending(a):
                await self._report_once(a, request.jira_issue_key, text)
            a = await self._d.changes.transition(attempt_id, S.COMPLETED)
            await self._revision_final(a)
            return StepResult(a.status.value)
        text = (
            f"AI Code Change Agent created a draft pull request for {request.jira_issue_key}.\n"
            f"Repository: {await self._repository_name(a)}\n"
            f"Branch: {manifest.branch}\n"
            f"Draft PR: {result.pr_url}\n"
            f"Summary: {safe_prose(plan.summary, 600)}\n"
            f"Tests and checks run by independent validation: {commands}\n"
            f"{_options_line(validation)}"
            f"Validation outcome: {outcome}. Attempt {a.number} ({a.id}).\n"
            "Review and merge are human decisions."
        )
        if await self._report_pending(a):
            await self._report_once(a, request.jira_issue_key, text)
        a = await self._d.changes.transition(attempt_id, S.COMPLETED)
        return StepResult(a.status.value)

    async def cleanup(self, attempt_id: uuid.UUID) -> None:
        """Workspaces are destroyed by the step that created them. An attempt that ended without
        a pull request is reported to Jira once.

        Building or storing that report must not fail silently: nothing else would ever deliver it
        (the durable reporter's retries only cover a report it has stored). Any error here raises
        `FailureReportError` (retryable), so the job, or the dead-job hook, runs this again; a
        re-run is idempotent (report id `attempt-<id>`, first stored text wins, JIRA_REPORT
        artifact). The attempt's outcome never changes."""
        a = await self._attempt(attempt_id)
        if a.status in TERMINAL and a.status is not S.COMPLETED:
            try:
                unused = await self._release_unused_slot(a)
                if await self._report_pending(a):
                    request = await self._d.changes.get_request(a.request_id)
                    try:
                        text = await self._failure_text(a)
                        if a.is_revision:
                            text = _revision_failure_text(a, request.jira_issue_key, text)
                    except Exception as exc:
                        if not _permanent_read_error(exc):
                            raise  # a store outage: retried below
                        # an artifact that will never read back (missing, corrupt): the Story
                        # still hears of the outcome, in fewer words
                        _log.warning("failure_detail_unreadable", attempt_id=str(a.id),
                                     code=_code(exc))  # fmt: skip
                        text = _minimal_failure_text(
                            a, request.jira_issue_key, await self._pushed_branch_if_readable(a)
                        )
                    if unused:
                        text += "\n" + SLOT_UNUSED_LINE
                    await self._report_once(a, request.jira_issue_key, text)
            except Exception as exc:
                _log.warning("jira_report_failed", attempt_id=str(a.id), code=_code(exc))
                raise FailureReportError from exc
        await self._revision_final(a)
        _log.info("workflow_finished", attempt_id=str(attempt_id))

    async def _release_unused_slot(self, a: CodeChangeAttempt) -> bool:
        """A revision attempt that ended undelivered gives back a reservation no agent used,
        before its record's terminal transition. True when its record shows the slot released
        (now or by an earlier run). Errors propagate: the report is retried."""
        store = self._d.revisions
        if a.revision_id is None or store is None:
            return False
        await store.release_slot(a.request_id, a.revision_id, a.failure_code)
        revision = await store.get(a.request_id, a.revision_id)
        return revision is not None and revision.slot_released_at is not None

    async def _record_pointer(
        self,
        a: CodeChangeAttempt,
        number: int | None,
        url: str | None,
        branch: str | None,
        head_sha: str | None,
    ) -> None:
        """Persist the delivered pull request on the attempt (ADR-022): the pointer a later
        `/revise` comment updates. A receipt without one cannot be the base of a revision."""
        if not (number and url and branch and head_sha):
            _log.warning("pull_request_pointer_incomplete", attempt_id=str(a.id))
            return
        await self._d.changes.record_delivery(
            a.id, pr_number=number, pr_url=url, branch=branch, head_sha=head_sha
        )

    async def _delivery_target(self, a: CodeChangeAttempt) -> DeliveryTarget | None:
        """Where the approved change may be published: the authorised target stored on the attempt
        (never re-derived from the Story or agent output). None: not authorised (no stored target,
        or one that does not match the attempt; no fallback to another repository)."""
        t = a.target
        if t is None or t.repository_id != a.repository_id:
            return None
        return DeliveryTarget(
            t.repository_id, t.provider, t.provider_repository_id, t.owner, t.name, t.default_branch
        )

    async def _repository_name(self, a: CodeChangeAttempt) -> str:
        """The repository named in Jira reports: the stored target's owner/name (the repository id
        for an attempt without one). Never a profile key or a placeholder."""
        return a.target.full_name if a.target is not None else str(a.repository_id)

    async def _failure_text(self, a: CodeChangeAttempt) -> str:
        reason = a.failure_code or a.status.value.lower()
        decisions = [
            m
            for m in await self._d.artifacts.list(self._scope(a))
            if m.kind is ArtifactKind.AUTOMATIC_DECISION
        ]
        stage = {
            S.BLOCKED: _blocked_stage(a.failure_code, planned=a.plan_sha256 is not None),
            S.REJECTED: "automatic policy gate",
        }.get(a.status) or next((s for p, s in _STAGES if reason.startswith(p)), "workflow")
        rejection = None
        if a.status is S.REJECTED:
            rejected = [
                p
                for p in await self._d.changes.approvals(a.id)
                if p.decision is ApprovalDecision.REJECTED
            ]
            rejection = max(rejected, key=lambda p: p.decided_at, default=None)
        operator = rejection is not None and rejection.actor != AUTOMATIC_ACTOR
        if operator and rejection is not None:
            # An operator's decision (changes reject): name the gate and the optional reason
            # (`--reason`), scanned like any other free text in a comment.
            subject = "plan" if rejection.gate is ApprovalGate.PLAN else "final change"
            stage = f"{rejection.gate.value.lower()} approval gate"
            reason = f"{subject} rejected by an operator" + (
                f"\nReason given by the operator: {safe_prose(rejection.reason, REASON_MAX)}"
                if rejection.reason
                else " (no rejection reason is recorded)"
            )
        elif a.status is S.REJECTED and decisions:
            latest = max(decisions, key=lambda m: (m.created_at, m.id))
            doc = await load_verified(
                self._d.artifacts, self._scope(a), latest.id, latest.sha256, AutomaticDecisionDoc
            )
            reason = f"{doc.gate} policy rejected: " + shorten("; ".join(doc.reasons), 600)
            stage = f"automatic {doc.gate.lower()} policy gate"
        # A failure reported here is final for this attempt: nothing re-runs a terminal attempt,
        # and nothing starts another one for this Story (its webhook guard is permanent, so
        # editing or moving it creates nothing). Only a new Story starts again.
        # An operator's own words never make the cause look temporary.
        # a classification code ("pytest_plugin_unavailable", "command_timeout") names the
        # repository's or the change's own cause, never a temporary one, whatever its words
        transient = (
            not operator
            and a.failure_code not in _CLASSIFICATION_CODES
            and any(word in reason for word in _TRANSIENT)
        )
        advice = (
            "no, an operator rejected this attempt"
            if operator
            else _EXHAUSTED_ADVICE
            if a.failure_code == JOB_ATTEMPTS_EXHAUSTED
            else _CODE_ADVICE[a.failure_code]
            if not operator and a.failure_code in _CODE_ADVICE
            else "not automatically; an operator must investigate the temporary cause. "
            + _NEW_STORY
            if transient
            else _FIX_FIRST
        )
        request = await self._d.changes.get_request(a.request_id)
        return (
            f"AI Code Change Agent could not complete {request.jira_issue_key}.\n"
            f"Repository: {await self._repository_name(a)}\n"
            f"Outcome: {a.status.value} at the {stage} stage (attempt {a.number}, {a.id}).\n"
            f"Reason: {reason}\n"
            f"{_blocked_lines(a)}"
            f"{_refusal_lines(a)}"
            f"{_option_lines(a)}"
            f"{await self._delivery_started_line(a)}"
            f"{await self._failure_detail(a)}"
            f"Retryable: {advice}.\n" + _pull_request_line(a, await self._pushed_branch(a))
        )

    async def _delivery_started_line(self, a: CodeChangeAttempt) -> str:
        """An attempt refused at publish had already entered delivery: nothing was written by the
        refusing run, but a worker of an earlier version may have pushed the branch or opened the
        draft pull request before it stopped. Name the branch so it is never silently orphaned."""
        if not (
            a.status is S.FAILED and a.failure_code in REFUSAL_CODES and a.manifest_ref
            and a.manifest_sha256
        ):  # fmt: skip
            return ""
        manifest = await load_verified(
            self._d.artifacts, self._scope(a), a.manifest_ref, a.manifest_sha256, DeliveryManifest
        )
        return (
            "Delivery had started when the report was refused: this run wrote nothing to the Git "
            "host, but an earlier worker may have left the branch "
            f"{safe_line(manifest.branch, 200)} or a draft pull request on "
            f"{await self._repository_name(a)}; check before filing a new issue.\n"
        )

    async def _pushed_branch(self, a: CodeChangeAttempt) -> str | None:
        """The branch left on the host when delivery failed after the branch was written."""
        metas = sorted(
            (m for m in await self._d.artifacts.list(self._scope(a))
             if m.kind is ArtifactKind.DELIVERY_RESULT),
            key=lambda m: (m.created_at, m.id),
            reverse=True,
        )  # fmt: skip
        for meta in metas:  # every run of the attempt: an earlier run may have pushed the branch
            doc = await load_verified(
                self._d.artifacts, self._scope(a), meta.id, meta.sha256, DeliveryResultDoc
            )
            if doc.outcome == DeliveryOutcome.GITHUB_BRANCH_PUBLISHED.value and doc.branch:
                return doc.branch
        return None

    async def _pushed_branch_if_readable(self, a: CodeChangeAttempt) -> str | None:
        try:
            return await self._pushed_branch(a)
        except (ArtifactIntegrityError, ArtifactNotFoundError) as exc:
            if not _permanent_read_error(exc):
                raise  # a store outage: the caller retries
            return None

    async def pull_request_created(self, attempt_id: uuid.UUID) -> bool:
        """True when the attempt's latest delivery result says the pull request was created (an
        attempt that died in DELIVERING after publishing: it is reported, not failed)."""
        a = await self._attempt(attempt_id)
        latest = await self._latest_optional(a, ArtifactKind.DELIVERY_RESULT)
        if latest is None:
            return False
        doc = await load_verified(
            self._d.artifacts, self._scope(a), latest[0], latest[1], DeliveryResultDoc
        )
        return doc.outcome in (
            DeliveryOutcome.PULL_REQUEST_CREATED.value,
            DeliveryOutcome.PULL_REQUEST_UPDATED.value,
        )

    async def _failure_detail(self, a: CodeChangeAttempt) -> str:
        """Bounded detail lines for the Jira comment: why independent validation failed (failed
        checks with their fixed detail, commands that did not pass; never file content or command
        output), or the planner's questions for a Story that needs clarification. Empty for every
        other outcome."""
        if (
            (a.failure_code or "").startswith("validation")
            or a.failure_code == REPAIR_NO_PROGRESS
            or blocked_by_validation(a.status.value, a.failure_code)
        ):
            return await self._validation_detail(a)
        if a.failure_code == REQUIRED_PERMISSION_MISSING:
            return await self._permission_detail(a)
        if a.failure_code == BRANCH_CONFLICT and a.manifest_ref and a.manifest_sha256:
            manifest = await load_verified(
                self._d.artifacts, self._scope(a), a.manifest_ref, a.manifest_sha256,
                DeliveryManifest,
            )  # fmt: skip
            return branch_exists_line(manifest.branch)
        if a.failure_code == IMPLEMENTATION_BLOCKED:
            return await self._blocked_detail(a)
        if a.failure_code != "story_needs_clarification":
            return ""
        latest = await self._latest_optional(a, ArtifactKind.IMPLEMENTATION_PLAN)
        if latest is None:
            return ""
        plan = await load_verified(
            self._d.artifacts, self._scope(a), latest[0], latest[1], ImplementationPlan
        )
        return clarification_detail(plan)

    async def _blocked_detail(self, a: CodeChangeAttempt) -> str:
        """The agent's own (bounded, secret-checked) summary of why it could not proceed."""
        latest = await self._latest_optional(a, ArtifactKind.IMPLEMENTATION_REPORT)
        if latest is None:
            return ""
        report = await load_verified(
            self._d.artifacts, self._scope(a), latest[0], latest[1], ImplementationReport
        )
        return f"Agent summary: {safe_prose(report.summary, 300)}\n"

    async def _permission_detail(self, a: CodeChangeAttempt) -> str:
        """Which fine-grained token permission a refused write needed (a fixed line)."""
        latest = await self._latest_optional(a, ArtifactKind.DELIVERY_RESULT)
        doc = (
            await load_verified(
                self._d.artifacts, self._scope(a), latest[0], latest[1], DeliveryResultDoc
            )
            if latest is not None
            else None
        )
        line = _PERMISSION_LINES.get(doc.failure_operation or "") if doc else None
        return (
            f"{line}\n"
            if line
            else "Missing token permission: Contents: Read and write, or Pull requests: Read and "
            "write\n"
        )

    async def _validation_detail(self, a: CodeChangeAttempt) -> str:
        latest = await self._latest_optional(a, ArtifactKind.VALIDATION_REPORT)
        if latest is None:
            return ""
        report = await load_verified(
            self._d.artifacts, self._scope(a), latest[0], latest[1], ValidationReport
        )
        return validation_detail(report)

    async def _report_pending(self, a: CodeChangeAttempt) -> bool:
        """False for a multi-repository child (its parent reports) and for an attempt whose report
        is already settled (a JIRA_REPORT artifact)."""
        if self._d.multirepo is not None and await self._d.multirepo.is_child(a.id):
            return False
        artifacts = await self._d.artifacts.list(self._scope(a))
        return not any(m.kind is ArtifactKind.JIRA_REPORT for m in artifacts)

    async def _attachment_section(self, a: CodeChangeAttempt) -> str:
        """Skipped attachments and stored screenshot evidence, stated by the harness (never left
        to the model). Supplementary: an unreadable manifest must not block the report itself."""
        if self._d.attachments is None:
            return ""
        scope = self._scope(a)
        try:
            return attachment_report_section(
                await self._d.attachments.skipped(scope), await self._d.artifacts.list(scope)
            )
        except Exception as exc:
            _log.warning("attachment_section_unreadable", attempt_id=str(a.id), code=_code(exc))
            return ""

    async def _report_once(self, a: CodeChangeAttempt, issue_key: str, text: str) -> None:
        """One Jira comment per attempt outcome, keyed `attempt-<id>`: the durable reporter stores
        the report before it posts, retries a transient failure (in the call, then from the
        worker's dispatcher across restarts) and never posts it twice. A JIRA_REPORT artifact marks
        it as settled here, either posted or permanently failed (PERMANENT_FAILURE: Jira refused it
        with 400/401/403/404 or similar, or the retries ran out). A pending retry (FAILED) stores
        nothing. Reporting never changes or re-runs the attempt. A multi-repository child reports
        nothing here: its parent posts one aggregated comment (callers check `_report_pending`
        first)."""
        scope = self._scope(a)
        section = await self._attachment_section(a)
        if section:
            text = text.rstrip() + "\n" + section
        outcome = await self._d.reporter.report(issue_key, text, report_id=report_id_of(a))
        _log.info("jira_report", attempt_id=str(a.id), outcome=str(outcome))
        if str(outcome) == "PERMANENT_FAILURE":
            _log.warning("jira_report_permanent_failure", attempt_id=str(a.id))
        if str(outcome) != "FAILED":
            await store_model(
                self._d.artifacts,
                scope,
                ArtifactKind.JIRA_REPORT,
                JiraReportDoc(status=a.status.value, outcome=str(outcome)),
            )


def report_id_of(a: CodeChangeAttempt) -> str:
    """The attempt's one Jira report: `revision-<id>-result` for a same-PR revision (ADR-022,
    ruling R10), else `attempt-<id>`."""
    if a.revision_id is not None:
        return f"revision-{a.revision_id}-result"
    return f"attempt-{a.id}"


async def end_revision_record(revisions: Any, a: CodeChangeAttempt) -> None:
    """Mirror a terminal revision attempt on its record, shared by the steps and the revision
    handler (ADR-022). An undelivered attempt first releases its reservation (a no-op when the
    agent started, or it was released already); the record becomes terminal
    only after that succeeded. `reason` is the attempt's failure code. Raises what the store
    raises (RevisionConflictError: the record is final already)."""
    if a.revision_id is None or not a.terminal:
        return  # paused at a gate: the resume job's steps finish the record
    outcome = revision_outcome(a)
    if outcome is not RevisionStatus.REVISION_DELIVERED:
        await revisions.release_slot(a.request_id, a.revision_id, a.failure_code)
    await revisions.transition(a.request_id, a.revision_id, outcome, reason=a.failure_code)


def revision_outcome(a: CodeChangeAttempt) -> RevisionStatus:
    """The revision record's final status for a terminal revision attempt."""
    if a.status is S.COMPLETED:
        return RevisionStatus.REVISION_DELIVERED
    if a.failure_code == PR_HEAD_CHANGED:
        return RevisionStatus.AWAITING_HUMAN_INTERVENTION
    return RevisionStatus.REVISION_FAILED


def _revision_failure_text(a: CodeChangeAttempt, issue_key: str, text: str) -> str:
    """A failed revision's report: the attempt's failure lines under a revision header, and never
    a claim that the review feedback was applied (nothing was pushed unless stated)."""
    lines = text.splitlines()[1:]  # drop the generic "could not complete" header
    kept = [ln for ln in lines if not ln.startswith(("Retryable:", "No pull request", "A branch"))]
    if a.failure_code == PR_HEAD_CHANGED:
        status = (
            "The pull request's branch changed while the revision ran (or no longer matches the "
            "recorded head): ACCA overwrote nothing and stopped. If this revision's delivery had "
            "been retried after an interrupted push, its commit may already be on the branch "
            "below the new commits: check the pull request. A person must review the new "
            "commits; post a new '/revise <feedback>' comment afterwards if needed."
        )
    elif a.failure_code == DELIVERY_UNKNOWN:
        status = (
            "The pull request may have received this revision's commit (the delivery outcome is "
            "unknown); check the pull request before requesting another revision."
        )
    else:
        status = (
            "The review feedback was NOT applied: the pull request was not changed by this "
            "revision. Fix the cause, then post a new '/revise <feedback>' comment (the "
            "revision limit applies)."
        )
    return "\n".join(
        [
            f"AI Code Change Agent could not apply review feedback (revision {a.revision_number}) "
            f"to pull request {a.pr_url} for {issue_key}.",
            *kept,
            status,
        ]
    )


def _blocked_stage(code: str | None, *, planned: bool = True) -> str:
    """Where a BLOCKED attempt stopped: dependency preparation (any phase), planning (the Story's
    task options, before any plan), preparation (no execution image for the toolchain) or
    validation (everything else)."""
    if (code or "").startswith(DEPENDENCY_PREFIX):
        return "dependency preparation"
    if code in PLANNING_BLOCKS and not planned:
        return "planning"
    return "preparation" if code == NO_EXECUTION_IMAGE else "validation"


def _refusal_lines(a: CodeChangeAttempt) -> str:
    """The hint of a delivery refusal that ended a DELIVERING attempt FAILED (DELIVERING cannot
    end BLOCKED, so _blocked_lines does not apply)."""
    code = a.failure_code
    if a.status is not S.FAILED or code not in REFUSAL_CODES or code not in BLOCKED_HINTS:
        return ""
    return f"Hint ({code}): {BLOCKED_HINTS[code]}.\n"


def _option_lines(a: CodeChangeAttempt) -> str:
    """The hint of an attempt the Story's task options stopped (planning, validation or
    publish); validation BLOCKED ones carry it in _blocked_lines already."""
    code = a.failure_code or ""
    if code not in PLANNING_BLOCKS | {TESTS_REQUESTED_NOT_RUN} or _blocked_lines(a):
        return ""
    return f"Hint ({code}): {BLOCKED_HINTS[code]}.\n"


def _validation_outcome(report: ValidationReport, issue_key: str, commands: str) -> tuple[str, str]:
    """The delivered report's outcome and its command list for the Jira comment: PASSED, or the
    TESTS NOT RUN line of a change delivered without tests (never PASSED for it)."""
    if report.tests_not_run:
        return (
            f"{tests_not_run_line(issue_key, report.unobtainable)} "
            "(only a syntax check and static checks)",
            "none (tests were not run)",
        )
    return report.decision.value, commands


def _options_line(report: ValidationReport) -> str:
    if not report.task_options:
        return ""
    labels = TaskOptions.of_snapshot(TaskOption(v) for v in report.task_options).labels
    return f"Task options (Jira): {', '.join(labels)}\n"


def _blocked_lines(a: CodeChangeAttempt) -> str:
    """The fixed BLOCKED wording with the reason code's hint, for an attempt validation blocked."""
    return (
        blocked_notice(a.failure_code)
        if blocked_by_validation(a.status.value, a.failure_code)
        else ""
    )


def _operation(value: str | None) -> str | None:
    """Only a known operation word is ever stored (never free text from an adapter)."""
    return value if value in PERMISSION_OPERATIONS else None


def _permanent_read_error(exc: BaseException) -> bool:
    """An artifact the failure text needs will never read back: missing, corrupt or not the
    expected schema. A storage outage underneath (`load_verified` wraps it too) is transient."""
    if isinstance(exc, ArtifactIntegrityError | ArtifactNotFoundError):
        return not isinstance(exc.__cause__, ArtifactStorageError)
    return False


def _pull_request_line(a: CodeChangeAttempt, branch: str | None) -> str:
    """What the comment says about GitHub: a branch may remain and is named so a human can delete
    it (the attempt is final; nothing else removes it)."""
    if a.failure_code == DELIVERY_UNKNOWN:
        return (
            "A branch or draft pull request may exist for this attempt (its delivery outcome "
            "is unknown); check the repository before filing a new issue."
        )
    if branch:
        return (
            f"No pull request was created, but branch {branch} was pushed and may remain in the "
            "repository; delete it or open the pull request by hand."
        )
    return "No pull request was created by this attempt."


def _minimal_failure_text(a: CodeChangeAttempt, issue_key: str, branch: str | None = None) -> str:
    """The failure comment from the attempt record alone (its detail could not be read)."""
    advice = _EXHAUSTED_ADVICE if a.failure_code == JOB_ATTEMPTS_EXHAUSTED else _FIX_FIRST
    return (
        f"AI Code Change Agent could not complete {issue_key}.\n"
        f"Outcome: {a.status.value} (attempt {a.number}, {a.id}).\n"
        f"Reason: {a.failure_code or a.status.value.lower()}\n"
        f"{_blocked_lines(a)}"
        "The detailed report could not be read; an operator must investigate.\n"
        f"Retryable: {advice}.\n" + _pull_request_line(a, branch)
    )


def _tree(baseline: VerifiedBaseline) -> TreeManifest:
    return TreeManifest(
        tuple(
            TreeEntry(f.path, len(f.content), hashlib.sha256(f.content).hexdigest(), f.executable)
            for f in baseline.files
        )
    )
