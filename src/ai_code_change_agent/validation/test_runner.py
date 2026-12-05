"""Runs the profile's validation commands in the fresh validation workspace.

Commands come only from the published repository profile, are re-checked against the platform
command policy, and run in a network-less container. Install commands and network commands are
never run here. Every record is classified (validation/classification.py) from the full,
unredacted output; only a redacted, bounded tail is stored.

Test commands run with platform test result capture (validation/test_evidence.py): a fresh nonce
per execution, the image's launcher, one verified frame. A test command that exits 0 PASSES only
with that verified evidence; the frame is never read to upgrade a run that did not exit 0."""

import hashlib
import json
import secrets
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime

from ai_code_change_agent.application.artifacts.redaction import storable_text
from ai_code_change_agent.application.jobs.queue import current_claim
from ai_code_change_agent.application.workspaces.errors import CommandBlockedError
from ai_code_change_agent.application.workspaces.models import (
    ApprovedCommand,
    CommandResult,
    CommandStatus,
    FileChange,
    ResultCapture,
    WorkspaceHandle,
)
from ai_code_change_agent.application.workspaces.policy import authorise_command
from ai_code_change_agent.application.workspaces.ports import WorkspaceRuntime
from ai_code_change_agent.domain.repositories.command_policy import CommandKind, CommandPolicy
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.validation.classification import (
    Classification,
    ReasonCode,
    classify,
    error_code,
    is_pytest,
)
from ai_code_change_agent.validation.git_inspector import changeset_sha256
from ai_code_change_agent.validation.schemas import (
    OUTPUT_TAIL_MAX,
    CheckStatus,
    CommandRecord,
    EvidenceBinding,
    ResultEvidence,
)
from ai_code_change_agent.validation.test_evidence import (
    UNAVAILABLE,
    BaselineTests,
    ChangeFocus,
    Extraction,
    Verdict,
    baseline_tests,
    extract_frame,
    runner_counts,
    verify_run,
)

VALIDATION_KINDS = (CommandKind.FORMAT_CHECK, CommandKind.LINT, CommandKind.BUILD, CommandKind.TEST)


def _nonce() -> str:
    return secrets.token_hex(16)


def _binding(
    handle: WorkspaceHandle,
    command: ApprovedCommand,
    changeset: str,
    started: datetime,
    ended: datetime,
    execution_id: str | None,
) -> EvidenceBinding:
    claim = current_claim()
    return EvidenceBinding(
        job_id=str(claim.job_id) if claim else None,
        attempt_id=str(handle.attempt_id),
        command_id=command.command_id,
        execution_id=execution_id,
        argv_sha256=hashlib.sha256(json.dumps(list(command.argv)).encode()).hexdigest(),
        changeset_sha256=changeset,
        started_at=started,
        ended_at=ended,
    )


async def collect_baseline_tests(
    runtime: WorkspaceRuntime,
    handle: WorkspaceHandle,
    profile: RepositoryProfile,
    policy: CommandPolicy,
    files: Sequence[str],
) -> BaselineTests:
    """The node ids under `files` on the BASELINE tree: a platform collect-only run of the
    profile's first test command, before the change is applied (R4). Unavailable when the profile
    has no runnable pytest test command or the collection did not produce a usable frame."""
    spec = next((c for c in profile.commands if c.kind is CommandKind.TEST), None)
    if spec is None:
        return UNAVAILABLE
    try:
        approved = authorise_command(profile, policy, spec.id)
    except CommandBlockedError:
        return UNAVAILABLE
    if not is_pytest(approved.argv):
        return UNAVAILABLE
    nonce = _nonce()
    result = await runtime.run_command(
        handle, approved, capture=ResultCapture(nonce, tuple(files), collect_only=True)
    )
    if result.status not in (CommandStatus.PASSED, CommandStatus.FAILED):
        return UNAVAILABLE
    extraction = extract_frame(
        result.stdout, result.stdout_tail, truncated=result.output_truncated, nonce=nonce
    )
    return baseline_tests(extraction, exit_code=result.exit_code)


def _evidence(
    result: CommandResult,
    extraction: Extraction,
    verdict: Verdict,
    binding: EvidenceBinding,
) -> ResultEvidence:
    found = extraction.state == "found" and extraction.frame is not None
    return ResultEvidence(
        exit_code=result.exit_code,
        process_status=result.status.value,
        timed_out=result.status is CommandStatus.TIMED_OUT,
        output_truncated=result.output_truncated,
        runner=runner_counts(extraction.frame) if found and extraction.frame else None,
        verification=verdict.verification,
        reason_code=verdict.reason_code,
        detail=extraction.detail,
        attestation="in_process" if found else None,
        frame_sha256=extraction.frame_sha256,
        binding=binding,
        changeset_tests=verdict.changeset_tests,
    )


async def _run_test(
    runtime: WorkspaceRuntime,
    handle: WorkspaceHandle,
    approved: ApprovedCommand,
    changes: Sequence[FileChange],
    baseline: frozenset[str],
    focus: ChangeFocus,
    tests: BaselineTests | None,
    changeset: str,
) -> CommandRecord:
    started = datetime.now(UTC)
    if not is_pytest(approved.argv):  # nothing but pytest can be captured: fail closed
        unsupported = ReasonCode.TEST_RESULT_UNSUPPORTED_RUNNER.value
        return CommandRecord(
            command_id=approved.command_id,
            kind=approved.kind.value,
            status=CommandStatus.BLOCKED.value,
            exit_code=None,
            duration_ms=0,
            output_tail=unsupported,
            reason=unsupported,
            outcome=CheckStatus.BLOCKED,
            reason_code=unsupported,
            repair_eligible=False,
            evidence=ResultEvidence(
                exit_code=None,
                process_status=CommandStatus.BLOCKED.value,
                timed_out=False,
                output_truncated=False,
                verification="unsupported",
                reason_code=unsupported,
                binding=_binding(handle, approved, changeset, started, started, None),
            ),
        )
    nonce = _nonce()
    result = await runtime.run_command(handle, approved, capture=ResultCapture(nonce, focus.files))
    ended = datetime.now(UTC)
    extraction = extract_frame(
        result.stdout, result.stdout_tail, truncated=result.output_truncated, nonce=nonce
    )
    output = (extraction.output + b"\n" + result.stderr).decode("utf-8", errors="replace")
    verdict = (
        verify_run(extraction, exit_code=result.exit_code, focus=focus, baseline=tests)
        if result.status is CommandStatus.PASSED
        else Verdict(None, None, "not_evaluated")
    )
    evidence = (
        None if verdict.outcome is None else Classification(verdict.outcome, verdict.reason_code)
    )
    outcome, code = classify(
        result.status.value,
        result.exit_code,
        result.reason,
        output,
        approved.argv,
        changes,
        baseline,
        evidence=evidence,
    )
    binding = _binding(handle, approved, changeset, started, ended, result.execution_id)
    return CommandRecord(
        command_id=approved.command_id,
        kind=approved.kind.value,
        status=result.status.value,
        exit_code=result.exit_code,
        duration_ms=result.duration_ms,
        output_tail=storable_text(output, OUTPUT_TAIL_MAX),
        reason=result.reason,
        outcome=outcome,
        reason_code=code,
        repair_eligible=outcome is CheckStatus.FAILED,
        evidence=_evidence(result, extraction, verdict, binding),
        output_truncated=result.output_truncated,
    )


async def run_commands(
    runtime: WorkspaceRuntime,
    handle: WorkspaceHandle,
    profile: RepositoryProfile,
    policy: CommandPolicy,
    *,
    changes: Sequence[FileChange] = (),
    baseline_paths: Iterable[str] = (),
    baseline_tests: BaselineTests | None = None,
) -> list[CommandRecord]:
    """`baseline_tests`: node ids of the change's existing test files collected on the baseline
    tree (None when the change modified or deleted no existing test file)."""
    records: list[CommandRecord] = []
    baseline = frozenset(baseline_paths)
    focus = ChangeFocus.of(changes)
    changeset = changeset_sha256(tuple(changes))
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
        if approved.kind is CommandKind.TEST:
            records.append(
                await _run_test(
                    runtime, handle, approved, changes, baseline, focus, baseline_tests, changeset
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
                output_truncated=result.output_truncated,
            )
        )
    return records
