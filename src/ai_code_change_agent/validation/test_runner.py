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
from collections.abc import Iterable, Mapping, Sequence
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
    CODE,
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
    changed_paths,
    changeset_requirement,
    extract_frame,
    runner_counts,
    touches_test_config,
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


class BaselineCollectionError(Exception):
    """A baseline collect-only run did not complete (timeout, infrastructure, a workspace limit):
    validation ends BLOCKED and retryable instead of weakening the change's-tests rule (F10).
    The message is the runtime's fixed code."""


def _extract(result: CommandResult, nonce: str) -> Extraction:
    return extract_frame(
        result.stdout,
        result.stdout_tail,
        truncated=result.output_truncated
        if result.stdout_truncated is None
        else result.stdout_truncated,
        nonce=nonce,
        total=result.stdout_bytes,
    )


async def collect_baseline_tests(
    runtime: WorkspaceRuntime,
    handle: WorkspaceHandle,
    profile: RepositoryProfile,
    policy: CommandPolicy,
    files: Sequence[str],
) -> dict[str, BaselineTests]:
    """Per test command (F4): a platform collect-only run of that command (same argv and cwd) on
    the BASELINE tree, before the change is applied, listing the node hashes under `files`,
    per-file counts and the deselected count (R4, F5). A command that cannot be captured (not
    pytest, refused by policy) has no entry. A run that completed but produced no usable frame is
    unavailable (the documented fallback), a run interrupted only by collection errors keeps the
    files that collected (N3); one that could not complete raises BaselineCollectionError."""
    found: dict[str, BaselineTests] = {}
    for spec in profile.commands:
        if spec.kind is not CommandKind.TEST:
            continue
        try:
            approved = authorise_command(profile, policy, spec.id)
        except CommandBlockedError:
            continue
        if not is_pytest(approved.argv):
            continue
        nonce = _nonce()
        result = await runtime.run_command(
            handle, approved, capture=ResultCapture(nonce, tuple(files), collect_only=True)
        )
        if result.status not in (CommandStatus.PASSED, CommandStatus.FAILED):
            code = result.reason or result.status.value.lower()
            raise BaselineCollectionError(code if CODE.fullmatch(code) else "command_error")
        found[spec.id] = baseline_tests(_extract(result, nonce), exit_code=result.exit_code)
    return found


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
        detail=extraction.detail or verdict.detail,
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
    config_touched: bool,
) -> tuple[CommandRecord, Verdict | None]:
    started = datetime.now(UTC)
    if not is_pytest(approved.argv):  # nothing but pytest can be captured: fail closed
        unsupported = ReasonCode.TEST_RESULT_UNSUPPORTED_RUNNER.value
        return _unsupported(approved, handle, changeset, started, unsupported), None
    nonce = _nonce()
    result = await runtime.run_command(handle, approved, capture=ResultCapture(nonce, focus.files))
    ended = datetime.now(UTC)
    extraction = _extract(result, nonce)
    # stderr first: pytest writes its report and final summary to stdout, and the classifier reads
    # the summary from the end of the output, so a long stderr must never bury it (F2)
    output = (result.stderr + b"\n" + extraction.output + b"\n").decode("utf-8", errors="replace")
    verdict = (
        verify_run(
            extraction,
            exit_code=result.exit_code,
            focus=focus,
            baseline=tests,
            config_touched=config_touched,
            changed=changed_paths(changes),
            changes=changes,
        )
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
    record = CommandRecord(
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
    return record, verdict


def _unsupported(
    approved: ApprovedCommand,
    handle: WorkspaceHandle,
    changeset: str,
    started: datetime,
    unsupported: str,
) -> CommandRecord:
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


def _not_executed(record: CommandRecord) -> CommandRecord:
    """A verified test command whose run executed none of the change's tests that passed, when no
    other required test command did either (F3): BLOCKED, never repaired."""
    code = ReasonCode.CHANGESET_TESTS_NOT_EXECUTED.value
    evidence = record.evidence
    return record.model_copy(
        update={
            "outcome": CheckStatus.BLOCKED,
            "reason_code": code,
            "repair_eligible": False,
            "evidence": None
            if evidence is None
            else evidence.model_copy(update={"verification": "rejected", "reason_code": code}),
        }
    )


async def run_commands(
    runtime: WorkspaceRuntime,
    handle: WorkspaceHandle,
    profile: RepositoryProfile,
    policy: CommandPolicy,
    *,
    changes: Sequence[FileChange] = (),
    baseline_paths: Iterable[str] = (),
    baseline_tests: Mapping[str, BaselineTests] | None = None,
    config_touched: bool | None = None,
    passed_test_files: set[str] | None = None,
    collected_test_files: set[str] | None = None,
) -> list[CommandRecord]:
    """`baseline_tests`: per test command id, its collect-only run on the baseline tree (None
    when no baseline collection was needed). `config_touched`: the engine's verdict that the
    change can alter pytest's selection (None: judged from the changes alone, every line of a
    modified file counted as added). The change's-tests rule is judged once, after every
    command ran, over the required test commands (F3). `passed_test_files`, when given, receives
    the files with a PASSED test in each required test command whose final outcome is a verified
    pass (the source-coverage check); `collected_test_files` the files any required test command
    that exited 0 collected or deselected items in."""
    touched = touches_test_config(changes) if config_touched is None else config_touched
    records: list[CommandRecord] = []
    verdicts: list[tuple[int, Verdict]] = []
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
            tests = None if baseline_tests is None else baseline_tests.get(spec.id, UNAVAILABLE)
            record, verdict = await _run_test(
                runtime, handle, approved, changes, baseline, focus, tests, changeset, touched
            )
            if verdict is not None and record.required:
                verdicts.append((len(records), verdict))
            records.append(record)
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
    required = [r for r in records if r.kind == CommandKind.TEST.value and r.required]
    passed = all(r.outcome is CheckStatus.PASSED for r in required)
    if passed and not changeset_requirement([v for _, v in verdicts]):
        for index, _ in verdicts:
            records[index] = _not_executed(records[index])
    if collected_test_files is not None:
        for _, verdict in verdicts:
            collected_test_files.update(verdict.collected_files)
    if passed_test_files is not None:
        for index, verdict in verdicts:
            ev = records[index].evidence
            if records[index].outcome is CheckStatus.PASSED and ev is not None and ev.verified:
                passed_test_files.update(verdict.passed_files)
    return records
