"""Run one real Jira Story through the local ACCA stack with one command (no ngrok).

    uv run python scripts/run_story.py --issue KAN-123 [--dry-run] [--timeout-minutes 90]
    uv run python scripts/run_story.py --issue KAN-123 --status      # one-shot status, no writes

Usually invoked as `make run-story ISSUE=KAN-123 [DRY_RUN=1]` (after the Makefile has ensured Floci,
its resources and the webhook Lambda), or `make story-status ISSUE=KAN-123`.

Steps, all through the existing components:
 1. environment: .env present (never read here), Settings valid, Jira REST and webhook secret set,
    Docker up, Floci reachable, webhook Lambda Active with its route, job queue idle;
 2. preflight (read-only): fetch the real Story (scripts/jira_webhook_simulator), check project and
    issue type, refuse a Story already accepted (its per-Story guard exists), resolve the target
    repositories exactly as the worker does (only the Summary's [keyword] declaration and the
    mapping table;
    the same all-or-nothing preflight with one read-only GET /repos/{owner}/{name} per repository
    with its owner's PAT), read the campaign budget from its ledger;
 3. print the execution summary: Story, repository and base branch, model, budget, and whether the
    configuration lets the worker open a draft PR and post a Jira comment;
 4. --dry-run stops here and sends nothing. Otherwise the requested issue key is the target: no
    terminal and no retyped key is needed (the summary above states what is enabled);
 5. send the signed jira:issue_created to the local Floci HTTP API (the simulator's code path) and
    require `accepted`;
 6. start the background worker if none runs (`make worker-start`); it relays the outbox, takes the
    job from SQS, re-reads the Story from Jira and runs the workflow (Deep Agent, Docker sandbox,
    validation, draft PR, Jira report) under its own approval policy and budget;
 7. follow the request and attempt states until a terminal state or the timeout (Ctrl-C stops only
    the monitoring; the worker keeps going), then print the result: status, failure code, draft PR
    (looked up read-only with `gh`), Jira report state and the attempt's model cost, and write it
    to var/run-story/<KEY>.md.

Nothing here writes to GitHub or Jira itself, inserts jobs, or calls a model: the worker does, as
configured. Secrets are never printed. Exit codes: 0 done (or dry run), 1 failure, 2 refused.
"""

import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:  # run as a file: make the scripts package importable
    sys.path.insert(0, str(PROJECT_ROOT))

from ai_code_change_agent.application.artifacts.errors import ArtifactError  # noqa: E402
from ai_code_change_agent.application.artifacts.models import (  # noqa: E402
    ArtifactKind,
    ArtifactScope,
)
from ai_code_change_agent.application.attachments.collector import (  # noqa: E402
    MODEL_UNSUPPORTED,
    model_supports_attachments,
)
from ai_code_change_agent.application.jira.errors import JiraIntegrationError  # noqa: E402
from ai_code_change_agent.application.jira.task_options import (  # noqa: E402
    TASK_OPTIONS_FIELD,
    TaskOptionError,
    parse_task_options,
)
from ai_code_change_agent.application.multirepo.models import ParentStatus  # noqa: E402
from ai_code_change_agent.application.multirepo.preflight import (  # noqa: E402
    preflight_repositories,
    problem_line,
)
from ai_code_change_agent.application.repositories.diagnostics import (  # noqa: E402
    live_guidance,
)
from ai_code_change_agent.application.repositories.live_resolver import (  # noqa: E402
    selection_failure,
    story_text,
)
from ai_code_change_agent.application.repositories.summary_selection import (  # noqa: E402
    declarations_of,
    resolve_summary,
)
from ai_code_change_agent.application.workspaces.errors import (  # noqa: E402
    WORKSPACE_LIMIT_HINTS,
)
from ai_code_change_agent.cli.stores import CliStores  # noqa: E402
from ai_code_change_agent.composition import commit_identity  # noqa: E402
from ai_code_change_agent.core.config import Settings  # noqa: E402
from ai_code_change_agent.core.errors import ConfigurationError  # noqa: E402
from ai_code_change_agent.domain import attachments as rules  # noqa: E402
from ai_code_change_agent.domain.changes.multirepo import (  # noqa: E402
    DeclarationError,
    RepositoryDeclaration,
)
from ai_code_change_agent.domain.changes.states import AttemptStatus  # noqa: E402
from ai_code_change_agent.domain.repositories.selection import (  # noqa: E402
    RepositorySelectionError,
)
from ai_code_change_agent.integrations.jira.mapper import map_issue  # noqa: E402
from ai_code_change_agent.persistence.dynamodb import keys  # noqa: E402
from ai_code_change_agent.persistence.dynamodb.multirepo_store import (  # noqa: E402
    DynamoMultiRepoStore,
)
from scripts import local_status  # noqa: E402
from scripts.deploy_webhook_lambda_floci import DeployError, load_settings  # noqa: E402
from scripts.jira_webhook_simulator import cli as sim  # noqa: E402
from scripts.send_test_webhook import local_url  # noqa: E402

EXIT_OK, EXIT_FAILED, EXIT_REFUSED = 0, 1, 2
CAMPAIGN_UNIT = Decimal("1E-10")  # persistence/dynamodb/campaign_store.py _UNIT
TERMINAL = frozenset(
    {
        AttemptStatus.COMPLETED,
        AttemptStatus.BLOCKED,
        AttemptStatus.FAILED,
        AttemptStatus.CANCELLED,
        AttemptStatus.REJECTED,
    }
)
AWAITING = frozenset({AttemptStatus.AWAITING_PLAN_APPROVAL, AttemptStatus.AWAITING_FINAL_APPROVAL})
WORKER_PATTERN = "ai-code-change worker"
REPORT_DIR = PROJECT_ROOT / "var" / "run-story"


class StopRun(Exception):  # noqa: N818 - control flow: a refusal or failure with its exit code
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Plan:
    issue_key: str
    issue_id: str
    summary: str
    project: str
    repository: str
    base_branch: str
    provider: str
    model: str
    campaign: str
    spent_usd: Decimal
    ceiling_usd: Decimal
    max_model_calls: int
    max_cost_per_phase_usd: Decimal
    approval_mode: str
    draft_pr_enabled: bool
    jira_report_enabled: bool
    attachments: tuple[str, ...] = ()  # preview lines: what the worker would send or skip
    # (owner/name, base branch) of every repository, in dependency order; empty for one repository
    repositories: tuple[tuple[str, str], ...] = ()
    task_options: tuple[str, ...] = ()  # the Story's task-option labels (JIRA_OPTIONS_FIELD)

    @property
    def targets(self) -> tuple[tuple[str, str], ...]:
        return self.repositories or ((self.repository, self.base_branch),)

    @property
    def multi(self) -> bool:
        return len(self.targets) > 1

    @property
    def repository_list(self) -> str:
        """ "a (main), b (master)": every repository with its base branch."""
        return ", ".join(f"{name} ({branch})" for name, branch in self.targets)

    @property
    def remaining_usd(self) -> Decimal:
        return self.ceiling_usd - self.spent_usd


# ---- 1. environment --------------------------------------------------------------------------


def docker_ready() -> bool:
    if shutil.which("docker") is None:
        return False
    result = subprocess.run(
        ["docker", "info", "--format", "{{.ServerVersion}}"],  # noqa: S607
        capture_output=True,
        check=False,
        timeout=20,
    )
    return result.returncode == 0


def check_environment(settings: Settings, client: local_status.Client) -> list[tuple[str, bool]]:
    """(check, passed) for everything the run needs; values are never read or printed."""
    checks = [
        (".env present", (PROJECT_ROOT / ".env").is_file()),
        ("Jira REST configured", settings.jira_rest_configured),
        ("webhook secret and project keys set", settings.jira_webhook_configured),
        ("model configured", bool(settings.llm_provider and settings.llm_model)),
        ("Docker available", docker_ready()),
    ]
    if settings.github_configured:  # the worker needs both to start; checked before sending
        key = settings.approval_signing_key
        signing = key is not None and len(key.get_secret_value().encode()) >= 32
        checks.append(
            ("approval signing key set (APPROVAL_SIGNING_KEY, 32 bytes or more)", signing)
        )
        try:
            commit_identity(settings)
            identity = True
        except ConfigurationError:
            identity = False
        checks.append(("commit identity set (GIT_COMMIT_IDENTITY_NAME and _EMAIL)", identity))
    try:
        checks.append(("webhook Lambda and route on Floci", local_status.lambda_status(client)[0]))
        checks.append(
            ("job queue idle (nothing waiting or in flight)", local_status.idle(client)[0])
        )
    except (ClientError, BotoCoreError, DeployError):
        checks.append(("Floci reachable", False))
    return checks


# ---- 2. preflight ----------------------------------------------------------------------------


async def preflight(settings: Settings, stores: CliStores, raw: dict[str, Any]) -> Plan:
    field_map: dict[str, str] = {}
    if settings.jira_options_field:
        field_map[TASK_OPTIONS_FIELD] = settings.jira_options_field
    issue = map_issue(raw, field_map)
    guard = await stores.table.get(keys.issue_guard(issue.id))
    if guard is not None:
        raise StopRun(
            EXIT_REFUSED,
            f"{issue.key} was already accepted (request {guard.get('request_id')}); a new delivery "
            "would be a duplicate. Create a new Story.",
        )
    try:  # the worker BLOCKs such a Story before any agent run: refuse it here too
        options = parse_task_options(issue)
    except TaskOptionError as exc:
        raise StopRun(
            EXIT_REFUSED,
            f"task options not understood: {exc.code}. Check only these options in the Jira "
            "options field (JIRA_OPTIONS_FIELD): Skip validation, No new tests, "
            "No new test files, No test file changes.",
        ) from None
    # The same decision as the worker's intake: the Summary's declaration and the mapping table
    # alone say whether it is one repository or several. The description never selects one.
    try:
        resolution = await resolve_summary(issue.summary, stores.repository_mappings())
    except RepositorySelectionError as exc:
        failed = selection_failure(exc)
        raise StopRun(
            EXIT_REFUSED,
            f"repository not selected: {failed.failure_code}"
            + (f" ({failed.detail})" if failed.detail != failed.failure_code else "")
            + ".\n"
            + "\n".join(f"  {line}" for line in live_guidance(failed)),
        ) from None
    references = [r.reference for r in resolution.repositories]
    repositories: tuple[tuple[str, str], ...] = ()
    if len(references) > 1:
        try:
            declarations = declarations_of(resolution, story_text(issue))
        except DeclarationError as exc:
            raise StopRun(EXIT_REFUSED, f"invalid repository dependencies: {exc}") from None
        repositories = await resolve_declared(settings, stores, declarations)
        repository, base_branch = repositories[0]
    else:
        result = await stores.live_resolver().authorise(references[0])
        target = result.target
        if not result.resolved or target is None:
            raise StopRun(
                EXIT_REFUSED,
                f"repository not resolved: {result.failure_code} ({result.detail}).\n"
                + "\n".join(f"  {line}" for line in live_guidance(result)),
            )
        repository, base_branch = target.full_name, target.default_branch
    spent_item = await stores.table.get(keys.campaign_spent(settings.llm_campaign_id))
    spent = Decimal(str((spent_item or {}).get("spent_units", 0))) * CAMPAIGN_UNIT
    plan = Plan(
        issue_key=issue.key,
        issue_id=issue.id,
        summary=sim.printable(issue.summary),
        project=issue.project.key if issue.project and issue.project.key else "",
        repository=repository,
        base_branch=base_branch,
        provider=str(settings.llm_provider),
        model=str(settings.llm_model),
        campaign=settings.llm_campaign_id,
        spent_usd=spent,
        ceiling_usd=Decimal(str(settings.llm_campaign_budget_usd)),
        max_model_calls=settings.deep_agent_max_model_calls,
        max_cost_per_phase_usd=Decimal(str(settings.llm_max_cost_per_phase_usd)),
        approval_mode=str(settings.workflow_approval_mode),
        draft_pr_enabled=settings.github_configured,
        jira_report_enabled=settings.jira_rest_configured,
    )
    if plan.remaining_usd <= 0:
        raise StopRun(EXIT_REFUSED, f"campaign {plan.campaign} budget is exhausted")
    return replace(
        plan,
        attachments=attachment_preview(settings, issue),
        repositories=repositories,
        task_options=options.labels,
    )


async def resolve_declared(
    settings: Settings,
    stores: CliStores,
    declarations: list[RepositoryDeclaration],
) -> tuple[tuple[str, str], ...]:
    """Every selected repository resolved live by the coordinator's own preflight
    (application/multirepo/preflight.py: the owner's credential, one read-only GET each, the same
    cap, duplicate check and dependency validation). All or nothing: one failure refuses the run
    and every failure is named with its repository, owner, code and fix.
    Returns (owner/name, base branch) in dependency order."""
    checked = await preflight_repositories(
        stores.live_resolver(), declarations, settings.multi_repo_max_repositories
    )
    if checked.retryable is not None:
        name, result = checked.retryable
        raise StopRun(
            EXIT_REFUSED,
            f"repositories not resolved (temporary): {problem_line(name, result)}\n"
            "  Run again later; nothing was sent.",
        )
    if not checked.ok:
        lines = {problem_line(n, r): live_guidance(r) for n, r in checked.failures}
        problems = [
            "\n".join([p, *(f"    {line}" for line in lines.get(p, ()))]) for p in checked.problems
        ]
        raise StopRun(
            EXIT_REFUSED,
            f"repositories not resolved ({len(declarations)} selected; one failure stops them "
            "all, nothing was sent):\n" + "\n".join(f"  - {p}" for p in problems),
        )
    targets = {
        result.repository_key: result.target
        for _, result in checked.resolved
        if result.target is not None
    }
    return tuple((targets[key].full_name, targets[key].default_branch) for key in checked.order)


def attachment_preview(settings: Settings, issue: Any) -> tuple[str, ...]:
    """From Jira metadata only (nothing downloaded): which attachments the worker would give
    the agent and which it would skip, by the same rules (content is checked by the worker)."""
    if not issue.attachments:
        return ()
    if not settings.jira_attachments_enabled:
        return (f"{len(issue.attachments)} attached; JIRA_ATTACHMENTS_ENABLED=false: none sent",)
    if not model_supports_attachments(str(settings.llm_provider), str(settings.llm_model or "")):
        return (f"{len(issue.attachments)} attached; {MODEL_UNSUPPORTED}: none sent",)
    limits = rules.Limits(
        settings.jira_attachment_allowed_types,
        min(settings.jira_attachment_max_bytes, settings.artifact_max_bytes),
        settings.jira_attachment_max_total_bytes,
        settings.jira_attachment_max_count,
    )
    candidates = [
        rules.Candidate(a.id, a.filename, rules.normalized_type(a.mime_type), a.size)
        for a in issue.attachments
    ]
    chosen, rejected = rules.select(candidates, limits)
    lines = [
        f"send {rules.safe_name(c.filename, c.attachment_id)} ({c.mime_type}, {c.size} bytes)"
        for c in chosen
    ]
    lines += [
        f"skip {rules.safe_name(c.filename, c.attachment_id)} ({c.mime_type}): "
        f"{rejected[c.attachment_id].value}"
        for c in candidates
        if c.attachment_id in rejected
    ]
    return tuple(lines)


def summary(plan: Plan) -> list[str]:
    yes = {True: "yes (enabled in configuration)", False: "no (disabled in configuration)"}
    return [
        f"Story:        {plan.issue_key} (id {plan.issue_id}, project {plan.project}): "
        f"{plan.summary}",
        f"Repositories: {plan.repository_list}"
        if plan.multi
        else f"Repository:   {plan.repository}, base branch {plan.base_branch}",
        f"Model:        {plan.provider} {plan.model}; at most {plan.max_model_calls} calls per "
        f"phase, USD {plan.max_cost_per_phase_usd} per phase",
        f"Budget:       campaign {plan.campaign}: USD {plan.spent_usd:.4f} spent of "
        f"{plan.ceiling_usd}, USD {plan.remaining_usd:.4f} left (hard ceiling, enforced per call)",
        f"Approvals:    workflow approval mode {plan.approval_mode}",
        f"Draft PR:     {yes[plan.draft_pr_enabled]}",
        f"Jira report:  {yes[plan.jira_report_enabled]}",
        "Webhook:      local Floci HTTP API only (no ngrok, no public URL)",
        *(f"Attachment:   {line}" for line in plan.attachments),
        *([f"Options:      {', '.join(plan.task_options)}"] if plan.task_options else []),
    ]


# ---- 5. send ---------------------------------------------------------------------------------


def send(raw: dict[str, Any], secret: str) -> str:
    """POST the signed event for the real Story; returns the delivery id. Only `accepted` passes."""
    body = sim.serialize(sim.build_event(raw))
    delivery_id = str(uuid.uuid4())
    headers = {
        "Content-Type": "application/json",
        "X-Hub-Signature": sim.signature(body, secret),
        "X-Atlassian-Webhook-Identifier": delivery_id,
    }
    response = httpx.post(local_url(), content=body, headers=headers, timeout=60.0)
    _, line = sim.describe_response(response)
    try:
        status = response.json().get("status")
    except (ValueError, AttributeError):
        status = None
    if response.status_code not in (200, 202) or status != "accepted":
        raise StopRun(
            EXIT_FAILED, f"webhook did not accept the Story: HTTP {response.status_code}: {line}"
        )
    return delivery_id


# ---- 6. worker -------------------------------------------------------------------------------


def worker_running() -> bool:
    found = subprocess.run(  # noqa: S603
        ["pgrep", "-f", WORKER_PATTERN],  # noqa: S607
        capture_output=True,
        check=False,
    )
    return found.returncode == 0


def start_worker() -> None:
    result = subprocess.run(
        ["make", "--no-print-directory", "worker-start"],  # noqa: S607
        cwd=PROJECT_ROOT,
        check=False,
    )
    if result.returncode != 0:
        raise StopRun(EXIT_FAILED, "could not start the worker (make worker-start)")


# ---- 7. monitor ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Snapshot:
    request_id: str | None
    request_status: str | None
    attempt_id: str | None
    attempt_status: AttemptStatus | None
    failure_code: str | None
    parent_status: str | None = None  # a multi-repository Story: its parent's status
    children: tuple[str, ...] = ()  # "owner/name: STATUS" per child

    @property
    def line(self) -> str:
        if self.request_id is None:
            return "intake: no request recorded yet"
        text = f"request {self.request_status}"
        if self.parent_status is not None:
            return text + f", parent {self.parent_status}: " + "; ".join(self.children)
        if self.attempt_id is not None:
            text += f", attempt {self.attempt_id}: {self.attempt_status}"
        if self.failure_code:
            text += f" ({self.failure_code})"
            hint = WORKSPACE_LIMIT_HINTS.get(self.failure_code)
            if hint:  # plain language, never a host path
                text += f"\n  hint: {hint}"
        return text

    @property
    def finished(self) -> bool:
        if self.parent_status is not None:
            return self.parent_status != ParentStatus.RUNNING
        if self.attempt_status in TERMINAL:
            return True
        # Intake refused (reported) before any attempt started.
        return self.attempt_id is None and self.request_status not in (None, "RECEIVED")

    @property
    def succeeded(self) -> bool:
        if self.parent_status is not None:
            return self.parent_status == ParentStatus.COMPLETED
        return self.attempt_status is AttemptStatus.COMPLETED


async def snapshot(stores: CliStores, issue_id: str) -> Snapshot:
    guard = await stores.table.get(keys.issue_guard(issue_id))
    if guard is None or not isinstance(guard.get("request_id"), str):
        return Snapshot(None, None, None, None, None)
    request = await stores.changes.get_request(uuid.UUID(guard["request_id"]))
    if request.current_attempt_id is None:
        found = await DynamoMultiRepoStore(stores.table).find_by_request(request.id)
        if found is None:
            return Snapshot(str(request.id), request.status, None, None, None)
        parent, children = found
        return Snapshot(
            str(request.id),
            request.status,
            None,
            None,
            None,
            parent_status=parent.status.value,
            children=tuple(f"{c.repository_key}: {c.status.value}" for c in children),
        )
    attempt = await stores.changes.get_attempt(request.current_attempt_id)
    return Snapshot(
        str(request.id), request.status, str(attempt.id), attempt.status, attempt.failure_code
    )


async def story_status(stores: CliStores, issue_key: str) -> list[str]:
    """Read-only answer to "what happened to this Story", from DynamoDB alone (the issue-key
    index, the intake job, the attempt and its Jira report row): no Jira or GitHub call."""
    rows = await stores.table.query(
        key_condition="GSI1PK = :pk", values={":pk": keys.issue_key_gsi1pk(issue_key)}, index="GSI1"
    )
    pks = [str(r["PK"]) for r in rows if r.get("SK") == keys.SK_REQUEST and "PK" in r]
    if not pks:
        return ["intake: no request recorded yet"]
    request = await stores.changes.get_request(uuid.UUID(pks[-1].removeprefix("REQ#")))
    lines = [f"request {request.id}: {request.status}"]
    guard = await stores.table.get(keys.job_dedupe_guard(f"code_change.intake:{request.id}"))
    job_id = uuid.UUID(str(guard["job_id"])) if guard else None
    job = await stores.table.get(keys.job(job_id)) if job_id else None
    if job is not None:
        lines.append(
            f"job {job_id}: status={job.get('status')} "
            f"attempts={job.get('attempts')}/{job.get('max_attempts')} "
            f"last_error={job.get('last_error') or '-'}"
        )
    if request.current_attempt_id is None:
        found = await DynamoMultiRepoStore(stores.table).find_by_request(request.id)
        if found is None:
            return [*lines, "attempt: none started"]
        parent, children = found
        return [
            *lines,
            f"parent {parent.id}: {parent.status.value} (multi-repository, {len(children)} "
            "repositories)",
            *(
                f"child {c.repository_key}: {c.status.value} runs={c.runs} "
                f"pr={c.pr_url or '-'} failure_code={c.failure_code or '-'}"
                for c in children
            ),
            f"jira report: {parent.jira_report or 'pending'} "
            f"comment={parent.jira_comment_id or '-'}",
        ]
    attempt = await stores.changes.get_attempt(request.current_attempt_id)
    lines.append(
        f"attempt {attempt.id} (number {attempt.number}): {attempt.status.value}"
        f" failure_code={attempt.failure_code or '-'}"
    )
    report = await stores.reports().get(f"attempt-{attempt.id}")
    lines.append(
        "jira report: none recorded"
        if report is None
        else f"jira report {report.report_id}: state={report.state.value} "
        f"attempts={report.attempts} last_error={report.last_error or '-'}"
    )
    return lines


async def monitor(
    take: Callable[[], Awaitable[Snapshot]],
    *,
    timeout_seconds: float,
    poll_seconds: float = 10.0,
    out: Callable[[str], None] = print,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> Snapshot:
    """Print every state change until a terminal state or the timeout."""
    deadline = clock() + timeout_seconds
    last = ""
    while True:
        current = await take()
        if current.line != last:
            out(f"[{time.strftime('%H:%M:%S')}] {current.line}")
            last = current.line
            if current.attempt_status in AWAITING:
                out(
                    "  waiting for an approval: uv run ai-code-change changes show "
                    f"{current.attempt_id}"
                )
        if current.finished or clock() >= deadline:
            return current
        await sleep(poll_seconds)


# ---- final report ----------------------------------------------------------------------------


def _run(cmd: list[str]) -> str:
    result = subprocess.run(  # noqa: S603
        cmd, cwd=PROJECT_ROOT, capture_output=True, text=True, check=False, timeout=120
    )
    return result.stdout.strip() if result.returncode == 0 else ""


@dataclass(frozen=True)
class RecordedPr:
    """What the worker stored about one repository's draft PR (never what GitHub search finds)."""

    repository: str
    url: str | None = None
    created: bool | None = None  # delivery result: created by this run (True) / reused (False)
    failure: str | None = None  # why no PR is recorded: a failure code or the stage reached


async def recorded_prs(stores: CliStores, plan: Plan, result: Snapshot) -> list[RecordedPr]:
    """The PR of every target repository from DynamoDB and the artifact store: the child rows of a
    multi-repository Story, else the attempt's latest delivery result. Read-only."""
    if plan.multi:
        found = (
            await DynamoMultiRepoStore(stores.table).find_by_request(uuid.UUID(result.request_id))
            if result.request_id
            else None
        )
        children = {c.repository_key.lower(): c for c in found[1]} if found else {}
        recorded = []
        for name, _ in plan.targets:
            child = children.get(name.lower())
            if child is None:
                recorded.append(RecordedPr(name, failure="no child run recorded"))
            elif child.pr_url:
                recorded.append(RecordedPr(name, child.pr_url))
            else:
                recorded.append(RecordedPr(name, failure=child.failure_code or child.status.value))
        return recorded
    if result.attempt_id is None:
        return [RecordedPr(plan.repository, failure=f"no attempt started, {result.line}")]
    attempt = await stores.changes.get_attempt(uuid.UUID(result.attempt_id))
    stage = attempt.failure_code or attempt.status.value
    scope = ArtifactScope(attempt.request_id, attempt.id)
    artifacts = stores.artifacts()
    try:
        metas = [m for m in await artifacts.list(scope) if m.kind is ArtifactKind.DELIVERY_RESULT]
        doc = (
            json.loads(
                await artifacts.get(scope, max(metas, key=lambda m: (m.created_at, m.id)).id)
            )
            if metas
            else {}
        )
    except (ArtifactError, ValueError):
        return [RecordedPr(plan.repository, failure=f"{stage}; delivery result unreadable")]
    if isinstance(doc.get("pr_url"), str) and doc["pr_url"]:
        created = doc.get("created")
        return [
            RecordedPr(
                plan.repository, doc["pr_url"], created if isinstance(created, bool) else None
            )
        ]
    code = doc.get("failure_code")
    return [RecordedPr(plan.repository, failure=code if isinstance(code, str) and code else stage)]


def gh_check(url: str) -> str:
    """Optional cross-check of a recorded PR with the developer's own gh login. It only adds a
    clause: it never replaces or hides the recorded URL."""
    if shutil.which("gh") is None:
        return "could not verify on GitHub (gh is not installed)"
    try:
        done = subprocess.run(  # noqa: S603
            ["gh", "pr", "view", url, "--json", "isDraft,headRefName,state"],  # noqa: S607
            cwd=PROJECT_ROOT, capture_output=True, text=True, check=False, timeout=60,
        )  # fmt: skip
    except (OSError, subprocess.TimeoutExpired):
        return "could not verify on GitHub (gh did not run or timed out)"
    if done.returncode != 0:
        return "could not verify on GitHub (gh failed: not logged in, no access or PR not found)"
    try:
        data = json.loads(done.stdout)
        return f"GitHub: draft={data['isDraft']}, head {data['headRefName']}, state {data['state']}"
    except (ValueError, KeyError, TypeError):
        return "could not verify on GitHub (gh output not understood)"


def draft_pr_lines(
    plan: Plan, recorded: list[RecordedPr], check: Callable[[str], str] = gh_check
) -> list[str]:
    """One "Draft PR:" line per repository, derived only from the recorded state."""
    lines = []
    for pr in recorded:
        label = f"{pr.repository}: " if plan.multi else ""
        if pr.url is None:
            text = f"none recorded (attempt ended without a PR: {pr.failure or 'unknown'})"
        else:
            origin = (
                "recorded"
                if pr.created is None
                else ("created by this run" if pr.created else "already existed")
            )
            text = f"{pr.url} ({origin}); {check(pr.url)}"
        lines.append(f"Draft PR:     {label}{text}")
    return lines


def final_lines(plan: Plan, result: Snapshot, delivery_id: str, pr_lines: list[str]) -> list[str]:
    reports = [
        line
        for line in _run(
            ["uv", "run", "ai-code-change", "reports", "list", "--limit", "50"]
        ).splitlines()
        if f"issue={plan.issue_key} " in line
    ]
    cost = _run(["uv", "run", "ai-code-change", "costs", "--issue", plan.issue_key])
    if plan.multi:
        story = f"Story:        {plan.issue_key} -> {plan.repository_list}"
        attempt = f"Parent:       {result.parent_status or ''}"
    else:
        story = f"Story:        {plan.issue_key} -> {plan.repository} ({plan.base_branch})"
        attempt = f"Attempt:      {result.attempt_id} {result.attempt_status or ''}"
    return [
        story,
        f"Delivery:     {delivery_id}",
        f"Request:      {result.request_id}",
        attempt,
        f"Outcome:      {result.line}",
        *pr_lines,
        f"Jira report:  {'; '.join(reports) or 'none recorded'}",
        "Model cost:",
        *(f"  {c}" for c in (cost.splitlines() or ["no usage recorded"])),
    ]


# ---- main ------------------------------------------------------------------------------------


def run(args: argparse.Namespace) -> int:
    issue_key = args.issue.strip().upper()
    if not sim.ISSUE_KEY.fullmatch(issue_key):
        raise StopRun(EXIT_REFUSED, f"{args.issue!r} is not a Jira issue key like KAN-123")
    settings = load_settings()
    stores = CliStores(settings)
    if args.status:
        for line in asyncio.run(story_status(stores, issue_key)):
            print(line)
        return EXIT_OK

    print("== environment")
    checks = check_environment(settings, local_status.floci())
    for name, passed in checks:
        print(f"  [{'ok' if passed else 'FAIL'}] {name}")
    if not all(passed for _, passed in checks):
        raise StopRun(
            EXIT_FAILED,
            "environment not ready (see FAIL lines; 'make local-prepare' sets up Floci)",
        )

    print("== preflight (read-only)")
    raw = sim.fetch_issue(settings, issue_key)
    sim.check_story(raw, issue_key, settings)
    plan = asyncio.run(preflight(settings, stores, raw))
    for line in summary(plan):
        print(f"  {line}")
    if args.dry_run:
        body = sim.serialize(sim.build_event(raw))
        print(f"  event: {sim.EVENT}, {len(body)} bytes, signed; dry run: nothing sent")
        return EXIT_OK

    # The ISSUE argument is the target; the summary above is printed before anything is sent.
    # Use --dry-run to stop here. Delivery, the Jira report and the approval gates stay governed
    # by configuration and the worker's own approvals.
    writes = [
        label
        for label, enabled in (
            ("open a draft PR on " + ", ".join(n for n, _ in plan.targets), plan.draft_pr_enabled),
            ("post a Jira report", plan.jira_report_enabled),
        )
        if enabled
    ]
    if writes:
        print(f"  External writes enabled by configuration: the worker may {' and '.join(writes)}.")
    actions = [
        f"makes paid model calls ({plan.provider} {plan.model}, at most "
        f"{plan.max_model_calls} per attempt)"
    ]
    if plan.draft_pr_enabled:
        actions.append("pushes a branch and opens a draft PR")
    if plan.jira_report_enabled:
        actions.append("posts a Jira report")
    print(f"  This is not a dry run: it {', '.join(actions)}.")
    print(f"  Proceeding with {issue_key} as requested. DRY_RUN=1 (--dry-run) sends nothing.")
    secret = settings.jira_webhook_secret
    assert secret is not None  # noqa: S101 - checked by check_environment
    print("== webhook (local Floci HTTP API)")
    delivery_id = send(raw, secret.get_secret_value())
    print(f"  accepted: delivery {delivery_id}")
    print("== worker")
    if worker_running():
        print("  already running")
    else:
        start_worker()
    print(
        "== progress (Ctrl-C stops watching; the worker continues; "
        f"timeout {args.timeout_minutes} min)"
    )
    result = asyncio.run(
        monitor(lambda: snapshot(stores, plan.issue_id), timeout_seconds=args.timeout_minutes * 60)
    )
    try:
        recorded = asyncio.run(recorded_prs(stores, plan, result))
    except Exception as exc:
        reason = f"stored state could not be read ({type(exc).__name__})"
        recorded = [RecordedPr(plan.repository, failure=reason)]
    pr_lines = draft_pr_lines(plan, recorded)
    lines = final_lines(plan, result, delivery_id, pr_lines)
    print("== result")
    for line in lines:
        print(f"  {line}")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report = REPORT_DIR / f"{issue_key}.md"
    report.write_text(
        "# run-story " + issue_key + "\n\n" + "\n".join(f"- {line}" for line in lines) + "\n"
    )
    print(f"  report: {report.relative_to(PROJECT_ROOT)}")
    return EXIT_OK if result.succeeded else EXIT_FAILED


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one real Jira Story through local ACCA.")
    parser.add_argument("--issue", required=True, help="existing Jira Story key, e.g. KAN-123")
    parser.add_argument("--dry-run", action="store_true", help="checks and preflight only")
    parser.add_argument("--status", action="store_true", help="one-shot request/attempt status")
    parser.add_argument("--timeout-minutes", type=float, default=90.0)
    args = parser.parse_args(argv)
    try:
        return run(args)
    except StopRun as exc:
        print(f"{'refused' if exc.code == EXIT_REFUSED else 'failed'}: {exc}", file=sys.stderr)
        return exc.code
    except sim.RefusedError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return EXIT_REFUSED
    except JiraIntegrationError as exc:
        print(f"failed: Jira fetch failed: {exc.code}; nothing was sent", file=sys.stderr)
        return EXIT_FAILED
    except (DeployError, ClientError) as exc:
        print(f"failed: {exc}", file=sys.stderr)
        return EXIT_FAILED
    except (BotoCoreError, httpx.HTTPError) as exc:
        print(f"failed: {type(exc).__name__}", file=sys.stderr)
        return EXIT_FAILED
    except KeyboardInterrupt:
        print(
            "\nstopped watching; the worker keeps running ('make story-status ISSUE=...')",
            file=sys.stderr,
        )
        return EXIT_FAILED


if __name__ == "__main__":
    raise SystemExit(main())
