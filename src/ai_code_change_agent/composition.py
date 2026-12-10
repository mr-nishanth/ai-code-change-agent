"""Composition root: the only place that wires adapters to ports. Built once per process.

Storage is DynamoDB (application table and checkpoint table), SQS (the job queue) and S3
(artifacts and offloaded checkpoints), all through one `AwsClients` per process. Webhook intake
(the Lambda handler, `ingress`) builds only the webhook repository on DynamoDB; it never creates an
SQS or S3 client."""

import asyncio
import contextlib
import sys
import uuid
from collections.abc import AsyncIterator, Callable, Coroutine, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from langchain_core.tools import BaseTool

from ai_code_change_agent.agents.coding.agent import CodingAgent
from ai_code_change_agent.agents.coding.configuration import CodingAgentConfig
from ai_code_change_agent.agents.coding.tools import build_reference_tool, build_search_tool
from ai_code_change_agent.application.artifacts.ports import ScopedArtifacts
from ai_code_change_agent.application.artifacts.service import ArtifactService
from ai_code_change_agent.application.attachments.collector import (
    AttachmentCollector,
    model_supports_attachments,
)
from ai_code_change_agent.application.browser.credentials import CredentialError, load_credentials
from ai_code_change_agent.application.browser.ports import BrowserProvider
from ai_code_change_agent.application.changes.opening import open_change_service
from ai_code_change_agent.application.changes.service import CodeChangeService
from ai_code_change_agent.application.costs.pricing import PriceTable
from ai_code_change_agent.application.costs.report import CostQuery, totals
from ai_code_change_agent.application.costs.service import CostReporter
from ai_code_change_agent.application.costs.usage import UsageTracker
from ai_code_change_agent.application.dependencies.ports import DependencyPreparer
from ai_code_change_agent.application.git_providers.baseline import BaselineReaders
from ai_code_change_agent.application.git_providers.delivery import DeliveryPublishers
from ai_code_change_agent.application.jira.reports import DurableJiraReporter
from ai_code_change_agent.application.jira.task_options import TASK_OPTIONS_FIELD
from ai_code_change_agent.application.jobs.queue import Job, JobLeaseReader, JobQueue
from ai_code_change_agent.application.jobs.worker import Worker
from ai_code_change_agent.application.multirepo.coordinator import Coordinator
from ai_code_change_agent.application.multirepo.models import MultiRepoStore
from ai_code_change_agent.application.references.ports import SearchResult
from ai_code_change_agent.application.repositories.live_resolver import LiveRepositoryResolver
from ai_code_change_agent.application.repositories.profile_reader import ProfileReader
from ai_code_change_agent.application.workspaces.models import TEST_RESULT_PROTOCOL
from ai_code_change_agent.application.workspaces.reaper import (
    ReapPolicy,
    ServiceAttemptStatus,
    StoreOwnershipReader,
)
from ai_code_change_agent.application.workspaces.target_baseline import TargetBaselineProvider
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.core.tracing import configure_tracing, flush_traces
from ai_code_change_agent.domain.attachments import Limits, request_limit
from ai_code_change_agent.domain.browser.destinations import (
    DestinationPolicy,
    canonical_host,
    endpoint_denials,
    parse_ip,
)
from ai_code_change_agent.domain.dependencies.policy import DependencyPolicyError
from ai_code_change_agent.domain.repositories.command_policy import CommandPolicy
from ai_code_change_agent.execution.browser import protocol as browser_protocol
from ai_code_change_agent.execution.browser.adapter import DockerBrowserProvider
from ai_code_change_agent.execution.browser.session import BrowserLimits, reap_orphans
from ai_code_change_agent.execution.docker.dependencies import DockerDependencyPreparer
from ai_code_change_agent.execution.docker.image_identity import image_identity_state
from ai_code_change_agent.execution.docker.metadata_verifier import MetadataVerifier
from ai_code_change_agent.execution.docker.process import SubprocessRunner
from ai_code_change_agent.execution.docker.release_manifest import (
    BrowserReleaseManifest,
    ManifestError,
    ReleaseManifest,
    image_label,
    load_browser_release_manifest,
    load_release_manifest,
    release_image_state,
)
from ai_code_change_agent.execution.docker.resolver_network import ResolverEgress, egress_hosts
from ai_code_change_agent.execution.docker.runtime import (
    IMAGE_BUILD_HINT,
    ContainerLimits,
    DockerWorkspaceRuntime,
    check_image_present,
    workspace_root_label,
)
from ai_code_change_agent.execution.docker.sandbox import SandboxLimits, SandboxManager
from ai_code_change_agent.execution.s3_artifacts import S3ArtifactStore
from ai_code_change_agent.execution_adapters import ExecutionAdapter, python_adapter
from ai_code_change_agent.ingress.intake import app_table as app_table
from ai_code_change_agent.ingress.intake import build_webhook_service as build_webhook_service
from ai_code_change_agent.integrations.aws import AwsClients
from ai_code_change_agent.integrations.github.authentication import (
    GitHubCredentials,
    GitHubTokenAuth,
)
from ai_code_change_agent.integrations.github.baseline import PROVIDER_KEY as GITHUB_KEY
from ai_code_change_agent.integrations.github.baseline import GitHubBaselineReader
from ai_code_change_agent.integrations.github.http import GitHubRequestPolicy, request_budget
from ai_code_change_agent.integrations.github.publisher import CommitIdentity, GitHubPublisher
from ai_code_change_agent.integrations.github.repositories import GitHubRepositoryClient
from ai_code_change_agent.integrations.jira.authentication import BasicAuthenticator
from ai_code_change_agent.integrations.jira.client import JiraClientConfig, JiraHttpClient
from ai_code_change_agent.integrations.jira.issues import JiraCloudIssueReader
from ai_code_change_agent.integrations.jira.reporting import JiraOutcomeReporter
from ai_code_change_agent.integrations.web.fetcher import HttpReferenceFetcher
from ai_code_change_agent.integrations.web.search import AnthropicDocumentSearch
from ai_code_change_agent.orchestration.dead_jobs import AttemptRecovery
from ai_code_change_agent.orchestration.intake import (
    CHILD,
    INTAKE,
    PARENT_REPORT,
    RESUME,
    ChildHandler,
    IntakeHandler,
    ParentReportHandler,
    ResumeHandler,
)
from ai_code_change_agent.orchestration.langgraph.checkpointer import dynamodb_checkpointer
from ai_code_change_agent.orchestration.langgraph.graph import build_graph
from ai_code_change_agent.orchestration.langgraph.runner import WorkflowRunner
from ai_code_change_agent.orchestration.revision import REVISE, ReviseHandler
from ai_code_change_agent.orchestration.steps import (
    CodeChangeSteps,
    StepDependencies,
    drain_teardowns,
)
from ai_code_change_agent.persistence.dynamodb import PersistenceError, RetryPolicy, Table
from ai_code_change_agent.persistence.dynamodb.campaign_store import DynamoCampaignLedger
from ai_code_change_agent.persistence.dynamodb.change_store import DynamoChangeUnitOfWork
from ai_code_change_agent.persistence.dynamodb.jira_report_store import DynamoJiraReportStore
from ai_code_change_agent.persistence.dynamodb.job_queue import DynamoSqsJobQueue
from ai_code_change_agent.persistence.dynamodb.multirepo_store import DynamoMultiRepoStore
from ai_code_change_agent.persistence.dynamodb.repository_mapping_store import (
    DynamoRepositoryMappingStore,
)
from ai_code_change_agent.persistence.dynamodb.revision_store import DynamoRevisionStore
from ai_code_change_agent.persistence.dynamodb.usage_store import DynamoUsageStore
from ai_code_change_agent.providers.llm.factory import build_chat_model

_log = get_logger(__name__)


# ---- storage --------------------------------------------------------------------------------
async def require_tables(settings: Settings, aws: AwsClients) -> None:
    """Fail fast when the application or checkpoint table does not exist or is not ACTIVE."""
    for name in (
        settings.dynamodb_table_name,
        settings.dynamodb_checkpoint_table_name,
        settings.dynamodb_repository_mappings_table_name,
    ):
        try:
            status = await Table(aws.dynamodb, name).status()
        except PersistenceError as exc:
            status = str(exc)
        if status != "ACTIVE":
            msg = f"DynamoDB table {name} is not available ({status}); run the Floci bootstrap"
            raise ConfigurationError(msg)


def build_job_queue(settings: Settings, aws: AwsClients) -> DynamoSqsJobQueue:
    """The job queue: job items (and their outbox entry) in the table, delivery through SQS. The
    lease renewal (J4) uses its own bounded clients and a single attempt (`heartbeat_config`), so
    a renewal the worker abandoned at its margin cannot keep running for minutes."""
    return DynamoSqsJobQueue(
        app_table(settings, aws),
        aws.sqs,
        aws.queue_url,
        heartbeat_table=Table(
            aws.dynamodb_heartbeat, settings.dynamodb_table_name, retry=RetryPolicy(attempts=1)
        ),
        heartbeat_sqs=aws.sqs_heartbeat,
    )


def build_repository_mappings(settings: Settings, aws: AwsClients) -> DynamoRepositoryMappingStore:
    return DynamoRepositoryMappingStore(
        Table(aws.dynamodb, settings.dynamodb_repository_mappings_table_name)
    )


def build_usage_store(settings: Settings, aws: AwsClients) -> DynamoUsageStore:
    return DynamoUsageStore(app_table(settings, aws))


def build_campaign_ledger(settings: Settings, aws: AwsClients) -> DynamoCampaignLedger:
    return DynamoCampaignLedger(
        app_table(settings, aws),
        campaign_id=settings.llm_campaign_id,
        ceiling_usd=settings.llm_campaign_budget_usd,
    )


# ---- Jira -----------------------------------------------------------------------------------
def _jira_authenticator(settings: Settings) -> BasicAuthenticator | None:
    if not settings.jira_rest_configured:
        return None
    assert settings.jira_email is not None and settings.jira_api_token is not None  # noqa: S101
    return BasicAuthenticator(settings.jira_email, settings.jira_api_token)


def build_jira_reader(settings: Settings) -> JiraCloudIssueReader | None:
    """Read-only Jira REST reader, or None without JIRA_BASE_URL/EMAIL/API_TOKEN."""
    auth = _jira_authenticator(settings)
    if auth is None:
        return None
    assert settings.jira_base_url is not None  # noqa: S101 - guarded by jira_rest_configured
    client = JiraHttpClient(
        JiraClientConfig(
            base_url=settings.jira_base_url,
            connect_timeout_seconds=settings.jira_connect_timeout_seconds,
            read_timeout_seconds=settings.jira_read_timeout_seconds,
            max_retries=settings.jira_max_retries,
            max_response_bytes=settings.jira_max_response_bytes,
        ),
        auth,
    )
    field_map: dict[str, str] = {}
    if settings.jira_options_field:
        field_map[TASK_OPTIONS_FIELD] = settings.jira_options_field
    return JiraCloudIssueReader(
        client,
        field_map=field_map,
        comment_page_size=settings.jira_comment_page_size,
        max_comments=settings.jira_max_comments,
    )


def build_browser_provider(
    settings: Settings, artifacts: ScopedArtifacts | None = None
) -> BrowserProvider | None:
    """The disposable-browser provider, or None when BROWSER_ENABLED is off (then no Story ever
    starts a browser). The hard-deny policy is the platform's plus the owner's additions plus ACCA's
    own configured endpoints; there is no list of permitted websites."""
    if not settings.browser_enabled:
        return None
    own_hosts, own_ports, own_ips = endpoint_denials(
        [settings.aws_endpoint_url or "", settings.bedrock_endpoint_url or ""]
    )
    extra_hosts = own_hosts | settings.browser_deny_hosts
    names = frozenset(h for h in extra_hosts if parse_ip(h) is None)
    ips = frozenset(h for h in extra_hosts if parse_ip(h) is not None) | own_ips
    ports = (own_ports - {80, 443}) | settings.browser_deny_ports  # never all web browsing
    jira_host = urlsplit(settings.jira_base_url).hostname if settings.jira_base_url else None
    require_trace_privacy(settings)
    if (
        settings.browser_credentials_file is not None
        and settings.langsmith_tracing
        and not (settings.langsmith_hide_inputs and settings.langsmith_hide_outputs)
    ):  # a logged-in page would be sent to a third party
        msg = "BROWSER_CREDENTIALS_FILE needs LANGSMITH_HIDE_INPUTS and LANGSMITH_HIDE_OUTPUTS"
        raise ConfigurationError(msg)
    credentials = None
    if settings.browser_credentials_file is not None:
        try:  # a configured file that cannot be trusted stops the worker at start-up
            credentials = load_credentials(settings.browser_credentials_file)
        except CredentialError as exc:
            msg = f"BROWSER_CREDENTIALS_FILE is not usable: {exc.code}"
            raise ConfigurationError(msg) from None
    return DockerBrowserProvider(
        runner=SubprocessRunner(),
        image=_browser_image(settings),
        limits=BrowserLimits(lifetime_seconds=settings.browser_session_timeout_seconds),
        policy=_browser_policy(settings, ports, names, ips),
        ignore_hosts=frozenset({canonical_host(jira_host)}) if jira_host else frozenset(),
        ignore_https_errors=settings.browser_ignore_https_errors,
        deny_hosts=tuple(sorted(names)),
        deny_ports=tuple(sorted(ports)),
        deny_ips=tuple(sorted(ips)),
        deny_cidrs=tuple(sorted(settings.browser_deny_cidrs)),
        credentials=credentials,
        artifacts=artifacts,
        screenshots_enabled=settings.browser_screenshot_enabled,
        screenshot_max_bytes=settings.browser_screenshot_max_bytes,
        max_screenshots=settings.browser_max_screenshots_per_attempt,
    )


def require_trace_privacy(settings: Settings) -> None:
    """Browser tool outputs (page snapshots, screenshots, typed text, URLs) must not go to a
    third-party trace service in staging/production: tracing a browser there needs both LangSmith
    hide flags. Development only warns. The flags hide ALL inputs and outputs of the traces:
    there is no selective redaction."""
    if not settings.browser_enabled or not settings.langsmith_tracing:
        return
    if settings.langsmith_hide_inputs and settings.langsmith_hide_outputs:
        return
    if settings.app_env in ("staging", "production"):
        msg = (
            "LANGSMITH_TRACING with BROWSER_ENABLED in staging/production needs "
            "LANGSMITH_HIDE_INPUTS and LANGSMITH_HIDE_OUTPUTS: page content must not reach traces"
        )
        raise ConfigurationError(msg)
    _log.warning("browser_page_content_reaches_langsmith_traces")


def _browser_policy(
    settings: Settings, ports: frozenset[int], names: frozenset[str], ips: frozenset[str]
) -> DestinationPolicy:
    return DestinationPolicy().with_additions(
        ports=ports, hosts=names, ips=ips, networks=settings.browser_deny_cidrs
    )


def _browser_image(settings: Settings) -> str:
    """Staging and production: the reviewed manifest's image id (immutable), never a name.
    Development: the explicit local image or the default tag."""
    if _release_enforced(settings):
        manifest = _browser_manifest()
        _require_browser_reference(settings, manifest)  # also for a caller that skipped start
        return manifest.image_id
    return settings.browser_image or browser_protocol.DEFAULT_IMAGE


@lru_cache(maxsize=1)
def _browser_manifest() -> BrowserReleaseManifest:
    """Read once per process: what start verified is what every later session runs."""
    try:
        return load_browser_release_manifest()
    except ManifestError as exc:
        raise ConfigurationError(f"browser_image_{exc.code}: {exc}") from None


def _require_browser_reference(settings: Settings, manifest: BrowserReleaseManifest) -> None:
    if settings.browser_image != manifest.reference:
        msg = (
            "browser_image_not_approved: BROWSER_IMAGE must be exactly the reviewed release "
            f"reference {manifest.reference}; a tag, an unset value or any other image is "
            "refused in staging and production"
        )
        raise ConfigurationError(msg)


def require_browser_image(
    settings: Settings,
    state_of: Callable[[BrowserReleaseManifest], str] | None = None,
    label_of: Callable[[str], str | None] | None = None,
) -> None:
    """Staging and production start a browser only from the reviewed release manifest: exactly its
    `repository@digest` as BROWSER_IMAGE (an unset one never falls back to the default tag), the
    local image with its id, platform and repo digest, and the Playwright version the client in
    this checkout speaks. Nothing is pulled; no other image is tried. Development is unchanged."""
    if not settings.browser_enabled or not _release_enforced(settings):
        return
    manifest = _browser_manifest()
    _require_browser_reference(settings, manifest)
    state = (state_of or release_image_state)(manifest)
    problems = {
        "mismatch": "browser_image_mismatch: the local image is not the approved artifact",
        "platform_mismatch": (
            f"browser_image_platform_mismatch: the approved platform is {manifest.platform}"
        ),
        "missing": "browser_image_missing: the approved image is not on this machine",
    }
    if state != "verified":
        cause = problems.get(state, "browser_image_unverifiable: Docker could not verify the image")
        msg = (
            f"{cause} ({manifest.reference}). The browser never pulls and no other image is "
            "used; load the approved image by digest, or fix the manifest through review."
        )
        raise ConfigurationError(msg)
    found = (label_of or (lambda i: image_label(i, browser_protocol.PLAYWRIGHT_LABEL)))(
        manifest.image_id
    )
    expected = browser_protocol.PLAYWRIGHT_VERSION
    if not (found == manifest.playwright_version == expected):
        msg = (
            "browser_runtime_version_mismatch: the image carries Playwright "
            f"{found or 'unknown or unreadable'}, the manifest {manifest.playwright_version}, "
            f"this checkout expects {expected}; they must be identical"
        )
        raise ConfigurationError(msg)


async def _reap_browser_orphans() -> None:
    """Best-effort startup cleanup of browser resources a dead worker on this host left."""
    with contextlib.suppress(OSError, TimeoutError, Exception):
        await asyncio.wait_for(reap_orphans(SubprocessRunner()), timeout=15.0)


def build_attachment_collector(
    settings: Settings, reader: JiraCloudIssueReader | None, artifacts: ScopedArtifacts
) -> AttachmentCollector | None:
    """Story attachments for the coding agent, or None when disabled or without Jira REST.
    The per-file limit never exceeds the artifact limit, so every accepted file can be stored."""
    if not settings.jira_attachments_enabled or reader is None:
        return None
    return AttachmentCollector(
        reader,
        artifacts,
        Limits(
            allowed_types=settings.jira_attachment_allowed_types,
            max_bytes=min(settings.jira_attachment_max_bytes, settings.artifact_max_bytes),
            max_total_bytes=settings.jira_attachment_max_total_bytes,
            max_count=settings.jira_attachment_max_count,
            # the attachments' estimated tokens stay within half the model's context window
            context_tokens=settings.llm_context_tokens,
            # and their base64 size, plus a reserve for the rest of the request, within the
            # provider's request limit
            request_bytes=request_limit(settings.llm_provider),
        ),
        model_supported=model_supports_attachments(settings.llm_provider, settings.llm_model or ""),
    )


def build_jira_reporter(settings: Settings) -> JiraOutcomeReporter:
    """Disabled unless JIRA_REPORTING_ENABLED=true (Settings also requires the REST config)."""
    return JiraOutcomeReporter(
        enabled=settings.jira_reporting_enabled,
        base_url=settings.jira_base_url,
        authenticator=_jira_authenticator(settings),
        timeout_seconds=settings.jira_read_timeout_seconds,
    )


# ---- GitHub --------------------------------------------------------------------------------
def build_github_policy(settings: Settings) -> GitHubRequestPolicy:
    """The one GitHub request policy of this process (rate limits, inline-wait cap, jittered
    retries of reads), shared by every GitHub client so they share one rate-limit gate."""
    return GitHubRequestPolicy(
        inline_wait_cap_seconds=settings.github_rate_limit_inline_wait_seconds
    )


def build_live_repository_resolver(
    credentials: GitHubCredentials,
    settings: Settings | None = None,
    policy: GitHubRequestPolicy | None = None,
) -> LiveRepositoryResolver:
    """The intake's and the multi-repository coordinator's resolver: every selected owner/repo is
    authorised by a live GET with its owner's own PAT."""
    languages = settings.repository_language_list if settings is not None else ("Python",)
    return LiveRepositoryResolver(
        GitHubRepositoryClient(credentials=credentials, policy=policy), languages=languages
    )


def build_github_credentials(settings: Settings) -> GitHubCredentials | None:
    """The owner-scoped GitHub credentials of this process (shared by the live repository check,
    the baseline reader and the publisher): one fine-grained PAT per owner from GITHUB_PAT_TOKENS,
    plus the legacy GITHUB_PAT_TOKEN bound to GITHUB_PAT_TOKEN_OWNER (required with it). None
    without any token. Never a default token and never another owner's token."""
    if not settings.github_configured:
        return None
    return GitHubCredentials(
        {
            owner: GitHubTokenAuth(token, allow_classic=settings.github_allow_classic_tokens)
            for owner, token in settings.github_owner_tokens.items()
        },
        legacy=GitHubTokenAuth(
            settings.github_pat_token, allow_classic=settings.github_allow_classic_tokens
        )
        if settings.github_pat_token
        else None,
        legacy_owner=settings.github_pat_token_owner,
    )


def build_baseline_provider(
    credentials: GitHubCredentials | None, policy: GitHubRequestPolicy | None = None
) -> TargetBaselineProvider:
    readers = BaselineReaders()
    if credentials is not None:
        readers.register(GITHUB_KEY, GitHubBaselineReader(credentials=credentials, policy=policy))
    return TargetBaselineProvider(readers)


def commit_identity(settings: Settings) -> CommitIdentity:
    """The configured author and committer of ACCA's commits. There is no default identity."""
    name, email = settings.git_commit_identity_name, settings.git_commit_identity_email
    if name is None or email is None:
        msg = (
            "GIT_COMMIT_IDENTITY_NAME and GIT_COMMIT_IDENTITY_EMAIL are required to create commits"
        )
        raise ConfigurationError(msg)
    return CommitIdentity(name, email)


def build_delivery_publishers(
    settings: Settings,
    credentials: GitHubCredentials | None,
    policy: GitHubRequestPolicy | None = None,
) -> DeliveryPublishers:
    """The GitHub publisher is registered only with GITHUB_PR_CREATE_ENABLED (and a PAT)."""
    publishers = DeliveryPublishers()
    if settings.github_pr_create_enabled and credentials is not None:
        publisher = GitHubPublisher(
            credentials=credentials, identity=commit_identity(settings), policy=policy
        )
        publishers.register(GITHUB_KEY, publisher)
    return publishers


# ---- execution ---------------------------------------------------------------------------
def build_artifact_service(settings: Settings, aws: AwsClients) -> ArtifactService:
    """Artifacts in the S3 bucket (write-once, re-hashed on read). Workspaces and dependency
    bundles stay on the local disk (WORKSPACE_ROOT, ARTIFACT_ROOT)."""
    store = S3ArtifactStore(
        aws.s3, settings.s3_bucket_name, max_artifact_bytes=settings.artifact_max_bytes
    )
    return ArtifactService(
        store,
        max_artifact_bytes=settings.artifact_max_bytes,
        max_attempt_bytes=settings.artifact_max_attempt_bytes,
    )


def _image(settings: Settings) -> str:
    if settings.workspace_root is None or settings.workspace_image is None:
        msg = "WORKSPACE_ROOT and WORKSPACE_IMAGE are required for execution"
        raise ConfigurationError(msg)
    if _release_enforced(settings):  # staging/production: the reviewed manifest's image id
        return _release_manifest().image_id
    # a pinned image id is what runs: immutable, unlike the tag it was verified under
    return settings.workspace_image_id or settings.workspace_image


def _release_enforced(settings: Settings) -> bool:
    return settings.app_env in ("staging", "production")


@lru_cache(maxsize=1)
def _release_manifest() -> ReleaseManifest:
    """Read once per process: what start verified is what every later container uses, even if the
    file on disk changes afterwards (a new manifest needs a restart)."""
    try:
        return load_release_manifest()
    except ManifestError as exc:
        raise ConfigurationError(f"execution_image_{exc.code}: {exc}") from None


def _require_release_identity(
    settings: Settings, state_of: Callable[[ReleaseManifest], str]
) -> None:
    """Staging and production run only the image the reviewed release manifest names: that exact
    reference (an immutable digest, never a tag), that image id, that platform. Nothing is pulled
    and no other image is tried; containers then run by the manifest's image id."""
    manifest = _release_manifest()
    if settings.workspace_image != manifest.reference or settings.workspace_image_id not in (
        None,
        manifest.image_id,
    ):
        msg = (
            "execution_image_not_approved: WORKSPACE_IMAGE must be exactly the reviewed release "
            f"reference {manifest.reference} (and WORKSPACE_IMAGE_ID, when set, its image id); "
            "a tag or any other image is refused in staging and production"
        )
        raise ConfigurationError(msg)
    state = state_of(manifest)
    problems = {
        "mismatch": "execution_image_mismatch: the local image is not the approved artifact",
        "platform_mismatch": (
            f"execution_image_platform_mismatch: the approved platform is {manifest.platform}"
        ),
        "missing": "execution_image_missing: the approved image is not on this machine",
    }
    if state == "verified":
        return
    msg = (
        f"{problems.get(state, 'execution_image_unverifiable: Docker could not verify the image')} "
        f"({manifest.reference}). The sandbox never pulls and no other image is used; load the "
        f"approved image by digest, or fix the manifest through review. {IMAGE_BUILD_HINT}"
    )
    raise ConfigurationError(msg)


def build_workspace_runtime(settings: Settings) -> DockerWorkspaceRuntime:
    adapters = execution_adapters(settings)  # fails fast without WORKSPACE_ROOT/WORKSPACE_IMAGE
    assert settings.workspace_root is not None  # noqa: S101
    return DockerWorkspaceRuntime(
        root=Path(settings.workspace_root),
        images={family: a.image for family, a in adapters.items()},
        containers={family: a.container for family, a in adapters.items()},
        policy=CommandPolicy(),
        limits=ContainerLimits(
            memory_mb=settings.workspace_memory_limit_mb,
            cpus=settings.workspace_cpu_limit,
            pids=settings.workspace_pids_limit,
            max_workspace_bytes=settings.workspace_disk_limit_mb * 1024 * 1024,
            max_entries=settings.workspace_max_entries,
            min_free_bytes=settings.workspace_min_free_mb * 1024 * 1024,
            monitor_interval_seconds=settings.workspace_monitor_interval_seconds,
            monitor_stall_seconds=settings.workspace_monitor_stall_seconds,
            file_size_bytes=settings.workspace_file_size_bytes,
        ),
        dependency_root=dependency_root(settings) if settings.artifact_root else None,
    )


def dependency_root(settings: Settings) -> Path:
    if settings.artifact_root is None:
        msg = "ARTIFACT_ROOT is required for dependency bundles"
        raise ConfigurationError(msg)
    return Path(settings.artifact_root) / "dependency-bundles"


async def _reap_dependency_orphans(preparer: DockerDependencyPreparer) -> None:
    """Best-effort startup cleanup of containers/temp dirs left by a dead worker."""
    with contextlib.suppress(OSError, DependencyPolicyError, TimeoutError):
        await asyncio.wait_for(preparer.reap_orphans(), timeout=5.0)
    egress = preparer.egress
    if isinstance(egress, ResolverEgress):
        with contextlib.suppress(OSError, DependencyPolicyError, TimeoutError):
            await asyncio.wait_for(egress.reap_orphans(), timeout=5.0)
    with contextlib.suppress(OSError):
        await asyncio.to_thread(preparer.sweep_stale)


def build_dependency_preparer(settings: Settings) -> DockerDependencyPreparer:
    runner = SubprocessRunner()
    return DockerDependencyPreparer(
        root=dependency_root(settings),
        image=_image(settings),
        index_url=settings.dependency_index_url,
        runner=runner,
        corporate_ca_file=settings.corporate_ca_file,
        cpus=settings.workspace_cpu_limit,
        egress=ResolverEgress(
            runner=runner,
            image=_image(settings),
            allow_hosts=egress_hosts(settings.dependency_index_url),
            network=settings.dependency_resolver_network,
            lifetime_seconds=settings.dependency_timeout_seconds + 120,
        ),
        verifier=MetadataVerifier(
            settings.dependency_index_url,
            allow_unverified_index=settings.dependency_allow_unverified_index,
            corporate_ca_file=settings.corporate_ca_file,
        ),
        max_packages=settings.dependency_max_packages,
        max_bytes=settings.dependency_max_bytes,
        timeout_seconds=settings.dependency_timeout_seconds,
    )


def build_reference_tools(
    settings: Settings, usage: UsageTracker | None = None
) -> Callable[[str], list[BaseTool]] | None:
    """The agent's harness-side research tools (search_docs when the Anthropic provider and
    REFERENCE_SEARCH_ENABLED allow it, and fetch_reference), or None when no domain is
    allow-listed. Built afresh per phase run (per-phase budgets); searches are costed."""
    if not settings.reference_allowed_hosts:
        return None
    hosts = sorted(settings.reference_allowed_hosts)
    fetcher = HttpReferenceFetcher(
        allowed_hosts=hosts,
        max_bytes=settings.reference_max_bytes,
        timeout_seconds=settings.reference_timeout_seconds,
        max_url_chars=settings.reference_max_url_chars,
        max_redirects=settings.reference_max_redirects,
    )
    searcher = None
    if (
        settings.reference_search_enabled
        and settings.llm_provider == "anthropic"
        and settings.anthropic_api_key is not None
        and settings.llm_model
    ):
        searcher = AnthropicDocumentSearch(
            api_key=settings.anthropic_api_key.get_secret_value(),
            model=settings.llm_model,
            allowed_hosts=hosts,
            secondary_hosts=sorted(settings.reference_secondary_hosts),
            max_hits=settings.reference_search_max_hits,
            max_url_chars=settings.reference_max_url_chars,
        )

    def tools(thread_id: str) -> list[BaseTool]:
        out = [
            build_reference_tool(
                fetcher,
                max_calls=settings.reference_max_fetches,
                thread_id=thread_id,
                max_url_chars=settings.reference_max_url_chars,
            )
        ]
        if searcher is not None:

            async def record(result: SearchResult) -> None:
                if usage is not None:
                    await usage.record_search(thread_id, result)

            out.insert(
                0,
                build_search_tool(
                    searcher,
                    max_calls=settings.reference_max_searches,
                    on_result=record,
                    allowed=(lambda: usage.search_allowed(thread_id)) if usage else None,
                    thread_id=thread_id,
                ),
            )
        return out

    return tools


def execution_adapters(
    settings: Settings, preparer: DependencyPreparer | None = None
) -> dict[str, ExecutionAdapter]:
    """The one toolchain family -> execution adapter mapping every execution part is derived
    from. Repository execution is Python only, so the single entry uses WORKSPACE_IMAGE; a profile
    declaring another toolchain is BLOCKED before any work."""
    return {
        "python": python_adapter(
            image=_image(settings),
            max_packages=settings.dependency_max_packages,
            index_url=settings.dependency_index_url,
            preparer=preparer,
        )
    }


def execution_images(settings: Settings) -> dict[str, str]:
    """Toolchain family -> execution image (from `execution_adapters`)."""
    return {family: a.image for family, a in execution_adapters(settings).items()}


def build_sandbox_manager(settings: Settings) -> SandboxManager:
    adapters = execution_adapters(settings)
    return SandboxManager(
        image=_image(settings),
        images={family: a.image for family, a in adapters.items()},
        containers={family: a.container for family, a in adapters.items()},
        limits=SandboxLimits(
            cpus=settings.workspace_cpu_limit,
            memory_mb=settings.workspace_memory_limit_mb,
            pids=settings.workspace_pids_limit,
            disk_bytes=settings.workspace_disk_limit_mb * 1024 * 1024,
            command_timeout_seconds=settings.deep_agent_execute_timeout_seconds,
            lifetime_seconds=settings.workspace_timeout_seconds,
            max_entries=settings.workspace_max_entries,
            min_free_bytes=settings.workspace_min_free_mb * 1024 * 1024,
            file_size_bytes=settings.workspace_file_size_bytes,
        ),
        runner=SubprocessRunner(),
        root_label=workspace_root_label(Path(settings.workspace_root))
        if settings.workspace_root
        else None,
    )


def workspace_reap_policy(settings: Settings) -> ReapPolicy:
    grace = settings.workspace_reaper_grace_seconds
    return ReapPolicy(
        grace_seconds=grace,
        ambiguous_after_seconds=settings.workspace_timeout_seconds + grace,
        quarantine_retention_seconds=settings.workspace_quarantine_retention_seconds,
    )


def build_workspace_reaper(
    settings: Settings,
    runtime: DockerWorkspaceRuntime,
    leases: JobLeaseReader,
    changes: CodeChangeService,
) -> Callable[[], Coroutine[Any, Any, int]]:
    """One reaper pass over WORKSPACE_ROOT, deciding from the job items and attempts (worker
    start-up and the maintenance loop). Bounded; never raises."""
    ownership = StoreOwnershipReader(
        leases, ServiceAttemptStatus(changes), lambda: datetime.now(UTC)
    )
    policy = workspace_reap_policy(settings)

    async def reap() -> int:
        try:
            return await asyncio.wait_for(
                runtime.reap_stale_workspaces(ownership, policy), timeout=30.0
            )
        except Exception as exc:  # best effort: never stops start-up or the maintenance loop
            _log.warning("workspace_reaper_failed", error=type(exc).__name__)
            return 0

    return reap


# ---- worker ---------------------------------------------------------------------------------
@dataclass
class WorkerApp:
    worker: Worker
    runner: WorkflowRunner
    changes: CodeChangeService
    costs: CostReporter


def build_price_table(settings: Settings) -> PriceTable:
    return (
        PriceTable.from_file(settings.llm_pricing_file)
        if settings.llm_pricing_file
        else PriceTable()
    )


def build_cost_reporter(
    query: CostQuery,
    settings: Settings,
    changes: CodeChangeService,
    session_id: uuid.UUID,
    write: Callable[[str], Any] = sys.stdout.write,
) -> CostReporter:
    """Cost reports from the usage ledger `query` (any `CostQuery` adapter)."""

    async def status_of(attempt_id: uuid.UUID) -> tuple[str, bool]:
        attempt = await changes.get_attempt(attempt_id)
        return attempt.status.value, attempt.terminal

    def flushed(text: str) -> None:
        write(text)
        with contextlib.suppress(Exception):
            sys.stdout.flush()

    return CostReporter(
        query,
        build_price_table(settings),
        provider=settings.llm_ledger_provider,
        primary_model=settings.llm_model or "-",
        session_id=session_id,
        status_of=status_of,
        write=flushed,
    )


def build_change_service(settings: Settings, aws: AwsClients) -> CodeChangeService:
    table = app_table(settings, aws)
    return open_change_service(settings, lambda: DynamoChangeUnitOfWork(table))


def require_execution_image(
    settings: Settings,
    check: Callable[[str], str] | None = None,
    identity: Callable[[str, str | None], str] | None = None,
    release: Callable[[ReleaseManifest], str] | None = None,
) -> None:
    """Fail fast, before the worker takes a job, when WORKSPACE_IMAGE is not built locally or was
    built before the current test result protocol (its label). Nothing is pulled (the sandbox runs
    with --pull never); the remedy is the local build. A worker without WORKSPACE_ROOT or
    WORKSPACE_IMAGE is refused later by worker_app with its own message."""
    if settings.workspace_root is None or settings.workspace_image is None:
        return
    _require_image_identity(settings, identity or image_identity_state)
    if _release_enforced(settings):
        _require_release_identity(settings, release or release_image_state)
    image = _image(settings)  # the pinned id when configured: the image that will really run
    state = (check or check_image_present)(image)
    if state == "missing":
        msg = (
            f"execution image {image} is not built on this machine "
            f"(the sandbox never pulls images). {IMAGE_BUILD_HINT}"
        )
        raise ConfigurationError(msg)
    if state == "outdated":
        msg = (
            f"execution image {image} was built before the current test "
            f"result protocol ({TEST_RESULT_PROTOCOL}): validation would block every attempt. "
            f"Rebuild it from this checkout. {IMAGE_BUILD_HINT}"
        )
        raise ConfigurationError(msg)
    if state != "present":
        msg = "Docker is not reachable: start Docker Desktop (or the daemon), then retry"
        raise ConfigurationError(msg)


def _require_image_identity(settings: Settings, verify: Callable[[str, str | None], str]) -> None:
    """The pin (WORKSPACE_IMAGE_ID or a name@sha256 WORKSPACE_IMAGE) must hold; a mutable tag
    alone is allowed only until REQUIRE_PINNED_EXECUTION_IMAGE is set. Never pulls, never falls back
    to another image."""
    assert settings.workspace_image is not None  # noqa: S101
    state = verify(settings.workspace_image, settings.workspace_image_id)
    if state == "verified":
        return
    if state == "unpinned":
        # staging and production never trust a movable tag
        if settings.require_pinned_execution_image or settings.app_env in ("staging", "production"):
            msg = (
                "the execution image must be pinned (REQUIRE_PINNED_EXECUTION_IMAGE, or APP_ENV "
                "staging/production) but it is a mutable tag: "
                "set WORKSPACE_IMAGE_ID=sha256:<image id> (docker image inspect --format "
                "'{{.Id}}' <image>) or a name@sha256:<digest> WORKSPACE_IMAGE"
            )
            raise ConfigurationError(msg)
        _log.warning("execution_image_unpinned", image=settings.workspace_image)
        return
    if state == "docker_unavailable":
        msg = "Docker is not reachable: start Docker Desktop (or the daemon), then retry"
        raise ConfigurationError(msg)
    msg = (
        "the local execution image does not match the pin (WORKSPACE_IMAGE_ID / the "
        f"WORKSPACE_IMAGE digest): it is {state}. Nothing is pulled and no other image is used. "
        f"Rebuild or load the pinned image, or correct the pin. {IMAGE_BUILD_HINT}"
    )
    raise ConfigurationError(msg)


def require_worker_environment(settings: Settings) -> None:
    """The worker's staging/production rule: real AWS Bedrock only (the Claude API is for local
    development and tests). Other processes (the webhook Lambda) need no model provider."""
    if settings.app_env in ("staging", "production") and settings.llm_provider != "bedrock":
        msg = f"{settings.app_env} worker requires LLM_PROVIDER=bedrock (anthropic is local only)"
        raise ConfigurationError(msg)


@asynccontextmanager
async def worker_app(settings: Settings, aws: AwsClients | None = None) -> AsyncIterator[WorkerApp]:
    """Everything the worker needs, built once. Fails fast on missing configuration (in staging
    and production also on a provider other than bedrock) and on a missing application or
    checkpoint table."""
    require_worker_environment(settings)
    tracing = configure_tracing(settings)  # LangSmith: worker only, off unless configured
    clients = aws or AwsClients(settings)
    jira = build_jira_reader(settings)
    if jira is None:
        msg = "JIRA_BASE_URL, JIRA_EMAIL and JIRA_API_TOKEN are required for the worker"
        raise ConfigurationError(msg)
    auth = build_github_credentials(settings)
    if auth is None:
        msg = "GITHUB_PAT_TOKENS (or GITHUB_PAT_TOKEN) is required for the worker"
        raise ConfigurationError(msg)
    changes = build_change_service(settings, clients)
    runtime = build_workspace_runtime(settings)
    usage_store = build_usage_store(settings, clients)
    queue = build_job_queue(settings, clients)
    costs = build_cost_reporter(usage_store, settings, changes, uuid.uuid4())
    prices = build_price_table(settings)
    if settings.llm_model and not prices.knows(settings.llm_model):
        _log.warning(
            "llm_model_unpriced",
            model=settings.llm_model,
            note="costs are reported as unknown until LLM_PRICING_FILE prices this model; the "
            "phase budget uses the matching Claude list price when one exists",
        )
    usage = UsageTracker(
        usage_store,
        build_price_table(settings),
        provider=settings.llm_ledger_provider,
        model=settings.llm_model or "-",
        session_id=costs.session_id,
        phase_budget_usd=Decimal(str(settings.llm_max_cost_per_phase_usd)),
        campaign=build_campaign_ledger(settings, clients),
        max_input_tokens=settings.llm_context_tokens,
        max_output_tokens=settings.llm_max_output_tokens,
    )
    try:
        await require_tables(settings, clients)
        saver = dynamodb_checkpointer(clients, settings)
        artifacts = build_artifact_service(settings, clients)
        # every app-posted comment is stored before it is posted and retried (durable reporting)
        reporter = DurableJiraReporter(
            build_jira_reporter(settings),
            DynamoJiraReportStore(app_table(settings, clients)),
        )
        github_policy = build_github_policy(settings)
        # one live resolver (same extractor and checks) for single- and multi-repository Stories
        resolver = build_live_repository_resolver(auth, settings, github_policy)
        coordinator = build_coordinator(
            settings,
            store=DynamoMultiRepoStore(app_table(settings, clients)),
            queue=queue,
            usage=usage_store,
            changes=changes,
            artifacts=artifacts,
            resolver=resolver,
            reporter=reporter,
        )
        revisions = DynamoRevisionStore(app_table(settings, clients))
        preparer = build_dependency_preparer(settings)
        await _reap_dependency_orphans(preparer)
        adapters = execution_adapters(settings, preparer)  # every execution part derives from it
        reap_workspaces = build_workspace_reaper(settings, runtime, queue, changes)
        await reap_workspaces()  # start-up pass; then every maintenance round (periodic below)
        require_browser_image(settings)  # before any browser container can be created
        browser = build_browser_provider(settings, artifacts)
        if browser is not None:
            await _reap_browser_orphans()
        deps = StepDependencies(
            changes=changes,
            profiles=ProfileReader(),
            baselines=build_baseline_provider(auth, github_policy),
            runtime=runtime,
            sandboxes=build_sandbox_manager(settings),
            agent=CodingAgent(
                build_chat_model(settings),
                CodingAgentConfig(
                    recursion_limit=settings.deep_agent_recursion_limit,
                    run_timeout_seconds=settings.deep_agent_run_timeout_seconds,
                    clear_tool_outputs_tokens=settings.llm_context_tokens // 2,
                    max_model_calls=settings.deep_agent_max_model_calls,
                    max_tool_calls=settings.agent_max_tool_calls_per_run,
                    max_phase_cost_usd=settings.llm_max_cost_per_phase_usd,
                    browser_max_actions=settings.browser_max_actions,
                    browser_navigation_timeout_ms=settings.browser_navigation_timeout_ms,
                    browser_action_timeout_ms=settings.browser_action_timeout_ms,
                    browser_max_screenshots=settings.browser_max_screenshots_per_attempt,
                    browser_screenshots=settings.browser_screenshot_enabled,
                    provider=settings.llm_provider,
                ),
                build_reference_tools(settings, usage),
                usage.handlers,
            ),
            engine=validation_engine(runtime, adapters),
            artifacts=artifacts,
            jira=jira,
            publishers=build_delivery_publishers(settings, auth, github_policy),
            reporter=reporter,
            delivery_enabled=settings.code_change_delivery_enabled,
            pr_create_enabled=settings.github_pr_create_enabled,
            max_repairs=settings.max_repair_attempts,
            dependencies=preparer,
            dependency_toolchains={family: a.dependencies for family, a in adapters.items()},
            approval_mode=settings.workflow_approval_mode,
            manual_final_approval=settings.manual_final_approval_required(),
            max_dependency_packages=settings.dependency_max_packages,
            dependency_index_url=settings.dependency_index_url,
            multirepo=coordinator,
            toolchains=frozenset(adapters),
            attachments=build_attachment_collector(settings, jira, artifacts),
            browser=browser,
            revisions=revisions,
            max_review_revisions=settings.agent_max_review_revisions,
            allow_unvalidated_delivery=settings.allow_unvalidated_delivery,
        )
        steps = CodeChangeSteps(deps)
        runner = WorkflowRunner(build_graph(steps, saver))
        # ends what a DEAD job leaves behind, whichever path recorded it DEAD
        recovery = AttemptRecovery(
            changes=changes,
            report=steps.cleanup,
            complete=steps.report,
            coordinator=coordinator,
            delivered=steps.pull_request_created,
        )
        intake = IntakeHandler(
            changes=changes,
            jira=jira,
            resolver=resolver,
            mappings=build_repository_mappings(settings, clients),
            start=costs.around(runner.start),
            reporter=deps.reporter,
            coordinator=coordinator,
            recovery=recovery,
        )
        # same-PR review revisions (ADR-022): the PR state is read with the publisher's owner PAT
        revise = ReviseHandler(
            changes=changes,
            revisions=revisions,
            comments=jira,
            pull_requests=deps.publishers.get(GITHUB_KEY),  # type: ignore[arg-type]
            start=costs.around(runner.start),
            reporter=deps.reporter,
            max_revisions=settings.agent_max_review_revisions,
            recovery=recovery,
        )
        deps.revision_check = revise.precheck  # author and PR re-checked right before the push
        handlers: dict[str, Any] = {
            INTAKE: intake,
            RESUME: ResumeHandler(
                runner.resume,
                changes=changes,
                coordinator=coordinator,
                report=steps.cleanup,  # the once-per-attempt Jira report (checkpoint_expired)
                around=costs.around,
            ),
            CHILD: ChildHandler(
                coordinator=coordinator, changes=changes, start=costs.around(runner.start)
            ),
            PARENT_REPORT: ParentReportHandler(coordinator=coordinator),
            REVISE: revise,
        }
        worker = Worker(
            queue,
            handlers,
            lease_seconds=settings.job_lease_seconds,
            heartbeat_seconds=settings.job_heartbeat_seconds,
            concurrency=settings.max_concurrent_jobs,
            relay_seconds=settings.job_relay_seconds,
            sweep_seconds=settings.job_sweep_seconds,
            on_dead={
                INTAKE: intake.on_dead,
                RESUME: recovery.resume_dead,
                CHILD: recovery.child_dead,
                PARENT_REPORT: parent_report_dead(coordinator),
                REVISE: revise.on_dead,
            },
            periodic=[
                ("jira_report_retry", reporter.retry_due),
                ("workspace_reaper", reap_workspaces),
            ],
            # every job gets its own GitHub request budget (ACCA_GITHUB_MAX_REQUESTS_PER_JOB)
            job_context=lambda _job: request_budget(settings.github_max_requests_per_job),
        )
        note_manual_final_approval(settings)
        yield WorkerApp(worker, runner, changes, costs)
    finally:
        if not await drain_teardowns(
            wait_seconds=30.0
        ):  # a cancelled phase's cleanup, not abandoned
            _log.warning("sandbox_teardown_unfinished_at_shutdown")
        await jira.aclose()
        if tracing:
            flush_traces()


def note_manual_final_approval(settings: Settings) -> None:
    """Startup warning: automatic mode does not approve FINAL when a draft PR can be opened."""
    if settings.workflow_approval_mode != "automatic":
        return
    if not settings.manual_final_approval_required():
        return
    _log.warning(
        "manual_final_approval_required",
        app_env=settings.app_env,
        note="FINAL stays manual while code-change delivery is enabled; "
        "WORKFLOW_APPROVAL_MODE=automatic does not apply to FINAL",
    )


def parent_report_dead(coordinator: Coordinator) -> Callable[[Job], Coroutine[Any, Any, None]]:
    """on_dead of `code_change.parent_report`: settle the parent's report projection."""

    async def hook(job: Job) -> None:
        try:
            parent_id = uuid.UUID(str(job.payload["parent_id"]))
        except (KeyError, ValueError):
            return
        await coordinator.settle_report(parent_id)

    return hook


def build_coordinator(
    settings: Settings,
    *,
    store: MultiRepoStore,
    queue: JobQueue,
    usage: CostQuery,
    changes: CodeChangeService,
    artifacts: Any,
    resolver: LiveRepositoryResolver,
    reporter: Any,
) -> Coordinator:
    """The multi-repository coordinator over the given store, job queue and usage ledger."""

    async def cost_of_issue(issue_key: str) -> str:
        return totals(r.record for r in await usage.rows(issue_keys=[issue_key])).money()

    return Coordinator(
        store=store,
        changes=changes,
        queue=queue,
        artifacts=artifacts,
        resolver=resolver,
        reporter=reporter,
        max_repositories=settings.multi_repo_max_repositories,
        max_job_attempts=settings.job_max_attempts,
        cost_of_issue=cost_of_issue,
    )


def validation_engine(
    runtime: DockerWorkspaceRuntime, adapters: Mapping[str, ExecutionAdapter]
) -> Any:
    from ai_code_change_agent.validation.engine import ValidationEngine

    return ValidationEngine(runtime, toolchains={f: a.checks for f, a in adapters.items()})
