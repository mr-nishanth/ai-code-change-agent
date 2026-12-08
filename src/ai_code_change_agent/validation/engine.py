"""The independent Python validation engine (not an AI agent).

Input: the pinned baseline, the changeset the platform extracted from the implementation
sandbox, the approved plan and the published repository profile. It never trusts the agent's
report. It rebuilds a FRESH workspace from the baseline, applies the changeset, proves the
rebuilt tree is exactly baseline + changes, runs the profile's validation commands in a new
network-less container, and decides PR eligibility. The fresh workspace is always destroyed.
"""

import asyncio
import uuid
from collections.abc import Awaitable, Callable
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
from ai_code_change_agent.domain.repositories.command_policy import CommandPolicy
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.validation import rules, source_coverage, task_options_rules
from ai_code_change_agent.validation.classification import ReasonCode, error_code
from ai_code_change_agent.validation.decision import commands_check, decide, required_tests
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
from ai_code_change_agent.validation.test_evidence import (
    BaselineTests,
    ChangeFocus,
    pytest_plugin_modules,
    touches_test_config,
)

BaselineFactory = Callable[[], Awaitable[BaselineSource]]
MAX_CONFTESTS_READ = 200  # baseline conftest.py files read for pytest_plugins (more: dynamic)
MAX_CONFTEST_BYTES = 256 * 1024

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


@dataclass(frozen=True)
class _Run:
    """One fresh rebuild: its integrity check, the commands it ran (none when `executed` is
    False), the baseline text of the modified .py files and the test-file option check."""

    rebuild: CheckRecord
    commands: list[CommandRecord]
    baseline_text: dict[str, bytes]
    coverage: source_coverage.Evidence | None
    options: CheckRecord | None = None
    executed: bool = False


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


def _options_check(data: ValidationInput, baseline_text: dict[str, bytes]) -> CheckRecord | None:
    """The Story's test-file options on the real changeset (None: no such option). A changed file
    that is not created existed at baseline; its content is needed only for "No new tests" (an
    unreadable one counts as empty, so every test in it is new: fail closed)."""
    options = data.task_options
    if not options.forbids_new_tests:
        return None
    baseline = {
        c.path: baseline_text.get(c.path, b"") for c in data.changes if c.op is not ChangeOp.CREATE
    }
    found = task_options_rules.changeset_violations(options, data.changes, baseline)
    if not found:
        return CheckRecord(kind=CheckKind.TASK_OPTIONS, status=CheckStatus.PASSED)
    violated = ReasonCode.TASK_OPTION_VIOLATED.value
    return CheckRecord(
        kind=CheckKind.TASK_OPTIONS,
        status=CheckStatus.FAILED,
        detail="; ".join(v.line() for v in found),
        reason_code=violated,
    )


def _unsupported(changes: tuple[FileChange, ...]) -> list[CheckRecord]:
    """When nothing ran to judge the Python linkage, the source-coverage check is still recorded
    if the change has a technology the platform cannot validate (BLOCKED, never repaired)."""
    check = source_coverage.evaluate(changes, None)
    return [check] if check.status is CheckStatus.BLOCKED else []


class ValidationEngine:
    def __init__(self, runtime: WorkspaceRuntime, policy: CommandPolicy | None = None) -> None:
        self._runtime = runtime
        self._policy = policy or CommandPolicy()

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
        if static_ok:
            run = await self._fresh_run(data)
            commands = run.commands
            checks.append(run.rebuild)
            if run.options is not None:
                checks.append(run.options)
            checks.append(rules.test_evidence_tamper(changes, run.baseline_text))
            if run.rebuild.status is not CheckStatus.PASSED:
                checks += _unsupported(changes)
            elif not run.executed:
                # a test-file option the change violates is a static failure: nothing executes;
                # else the Story opted out of validation: no command runs, never a pass
                failed = run.options is not None and run.options.status is CheckStatus.FAILED
                reason = (
                    ReasonCode.STATIC_CHECKS_FAILED if failed else ReasonCode.VALIDATION_OPTED_OUT
                )
                checks += _skipped(reason.value, *_NOT_RUN)
            else:
                tests = required_tests(commands)
                checks += [tests, commands_check(commands, data.validation_policy)]
                # the Python linkage is judged only on tests that passed (else not evaluated)
                passed = tests.status is CheckStatus.PASSED
                checks.append(
                    await asyncio.to_thread(  # the import walk: off the loop, heartbeats go on
                        source_coverage.evaluate, changes, run.coverage if passed else None
                    )
                )
        else:  # nothing is executed for a changeset that already fails a static rule
            kinds: tuple[CheckKind, ...] = (
                CheckKind.REBUILD_INTEGRITY,
                CheckKind.TEST_EVIDENCE_INTEGRITY,
                *_NOT_RUN,
            )
            if data.task_options.forbids_new_tests:
                kinds = (CheckKind.TASK_OPTIONS, *kinds)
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

    async def _fresh_run(self, data: ValidationInput) -> _Run:
        """Rebuild baseline + changes in a fresh workspace and run the profile's commands, unless
        a test-file option is violated (a static failure) or the Story opted out of validation
        (then the rebuild is still proven, nothing executes)."""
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
            options = await asyncio.to_thread(_options_check, data, baseline_text)
            if data.task_options.skip_validation or (
                options is not None and options.status is CheckStatus.FAILED
            ):
                return await self._rebuild_only(handle, data, baseline, baseline_text, options)
            from ai_code_change_agent.validation.test_runner import BaselineCollectionError

            touched = await self._config_touched(handle, data, baseline, baseline_text)
            try:
                tests = await self._baseline_tests(handle, data, baseline, touched)
            except BaselineCollectionError as exc:
                # F10: never a silent fallback to the weaker rule; BLOCKED, retryable
                failed = ReasonCode.BASELINE_COLLECTION_FAILED.value
                return _Run(
                    CheckRecord(
                        kind=CheckKind.REBUILD_INTEGRITY,
                        status=CheckStatus.BLOCKED,
                        detail=str(exc),
                        reason_code=failed,
                    ),
                    [],
                    baseline_text,
                    None,
                    options,
                )
            applying = True
            await self._apply(handle, data)
            applying = False
            rebuilt, differs = await self._rebuilt(handle, data, baseline)
            if differs is not None:
                return _Run(differs, [], baseline_text, None, options)
            # read before any command runs, so nothing a command writes can link a module
            tree = await self._python_tree(handle, rebuilt, data.changes)
            passed_files: set[str] = set()
            collected_files: set[str] = set()
            from ai_code_change_agent.validation.test_runner import run_commands

            commands = await run_commands(
                self._runtime,
                handle,
                data.profile,
                self._policy,
                changes=data.changes,
                baseline_paths=baseline.paths,
                baseline_tests=tests,
                config_touched=touched,
                passed_test_files=passed_files,
                collected_test_files=collected_files,
            )
            return _Run(
                CheckRecord(kind=CheckKind.REBUILD_INTEGRITY, status=CheckStatus.PASSED),
                commands,
                baseline_text,
                source_coverage.Evidence(tree, frozenset(passed_files), frozenset(collected_files)),
                options,
                executed=True,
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

    async def _rebuild_only(
        self,
        handle: WorkspaceHandle,
        data: ValidationInput,
        baseline: TreeManifest,
        baseline_text: dict[str, bytes],
        options: CheckRecord | None,
    ) -> _Run:
        """The rebuild proof without executing anything (no baseline collection, no command)."""
        try:
            await self._apply(handle, data)
        except WorkspaceError as exc:
            failed = self._workspace_failure(exc, True, baseline_text)
            return replace(failed, options=options)
        _, differs = await self._rebuilt(handle, data, baseline)
        passed = CheckRecord(kind=CheckKind.REBUILD_INTEGRITY, status=CheckStatus.PASSED)
        return _Run(differs or passed, [], baseline_text, None, options)

    async def _python_tree(
        self, handle: WorkspaceHandle, rebuilt: TreeManifest, changes: tuple[FileChange, ...]
    ) -> source_coverage.Tree:
        """The work tree's .py files for the source-coverage check (only when the change has a
        Python source file to judge); a file that cannot be read, or more files or total bytes
        than are read, leave the tree incomplete (its imports are not followed)."""
        if not source_coverage.needs_tree(changes):
            return source_coverage.Tree({}, complete=True)
        paths = sorted(p for p in rebuilt.paths if source_coverage.is_python(p))
        complete = len(paths) <= source_coverage.MAX_TREE_FILES
        files: dict[str, bytes] = {}
        total = 0
        for path in paths[: source_coverage.MAX_TREE_FILES]:
            try:
                content = await self._runtime.read_file(
                    handle, path, tree="work", max_bytes=source_coverage.MAX_FILE_BYTES
                )
            except WorkspaceError:
                complete = False
                continue
            total += len(content)
            if total > source_coverage.MAX_TREE_BYTES:
                complete = False
                break
            files[path] = content
        return source_coverage.Tree(files, complete)

    async def _config_touched(
        self,
        handle: WorkspaceHandle,
        data: ValidationInput,
        baseline: TreeManifest,
        baseline_text: dict[str, bytes],
    ) -> bool:
        """Can the change alter what pytest selects (F5, review 6 N1)? A configuration file, a
        hook or plugin list it adds to any module, or a module that a baseline conftest loads
        through pytest_plugins (read from the syntax tree; an unreadable, unparsable or dynamic
        list, or more conftests than are read, makes every .py change count)."""
        conftests = sorted(p for p in baseline.paths if p.rsplit("/", 1)[-1] == "conftest.py")
        modules: set[str] = set()
        dynamic = len(conftests) > MAX_CONFTESTS_READ
        for path in conftests[:MAX_CONFTESTS_READ]:
            try:
                text = await self._runtime.read_file(
                    handle, path, tree="baseline", max_bytes=MAX_CONFTEST_BYTES
                )
            except WorkspaceError:
                dynamic = True
                continue
            names, unknown = pytest_plugin_modules(text)
            modules |= names
            dynamic = dynamic or unknown
        return touches_test_config(
            data.changes, baseline_text, frozenset(modules), plugins_dynamic=dynamic
        )

    async def _baseline_tests(
        self,
        handle: WorkspaceHandle,
        data: ValidationInput,
        baseline: TreeManifest,
        config_touched: bool,
    ) -> dict[str, BaselineTests] | None:
        """R4/F4/F5: when the change modifies or deletes existing test files, or touches pytest
        configuration, every test command runs a platform collect-only on the BASELINE tree (the
        change is not applied yet, so it cannot influence it), listing those files' node hashes,
        per-file counts and the deselected count; the work tree is rebuilt from the baseline
        afterwards. None when nothing needs a baseline. A collection that could not complete
        raises BaselineCollectionError."""
        existing = [p for p in ChangeFocus.of(data.changes).existing if p in baseline.paths]
        if not existing and not config_touched:
            return None
        from ai_code_change_agent.validation.test_runner import collect_baseline_tests

        try:
            return await collect_baseline_tests(
                self._runtime, handle, data.profile, self._policy, existing
            )
        finally:
            await self._runtime.reset_work(handle)  # whatever the collection wrote is gone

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
