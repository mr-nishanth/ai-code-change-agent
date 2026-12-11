"""Execution adapter contract (docs/architecture/LLD.md, "Execution adapters").

The engine and the steps choose the adapter from the profile's toolchain; an adapter supplies only
toolchain-specific parts. Workspace lifecycle, static and security rules, the rebuild proof, the
decision and delivery eligibility stay in the engine and steps."""

import dataclasses
import uuid
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.dependencies.ports import DependencyBundle
from ai_code_change_agent.application.dependencies.python import PythonDependencyToolchain
from ai_code_change_agent.application.jira.comment_lines import NO_EXECUTION_IMAGE
from ai_code_change_agent.application.jira.task_options import NO_OPTIONS
from ai_code_change_agent.application.workspaces.errors import WorkspaceRuntimeError
from ai_code_change_agent.application.workspaces.models import ApprovedCommand, FileChange
from ai_code_change_agent.composition import (
    build_sandbox_manager,
    build_workspace_runtime,
    execution_adapters,
    validation_engine,
)
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.domain.changes.models import ApprovalDecision, ApprovalGate
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.domain.dependencies.manifests import ManifestDiscoveryResult
from ai_code_change_agent.domain.repositories.command_policy import CommandKind
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.domain.repositories.selection import parse_reference
from ai_code_change_agent.domain.repositories.templates import builtin_profile_document
from ai_code_change_agent.domain.repositories.toolchains import single_toolchain
from ai_code_change_agent.execution.docker.python_toolchain import PYTHON_CONTAINER
from ai_code_change_agent.execution.docker.sandbox import SandboxLimits, SandboxManager
from ai_code_change_agent.execution_adapters import ADAPTER_LANGUAGES, ExecutionAdapter
from ai_code_change_agent.orchestration.steps import dependency_preparation
from ai_code_change_agent.validation.adapter import ChecksBlocked, ChecksContext, ChecksRun
from ai_code_change_agent.validation.decision import blocking_reason
from ai_code_change_agent.validation.eligibility import (
    EVIDENCE_MISMATCH,
    EVIDENCE_MISSING,
    delivery_refusals,
)
from ai_code_change_agent.validation.engine import ValidationEngine, ValidationInput
from ai_code_change_agent.validation.python_checks import PythonChecks
from ai_code_change_agent.validation.schemas import (
    CheckKind,
    CheckRecord,
    CheckStatus,
    CommandRecord,
    Decision,
    ValidationReport,
)
from tests.support.changes import python_profile
from tests.support.live_repos import live_resolver, repo_state
from tests.support.workflow import make_rig
from tests.unit.execution.fakes import FILES, FakeRunner, ListBaseline, created, make_runtime, spec
from tests.unit.validation.test_engine_evidence import APP, data

P, B = CheckStatus.PASSED, CheckStatus.BLOCKED
UNSUPPORTED = "unsupported_toolchain"


def profile(*toolchains: str) -> RepositoryProfile:
    doc = python_profile(toolchains=list(toolchains))
    return RepositoryProfile.model_validate({**doc, "commands": doc["commands"][:1]})


def passed_test(evidence: Any = None) -> CommandRecord:
    return CommandRecord(
        command_id="test",
        kind="test",
        status="PASSED",
        exit_code=0,
        duration_ms=1,
        outcome=P,
        repair_eligible=False,
        evidence=evidence,
    )


class FakeChecks:
    """A second toolchain's validation adapter: scripted, records every call."""

    def __init__(
        self,
        commands: tuple[CommandRecord, ...] = (),
        *,
        raises: BaseException | None = None,
        blocked: ChecksBlocked | None = None,
        coverage_record: CheckRecord | None = None,
        syntax_record: CheckRecord | None = None,
    ) -> None:
        self.syntax_record = syntax_record or CheckRecord(kind=CheckKind.SYNTAX, status=P)
        self.commands = commands
        self.raises = raises
        self.blocked = blocked
        self.coverage_record = coverage_record or CheckRecord(
            kind=CheckKind.SOURCE_COVERAGE, status=P
        )
        self.calls: list[tuple[str, Any]] = []

    async def before_change(self, ctx: ChecksContext) -> object:
        self.calls.append(("before_change", ctx.data.attempt_id))
        if self.blocked is not None:
            raise self.blocked
        return "baseline-facts"

    async def run_checks(self, ctx: ChecksContext, rebuilt: Any, before: object) -> ChecksRun:
        self.calls.append(("run_checks", before))
        if self.raises is not None:
            raise self.raises
        return ChecksRun(self.commands, "evidence")  # type: ignore[arg-type]  # a tuple

    async def syntax_check(self, ctx: ChecksContext) -> CheckRecord:
        self.calls.append(("syntax_check", ctx.data.attempt_id))
        return self.syntax_record

    async def coverage(
        self, changes: tuple[FileChange, ...], evidence: object | None
    ) -> CheckRecord:
        self.calls.append(("coverage", evidence))
        return self.coverage_record

    def executed(self) -> list[str]:
        return [name for name, _ in self.calls if name in {"before_change", "run_checks"}]


class Counting:
    """Counts workspace creation and destruction around a real runtime."""

    def __init__(self, runtime: Any) -> None:
        self.runtime = runtime
        self.created = 0
        self.destroyed = 0
        real_create, real_destroy = runtime.create, runtime.destroy

        async def create(*a: Any, **k: Any) -> Any:
            self.created += 1
            return await real_create(*a, **k)

        async def destroy(*a: Any, **k: Any) -> Any:
            self.destroyed += 1
            return await real_destroy(*a, **k)

        runtime.create, runtime.destroy = create, destroy


async def engine_run(
    tmp_path: Path, toolchains: dict[str, Any] | None, d: ValidationInput
) -> tuple[ValidationReport, Counting, FakeRunner]:
    runtime, fake = make_runtime(tmp_path)
    counting = Counting(runtime)
    report = await ValidationEngine(runtime, toolchains=toolchains).validate(d)
    return report, counting, fake


def check(report: ValidationReport, kind: CheckKind) -> CheckRecord:
    return next(c for c in report.checks if c.kind is kind)


async def bound_tests(tmp_path: Path, d: ValidationInput) -> tuple[CommandRecord, ...]:
    """Test records with verified platform evidence bound to `d`'s attempt and changeset (a real
    run of the Python adapter on the same input)."""
    (tmp_path / "python-run").mkdir()
    runtime, _ = make_runtime(tmp_path / "python-run")
    python = dataclasses.replace(d, profile=profile("python"))
    report = await ValidationEngine(runtime).validate(python)
    tests = tuple(c for c in report.commands if c.kind == "test")
    assert tests and all(c.evidence is not None and c.evidence.verified for c in tests)
    return tests


# ----- adapter choice --------------------------------------------------------------------


async def test_the_profile_toolchain_chooses_the_adapter(tmp_path: Path) -> None:
    d = data((APP,), profile("fake"))
    tests = await bound_tests(tmp_path, d)
    python, fake = FakeChecks(tests), FakeChecks(tests)
    report, _, _ = await engine_run(tmp_path, {"python": python, "fake": fake}, d)
    assert python.calls == [] and fake.executed() == ["before_change", "run_checks"]
    assert fake.calls[0] == ("before_change", d.attempt_id)
    assert fake.calls[1] == ("run_checks", "baseline-facts")  # what before_change returned
    assert fake.calls[2] == ("coverage", "evidence")  # what run_checks returned
    assert report.decision is Decision.PASSED


@pytest.mark.parametrize("toolchains", [("node",), (), ("python", "fake")])
async def test_an_unsupported_toolchain_is_blocked_and_nothing_executes(
    tmp_path: Path, toolchains: tuple[str, ...]
) -> None:
    python, fake = FakeChecks((passed_test(),)), FakeChecks((passed_test(),))
    d = data((APP,), profile(*toolchains))
    report, counting, runner = await engine_run(tmp_path, {"python": python, "fake": fake}, d)
    assert report.decision is Decision.BLOCKED and not report.passed
    assert blocking_reason(report.checks) == UNSUPPORTED
    blocked = check(report, CheckKind.COMMANDS)
    assert blocked.status is B and blocked.mandatory and blocked.reason_code == UNSUPPORTED
    assert not [c for c in report.checks if c.status is P and c.kind is not CheckKind.SECRETS
                and c.kind in (CheckKind.REBUILD_INTEGRITY, CheckKind.REQUIRED_TESTS,
                               CheckKind.SOURCE_COVERAGE, CheckKind.TEST_EVIDENCE_INTEGRITY)]  # fmt: skip
    assert python.calls == [] and fake.calls == [] and report.commands == []
    assert counting.created == 0 and runner.runs() == []


async def test_the_default_engine_runs_only_python(tmp_path: Path) -> None:
    report, counting, runner = await engine_run(tmp_path, None, data((APP,), profile("fake")))
    assert blocking_reason(report.checks) == UNSUPPORTED
    assert counting.created == 0 and runner.runs() == []


# ----- what the engine keeps -------------------------------------------------------------


async def test_required_validation_calls_the_adapter_and_the_engine_decides(
    tmp_path: Path,
) -> None:
    failed = CommandRecord(
        command_id="test", kind="test", status="FAILED", exit_code=1, duration_ms=1,
        outcome=CheckStatus.FAILED, reason_code="tests_failed", repair_eligible=True,
    )  # fmt: skip
    fake = FakeChecks((failed,))
    report, counting, _ = await engine_run(tmp_path, {"fake": fake}, data((APP,), profile("fake")))
    assert fake.executed() == ["before_change", "run_checks"]
    assert report.commands == [failed]  # the adapter's records, as a list
    assert check(report, CheckKind.REQUIRED_TESTS).status is CheckStatus.FAILED
    assert report.decision is Decision.FAILED
    assert check(report, CheckKind.REBUILD_INTEGRITY).status is P  # the engine's rebuild proof
    assert counting.created == counting.destroyed == 1


async def test_an_adapter_with_no_test_command_is_never_deliverable(tmp_path: Path) -> None:
    d = data((APP,), profile("fake"))
    report, _, _ = await engine_run(tmp_path, {"fake": FakeChecks(())}, d)
    tests = check(report, CheckKind.REQUIRED_TESTS)
    assert tests.status is B and tests.reason_code == "profile_defines_no_test_command"
    assert report.decision is Decision.BLOCKED
    assert delivery_refusals(
        report, attempt_id=d.attempt_id, changes=d.changes, base_commit_sha=d.base_commit_sha
    )


async def test_a_passed_test_without_verified_evidence_is_never_deliverable(
    tmp_path: Path,
) -> None:
    d = data((APP,), profile("fake"))
    report, _, _ = await engine_run(tmp_path, {"fake": FakeChecks((passed_test(),))}, d)
    tests = check(report, CheckKind.REQUIRED_TESTS)
    assert tests.status is B and tests.reason_code == EVIDENCE_MISSING
    assert report.decision is Decision.BLOCKED
    refusals = delivery_refusals(
        report,
        attempt_id=d.attempt_id,
        changes=d.changes,
        base_commit_sha=d.base_commit_sha,
        profile=d.profile,
    )
    assert EVIDENCE_MISSING in refusals


async def test_unverified_or_foreign_evidence_blocks_required_tests(tmp_path: Path) -> None:
    d = data((APP,), profile("fake"))
    (good, *_) = await bound_tests(tmp_path, d)
    assert good.evidence is not None
    unverified = good.model_copy(
        update={"evidence": good.evidence.model_copy(update={"verification": "rejected"})}
    )
    other = dataclasses.replace(d, attempt_id=uuid.uuid4())  # same change, another attempt
    for i, (records, run) in enumerate(((good, d), (unverified, d), (good, other))):
        root = tmp_path / f"run{i}"
        root.mkdir()
        report, _, _ = await engine_run(root, {"fake": FakeChecks((records,))}, run)
        tests = check(report, CheckKind.REQUIRED_TESTS)
        if i == 0:  # verified and bound to this attempt: the engine's verdict stands
            assert tests.status is P and report.decision is Decision.PASSED
        else:
            assert tests.status is B and tests.reason_code == EVIDENCE_MISSING, i
            assert report.decision is Decision.BLOCKED


@pytest.mark.parametrize(
    "record",
    [CheckRecord(kind=CheckKind.COMMANDS, status=P),
     CheckRecord(kind=CheckKind.SOURCE_COVERAGE, status=P, mandatory=False)],
    ids=["wrong-kind", "not-mandatory"],
)  # fmt: skip
async def test_an_invalid_coverage_record_becomes_a_mandatory_block(
    tmp_path: Path, record: CheckRecord
) -> None:
    d = data((APP,), profile("fake"))
    tests = await bound_tests(tmp_path, d)
    report, _, _ = await engine_run(
        tmp_path, {"fake": FakeChecks(tests, coverage_record=record)}, d
    )
    coverage = [c for c in report.checks if c.kind is CheckKind.SOURCE_COVERAGE]
    assert coverage == [
        CheckRecord(
            kind=CheckKind.SOURCE_COVERAGE,
            status=B,
            detail="the toolchain returned an invalid source-coverage record",
            reason_code="coverage_record_invalid",
        )
    ]
    assert report.decision is Decision.BLOCKED
    # the other call site: a rebuild that did not pass
    blocked = FakeChecks(
        blocked=ChecksBlocked("baseline_collection_failed", "x"), coverage_record=record
    )
    root = tmp_path / "blocked"
    root.mkdir()
    report, _, _ = await engine_run(root, {"fake": blocked}, d)
    coverage = [c for c in report.checks if c.kind is CheckKind.SOURCE_COVERAGE]
    assert [(c.status, c.mandatory, c.reason_code) for c in coverage] == [
        (B, True, "coverage_record_invalid")
    ]


def test_one_rule_selects_the_toolchain() -> None:
    registered = frozenset({"python", "fake"})
    assert single_toolchain(profile("python"), registered) == "python"
    assert single_toolchain(profile("fake"), registered) == "fake"
    for toolchains in ((), ("node",), ("python", "fake"), ("python", "python")):
        assert single_toolchain(profile(*toolchains), registered) is None, toolchains
    # prepare blocks every one of them with today's code; the built-in profile still passes
    assert dependency_preparation(profile("python", "fake"), registered) == NO_EXECUTION_IMAGE
    assert dependency_preparation(profile(), registered) == NO_EXECUTION_IMAGE
    assert dependency_preparation(profile("python"), frozenset({"python"})) is None
    builtin = RepositoryProfile.model_validate(builtin_profile_document())
    assert dependency_preparation(builtin, frozenset({"python"})) is None


async def test_a_blocked_baseline_step_runs_nothing_more(tmp_path: Path) -> None:
    fake = FakeChecks((passed_test(),), blocked=ChecksBlocked("baseline_collection_failed", "x"))
    report, counting, _ = await engine_run(tmp_path, {"fake": fake}, data((APP,), profile("fake")))
    rebuild = check(report, CheckKind.REBUILD_INTEGRITY)
    assert rebuild.status is B and rebuild.reason_code == "baseline_collection_failed"
    assert rebuild.detail == "x" and fake.executed() == ["before_change"]
    assert report.decision is Decision.BLOCKED and counting.destroyed == 1


async def test_an_adapter_exception_destroys_the_workspace_and_yields_no_report(
    tmp_path: Path,
) -> None:
    fake = FakeChecks(raises=RuntimeError("adapter bug"))
    runtime, _ = make_runtime(tmp_path)
    counting = Counting(runtime)
    engine = ValidationEngine(runtime, toolchains={"fake": fake})
    with pytest.raises(RuntimeError, match="adapter bug"):
        await engine.validate(data((APP,), profile("fake")))
    assert counting.created == counting.destroyed == 1


async def test_without_add_tests_only_the_syntax_check_is_called(tmp_path: Path) -> None:
    fake = FakeChecks((passed_test(),))
    d = dataclasses.replace(data((APP,), profile("fake")), task_options=NO_OPTIONS)
    report, _, runner = await engine_run(tmp_path, {"fake": fake}, d)
    assert fake.executed() == [] and runner.runs() == []
    assert [name for name, _ in fake.calls] == ["syntax_check"]
    assert report.decision is Decision.NOT_VALIDATED and not report.passed
    refusals = delivery_refusals(
        report,
        attempt_id=d.attempt_id,
        changes=d.changes,
        base_commit_sha=d.base_commit_sha,
        task_options=NO_OPTIONS,
    )
    assert refusals == []  # only the explicit no-tests branch


async def test_an_invalid_syntax_record_becomes_a_mandatory_block(tmp_path: Path) -> None:
    fake = FakeChecks(syntax_record=CheckRecord(kind=CheckKind.SECRETS, status=P))
    d = dataclasses.replace(data((APP,), profile("fake")), task_options=NO_OPTIONS)
    report, _, _ = await engine_run(tmp_path, {"fake": fake}, d)
    assert report.decision is Decision.BLOCKED
    (syntax,) = [c for c in report.checks if c.kind is CheckKind.SYNTAX]
    assert syntax.status is B and syntax.mandatory


async def test_the_python_adapter_keeps_the_attempt_identity(tmp_path: Path) -> None:
    d = data((APP,))
    report, _, _ = await engine_run(tmp_path, None, d)
    assert report.decision is Decision.PASSED and report.attempt_id == str(d.attempt_id)
    tests = [c for c in report.commands if c.kind == "test"]
    assert tests and all(
        c.evidence and c.evidence.binding.attempt_id == str(d.attempt_id) for c in tests
    )

    def refusals(attempt_id: uuid.UUID) -> list[str]:
        return delivery_refusals(
            report,
            attempt_id=attempt_id,
            changes=d.changes,
            base_commit_sha=d.base_commit_sha,
            profile=d.profile,
        )

    assert refusals(d.attempt_id) == []
    assert EVIDENCE_MISMATCH in refusals(uuid.uuid4())  # evidence of another attempt


# ----- containers: no image, no fallback -------------------------------------------------


async def test_the_sandbox_never_falls_back_to_the_python_image(tmp_path: Path) -> None:
    _, _, handle = await created(tmp_path)
    runner = FakeRunner()
    manager = SandboxManager(image="img:1", limits=SandboxLimits(), runner=runner, uid=1, gid=1)
    with pytest.raises(WorkspaceRuntimeError, match="no_image_for_toolchain"):
        await manager.start(handle, tmp_path, writable=False, toolchain="fake")
    images_only = SandboxManager(
        image="img:1", images={"fake": "fake:1"}, limits=SandboxLimits(), runner=runner,
        uid=1, gid=1, containers={},
    )  # fmt: skip
    with pytest.raises(WorkspaceRuntimeError, match="no_image_for_toolchain"):
        await images_only.start(handle, tmp_path, writable=False, toolchain="fake")
    assert runner.calls == []


async def test_a_command_without_a_container_toolchain_is_blocked(tmp_path: Path) -> None:
    runtime, runner = make_runtime(tmp_path, containers={})
    handle = await runtime.create(spec(), ListBaseline(FILES))
    command = ApprovedCommand("test", "python", CommandKind.TEST, ("pytest", "-q"), ".", 60)
    result = await runtime.run_command(handle, command)
    assert result.status.value == "BLOCKED" and result.reason == "no_image_for_toolchain"
    assert runner.runs() == []


# ----- composition -----------------------------------------------------------------------


def _settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, workspace_root=str(tmp_path / "ws"), workspace_image="img:1")


def test_one_mapping_provides_every_part(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    preparer = object()
    adapters = execution_adapters(settings, preparer=preparer)  # type: ignore[arg-type]
    assert list(adapters) == ["python"]
    python = adapters["python"]
    assert isinstance(python, ExecutionAdapter) and python.toolchain == "python"
    assert python.image == "img:1" and python.container is PYTHON_CONTAINER
    assert isinstance(python.checks, PythonChecks)
    assert isinstance(python.dependencies, PythonDependencyToolchain)
    assert python.dependencies.preparer is preparer
    assert python.dependencies.max_packages == settings.dependency_max_packages
    assert python.dependencies.index_url == settings.dependency_index_url
    assert {f: a.image for f, a in execution_adapters(settings).items()} == {"python": "img:1"}
    runtime = build_workspace_runtime(settings)
    assert runtime._images == {"python": "img:1"}
    assert runtime._container_toolchains == {"python": PYTHON_CONTAINER}
    manager = build_sandbox_manager(settings)
    assert manager._images == {"python": "img:1"}
    assert manager._containers == {"python": PYTHON_CONTAINER}
    engine = validation_engine(runtime, adapters)
    assert engine._toolchains == {"python": python.checks}


# ----- the steps and LangGraph, unchanged, drive a second adapter ------------------------


class FakeDependencies:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def discover(self, baseline_tree: Path) -> ManifestDiscoveryResult:
        self.calls.append(("discover", baseline_tree.name))
        return ManifestDiscoveryResult()

    def merge(self, discovered: ManifestDiscoveryResult, plan: Any) -> tuple[Any, ...]:
        self.calls.append(("merge", tuple(plan)))
        return ()

    async def bundle(self, requests: tuple[Any, ...]) -> DependencyBundle | None:
        self.calls.append(("bundle", requests))
        return None


async def test_a_second_adapter_runs_through_the_unchanged_workflow(tmp_path: Path) -> None:
    rig = await make_rig(tmp_path, profile=python_profile(toolchains=["fake"]))
    deps, checks = FakeDependencies(), FakeChecks((passed_test(),))
    rig.deps.toolchains = frozenset({"fake"})
    rig.deps.dependency_toolchains = {"fake": deps}
    rig.deps.engine = ValidationEngine(rig.deps.runtime, toolchains={"fake": checks})  # type: ignore[arg-type]
    seen: list[str] = []
    start = rig.sandboxes.start

    async def recording(handle: Any, work: Path, *, writable: bool, toolchain: str = "") -> Any:
        seen.append(toolchain)
        return await start(handle, work, writable=writable, toolchain=toolchain)

    rig.sandboxes.start = recording  # type: ignore[method-assign]
    await rig.runner.start(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert att.status is AttemptStatus.AWAITING_PLAN_APPROVAL
    assert att.plan_sha256 is not None
    await rig.deps.changes.decide(
        att.id, ApprovalGate.PLAN, att.plan_sha256, ApprovalDecision.APPROVED, "cli:op"
    )
    await rig.runner.resume(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert [name for name, _ in deps.calls][:1] == ["discover"] and ("bundle", ()) in deps.calls
    assert ("merge", ()) in deps.calls
    assert checks.executed() == ["before_change", "run_checks"]
    assert seen == ["fake", "fake"]  # the sandbox is started for the profile's toolchain
    # a PASSED test without verified platform evidence never reaches delivery
    assert att.status is not AttemptStatus.COMPLETED and rig.publisher.requests == []


def test_the_accepted_repository_languages_are_the_adapters_languages(tmp_path: Path) -> None:
    """One source of truth: a repository language is accepted only when an adapter can build and
    validate it; no setting widens that."""
    assert set(ADAPTER_LANGUAGES) == set(execution_adapters(_settings(tmp_path)))
    assert list(ADAPTER_LANGUAGES.values()) == ["Python"]


async def test_a_language_without_an_adapter_is_refused_as_not_built_yet() -> None:
    resolver = live_resolver(repo_state("acme", "web-app", language="TypeScript"))
    result = await resolver.authorise(parse_reference("acme/web-app"))
    assert result.code == "repository_profile_unsupported" and result.advice is not None
    assert "Python" in result.advice and "not built yet" in result.advice
    assert "TypeScript" not in result.advice  # provider text is never echoed
