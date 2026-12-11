"""The Python validation toolchain: for a Story asking for tests, baseline collection, pytest and
the profile's Python commands, and source coverage; otherwise a compile check of the changed
files. The engine owns the workspace, the rebuild proof and the decision."""

import asyncio
from dataclasses import dataclass

from ai_code_change_agent.application.workspaces.errors import WorkspaceError
from ai_code_change_agent.application.workspaces.models import (
    ApprovedCommand,
    ChangeOp,
    CommandStatus,
    FileChange,
    TreeManifest,
)
from ai_code_change_agent.domain.repositories.command_policy import CommandKind
from ai_code_change_agent.validation import source_coverage
from ai_code_change_agent.validation.adapter import ChecksBlocked, ChecksContext, ChecksRun
from ai_code_change_agent.validation.classification import ReasonCode
from ai_code_change_agent.validation.schemas import CheckKind, CheckRecord, CheckStatus
from ai_code_change_agent.validation.test_evidence import (
    BaselineTests,
    ChangeFocus,
    pytest_plugin_modules,
    touches_test_config,
)

MAX_CONFTESTS_READ = 200  # baseline conftest.py files read for pytest_plugins (more: dynamic)
MAX_CONFTEST_BYTES = 256 * 1024
SYNTAX_ARGV = ("python", "-I", "-m", "py_compile")
SYNTAX_BATCH = 50  # files per command (the command policy's bound)
SYNTAX_TIMEOUT_SECONDS = 120


@dataclass(frozen=True)
class _Before:
    """What the baseline tree said before the change: whether the change can alter pytest's
    selection, and the baseline collection (None when nothing needs one)."""

    config_touched: bool
    tests: dict[str, BaselineTests] | None


async def _config_touched(ctx: ChecksContext) -> bool:
    """Can the change alter what pytest selects (F5, review 6 N1)? A configuration file, a
    hook or plugin list it adds to any module, or a module that a baseline conftest loads
    through pytest_plugins (read from the syntax tree; an unreadable, unparsable or dynamic
    list, or more conftests than are read, makes every .py change count)."""
    conftests = sorted(p for p in ctx.baseline.paths if p.rsplit("/", 1)[-1] == "conftest.py")
    modules: set[str] = set()
    dynamic = len(conftests) > MAX_CONFTESTS_READ
    for path in conftests[:MAX_CONFTESTS_READ]:
        try:
            text = await ctx.runtime.read_file(
                ctx.handle, path, tree="baseline", max_bytes=MAX_CONFTEST_BYTES
            )
        except WorkspaceError:
            dynamic = True
            continue
        names, unknown = pytest_plugin_modules(text)
        modules |= names
        dynamic = dynamic or unknown
    return touches_test_config(
        ctx.data.changes, dict(ctx.baseline_text), frozenset(modules), plugins_dynamic=dynamic
    )


async def _baseline_tests(
    ctx: ChecksContext, config_touched: bool
) -> dict[str, BaselineTests] | None:
    """R4/F4/F5: when the change modifies or deletes existing test files, or touches pytest
    configuration, every test command runs a platform collect-only on the BASELINE tree (the
    change is not applied yet, so it cannot influence it), listing those files' node hashes,
    per-file counts and the deselected count; the work tree is rebuilt from the baseline
    afterwards. None when nothing needs a baseline. A collection that could not complete
    raises BaselineCollectionError."""
    existing = [p for p in ChangeFocus.of(ctx.data.changes).existing if p in ctx.baseline.paths]
    if not existing and not config_touched:
        return None
    from ai_code_change_agent.validation.test_runner import collect_baseline_tests

    try:
        return await collect_baseline_tests(
            ctx.runtime, ctx.handle, ctx.data.profile, ctx.policy, existing
        )
    finally:
        await ctx.runtime.reset_work(ctx.handle)  # whatever the collection wrote is gone


async def _python_tree(
    ctx: ChecksContext, rebuilt: TreeManifest, changes: tuple[FileChange, ...]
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
            content = await ctx.runtime.read_file(
                ctx.handle, path, tree="work", max_bytes=source_coverage.MAX_FILE_BYTES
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


class PythonChecks:
    """`ValidationToolchain` for Python repositories."""

    async def before_change(self, ctx: ChecksContext) -> object:
        from ai_code_change_agent.validation.test_runner import BaselineCollectionError

        touched = await _config_touched(ctx)
        try:
            tests = await _baseline_tests(ctx, touched)
        except BaselineCollectionError as exc:
            # F10: never a silent fallback to the weaker rule; BLOCKED, retryable
            raise ChecksBlocked(ReasonCode.BASELINE_COLLECTION_FAILED.value, str(exc)) from exc
        return _Before(touched, tests)

    async def run_checks(
        self, ctx: ChecksContext, rebuilt: TreeManifest, before: object
    ) -> ChecksRun:
        assert isinstance(before, _Before)  # noqa: S101 - what before_change returned
        # read before any command runs, so nothing a command writes can link a module
        tree = await _python_tree(ctx, rebuilt, ctx.data.changes)
        passed_files: set[str] = set()
        collected_files: set[str] = set()
        from ai_code_change_agent.validation.test_runner import run_commands

        commands = await run_commands(
            ctx.runtime,
            ctx.handle,
            ctx.data.profile,
            ctx.policy,
            changes=ctx.data.changes,
            baseline_paths=ctx.baseline.paths,
            baseline_tests=before.tests,
            config_touched=before.config_touched,
            passed_test_files=passed_files,
            collected_test_files=collected_files,
        )
        evidence = source_coverage.Evidence(
            tree, frozenset(passed_files), frozenset(collected_files)
        )
        return ChecksRun(commands, evidence)

    async def syntax_check(self, ctx: ChecksContext) -> CheckRecord:
        """Compile every created or modified .py file in the sandbox (py_compile: nothing is
        imported or executed). A file that does not compile is FAILED (repairable); a run that
        could not reach a verdict is BLOCKED."""
        paths = sorted(
            c.path
            for c in ctx.data.changes
            if c.op is not ChangeOp.DELETE and c.path.endswith(".py")
        )
        for start in range(0, len(paths), SYNTAX_BATCH):
            command = ApprovedCommand(
                command_id="syntax",
                family="python",
                kind=CommandKind.BUILD,
                argv=(*SYNTAX_ARGV, *paths[start : start + SYNTAX_BATCH]),
                cwd=".",
                timeout_seconds=SYNTAX_TIMEOUT_SECONDS,
            )
            result = await ctx.runtime.run_command(ctx.handle, command)
            if result.status is CommandStatus.PASSED:
                continue
            output = (result.stderr + result.stdout).decode("utf-8", errors="replace").strip()
            if result.status is CommandStatus.FAILED and result.reason is None:
                return CheckRecord(
                    kind=CheckKind.SYNTAX,
                    status=CheckStatus.FAILED,
                    detail=output or "a changed file does not compile",
                    reason_code=ReasonCode.SYNTAX_ERROR.value,
                )
            return CheckRecord(
                kind=CheckKind.SYNTAX,
                status=CheckStatus.BLOCKED,
                detail="the changed files could not be compiled",
                reason_code=result.reason or ReasonCode.SYNTAX_CHECK_INCOMPLETE.value,
            )
        detail = f"{len(paths)} Python file(s) compiled" if paths else "no Python file to compile"
        return CheckRecord(kind=CheckKind.SYNTAX, status=CheckStatus.PASSED, detail=detail)

    async def coverage(
        self, changes: tuple[FileChange, ...], evidence: object | None
    ) -> CheckRecord:
        assert evidence is None or isinstance(evidence, source_coverage.Evidence)  # noqa: S101
        return await asyncio.to_thread(  # the import walk: off the loop, heartbeats go on
            source_coverage.evaluate, changes, evidence
        )


PYTHON_CHECKS = PythonChecks()
