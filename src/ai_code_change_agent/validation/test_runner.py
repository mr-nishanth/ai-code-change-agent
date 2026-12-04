"""Runs the profile's validation commands in the fresh validation workspace.

Commands come only from the published repository profile, are re-checked against the platform
command policy, and run in a network-less container. Install commands and network commands are
never run here. Every record is classified (validation/classification.py) from the full,
unredacted output; only a redacted, bounded tail is stored."""

from collections.abc import Iterable, Sequence

from ai_code_change_agent.application.artifacts.redaction import storable_text
from ai_code_change_agent.application.workspaces.errors import CommandBlockedError
from ai_code_change_agent.application.workspaces.models import FileChange, WorkspaceHandle
from ai_code_change_agent.application.workspaces.policy import authorise_command
from ai_code_change_agent.application.workspaces.ports import WorkspaceRuntime
from ai_code_change_agent.domain.repositories.command_policy import CommandKind, CommandPolicy
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.validation.classification import classify, error_code
from ai_code_change_agent.validation.schemas import OUTPUT_TAIL_MAX, CheckStatus, CommandRecord

VALIDATION_KINDS = (CommandKind.FORMAT_CHECK, CommandKind.LINT, CommandKind.BUILD, CommandKind.TEST)


async def run_commands(
    runtime: WorkspaceRuntime,
    handle: WorkspaceHandle,
    profile: RepositoryProfile,
    policy: CommandPolicy,
    *,
    changes: Sequence[FileChange] = (),
    baseline_paths: Iterable[str] = (),
) -> list[CommandRecord]:
    records: list[CommandRecord] = []
    baseline = frozenset(baseline_paths)
    ordered = sorted(
        (c for c in profile.commands if c.kind in VALIDATION_KINDS),
        key=lambda c: VALIDATION_KINDS.index(c.kind),
    )
    for spec in ordered:
        try:
            approved = authorise_command(profile, policy, spec.id)
        except CommandBlockedError as exc:
            blocked = error_code(exc)
            records.append(
                CommandRecord(
                    command_id=spec.id,
                    kind=spec.kind.value,
                    status="BLOCKED",
                    exit_code=None,
                    duration_ms=0,
                    output_tail=blocked,
                    reason=blocked,
                    outcome=CheckStatus.BLOCKED,
                    reason_code=blocked,
                    repair_eligible=False,
                )
            )
            continue
        result = await runtime.run_command(handle, approved)
        output = (result.stdout + b"\n" + result.stderr).decode("utf-8", errors="replace")
        outcome, code = classify(
            result.status.value,
            result.exit_code,
            result.reason,
            output,
            approved.argv,
            changes,
            baseline,
        )
        records.append(
            CommandRecord(
                command_id=spec.id,
                kind=spec.kind.value,
                status=result.status.value,
                exit_code=result.exit_code,
                duration_ms=result.duration_ms,
                output_tail=storable_text(output, OUTPUT_TAIL_MAX),
                reason=result.reason,
                outcome=outcome,
                reason_code=code,
                repair_eligible=outcome is CheckStatus.FAILED,
            )
        )
    return records
