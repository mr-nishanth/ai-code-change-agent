"""Typed settings: the environment variable contract of the AI Code Change Agent.

Every variable is documented in .env.example and docs/CONFIGURATION.md. Secrets (the GitHub
fine-grained PAT, Jira and model keys...) are SecretStr and never logged.
Production-like environments fail fast when required configuration is missing.
"""

import ipaddress
import json
import os
import re
import tomllib
from decimal import Decimal
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import (
    Field,
    PrivateAttr,
    SecretStr,
    ValidationInfo,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.core.reference_hosts import DEFAULT_SOURCES_FILE, load_reference_sources
from ai_code_change_agent.domain.attachments import SUPPORTED_TYPES as ATTACHMENT_SUPPORTED_TYPES
from ai_code_change_agent.domain.browser.destinations import (
    canonical_host,
    parse_ip,
    valid_host_name,
)

Environment = Literal["development", "test", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]
_PROJECT_KEY = re.compile(r"[A-Z][A-Z0-9_]{1,31}")
_AWS_REGION = re.compile(r"[a-z]{2}(-[a-z]+)+-[0-9]{1,2}")
_DYNAMODB_TABLE = re.compile(r"[A-Za-z0-9_.-]{3,255}")
_SQS_QUEUE = re.compile(r"[A-Za-z0-9_-]{1,80}")
_S3_BUCKET = re.compile(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]")
# A local AWS endpoint override (Floci): loopback, or a single-label Docker host (acca-floci).
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_DOCKER_HOST = re.compile(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?")
# A fine-grained personal access token. A classic token (ghp_) carries account-wide scopes and no
# repository selection; GITHUB_ALLOW_CLASSIC_TOKENS=false refuses it.
GITHUB_PAT_RE = re.compile(r"github_pat_[A-Za-z0-9_]{20,250}")
GITHUB_CLASSIC_TOKEN_RE = re.compile(r"ghp_[A-Za-z0-9]{36,251}")
_EMAIL = re.compile(
    r"[^\s<>@,;\"]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?\.[A-Za-z]{2,63}"
)


def github_token_allowed(token: str, *, allow_classic: bool) -> bool:
    if GITHUB_PAT_RE.fullmatch(token):
        return True
    return allow_classic and GITHUB_CLASSIC_TOKEN_RE.fullmatch(token) is not None


# A GitHub owner (user or organisation) login: the same rule as domain/repositories/selection.py.
GITHUB_OWNER_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}")
# A Jira custom field id, never a system field.
JIRA_CUSTOM_FIELD_RE = re.compile(r"customfield_[0-9]{1,18}")
MAX_GITHUB_OWNERS = 50
_LANGUAGE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 +#.'-]{0,39}")
_IMAGE = re.compile(r"[a-z0-9][a-z0-9._/-]{0,199}(:[A-Za-z0-9._-]{1,128})?(@sha256:[0-9a-f]{64})?")
_EMPTY_IS_UNSET = (
    "legacy_max_repair_attempts",
    "jira_base_url",
    "browser_credentials_file",
    "corporate_ca_file",
    "jira_email",
    "jira_api_token",
    "jira_webhook_secret",
    "jira_options_field",
    "git_commit_identity_name",
    "git_commit_identity_email",
    "github_pat_token",
    "github_pat_tokens",
    "github_pat_token_owner",
    "llm_model",
    "anthropic_api_key",
    "bedrock_region",
    "langsmith_api_key",
    "langsmith_endpoint",
    "langsmith_workspace_id",
    "langsmith_agent_id",
    "langsmith_project",
    "bedrock_credentials_profile",
    "workspace_root",
    "artifact_root",
    "workspace_image",
    "workspace_image_id",
    "aws_endpoint_url",
    "bedrock_endpoint_url",
    "approval_signing_key",
)


# ---- path settings ----------------------------------------------------------------------------
# A path setting may be absolute, start with ~/ (the current user's home), or be relative. Relative
# values resolve against the repository checkout (found from this package's location, never the
# process cwd); outside a checkout (an installed wheel, the Lambda ZIP) against the cwd as before.
# Storage roots and the credentials file must say so explicitly with ./ (./var/workspaces): a bare
# relative value stays an error there. '..' is refused everywhere. Paths are never resolve()d, so
# a symlinked component still reaches ensure_private_root and the credentials loader, which refuse
# it.
_PROJECT_NAME = "ai-code-change-agent"
# Storage roots the settings may create the parent of (the git-ignored var/ of the checkout).
_STORAGE_ROOT_SETTINGS = {"workspace_root": "WORKSPACE_ROOT", "artifact_root": "ARTIFACT_ROOT"}


def find_repository_root(start: Path) -> Path | None:
    """The nearest directory above `start` whose pyproject.toml names this project, or None."""
    for parent in start.parents:
        marker = parent / "pyproject.toml"
        try:
            with marker.open("rb") as handle:
                doc = tomllib.load(handle)
        except (OSError, tomllib.TOMLDecodeError):
            continue
        project = doc.get("project")
        if isinstance(project, dict) and project.get("name") == _PROJECT_NAME:
            return parent
    return None


@lru_cache(maxsize=1)
def repository_root() -> Path | None:
    """The checkout this package runs from (symlink-free, absolute), or None when installed."""
    return find_repository_root(Path(__file__).resolve())


def resolve_path_setting(value: str | Path, name: str, *, bare_relative: bool = True) -> Path:
    """An absolute path for a path setting. `name` (the variable, never the value) is used in
    error messages. Raises ValueError for '..', a ~user form, or (unless `bare_relative`) a
    relative value without the explicit ./ prefix."""
    text = str(value).strip()
    if not text:
        raise ValueError(f"{name} must not be empty")
    if text.startswith("~"):
        if text != "~" and not text.startswith("~/"):
            raise ValueError(f"{name} supports only ~/ (your own home directory), not ~user")
        path = Path(text).expanduser()
        if not path.is_absolute():  # HOME unset or relative
            raise ValueError(f"{name} uses ~/ but the home directory is unknown")
    else:
        path = Path(text)
    if ".." in path.parts:
        raise ValueError(f"{name} must not contain '..'")
    if path.is_absolute():
        return path
    if not bare_relative and not text.startswith("./"):
        msg = (
            f"{name} must be absolute, start with ~/, or be repository-relative starting with ./"
            " (for example ./var/workspaces)"
        )
        raise ValueError(msg)
    return (repository_root() or Path.cwd().absolute()) / path


def _create_checkout_storage_parent(path: Path) -> None:
    """Create the missing parent of a storage root when that parent sits directly in the
    repository checkout (the git-ignored var/ of a fresh clone): one non-recursive mkdir, mode
    0700, only under a checkout directory this user owns. Anything else is left to
    ensure_private_root, which reports storage_root_parent_missing with the setting and path."""
    root = repository_root()
    parent = path.parent
    if root is None or parent.parent != root or parent.exists() or parent.is_symlink():
        return
    try:
        info = os.lstat(root)
        if info.st_uid != os.getuid():
            return
        parent.mkdir(mode=0o700)
    except FileExistsError:
        return
    except OSError:
        return  # reported later, with the setting, by ensure_private_root


def _split_set(value: object) -> object:
    if isinstance(value, str):
        return frozenset(v.strip() for v in value.split(",") if v.strip())
    return value


class _DuplicateKeyError(Exception):
    """A JSON object repeats a key (json.loads would silently keep the last value)."""


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    out: dict[str, object] = {}
    for key, value in pairs:
        if key in out:
            raise _DuplicateKeyError
        out[key] = value
    return out


def _owner_tokens(raw: SecretStr | None, allow_classic: bool = False) -> dict[str, SecretStr]:
    """GITHUB_PAT_TOKENS: a JSON object {"owner": "github_pat_..."}. Every owner a valid login
    (case-insensitive, unique), every token a fine-grained PAT (or a classic token when allowed),
    no fine-grained token twice: it reaches one owner only, while one classic token may serve
    several. Error messages never contain a token (nor the input)."""
    if raw is None:
        return {}
    try:
        parsed = json.loads(raw.get_secret_value(), object_pairs_hook=_unique_pairs)
    except _DuplicateKeyError:
        msg = "GITHUB_PAT_TOKENS names the same owner twice (owners are case-insensitive)"
        raise ValueError(msg) from None
    except ValueError:
        msg = 'GITHUB_PAT_TOKENS must be a JSON object {"owner": "github_pat_..."}'
        raise ValueError(msg) from None
    if not isinstance(parsed, dict) or not parsed:
        msg = 'GITHUB_PAT_TOKENS must be a non-empty JSON object {"owner": "github_pat_..."}'
        raise ValueError(msg)
    if len(parsed) > MAX_GITHUB_OWNERS:
        msg = f"GITHUB_PAT_TOKENS holds more than {MAX_GITHUB_OWNERS} owners"
        raise ValueError(msg)
    out: dict[str, SecretStr] = {}
    seen: set[str] = set()
    for owner, token in parsed.items():
        key = owner.strip().lower() if isinstance(owner, str) else ""
        if not GITHUB_OWNER_RE.fullmatch(key):
            msg = "GITHUB_PAT_TOKENS has a key that is not a GitHub user or organisation login"
            raise ValueError(msg)
        if key in out:
            msg = "GITHUB_PAT_TOKENS names the same owner twice (owners are case-insensitive)"
            raise ValueError(msg)
        if not isinstance(token, str) or not github_token_allowed(
            token, allow_classic=allow_classic
        ):
            msg = (
                "GITHUB_PAT_TOKENS values must be fine-grained personal access tokens "
                "(classic tokens are refused by GITHUB_ALLOW_CLASSIC_TOKENS=false)"
            )
            raise ValueError(msg)
        if token in seen and GITHUB_PAT_RE.fullmatch(token):
            msg = "GITHUB_PAT_TOKENS uses the same token for two owners (one token, one owner)"
            raise ValueError(msg)
        seen.add(token)
        out[key] = SecretStr(token)
    return out


class Settings(BaseSettings):
    # hide_input_in_errors: a validation error never echoes the loaded values (tokens included).
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        hide_input_in_errors=True,
    )

    # ---- application ----------------------------------------------------------------------
    app_env: Environment = "development"
    app_name: str = Field(default="ai-code-change-agent", pattern=r"^[a-z][a-z0-9-]{1,62}$")
    log_level: LogLevel = "INFO"
    log_json: bool = True

    # ---- AWS: DynamoDB, SQS and S3 (integrations/aws/clients.py) ------------------------------
    # ACCA_-prefixed names so the standard AWS_* variables of a shell never configure the app.
    # development/test must point at the local emulator (Floci); staging/production must not set
    # an endpoint and use the default AWS credential chain of the process.
    aws_region: str = Field(default="us-east-1", validation_alias="ACCA_AWS_REGION")
    aws_endpoint_url: str | None = Field(default=None, validation_alias="ACCA_AWS_ENDPOINT_URL")
    dynamodb_table_name: str = Field(
        default="acca-local-app", validation_alias="ACCA_DYNAMODB_TABLE_NAME"
    )
    dynamodb_checkpoint_table_name: str = Field(
        default="acca-local-checkpoints", validation_alias="ACCA_DYNAMODB_CHECKPOINT_TABLE_NAME"
    )
    dynamodb_repository_mappings_table_name: str = Field(
        default="acca-local-repository-mappings",
        validation_alias="ACCA_DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME",
    )
    sqs_job_queue_name: str = Field(
        default="acca-local-jobs", validation_alias="ACCA_SQS_JOB_QUEUE_NAME"
    )
    s3_bucket_name: str = Field(
        default="acca-local-artifacts", validation_alias="ACCA_S3_BUCKET_NAME"
    )
    # Retention (DynamoDB TTL; checkpoints also an S3 lifecycle rule on their offloaded payloads).
    # Checkpoints are only needed to resume a paused attempt; a Jira delivery record only has to
    # outlive Jira's redelivery window (hours) because the Story guard is permanent.
    checkpoint_ttl_days: int = Field(
        default=30, ge=1, le=365, validation_alias="ACCA_CHECKPOINT_TTL_DAYS"
    )
    jira_delivery_retention_days: int = Field(
        default=30, ge=1, le=365, validation_alias="ACCA_JIRA_DELIVERY_RETENTION_DAYS"
    )

    # ---- Jira (webhook intake, read-only REST, optional outcome comment) ---------------------
    jira_base_url: str | None = None
    jira_email: str | None = None
    jira_api_token: SecretStr | None = None
    jira_webhook_secret: SecretStr | None = None
    jira_project_keys: Annotated[frozenset[str], NoDecode] = frozenset()
    jira_webhook_event: str = "jira:issue_created"
    jira_webhook_max_body_bytes: int = Field(default=1_048_576, ge=1024, le=10_485_760)
    # The Jira multi-checkbox field (customfield_<number>) of the Story's task options ("Skip
    # validation", "No new tests", "No new test files", "No test file changes"); unset = none.
    jira_options_field: str | None = None
    jira_connect_timeout_seconds: float = Field(default=5.0, gt=0, le=60)
    jira_read_timeout_seconds: float = Field(default=20.0, gt=0, le=120)
    jira_max_retries: int = Field(default=3, ge=0, le=10)
    jira_max_response_bytes: int = Field(default=5_242_880, ge=1024, le=52_428_800)
    jira_comment_page_size: int = Field(default=100, ge=1, le=100)
    jira_max_comments: int = Field(default=500, ge=1, le=5000)
    jira_reporting_enabled: bool = False  # one outcome comment; off unless explicitly enabled
    # Story attachments for the coding agent (images, PDFs; docs/S2137-MULTIMODAL-ATTACHMENTS.md)
    jira_attachments_enabled: bool = True
    jira_attachment_allowed_types: Annotated[frozenset[str], NoDecode] = frozenset(
        {"image/png", "image/jpeg", "image/gif", "image/webp", "application/pdf"}
    )
    jira_attachment_max_bytes: int = Field(default=5_242_880, ge=1024, le=52_428_800)
    # Raw bytes travel base64-encoded (4/3 larger). The default keeps the encoded total plus the
    # 1 MiB request reserve under Bedrock's 20 MB request limit (13 MB -> ~17.3 MB encoded); the
    # collector also checks each provider's limit (domain/attachments.py PROVIDER_REQUEST_LIMITS)
    # and skips an attachment that would not fit, so a larger setting cannot overflow a request.
    jira_attachment_max_total_bytes: int = Field(default=13_000_000, ge=1024, le=25_165_824)
    jira_attachment_max_count: int = Field(default=5, ge=1, le=20)

    # ---- GitHub (fine-grained personal access token; worker only) -------------------------------
    # Repository access: Metadata read, Contents read/write, Pull requests read/write. In staging
    # and production it is injected into the worker environment from AWS Secrets Manager.
    # A fine-grained PAT reaches ONE owner (user or organisation): one token per owner, as a JSON
    # object {"owner": "github_pat_..."} (owner keys case-insensitive). The legacy single token
    # GITHUB_PAT_TOKEN is bound to exactly one owner: GITHUB_PAT_TOKEN_OWNER (required with it).
    github_pat_tokens: SecretStr | None = None
    github_pat_token: SecretStr | None = None
    github_pat_token_owner: str | None = None
    # Accept classic tokens (ghp_). On by default; false refuses them. A classic token reaches every
    # repository its user can, so only the mapping table limits which repositories ACCA works on.
    github_allow_classic_tokens: bool = True
    # The approved author AND committer of every commit ACCA creates (the worker requires both
    # when GITHUB_PR_CREATE_ENABLED=true).
    git_commit_identity_name: str | None = None
    git_commit_identity_email: str | None = None
    github_pr_create_enabled: bool = False
    code_change_delivery_enabled: bool = False
    # The second key of the "Skip validation" task option: without it such a Story is BLOCKED.
    allow_unvalidated_delivery: bool = False
    # A GitHub rate limit whose wait is at most this is waited out inline (once); a longer one
    # reschedules the job through the queue's retry path instead of holding a worker slot.
    github_rate_limit_inline_wait_seconds: float = Field(
        default=30.0, ge=0, le=120, validation_alias="ACCA_GITHUB_RATE_LIMIT_INLINE_WAIT_SECONDS"
    )
    # GitHub requests one job may send (a multi-repository fan-out or a loop cannot drain the
    # token's hourly quota); exceeding it fails the job with github_request_budget_exceeded.
    github_max_requests_per_job: int = Field(
        default=300, ge=10, le=5000, validation_alias="ACCA_GITHUB_MAX_REQUESTS_PER_JOB"
    )
    # Primary languages (as GitHub reports them) a Story's repository may have; comma-separated.
    # A repository that reports no language is accepted. The built-in profile runs Python.
    repository_languages: str = Field(
        default="Python", validation_alias="ACCA_REPOSITORY_LANGUAGES"
    )

    # ---- LLM and Deep Agent ---------------------------------------------------------------
    # anthropic: the Claude API for local development and tests.
    # bedrock: AWS Bedrock for staging and production (the only provider the worker accepts there;
    # enforced by composition.require_worker_environment, not by Settings).
    llm_provider: Literal["anthropic", "bedrock"] = "anthropic"
    llm_model: str | None = None
    anthropic_api_key: SecretStr | None = None
    # Bedrock credentials come from the standard AWS chain of the worker (IAM role, profile,
    # environment); never from this file. An optional named profile selects one of them.
    bedrock_region: str | None = None
    bedrock_credentials_profile: str | None = None
    # Local only (development/test): the Bedrock Runtime of the Floci emulator, whose `proxy`
    # backend forwards Converse to an OpenAI-compatible endpoint. Same guard as
    # ACCA_AWS_ENDPOINT_URL; the client then uses the dummy credentials test/test. Unset,
    # LLM_PROVIDER=bedrock is real AWS Bedrock (the only option in staging/production).
    bedrock_endpoint_url: str | None = Field(
        default=None, validation_alias="ACCA_BEDROCK_ENDPOINT_URL"
    )
    llm_request_timeout_seconds: float = Field(default=180.0, gt=0, le=1800)
    llm_max_retries: int = Field(default=2, ge=0, le=10)
    llm_max_output_tokens: int = Field(default=8192, ge=256, le=128_000)
    # The model's usable input window: drives Deep Agents' summarisation (compress at 85%) and the
    # agent's tool-output trimming (50%).
    llm_context_tokens: int = Field(default=128_000, ge=8_192, le=2_000_000)
    # Client-side pacing of model calls (empty = unlimited).
    llm_requests_per_minute: float | None = Field(default=None, gt=0, le=10_000)
    # Optional JSON price list overriding application/costs/pricing.py (absolute, ~/ or relative to
    # the repository checkout).
    llm_pricing_file: Path | None = None
    deep_agent_recursion_limit: int = Field(default=250, ge=10, le=5000)
    # Cost safety for any model: model calls and USD per agent phase run (planning,
    # implementation, correction). An attempt has at most 1 + AGENT_MAX_REPAIR_CYCLES phases.
    deep_agent_max_model_calls: int = Field(default=80, ge=5, le=1000)
    llm_max_cost_per_phase_usd: float = Field(default=2.0, gt=0, le=1000)
    # Shared ceiling across jobs. The phase cap above still applies. A new id starts a new
    # counter; it does not raise this ceiling. Default is the S2131 campaign stop.
    llm_campaign_budget_usd: Decimal = Field(default=Decimal("1.00"), gt=0, le=1000)
    llm_campaign_id: str = Field(default="s2131", pattern=r"^[a-z0-9][a-z0-9._-]{0,63}$")
    deep_agent_execute_timeout_seconds: int = Field(default=300, ge=5, le=3600)
    deep_agent_run_timeout_seconds: float = Field(default=5400, ge=60, le=86_400)  # per phase

    # ---- execution sandbox and artifacts ---------------------------------------------------
    workspace_root: str | None = None
    artifact_root: str | None = None
    workspace_image: str | None = None  # the Python execution image (the only toolchain)
    # Optional pin of that image: its full id (sha256:<64 hex>). The worker verifies the local image
    # has this id before taking a job and every container then runs by the id, so a moved tag
    # cannot change what runs. A `name@sha256:...` WORKSPACE_IMAGE is verified the same way.
    workspace_image_id: str | None = None
    # Refuse to start unless the execution image is pinned (an id or a digest reference).
    require_pinned_execution_image: bool = False
    workspace_cpu_limit: float = Field(default=1.0, gt=0, le=16)
    workspace_memory_limit_mb: int = Field(default=2048, ge=128, le=65_536)
    workspace_pids_limit: int = Field(default=256, ge=16, le=4096)
    workspace_disk_limit_mb: int = Field(default=1024, ge=16, le=65_536)
    workspace_timeout_seconds: int = Field(default=7200, ge=60, le=86_400)  # whole sandbox life
    # Layer-1 workspace limits (execution/docker/workspace_monitor.py): measured by the host while
    # commands run; a hard per-file bound is --ulimit fsize. Monitoring, not a filesystem quota.
    workspace_monitor_interval_seconds: float = Field(default=1.0, ge=0.1, le=60)
    # a scan that does not finish within this long fails the run closed (a hung filesystem)
    workspace_monitor_stall_seconds: float = Field(default=30.0, ge=1, le=3600)
    # at least the 5,000-file baseline cap, so a repository that fits can always be measured
    workspace_max_entries: int = Field(default=100_000, ge=5_000, le=10_000_000)
    workspace_min_free_mb: int = Field(default=1024, ge=1, le=1_048_576)  # 0 (off) is refused
    workspace_max_file_mb: int = Field(default=256, ge=1, le=65_536)  # one file (fsize)
    # Workspace reaper (worker start-up and every maintenance round)
    workspace_reaper_grace_seconds: int = Field(default=900, ge=60, le=86_400)
    workspace_quarantine_retention_seconds: int = Field(default=604_800, ge=3600, le=7_776_000)
    artifact_max_bytes: int = Field(default=5 * 1024 * 1024, ge=1024, le=64 * 1024 * 1024)
    artifact_max_attempt_bytes: int = Field(default=100 * 1024 * 1024, ge=1024, le=1024**3)

    # ---- dependency preparation (ADR-010) ---------------------------------------------------
    dependency_index_url: str = "https://pypi.org/simple"  # the only index the resolver may use
    dependency_max_packages: int = Field(default=60, ge=1, le=500)  # resolved wheels per bundle
    dependency_max_bytes: int = Field(default=300 * 1024 * 1024, ge=1024 * 1024, le=4 * 1024**3)
    dependency_timeout_seconds: float = Field(default=600.0, gt=0, le=3600)
    # accept wheels whose sha256 the index does not publish (recorded "unverified"); off by default
    dependency_allow_unverified_index: bool = False
    # --internal Docker network of the resolver; its only egress is the allow-list proxy
    dependency_resolver_network: str = Field(
        default="aica-dep-resolver", pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}$"
    )
    # Optional developer-supplied root PEM of a TLS-inspecting proxy, trusted by the resolver
    # container only (added to its default trust store; verification is never disabled).
    corporate_ca_file: Path | None = Field(default=None, validation_alias="ACCA_CORPORATE_CA_FILE")

    # ---- reference fetching (ADR-011): the agent's harness-side web fetch ---------------------
    # Trusted hosts live in a version-controlled file of exact host names (no subdomains, no
    # wildcards); a missing file means the tools are not offered, an invalid one fails startup.
    reference_sources_file: Path = Field(default=DEFAULT_SOURCES_FILE, validate_default=True)
    _reference_hosts: frozenset[str] = PrivateAttr(default=frozenset())
    _reference_secondary_hosts: frozenset[str] = PrivateAttr(default=frozenset())
    reference_max_fetches: int = Field(default=20, ge=1, le=200)  # per agent phase
    # Longest URL the agent may request (fetch_reference; search hits above it are dropped).
    reference_max_url_chars: int = Field(default=300, ge=50, le=2000)
    reference_max_redirects: int = Field(default=3, ge=0, le=10)  # each hop re-checked
    reference_search_max_hits: int = Field(default=8, ge=1, le=20)  # per search_docs call
    # Web search (Anthropic server-side tool, worker side) restricted to the same exact hosts.
    reference_search_enabled: bool = True
    reference_max_searches: int = Field(default=5, ge=1, le=50)  # per agent phase
    reference_max_bytes: int = Field(default=1_048_576, ge=1024, le=16 * 1024 * 1024)
    reference_timeout_seconds: float = Field(default=20.0, gt=0, le=120)

    # ---- dynamic browser access (S2138; worker only; off by default) ---------------------------
    # There is no list of permitted websites: the Jira Story names the target. These settings only
    # add infrastructure to the platform's hard-deny policy and bound the session.
    browser_enabled: bool = False
    browser_image: str | None = None  # default: the image shipped in docker/browser
    browser_session_timeout_seconds: int = Field(default=1800, ge=60, le=3600)
    browser_navigation_timeout_ms: int = Field(default=20_000, ge=1000, le=60_000)
    browser_action_timeout_ms: int = Field(default=8_000, ge=500, le=60_000)
    browser_max_actions: int = Field(default=40, ge=1, le=200)  # per agent phase
    browser_ignore_https_errors: bool = False  # internal sites with a private CA
    browser_deny_hosts: Annotated[frozenset[str], NoDecode] = frozenset()  # additions only
    browser_deny_ports: Annotated[frozenset[int], NoDecode] = frozenset()  # additions only
    browser_deny_cidrs: Annotated[frozenset[str], NoDecode] = frozenset()  # additions only
    # Host-bound website credentials (a local 0600 JSON file); unset: the agent cannot log in.
    browser_credentials_file: Path | None = None
    browser_screenshot_enabled: bool = True
    browser_screenshot_max_bytes: int = Field(default=3_750_000, ge=10_000, le=3_750_000)
    browser_max_screenshots_per_attempt: int = Field(default=10, ge=1, le=50)

    # ---- LangSmith tracing (worker only; off by default) ---------------------------------------
    # Story text and repository content appear in traces unless the hide flags are set.
    langsmith_tracing: bool = False
    langsmith_api_key: SecretStr | None = None
    langsmith_endpoint: str | None = None  # region or self-hosted API URL (default: US cloud)
    langsmith_workspace_id: str | None = None
    langsmith_agent_id: str | None = (
        None  # agent-based workspace (with LANGSMITH_AGENT_ENVIRONMENT)
    )
    langsmith_agent_environment: Literal["local", "development", "staging", "production"] = "local"
    langsmith_project: str | None = None  # project-based workspace (never with an agent id)
    langsmith_hide_inputs: bool = False
    langsmith_hide_outputs: bool = False

    # ---- jobs and workflow -------------------------------------------------------------------
    # automatic: PLAN and FINAL gates are decided by deterministic policy (hash-bound records,
    # actor policy:automatic). manual: an operator decides with `ai-code-change changes approve`.
    workflow_approval_mode: Literal["automatic", "manual"] = "automatic"
    # HMAC key for approval seals. Required in staging/production and whenever both delivery
    # flags are on. The key is not written to DynamoDB. Empty is unset.
    approval_signing_key: SecretStr | None = None
    approval_ttl_seconds: int = Field(default=86_400, ge=60, le=604_800)
    approval_authorized_actors: Annotated[frozenset[str], NoDecode] = frozenset()

    def approval_seal_required(self) -> bool:
        """A missing key must stop the process before it can treat a table row as an approval."""
        return self.app_env in ("staging", "production") or (
            self.code_change_delivery_enabled and self.github_pr_create_enabled
        )

    def manual_final_approval_required(self) -> bool:
        """Staging and production with delivery on: the FINAL gate is a person, even when
        WORKFLOW_APPROVAL_MODE is automatic. development and test are unchanged."""
        return (
            self.app_env in ("staging", "production")
            and self.code_change_delivery_enabled
            and self.github_pr_create_enabled
        )

    max_concurrent_jobs: int = Field(default=2, ge=1, le=5)  # architecture rule: at most five
    # at most 3,600 s, well under the SQS visibility-timeout cap of 43,200 s
    job_lease_seconds: int = Field(default=300, ge=30, le=3600)
    job_heartbeat_seconds: int = Field(default=60, ge=5, le=1800)
    job_max_attempts: int = Field(default=3, ge=1, le=10)
    # Dispatcher role of the worker: the outbox relay is only the fallback for a job whose direct
    # send after commit failed (and for the Lambda's intake jobs), the sweep only recovers lost
    # messages; each tick is at least one GSI3 Query, so these intervals set the idle read cost.
    job_relay_seconds: float = Field(default=30.0, ge=1, le=3600)
    job_sweep_seconds: float = Field(default=300.0, ge=10, le=86_400)
    multi_repo_max_repositories: int = Field(default=5, ge=2, le=20)  # per Story
    # Validated implementation cycles per attempt, the first implementation included (ruling R1):
    # 3 = the first run plus at most two repair runs. The one source of truth for the repair
    # budget; `max_repair_attempts` is derived from it.
    agent_max_repair_cycles: int = Field(default=3, ge=1, le=5)
    # Deprecated name: it counted repair runs only. Still read so an existing .env keeps its
    # behaviour (cycles = value + 1); setting it and a different AGENT_MAX_REPAIR_CYCLES is refused.
    legacy_max_repair_attempts: int | None = Field(
        default=None, ge=0, le=4, validation_alias="MAX_REPAIR_ATTEMPTS"
    )
    # Tool calls per agent phase run (LangChain ToolCallLimitMiddleware, exit_behavior="error"):
    # a run past it ends with agent_tool_call_limit. Never disabled.
    agent_max_tool_calls_per_run: int = Field(default=200, ge=10, le=5000)
    # Same-PR review revisions per pull request (ruling R8), counted durably from the revision
    # slots; reaching it refuses further `/acca revise` comments (REVISION_LIMIT_REACHED).
    agent_max_review_revisions: int = Field(default=3, ge=1, le=10)

    @property
    def max_repair_attempts(self) -> int:
        """Repair runs an attempt may spend: every cycle after the first one."""
        return self.agent_max_repair_cycles - 1

    # ---- validators ----------------------------------------------------------------------------
    @field_validator("repository_languages")
    @classmethod
    def _repository_languages(cls, value: str) -> str:
        names = [n.strip() for n in value.split(",")]
        if not any(names) or not all(_LANGUAGE.fullmatch(n) for n in names if n):
            msg = (
                "ACCA_REPOSITORY_LANGUAGES must be a comma-separated list of GitHub language "
                "names such as 'Python' or 'Python,Jupyter Notebook'"
            )
            raise ValueError(msg)
        return ",".join(n for n in names if n)

    @field_validator(*_EMPTY_IS_UNSET, mode="before")
    @classmethod
    def _empty_is_unset(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator(
        "jira_project_keys",
        "approval_authorized_actors",
        "jira_attachment_allowed_types",
        "browser_deny_hosts",
        "browser_deny_ports",
        "browser_deny_cidrs",
        mode="before",
    )
    @classmethod
    def _comma_separated(cls, value: object) -> object:
        return _split_set(value)

    @field_validator("jira_attachment_allowed_types")
    @classmethod
    def _attachment_types(cls, value: frozenset[str]) -> frozenset[str]:
        lowered = frozenset(v.lower() for v in value)
        unknown = sorted(lowered - ATTACHMENT_SUPPORTED_TYPES)
        if unknown:
            msg = "JIRA_ATTACHMENT_ALLOWED_TYPES entries must be among " + ", ".join(
                sorted(ATTACHMENT_SUPPORTED_TYPES)
            )
            raise ValueError(msg)
        return lowered

    @field_validator("browser_credentials_file")
    @classmethod
    def _browser_credentials_file(cls, value: Path | None) -> Path | None:
        # Deliberately absolute only (S2138): a secret's location is never implied by the cwd,
        # the checkout or HOME.
        if value is not None and (not value.is_absolute() or ".." in value.parts):
            msg = "BROWSER_CREDENTIALS_FILE must be an absolute path without '..'"
            raise ValueError(msg)
        return value

    @field_validator("corporate_ca_file", mode="before")
    @classmethod
    def _corporate_ca_file(cls, value: object) -> object:
        # absolute or ~/ only: a per-developer file kept outside the checkout, never committed
        if not isinstance(value, str | Path):
            return value
        text = str(value).strip()
        if not text:
            return None
        if "," in text or "\n" in text or "\r" in text:
            msg = "ACCA_CORPORATE_CA_FILE must not contain a comma or a newline"
            raise ValueError(msg)
        if not text.startswith(("/", "~")):
            msg = "ACCA_CORPORATE_CA_FILE must be an absolute path or start with ~/"
            raise ValueError(msg)
        return resolve_path_setting(text, "ACCA_CORPORATE_CA_FILE")

    @field_validator("llm_pricing_file", mode="before")
    @classmethod
    def _llm_pricing_file(cls, value: object) -> object:
        if value is None or value == "" or not isinstance(value, str | Path):
            return None if value == "" else value
        return resolve_path_setting(value, "LLM_PRICING_FILE")

    @field_validator("reference_sources_file", mode="before")
    @classmethod
    def _reference_sources_file(cls, value: object) -> object:
        if not isinstance(value, str | Path):
            return value
        return resolve_path_setting(value, "REFERENCE_SOURCES_FILE")

    @field_validator("browser_image")
    @classmethod
    def _browser_image(cls, value: str | None) -> str | None:
        if value is not None and not _IMAGE.fullmatch(value):
            msg = "BROWSER_IMAGE must be a plain image reference"
            raise ValueError(msg)
        return value

    @field_validator("browser_deny_hosts")
    @classmethod
    def _browser_deny_hosts(cls, value: frozenset[str]) -> frozenset[str]:
        out = frozenset(canonical_host(v) for v in value)
        if any(parse_ip(h) is None and not valid_host_name(h) for h in out):
            msg = "BROWSER_DENY_HOSTS entries must be host names or IP addresses"
            raise ValueError(msg)
        return out

    @field_validator("browser_deny_cidrs")
    @classmethod
    def _browser_deny_cidrs(cls, value: frozenset[str]) -> frozenset[str]:
        try:
            return frozenset(str(ipaddress.ip_network(v, strict=False)) for v in value)
        except ValueError:
            msg = "BROWSER_DENY_CIDRS entries must be IP networks such as 10.5.0.0/16"
            raise ValueError(msg) from None

    @field_validator("browser_deny_ports")
    @classmethod
    def _browser_deny_ports(cls, value: frozenset[int]) -> frozenset[int]:
        if any(not 1 <= p <= 65_535 for p in value):
            msg = "BROWSER_DENY_PORTS entries must be ports from 1 to 65535"
            raise ValueError(msg)
        return value

    @field_validator("jira_project_keys")
    @classmethod
    def _project_keys(cls, value: frozenset[str]) -> frozenset[str]:
        bad = sorted(v for v in value if not _PROJECT_KEY.fullmatch(v))
        if bad:
            msg = "JIRA_PROJECT_KEYS entries must be Jira project keys (e.g. SHOP)"
            raise ValueError(msg)
        return value

    @field_validator("jira_base_url")
    @classmethod
    def _https(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d{1,5})?/?", value):
            msg = "JIRA_BASE_URL must be an https:// origin without path, query or credentials"
            raise ValueError(msg)
        return value.rstrip("/")

    @field_validator("bedrock_region")
    @classmethod
    def _region(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[a-z]{2}(-[a-z]+)+-[0-9]{1,2}", value):
            msg = "BEDROCK_REGION must be an AWS region name such as us-east-1"
            raise ValueError(msg)
        return value

    @field_validator("aws_region")
    @classmethod
    def _aws_region(cls, value: str) -> str:
        if not _AWS_REGION.fullmatch(value):
            msg = "ACCA_AWS_REGION must be an AWS region name such as us-east-1"
            raise ValueError(msg)
        return value

    @field_validator("git_commit_identity_name")
    @classmethod
    def _identity_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        name = value.strip()
        if not name or len(name) > 100 or not name.isprintable() or set(name) & set("<>"):
            msg = "GIT_COMMIT_IDENTITY_NAME must be 1-100 printable characters without < or >"
            raise ValueError(msg)
        return name

    @field_validator("git_commit_identity_email")
    @classmethod
    def _identity_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not _EMAIL.fullmatch(value.strip()):
            msg = "GIT_COMMIT_IDENTITY_EMAIL must be an email address"
            raise ValueError(msg)  # the value itself is never part of the message
        return value.strip()

    @field_validator(
        "dynamodb_table_name",
        "dynamodb_checkpoint_table_name",
        "dynamodb_repository_mappings_table_name",
    )
    @classmethod
    def _table_name(cls, value: str) -> str:
        if not _DYNAMODB_TABLE.fullmatch(value):
            msg = "DynamoDB table names are 3-255 characters of A-Z, a-z, 0-9, '_', '-' and '.'"
            raise ValueError(msg)
        return value

    @field_validator("sqs_job_queue_name")
    @classmethod
    def _queue_name(cls, value: str) -> str:
        if not _SQS_QUEUE.fullmatch(value):
            msg = "ACCA_SQS_JOB_QUEUE_NAME must be a standard SQS queue name (1-80 of A-Za-z0-9_-)"
            raise ValueError(msg)
        return value

    @field_validator("s3_bucket_name")
    @classmethod
    def _bucket_name(cls, value: str) -> str:
        if not _S3_BUCKET.fullmatch(value) or ".." in value:
            msg = "ACCA_S3_BUCKET_NAME must be a lower-case S3 bucket name"
            raise ValueError(msg)
        return value

    @field_validator("bedrock_credentials_profile")
    @classmethod
    def _profile(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[A-Za-z0-9_.+=,@-]{1,64}", value):
            msg = "BEDROCK_CREDENTIALS_PROFILE must be a plain AWS profile name"
            raise ValueError(msg)
        return value

    @field_validator("workspace_root", "artifact_root")
    @classmethod
    def _storage_root(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None:
            return None
        name = _STORAGE_ROOT_SETTINGS[str(info.field_name)]
        path = resolve_path_setting(value, name, bare_relative=False)
        if not PurePosixPath(str(path)).is_absolute():
            raise ValueError(f"{name} must resolve to an absolute path")
        if not Path(value).is_absolute() and not value.startswith("~"):
            _create_checkout_storage_parent(path)  # ./var/... on a fresh clone
        return str(path)

    @field_validator("workspace_image")
    @classmethod
    def _image(cls, value: str | None) -> str | None:
        if value is not None and not _IMAGE.fullmatch(value):
            msg = "WORKSPACE_IMAGE must be a plain image reference"
            raise ValueError(msg)
        return value

    @field_validator("workspace_image_id")
    @classmethod
    def _image_id(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
            msg = "WORKSPACE_IMAGE_ID must be a full image id: sha256:<64 lowercase hex digits>"
            raise ValueError(msg)
        return value

    @field_validator("dependency_index_url")
    @classmethod
    def _index(cls, value: str) -> str:
        if not re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d{1,5})?(/[A-Za-z0-9._~/-]*)?", value):
            msg = "DEPENDENCY_INDEX_URL must be an https:// package index URL without credentials"
            raise ValueError(msg)
        return value.rstrip("/")

    @model_validator(mode="after")
    def _coherent(self) -> "Settings":
        sources = load_reference_sources(self.reference_sources_file)
        self._reference_hosts = sources.allowed_hosts
        self._reference_secondary_hosts = sources.secondary_hosts
        allow_classic = self.github_allow_classic_tokens
        if self.github_pat_token is not None and not github_token_allowed(
            self.github_pat_token.get_secret_value(), allow_classic=allow_classic
        ):
            msg = (
                "GITHUB_PAT_TOKEN must be a fine-grained personal access token (github_pat_...); "
                "classic tokens are refused by GITHUB_ALLOW_CLASSIC_TOKENS=false"
            )
            raise ValueError(msg)  # the value itself is never part of the message
        owners = _owner_tokens(self.github_pat_tokens, allow_classic)  # never echoes a value
        if self.github_pat_token is not None and self.github_pat_token_owner is None:
            # a fine-grained PAT reaches ONE resource owner and GitHub has no API that names it
            # (GET /user is the token's user, not an organisation owner): never guessed
            msg = "GITHUB_PAT_TOKEN needs GITHUB_PAT_TOKEN_OWNER (the owner it was created for)"
            raise ValueError(msg)
        if self.github_pat_token_owner is not None:
            if not GITHUB_OWNER_RE.fullmatch(self.github_pat_token_owner.strip()):
                msg = "GITHUB_PAT_TOKEN_OWNER must be a GitHub user or organisation login"
                raise ValueError(msg)
            if self.github_pat_token is None:
                msg = "GITHUB_PAT_TOKEN_OWNER needs GITHUB_PAT_TOKEN"
                raise ValueError(msg)
            if self.github_pat_token_owner.strip().lower() in owners:
                msg = "the same owner is configured in GITHUB_PAT_TOKENS and GITHUB_PAT_TOKEN_OWNER"
                raise ValueError(msg)
        if (
            self.github_pat_token is not None
            and GITHUB_PAT_RE.fullmatch(self.github_pat_token.get_secret_value())
            and any(
                t.get_secret_value() == self.github_pat_token.get_secret_value()
                for t in owners.values()
            )
        ):
            msg = "GITHUB_PAT_TOKEN is also configured in GITHUB_PAT_TOKENS (one token, one owner)"
            raise ValueError(msg)
        if self.jira_options_field is not None and not JIRA_CUSTOM_FIELD_RE.fullmatch(
            self.jira_options_field
        ):
            msg = "JIRA_OPTIONS_FIELD must be a Jira custom field id (customfield_<number>)"
            raise ValueError(msg)
        if self.github_pr_create_enabled and not self.github_configured:
            msg = "GITHUB_PR_CREATE_ENABLED=true needs GITHUB_PAT_TOKENS or GITHUB_PAT_TOKEN"
            raise ValueError(msg)
        rest = [self.jira_base_url, self.jira_email, self.jira_api_token]
        if any(rest) and not all(rest):
            msg = "JIRA_BASE_URL, JIRA_EMAIL and JIRA_API_TOKEN must be set together"
            raise ValueError(msg)
        if self.jira_reporting_enabled and not self.jira_rest_configured:
            msg = "JIRA_REPORTING_ENABLED=true needs JIRA_BASE_URL, JIRA_EMAIL and JIRA_API_TOKEN"
            raise ValueError(msg)
        if self.langsmith_tracing and self.langsmith_api_key is None:
            msg = "LANGSMITH_TRACING=true needs LANGSMITH_API_KEY"
            raise ValueError(msg)
        if self.langsmith_agent_id and self.langsmith_project:
            msg = "set LANGSMITH_AGENT_ID or LANGSMITH_PROJECT, not both"
            raise ValueError(msg)
        if self.langsmith_endpoint and not self.langsmith_endpoint.startswith("https://"):
            msg = "LANGSMITH_ENDPOINT must be an https:// URL"
            raise ValueError(msg)
        if self.job_heartbeat_seconds * 2 > self.job_lease_seconds:
            msg = "JOB_HEARTBEAT_SECONDS must be at most half of JOB_LEASE_SECONDS"
            raise ValueError(msg)
        if self.legacy_max_repair_attempts is not None:
            derived = self.legacy_max_repair_attempts + 1
            if (
                "agent_max_repair_cycles" in self.model_fields_set
                and self.agent_max_repair_cycles != derived
            ):
                msg = (
                    "MAX_REPAIR_ATTEMPTS is deprecated and disagrees with AGENT_MAX_REPAIR_CYCLES "
                    "(cycles = repairs + 1); set only AGENT_MAX_REPAIR_CYCLES"
                )
                raise ValueError(msg)
            self.agent_max_repair_cycles = derived
        if self.job_sweep_seconds < self.job_relay_seconds:
            msg = "JOB_SWEEP_SECONDS must be at least JOB_RELAY_SECONDS"
            raise ValueError(msg)
        if self.workspace_monitor_interval_seconds >= self.deep_agent_execute_timeout_seconds:
            msg = (
                "WORKSPACE_MONITOR_INTERVAL_SECONDS must be shorter than "
                "DEEP_AGENT_EXECUTE_TIMEOUT_SECONDS"
            )
            raise ValueError(msg)
        if self.workspace_monitor_stall_seconds <= self.workspace_monitor_interval_seconds:
            msg = (
                "WORKSPACE_MONITOR_STALL_SECONDS must be longer than "
                "WORKSPACE_MONITOR_INTERVAL_SECONDS"
            )
            raise ValueError(msg)
        if (
            "workspace_max_file_mb" in self.model_fields_set
            and self.workspace_max_file_mb > self.workspace_disk_limit_mb
        ):
            msg = "WORKSPACE_MAX_FILE_MB must not exceed WORKSPACE_DISK_LIMIT_MB"
            raise ValueError(msg)
        if self.workspace_quarantine_retention_seconds < self.workspace_reaper_grace_seconds:
            msg = "WORKSPACE_QUARANTINE_RETENTION_SECONDS must be at least the reaper grace"
            raise ValueError(msg)
        # Process-specific staging/production requirements live with the process, not here (least
        # privilege): the webhook Lambda refuses to start without its webhook configuration
        # (ingress/lambda_handler.py) and the worker without LLM_PROVIDER=bedrock (composition).
        self._check_aws_endpoint()
        self._check_bedrock_endpoint()
        return self

    def _check_aws_endpoint(self) -> None:
        """The local endpoint guard: an override only in development/test and only to Floci.

        Raised as ConfigurationError (not a validation error) so no caller can mistake a refused
        endpoint for a typo it may retry with defaults; real AWS is never a silent fallback."""
        url = self.aws_endpoint_url
        local = self.app_env in ("development", "test")
        if url is None:
            if local:
                msg = (
                    f"APP_ENV={self.app_env} requires ACCA_AWS_ENDPOINT_URL (the local Floci"
                    " endpoint, e.g. http://127.0.0.1:4566); it never falls back to real AWS"
                )
                raise ConfigurationError(msg)
            return
        if not local:
            msg = f"APP_ENV={self.app_env} must not set ACCA_AWS_ENDPOINT_URL (real AWS only)"
            raise ConfigurationError(msg)
        if not _local_endpoint(url):
            msg = (
                "ACCA_AWS_ENDPOINT_URL must be http:// on a loopback host or a single-label"
                " Docker host name (e.g. http://acca-floci:4566), without path or credentials"
            )
            raise ConfigurationError(msg)
        self.aws_endpoint_url = url.rstrip("/")

    def _check_bedrock_endpoint(self) -> None:
        """The Floci Bedrock mode: the same local endpoint guard, bedrock only, dummy credentials
        only (a named profile would mean real credentials sent to an emulator)."""
        url = self.bedrock_endpoint_url
        if url is None:
            return
        if self.app_env not in ("development", "test"):
            msg = f"APP_ENV={self.app_env} must not set ACCA_BEDROCK_ENDPOINT_URL (real Bedrock)"
            raise ConfigurationError(msg)
        if self.llm_provider != "bedrock":
            msg = "ACCA_BEDROCK_ENDPOINT_URL needs LLM_PROVIDER=bedrock"
            raise ConfigurationError(msg)
        if self.bedrock_credentials_profile is not None:
            msg = (
                "ACCA_BEDROCK_ENDPOINT_URL uses the dummy credentials test/test; unset"
                " BEDROCK_CREDENTIALS_PROFILE"
            )
            raise ConfigurationError(msg)
        if not _local_endpoint(url):
            msg = (
                "ACCA_BEDROCK_ENDPOINT_URL must be http:// on a loopback host or a single-label"
                " Docker host name (e.g. http://acca-floci:4566), without path or credentials"
            )
            raise ConfigurationError(msg)
        self.bedrock_endpoint_url = url.rstrip("/")

    # ---- derived --------------------------------------------------------------------------
    @property
    def jira_webhook_configured(self) -> bool:
        return self.jira_webhook_secret is not None and bool(self.jira_project_keys)

    @property
    def reference_allowed_hosts(self) -> frozenset[str]:
        """The exact trusted documentation hosts loaded from reference_sources_file."""
        return self._reference_hosts

    @property
    def reference_secondary_hosts(self) -> frozenset[str]:
        """Trusted hosts that search ranks after documentation (secondary_hosts in the file)."""
        return self._reference_secondary_hosts

    @property
    def workspace_file_size_bytes(self) -> int:
        """--ulimit fsize: WORKSPACE_MAX_FILE_MB, never more than the workspace limit (a deployment
        with a small WORKSPACE_DISK_LIMIT_MB and no WORKSPACE_MAX_FILE_MB keeps working)."""
        return min(self.workspace_max_file_mb, self.workspace_disk_limit_mb) * 1024 * 1024

    @property
    def jira_rest_configured(self) -> bool:
        return bool(self.jira_base_url and self.jira_email and self.jira_api_token)

    @property
    def github_configured(self) -> bool:
        return self.github_pat_token is not None or self.github_pat_tokens is not None

    @property
    def github_owner_tokens(self) -> dict[str, SecretStr]:
        """GITHUB_PAT_TOKENS as owner (lower-cased) -> token; validated at load."""
        return _owner_tokens(self.github_pat_tokens, self.github_allow_classic_tokens)

    @property
    def repository_language_list(self) -> tuple[str, ...]:
        return tuple(n for n in self.repository_languages.split(",") if n)

    @property
    def llm_ledger_provider(self) -> str:
        """The provider recorded in the usage ledger: `bedrock-floci` for the local Floci proxy,
        so its rows (input/output tokens only, no cache) are never mistaken for Bedrock spend."""
        if self.llm_provider == "bedrock" and self.bedrock_endpoint_url is not None:
            return "bedrock-floci"
        return self.llm_provider

    @property
    def llm_configured(self) -> bool:
        if self.llm_provider == "bedrock":
            return self.llm_model is not None and self.bedrock_region is not None
        return self.llm_model is not None and self.anthropic_api_key is not None


def _local_endpoint(url: str) -> bool:
    try:
        parts = urlsplit(url)
        parts.port  # noqa: B018 - raises ValueError on a malformed port
    except ValueError:
        return False
    host = parts.hostname or ""
    return (
        parts.scheme == "http"
        and not parts.username
        and not parts.password
        and parts.path in ("", "/")
        and not parts.query
        and not parts.fragment
        and (host in _LOOPBACK_HOSTS or (_DOCKER_HOST.fullmatch(host) is not None))
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
