"""Configuration and inputs of the coding agent."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import StrEnum

from ai_code_change_agent.domain.changes.models import TaskOption


class AgentPhase(StrEnum):
    PLANNING = "planning"
    IMPLEMENTATION = "implementation"


@dataclass(frozen=True)
class CodingAgentConfig:
    recursion_limit: int = 250
    # wall-clock budget for one phase (all model and tool calls together)
    run_timeout_seconds: float = 5400.0
    # Clear old tool outputs (no model call) once the prompt exceeds this many tokens; keeps the
    # last five results and the todo list. Summarisation (built in) handles the rest.
    clear_tool_outputs_tokens: int = 60_000
    # Hard guards against runaway loops, for any model: model calls per phase run (the SDK's
    # recursion limit counts graph steps, not paid calls) and a USD budget per phase run.
    max_model_calls: int = 80
    # Tool calls per phase run (ToolCallLimitMiddleware, exit_behavior="error"): a run past it
    # ends with agent_tool_call_limit instead of looping on tools (AGENT_MAX_TOOL_CALLS_PER_RUN).
    max_tool_calls: int = 200
    max_phase_cost_usd: float | None = 2.0
    # Browser tools (only injected for a Story with a website target): actions per phase and the
    # per-command timeouts passed to the runner.
    browser_max_actions: int = 40
    browser_navigation_timeout_ms: int = 20_000
    browser_action_timeout_ms: int = 8_000
    browser_max_screenshots: int = 10  # distinct screenshots shown to the model per phase run
    browser_screenshots: bool = True
    # The model provider ("anthropic" or "bedrock"): selects the whole-request size limit checked
    # before the first model call (domain/attachments.py PROVIDER_REQUEST_LIMITS); None: unchecked.
    provider: str | None = None


@dataclass(frozen=True)
class MultiRepoBrief:
    """This repository's part in a multi-repository Story (read-only context)."""

    role: str | None
    responsibility: str | None
    siblings: tuple[str, ...]  # other repositories, changed by separate isolated runs
    downstream: tuple[str, ...]  # repositories that consume this one's published contract
    upstream_contracts: tuple[tuple[str, str, str], ...] = ()  # (repository key, sha256, text)
    # upstream repositories whose run skipped validation on the Story's request (NOT VALIDATED)
    unvalidated_upstreams: tuple[str, ...] = ()
    # (repository key, role, responsibility) of the other repositories: what is NOT this run's part
    sibling_parts: tuple[tuple[str, str | None, str | None], ...] = ()


@dataclass(frozen=True)
class StoryAttachment:
    """A validated Story attachment (image or PDF) sent to the model as a content block. The
    bytes are untrusted evidence; `name` is a platform-sanitised filename."""

    attachment_id: str
    name: str
    mime_type: str
    size: int
    sha256: str
    content: bytes = field(repr=False)


@dataclass(frozen=True)
class StoryAttachmentNote:
    """A Story attachment the model does not receive, with the platform's reason code."""

    attachment_id: str
    name: str
    mime_type: str
    reason: str


@dataclass(frozen=True)
class StoryBrowserTarget:
    """A website the Story names (extracted by the platform; the text is untrusted)."""

    url: str
    label: str = ""


@dataclass(frozen=True)
class StoryContext:
    """Verified inputs for one run: Story text (untrusted) and platform-resolved identifiers."""

    issue_key: str
    summary: str
    description: str | None
    acceptance_criteria: tuple[str, ...]
    repository_key: str
    base_commit_sha: str
    validation_commands: tuple[str, ...] = ()
    multi_repo: MultiRepoBrief | None = None
    # A single-repository Story: what the repository is for, from its mapping (context only; a
    # multi-repository run carries the same in `multi_repo`).
    repository_role: str | None = None
    repository_description: str | None = None
    repository_dependencies: tuple[str, ...] = ()
    # Jira's Environment field: read for browser targets only.
    environment: str | None = None
    attachments: tuple[StoryAttachment, ...] = ()
    unavailable_attachments: tuple[StoryAttachmentNote, ...] = ()
    # Websites the agent may inspect with the browser tools (empty: no browser for this Story) and
    # platform notes about them (an ambiguous or unavailable target).
    browser_targets: tuple[StoryBrowserTarget, ...] = ()
    browser_notes: tuple[str, ...] = ()
    # Credential REFERENCE names bound to the target hosts (never values): the agent may log in
    # with one of these through browser_login.
    browser_credentials: tuple[str, ...] = ()
    # Set by the workflow: records attachments the model provider refused (probe and drop) so the
    # delivered report states them. Not Story data; never shown to the model.
    on_attachments_rejected: Callable[[tuple[StoryAttachment, ...]], Awaitable[None]] | None = (
        field(default=None, repr=False, compare=False)
    )
    # A same-PR review revision (ADR-022): the reviewer's `/acca revise` feedback (untrusted
    # data, re-read from Jira and bounded) and the revision's number. None for a first attempt.
    review_feedback: str | None = None
    revision_number: int | None = None
    # The attempt's task-option snapshot (the Story's Jira options field, parsed and recorded by
    # the platform before the first agent run): stated to the agent as platform instructions.
    task_options: tuple[TaskOption, ...] = ()
