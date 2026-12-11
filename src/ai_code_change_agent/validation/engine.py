"""The independent validation engine (not an AI agent); Python is its only toolchain adapter.

Input: the pinned baseline, the changeset the platform extracted from the implementation
sandbox, the approved plan and the published repository profile. It never trusts the agent's
report. It rebuilds a FRESH workspace from the baseline, applies the changeset, proves the
rebuilt tree is exactly baseline + changes and decides PR eligibility. For a Story with the "Add
tests" task option it runs the profile's validation commands in a new network-less container
through the profile toolchain's adapter (validation/adapter.py). Otherwise no test runs: no test
file may have changed, the changed files must compile, and the report is NOT_VALIDATED at best.
The fresh workspace is always destroyed.
"""

import asyncio
import uuid
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, replace

from ai_code_change_agent.agents.coding.schemas import ImplementationPlan
from ai_code_change_agent.application.jira.task_options import NO_OPTIONS, TaskOptions
from ai_code_change_agent.application.workspaces.errors import WorkspaceError
from ai_code_change_agent.application.workspaces.models import (
    ChangeLimits,
    ChangeOp,
    FileChange,
    TreeManifest,
    WorkspaceHandle,
    WorkspaceSpec,
)
from ai_code_change_agent.application.workspaces.ports import BaselineSource, WorkspaceRuntime
from ai_code_change_agent.domain.dependencies.policy import Unobtainable
from ai_code_change_agent.domain.repositories.command_policy import CommandPolicy
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.validation import rules, task_options_rules
from ai_code_change_agent.validation.adapter import (
    ChecksBlocked,
    ChecksContext,
    ValidationToolchain,
)
from ai_code_change_agent.validation.classification import ReasonCode, error_code
from ai_code_change_agent.validation.decision import (
    commands_check,
    decide,
    required_tests,
)
from ai_code_change_agent.validation.eligibility import (
    EVIDENCE_MISSING,
    evidence_unbound,
    evidence_unverified,
)
from ai_code_change_agent.validation.git_inspector import changeset_sha256, expected_manifest
from ai_code_change_agent.validation.schemas import (
    REPORT_EVIDENCE_VERSION,
    ChangedFile,
    CheckKind,
    CheckRecord,
    CheckStatus,
    CommandRecord,
    ValidationReport,
)
from ai_code_change_agent.validation.security_scanner import secrets

BaselineFactory = Callable[[], Awaitable[BaselineSource]]

# Workspace error codes that only the changeset can cause, when raised while applying it
# (DockerWorkspaceRuntime.apply_changes and execution/fs.py): an unsafe, protected, duplicate,
# missing or existing path, a wrong operation, binary content, a file over the size limits, a
# path through a non-regular entry. They stay FAILED (the agent can fix them); every other
# workspace error during the fresh run (Docker, disk, baseline, workspace state) is BLOCKED.
CHANGESET_ERROR_CODES = frozenset(
    {
        "unsafe_path",
        "protected_path",
        "invalid_change",
        "workspace_limit_exceeded",
        "unsupported_file_entry",
    }
)


@dataclass(frozen=True)
class ValidationInput:
    request_id: uuid.UUID
    attempt_id: uuid.UUID
    repository_id: uuid.UUID
    profile_version_id: uuid.UUID
    base_commit_sha: str
    profile: RepositoryProfile
    plan: ImplementationPlan
    changes: tuple[FileChange, ...]
    baseline: BaselineFactory  # a fresh, verified source of the pinned baseline
    validation_policy: str = "standard"
    dependency_dir: str | None = None  # the attempt's verified dependency bundle (read-only)
    # the attempt's task-option snapshot (the Story's Jira options; never re-read from Jira)
    task_options: TaskOptions = NO_OPTIONS
    unobtainable: Unobtainable | None = None  # "Add tests", but the packages cannot be obtained

    @property
    def runs_tests(self) -> bool:
        return self.task_options.add_tests and self.unobtainable is None


@dataclass(frozen=True)
class _Run:
    """One fresh rebuild: its integrity check, the commands it ran, the baseline text of the
    modified .py files and the toolchain's coverage evidence. For a Story without "Add tests"
    (no command runs): the test-file check, and the syntax check (None when that failed)."""

    rebuild: CheckRecord
    commands: list[CommandRecord]
    baseline_text: dict[str, bytes]
    coverage: object | None
    test_files: CheckRecord | None = None
    syntax: CheckRecord | None = None


def _changed(changes: tuple[FileChange, ...]) -> list[ChangedFile]:
    import hashlib

    return [
        ChangedFile(
            path=c.path,
            operation=c.op.value,
            size=len(c.content or b""),
            sha256=hashlib.sha256(c.content).hexdigest() if c.content is not None else None,
        )
        for c in changes
    ]


def _skipped(reason: str, *kinds: CheckKind) -> list[CheckRecord]:
    return [
        CheckRecord(kind=kind, status=CheckStatus.SKIPPED, detail=reason, reason_code=reason)
        for kind in kinds
    ]


_NOT_RUN = (CheckKind.REQUIRED_TESTS, CheckKind.COMMANDS, CheckKind.SOURCE_COVERAGE)


def _test_files_check(data: ValidationInput) -> CheckRecord:
    """Without "Add tests", the real changeset touches no test file."""
    found = task_options_rules.changeset_violations(data.task_options, data.changes)
    if not found:
        return CheckRecord(kind=CheckKind.TASK_OPTIONS, status=CheckStatus.PASSED)
    return CheckRecord(
        kind=CheckKind.TASK_OPTIONS,
        status=CheckStatus.FAILED,
        detail="; ".join(v.line() for v in found),
        reason_code=ReasonCode.TASK_OPTION_VIOLATED.value,
    )


async def _unsupported(
    adapter: ValidationToolchain | None, changes: tuple[FileChange, ...]
) -> list[CheckRecord]:
    """When nothing ran to judge the source linkage, the source-coverage check is still recorded
    if the change has a technology the platform cannot validate (BLOCKED, never repaired)."""
    if adapter is None:
        return []
    check = _coverage_record(await adapter.coverage(changes, None))
    return [check] if check.status is CheckStatus.BLOCKED else []


def _syntax_record(check: CheckRecord) -> CheckRecord:
    """The adapter's syntax record, or a mandatory BLOCKED one in its place when it is of another
    kind or not mandatory (an adapter can never drop or rename the check)."""
    if check.kind is CheckKind.SYNTAX and check.mandatory is True:
        return check
    return CheckRecord(
        kind=CheckKind.SYNTAX,
        status=CheckStatus.BLOCKED,
        detail="the toolchain returned an invalid syntax record",
        reason_code=ReasonCode.SYNTAX_CHECK_INCOMPLETE.value,
    )


def _coverage_record(check: CheckRecord) -> CheckRecord:
    """The adapter's source-coverage record, or a mandatory BLOCKED one in its place when it is
    of another kind or not mandatory (an adapter can never drop or rename the check)."""
    if check.kind is CheckKind.SOURCE_COVERAGE and check.mandatory is True:
        return check
    return CheckRecord(
        kind=CheckKind.SOURCE_COVERAGE,
        status=CheckStatus.BLOCKED,
        detail="the toolchain returned an invalid source-coverage record",
        reason_code=ReasonCode.COVERAGE_RECORD_INVALID.value,
    )


def _evidence_bound(
    tests: CheckRecord, commands: list[CommandRecord], data: "ValidationInput"
) -> CheckRecord:
    """A PASSED required-tests check stays PASSED only when every PASSED required test command
    carries verified platform evidence bound to this attempt and changeset (the eligibility
    rule); otherwise it is BLOCKED validation_evidence_missing, whichever adapter ran it."""
    if tests.status is not CheckStatus.PASSED:
        return tests
    digest = changeset_sha256(data.changes)
    unbound = [
        c.command_id
        for c in commands
        if c.kind == "test"
        and c.required
        and c.outcome is CheckStatus.PASSED
        and (
            evidence_unverified(c)
            or evidence_unbound(c, attempt_id=data.attempt_id, changeset_sha256=digest)
        )
    ]
    if not unbound:
        return tests
    return CheckRecord(
        kind=CheckKind.REQUIRED_TESTS,
        status=CheckStatus.BLOCKED,
        detail=f"no verified evidence bound to this attempt: {', '.join(unbound)}",
        reason_code=EVIDENCE_MISSING,
    )


def _unasked(data: ValidationInput) -> tuple[CheckKind, ...]:
    """The extra mandatory checks of a run without tests."""
    return () if data.runs_tests else (CheckKind.TASK_OPTIONS, CheckKind.SYNTAX)


def _no_adapter(data: ValidationInput) -> list[CheckRecord]:
    """The profile does not name exactly one toolchain with a registered adapter: nothing
    executes (no workspace either), never a pass."""
    reason = ReasonCode.UNSUPPORTED_TOOLCHAIN.value
    kinds: tuple[CheckKind, ...] = (
        CheckKind.REBUILD_INTEGRITY,
        CheckKind.TEST_EVIDENCE_INTEGRITY,
        CheckKind.REQUIRED_TESTS,
        CheckKind.SOURCE_COVERAGE,
    )
    kinds = (*_unasked(data), *kinds)
    toolchains = ", ".join(data.profile.toolchains) or "none"
    blocked = CheckRecord(
        kind=CheckKind.COMMANDS,
        status=CheckStatus.BLOCKED,
        detail=f"no validation adapter for the profile's toolchains ({toolchains})",
        reason_code=reason,
    )
    return [blocked, *_skipped(reason, *kinds)]


def _default_toolchains() -> dict[str, ValidationToolchain]:
    from ai_code_change_agent.validation.python_checks import PYTHON_CHECKS

    return {"python": PYTHON_CHECKS}


class ValidationEngine:
    def __init__(
        self,
        runtime: WorkspaceRuntime,
        policy: CommandPolicy | None = None,
        toolchains: Mapping[str, ValidationToolchain] | None = None,
    ) -> None:
        self._runtime = runtime
        self._policy = policy or CommandPolicy()
        # toolchain family -> validation adapter (composition passes its one mapping)
        self._toolchains = dict(toolchains) if toolchains is not None else _default_toolchains()

    def _adapter(self, profile: RepositoryProfile) -> ValidationToolchain | None:
        """The adapter of the profile's single toolchain; None unless the profile names exactly
        one toolchain and it has a registered adapter."""
        if len(profile.toolchains) != 1:
            return None
        return self._toolchains.get(profile.toolchains[0])

    async def validate(self, data: ValidationInput) -> ValidationReport:
        changes = data.changes
        checks: list[CheckRecord] = [
            rules.changeset_present(changes),
            rules.path_safety(changes),
            rules.protected_paths(changes),
            rules.test_harness_controls(changes, data.plan),
            rules.plan_scope(changes, data.plan),
            rules.change_limits(changes, data.profile),
            secrets(changes),
        ]
        commands: list[CommandRecord] = []
        static_ok = all(c.status is CheckStatus.PASSED for c in checks)
        adapter = self._adapter(data.profile)
        add_tests = data.runs_tests
        if static_ok and adapter is None:
            checks += _no_adapter(data)
        elif static_ok:
            assert adapter is not None  # noqa: S101 - a missing adapter is blocked above
            run = await self._fresh_run(data, adapter)
            commands = run.commands
            checks.append(run.rebuild)
            if run.test_files is not None:
                checks.append(run.test_files)
            checks.append(rules.test_evidence_tamper(changes, run.baseline_text))
            if run.rebuild.status is not CheckStatus.PASSED:
                if add_tests:
                    checks += await _unsupported(adapter, changes)
            elif add_tests:
                tests = _evidence_bound(required_tests(commands), commands, data)
                checks += [tests, commands_check(commands, data.validation_policy)]
                # the source linkage is judged only on tests that passed (else not evaluated)
                passed = tests.status is CheckStatus.PASSED
                coverage = await adapter.coverage(changes, run.coverage if passed else None)
                checks.append(_coverage_record(coverage))
            elif run.syntax is None:  # a test file was changed: nothing executes
                reason = ReasonCode.STATIC_CHECKS_FAILED.value
                checks += _skipped(reason, CheckKind.SYNTAX, *_NOT_RUN)
            else:  # no test ran (not asked for, or no packages to run it with): never a pass
                checks.append(run.syntax)
                reason = (
                    ReasonCode.TESTS_NOT_REQUESTED
                    if data.unobtainable is None
                    else ReasonCode.TEST_DEPENDENCIES_UNOBTAINABLE
                )
                checks += _skipped(reason.value, *_NOT_RUN)
        else:  # nothing is executed for a changeset that already fails a static rule
            kinds: tuple[CheckKind, ...] = (
                *_unasked(data),
                CheckKind.REBUILD_INTEGRITY,
                CheckKind.TEST_EVIDENCE_INTEGRITY,
                *_NOT_RUN,
            )
            checks += _skipped(ReasonCode.STATIC_CHECKS_FAILED.value, *kinds)
        checks.append(self._acceptance(changes, data.plan, commands))
        decision, reasons = decide(checks)
        return ValidationReport(
            decision=decision,
            base_commit_sha=data.base_commit_sha,
            validation_policy=data.validation_policy,
            changeset_sha256=changeset_sha256(changes),
            changed_files=_changed(changes),
            checks=checks,
            commands=commands,
            reasons=reasons,
            evidence_version=REPORT_EVIDENCE_VERSION,
            task_options=[o.value for o in data.task_options.codes],
            unobtainable=data.unobtainable,
            attempt_id=str(data.attempt_id),
        )

    async def _baseline_text(
        self, handle: WorkspaceHandle, data: ValidationInput
    ) -> dict[str, bytes]:
        """Baseline content of the .py files the change modifies (for the tamper-risk check's
        added lines); a file that cannot be read is left out (all its lines count as added)."""
        texts: dict[str, bytes] = {}
        for c in data.changes:
            if c.op is ChangeOp.MODIFY and c.path.endswith(".py"):
                try:
                    texts[c.path] = await self._runtime.read_file(
                        handle,
                        c.path,
                        tree="baseline",
                        max_bytes=data.profile.limits.max_diff_bytes,
                    )
                except WorkspaceError:
                    continue
        return texts

    async def _fresh_run(self, data: ValidationInput, adapter: ValidationToolchain) -> _Run:
        """Rebuild baseline + changes in a fresh workspace. With "Add tests", run the profile's
        commands through the toolchain's adapter; without it, run no test: only the syntax
        check, and not even that when a test file was changed."""
        handle: WorkspaceHandle | None = None
        applying = False
        baseline_text: dict[str, bytes] = {}
        try:
            spec = WorkspaceSpec(
                data.request_id,
                data.attempt_id,
                data.repository_id,
                data.profile_version_id,
                data.base_commit_sha,
                data.dependency_dir,
            )
            handle = await self._runtime.create(spec, await data.baseline())
            baseline: TreeManifest = await self._runtime.manifest(handle, "baseline")
            baseline_text = await self._baseline_text(handle, data)
            ctx = ChecksContext(self._runtime, handle, data, baseline, baseline_text, self._policy)
            if not data.runs_tests:
                return await self._without_tests(ctx, adapter)
            try:
                before = await adapter.before_change(ctx)
            except ChecksBlocked as exc:
                return _Run(
                    CheckRecord(
                        kind=CheckKind.REBUILD_INTEGRITY,
                        status=CheckStatus.BLOCKED,
                        detail=exc.detail,
                        reason_code=exc.reason_code,
                    ),
                    [],
                    baseline_text,
                    None,
                )
            applying = True
            await self._apply(handle, data)
            applying = False
            rebuilt, differs = await self._rebuilt(handle, data, baseline)
            if differs is not None:
                return _Run(differs, [], baseline_text, None)
            checked = await adapter.run_checks(ctx, rebuilt, before)
            return _Run(
                CheckRecord(kind=CheckKind.REBUILD_INTEGRITY, status=CheckStatus.PASSED),
                list(checked.commands),
                baseline_text,
                checked.evidence,
            )
        except WorkspaceError as exc:
            return self._workspace_failure(exc, applying, baseline_text)
        finally:
            if handle is not None:
                await self._runtime.destroy(handle)

    @staticmethod
    def _workspace_failure(
        exc: WorkspaceError, applying: bool, baseline_text: dict[str, bytes]
    ) -> _Run:
        # only a change that cannot be applied is the agent's to fix; anything else (Docker,
        # disk, baseline, workspace state) means the checks could not run: BLOCKED
        caused_by_change = applying and exc.code in CHANGESET_ERROR_CODES
        return _Run(
            CheckRecord(
                kind=CheckKind.REBUILD_INTEGRITY,
                status=CheckStatus.FAILED if caused_by_change else CheckStatus.BLOCKED,
                detail=str(exc)[:200],
                reason_code=error_code(exc),
            ),
            [],
            baseline_text,
            None,
        )

    async def _apply(self, handle: WorkspaceHandle, data: ValidationInput) -> None:
        await self._runtime.apply_changes(
            handle,
            data.changes,
            ChangeLimits(
                max_files=data.profile.limits.max_files_changed,
                max_total_bytes=data.profile.limits.max_diff_bytes,
                max_file_bytes=data.profile.limits.max_diff_bytes,
            ),
        )

    async def _rebuilt(
        self, handle: WorkspaceHandle, data: ValidationInput, baseline: TreeManifest
    ) -> tuple[TreeManifest, CheckRecord | None]:
        """The rebuilt work tree, and the FAILED check when it is not exactly baseline + changes
        (None when it is)."""
        rebuilt = await self._runtime.manifest(handle, "work")
        if rebuilt.tree_hash == expected_manifest(baseline, data.changes).tree_hash:
            return rebuilt, None
        differs = ReasonCode.REBUILT_TREE_DIFFERS.value
        return rebuilt, CheckRecord(
            kind=CheckKind.REBUILD_INTEGRITY,
            status=CheckStatus.FAILED,
            detail=differs,
            reason_code=differs,
        )

    async def _without_tests(self, ctx: ChecksContext, adapter: ValidationToolchain) -> _Run:
        """The rebuild proof, the test-file check and the syntax check: no test runs."""
        data = ctx.data
        baseline_text = dict(ctx.baseline_text)
        test_files = await asyncio.to_thread(_test_files_check, data)
        try:
            await self._apply(ctx.handle, data)
        except WorkspaceError as exc:
            failed = self._workspace_failure(exc, True, baseline_text)
            return replace(failed, test_files=test_files)
        _, differs = await self._rebuilt(ctx.handle, data, ctx.baseline)
        if differs is not None:
            return _Run(differs, [], baseline_text, None, test_files)
        syntax = None
        if test_files.status is CheckStatus.PASSED:
            syntax = _syntax_record(await adapter.syntax_check(ctx))
        passed = CheckRecord(kind=CheckKind.REBUILD_INTEGRITY, status=CheckStatus.PASSED)
        return _Run(passed, [], baseline_text, None, test_files, syntax)

    @staticmethod
    def _acceptance(
        changes: tuple[FileChange, ...], plan: ImplementationPlan, commands: list[CommandRecord]
    ) -> CheckRecord:
        """Informational: did the change touch the tests the plan promised, and did tests run?
        Whether acceptance criteria are truly met is a human judgement at the final gate."""
        touched = {c.path for c in changes} & set(plan.tests)
        ran = any(c.kind == "test" and c.outcome is CheckStatus.PASSED for c in commands)
        detail = (
            f"{len(plan.acceptance_criteria)} criteria; planned tests touched: "
            f"{len(touched)}/{len(plan.tests)}; tests passed: {ran}"
        )
        return CheckRecord(
            kind=CheckKind.ACCEPTANCE_EVIDENCE,
            status=CheckStatus.INFO,
            detail=detail,
            mandatory=False,
        )
