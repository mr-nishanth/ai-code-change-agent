"""The Story's Jira task options through the workflow: snapshotted once before the first agent
run, carried to every prompt and to validation, never re-read from Jira. By default no test is
written or run and the draft pull request and Jira comment say so; "Add tests" runs them."""

from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.agents.coding.schemas import ImplementationPlan
from ai_code_change_agent.application.artifacts.hashing import load_verified, store_model
from ai_code_change_agent.application.artifacts.models import ArtifactKind
from ai_code_change_agent.application.jira.models import JiraCustomField, JiraIssue
from ai_code_change_agent.domain.changes.models import (
    ApprovalDecision,
    ApprovalGate,
    TaskOption,
)
from ai_code_change_agent.domain.changes.revisions import RevisionStatus
from ai_code_change_agent.domain.changes.states import AttemptStatus as S
from ai_code_change_agent.domain.dependencies.policy import DependencyPolicyError
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.orchestration.steps import CodeChangeSteps, DependencyLockDoc
from ai_code_change_agent.validation.schemas import Decision, ValidationReport
from tests.support import workflow
from tests.support.workflow import UNTESTED_FILES, FakeJira, Rig, StubReader, make_rig
from tests.unit.execution.fakes import runs_tests
from tests.unit.orchestration.test_automatic_workflow import (
    FakePreparer,
    _patch_baseline_files,
    kinds,
    plan_with,
)
from tests.unit.orchestration.test_revision_flow import delivered

FIELD_ID = "customfield_10099"


class OptionsJira(FakeJira):
    """The Story with the task-options checkbox field (no label: nothing ticked)."""

    def __init__(self, *labels: str, kind: str = "options") -> None:
        self.labels = labels
        self.kind = kind

    async def get_issue(self, issue_ref: str) -> JiraIssue:
        issue = await super().get_issue(issue_ref)
        fields: dict[str, Any] = {}
        if self.labels:
            fields["task_options"] = JiraCustomField(
                field_id=FIELD_ID,
                kind=self.kind,
                values=self.labels,
                select_options=self.kind == "options",
            )
        return issue.model_copy(update={"custom_fields": fields, "issue_type": "Story"})


async def rig_with(tmp_path: Path, *labels: str, **kw: Any) -> Rig:
    rig = await make_rig(tmp_path, **({"approval_mode": "automatic"} | kw))
    rig.deps.jira = OptionsJira(*labels)
    return rig


async def run(rig: Rig) -> Any:
    await rig.runner.start(rig.attempt_id)
    return await rig.deps.changes.get_attempt(rig.attempt_id)


async def latest_report(rig: Rig) -> ValidationReport:
    a = await rig.deps.changes.get_attempt(rig.attempt_id)
    scope = CodeChangeSteps._scope(a)
    metas = [m for m in await rig.artifacts.list(scope) if m.kind is ArtifactKind.VALIDATION_REPORT]
    latest = max(metas, key=lambda m: (m.created_at, m.id))
    return await load_verified(rig.artifacts, scope, latest.id, latest.sha256, ValidationReport)


def ran_tests(rig: Rig) -> bool:
    return any(runs_tests(c) for c in rig.commands)


# ----- the default: no tests ------------------------------------------------------------------


@pytest.mark.parametrize("reader", [None, StubReader(UNTESTED_FILES)], ids=["tested", "untested"])
async def test_by_default_a_draft_is_delivered_without_running_tests(
    tmp_path: Path, reader: StubReader | None
) -> None:
    rig = await rig_with(tmp_path, reader=reader)
    a = await run(rig)
    assert a.status is S.COMPLETED, a.failure_code
    assert a.task_options == () and not ran_tests(rig)
    assert any("py_compile" in c for c in rig.commands)
    report = await latest_report(rig)
    assert report.decision is Decision.NOT_VALIDATED and not report.passed
    (published,) = rig.publisher.requests
    pr = published.pull_request
    assert pr is not None and pr.draft
    assert "TESTS NOT RUN: Jira issue SHOP-1 did not ask for tests" in pr.body
    assert "PASSED" not in pr.body
    assert "Tests: not run" in published.commit_message
    ((_, text),) = rig.reporter.reports
    assert "TESTS NOT RUN" in text and "PASSED" not in text
    approvals = await rig.deps.changes.approvals(rig.attempt_id)
    assert [(p.gate, p.decision) for p in approvals] == [
        (ApprovalGate.PLAN, ApprovalDecision.APPROVED),
        (ApprovalGate.FINAL, ApprovalDecision.APPROVED),
    ]


async def test_a_file_that_does_not_compile_is_repaired(tmp_path: Path) -> None:
    rig = await rig_with(tmp_path)
    runner = rig.deps.runtime._runner  # type: ignore[attr-defined]
    compiles = [
        ProcessResult(1, b"", b"SyntaxError: invalid syntax", False, False),
        ProcessResult(0, b"", b"", False, False),
    ]
    runner.on_run = lambda argv: compiles.pop(0) if "py_compile" in argv else runner.honest(argv)
    a = await run(rig)
    assert a.status is S.COMPLETED, a.failure_code
    assert a.repair_count == 1 and not compiles
    assert "SyntaxError: invalid syntax" in (rig.agent.feedback[1] or "")


async def test_a_change_to_a_test_file_is_a_failed_repairable_change(tmp_path: Path) -> None:
    rig = await rig_with(tmp_path)
    rig.agent.edits = [
        {"app/greeting.py": workflow.GOOD, "tests/test_greeting.py": b"# a new test file\n"}
    ]
    a = await run(rig)
    assert a.status is S.FAILED and rig.publisher.requests == []
    assert "tests/test_greeting.py (test_file_changed: create)" in (rig.agent.feedback[1] or "")


async def test_a_plan_that_changes_a_test_file_is_refused_by_the_plan_policy(
    tmp_path: Path,
) -> None:
    rig = await rig_with(tmp_path)
    rig.agent.plan_result = ImplementationPlan.model_validate(
        workflow.PLAN.model_dump()
        | {
            "changes": [
                {"path": "app/greeting.py", "operation": "modify", "purpose": "p"},
                {"path": "tests/test_existing.py", "operation": "modify", "purpose": "p"},
            ]
        }
    )
    a = await run(rig)
    assert a.status is S.REJECTED
    assert len(rig.agent.stories) == 1  # never implemented
    ((_, text),) = rig.reporter.reports
    assert "plan_violates_task_option:tests/test_existing.py" in text


@pytest.mark.parametrize(
    "entry",
    [
        "tests/test_existing.py: cover the new greeting",
        "tests/test_new.py: add coverage",
        "tests/test_existing.py",
    ],
)
async def test_tests_listed_in_the_plan_are_never_added_to_its_changes(
    tmp_path: Path, entry: str
) -> None:
    rig = await rig_with(tmp_path)
    rig.agent.plan_result = ImplementationPlan.model_validate(
        workflow.PLAN.model_dump() | {"tests": [entry]}
    )
    a = await run(rig)
    assert a.status is S.COMPLETED, a.failure_code


async def test_a_static_failure_is_still_not_delivered(tmp_path: Path) -> None:
    rig = await rig_with(tmp_path)
    rig.agent.edits = [{"app/greeting.py": workflow.GOOD, "app/unplanned.py": b"x = 1\n"}]
    a = await run(rig)
    assert a.status is S.FAILED and rig.publisher.requests == []
    assert (await latest_report(rig)).decision is Decision.FAILED


# ----- Add tests -----------------------------------------------------------------------------


async def test_add_tests_runs_the_tests_and_reports_passed(tmp_path: Path) -> None:
    rig = await rig_with(tmp_path, "Add tests")
    a = await run(rig)
    assert a.status is S.COMPLETED, a.failure_code
    assert a.task_options == (TaskOption.ADD_TESTS,) and ran_tests(rig)
    assert (await latest_report(rig)).decision is Decision.PASSED
    (published,) = rig.publisher.requests
    assert "TESTS NOT RUN" not in published.pull_request.body  # type: ignore[union-attr]
    assert "Tests: not run" not in published.commit_message


# ----- parsing and the snapshot ------------------------------------------------------------


async def test_an_unrecognised_option_blocks_before_any_agent_run(tmp_path: Path) -> None:
    for labels, kind in ((("Skip validation",), "options"), (("Add tests",), "text")):
        (tmp_path / kind).mkdir()
        rig = await rig_with(tmp_path / kind, *labels)
        rig.deps.jira.kind = kind  # type: ignore[attr-defined]
        a = await run(rig)
        assert a.status is S.BLOCKED and a.failure_code == "task_option_unrecognised"
        assert rig.agent.stories == [] and a.task_options is None
        ((_, text),) = rig.reporter.reports
        assert "task_option_unrecognised" in text and "planning stage" in text
        assert "Validation could not be completed" not in text


async def test_the_snapshot_survives_a_jira_edit(tmp_path: Path) -> None:
    rig = await rig_with(tmp_path, "Add tests", approval_mode="manual")
    await rig.runner.start(rig.attempt_id)
    a = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert a.status is S.AWAITING_PLAN_APPROVAL and a.plan_sha256
    rig.deps.jira.labels = ("Bogus",)  # type: ignore[attr-defined]
    await rig.deps.changes.decide(
        a.id, ApprovalGate.PLAN, a.plan_sha256, ApprovalDecision.APPROVED, "cli:operator"
    )
    await rig.runner.resume(rig.attempt_id)
    a = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert a.status is S.AWAITING_FINAL_APPROVAL, a.failure_code
    assert [s.task_options for s in rig.agent.stories] == [(TaskOption.ADD_TESTS,)] * 2
    assert (await latest_report(rig)).passed


# ----- revisions -------------------------------------------------------------------------------


async def test_a_revision_follows_the_default_and_snapshots_its_own_options(
    tmp_path: Path,
) -> None:
    ctx = await delivered(tmp_path)  # the first attempt asked for tests
    ctx.rig.deps.jira = OptionsJira()
    revision = await ctx.revise()
    first, second = await ctx.attempts()
    assert revision.status is RevisionStatus.REVISION_DELIVERED, second.failure_code
    assert first.task_options == (TaskOption.ADD_TESTS,) and second.task_options == ()
    ((update, _),) = ctx.publisher.updates
    assert "Tests: not run" in update.commit_message
    assert "TESTS NOT RUN" in ctx.reporter.reports[-1][1]


# ----- packages are needed only to run tests --------------------------------------------------

# a manifest discovery refuses outright (a case a default run must never reach)
UNREADABLE_MANIFEST = {"requirements.txt": b"-e ../other\n"}
PYSPARK = {"requirements.txt": b"pyspark==3.5.0\n"}


@pytest.mark.parametrize(
    "files", [{"requirements.txt": b"pyspark==3.5.0\n"}, UNREADABLE_MANIFEST], ids=["sdist", "bad"]
)
async def test_by_default_no_dependency_is_discovered_or_prepared(
    tmp_path: Path, files: dict[str, bytes]
) -> None:
    preparer = FakePreparer(tmp_path / "deps", error="dependency_wheel_unavailable")
    rig = await rig_with(tmp_path, dependencies=preparer)
    _patch_baseline_files(rig, files)
    workflow.FakeAgent.plan_result = plan_with(dependencies=["pyspark"], tests=[])
    try:
        assert (await run(rig)).status is S.COMPLETED
    finally:
        workflow.FakeAgent.plan_result = None
    assert preparer.calls == []
    assert all(h.dependency_dir is None for h in rig.sandboxes.handles)
    stored = await kinds(rig)
    assert ArtifactKind.DEPENDENCY_LOCK not in stored
    assert ArtifactKind.REPOSITORY_DEPENDENCIES not in stored


async def test_add_tests_still_prepares_dependencies_and_blocks_on_failure(
    tmp_path: Path,
) -> None:
    preparer = FakePreparer(tmp_path / "deps", error="dependency_wheel_unavailable")
    rig = await rig_with(tmp_path, "Add tests", dependencies=preparer)
    _patch_baseline_files(rig, {"requirements.txt": b"pyspark==3.5.0\n"})
    a = await run(rig)
    assert (a.status, a.failure_code) == (S.BLOCKED, "dependency_wheel_unavailable")
    assert [r.requirement() for r in preparer.calls[0]] == ["pyspark==3.5.0"]
    assert rig.publisher.requests == []


async def test_by_default_a_dependency_lock_recorded_earlier_does_not_block(
    tmp_path: Path,
) -> None:
    """An attempt that was in flight when dependencies stopped being prepared without tests."""
    rig = await rig_with(tmp_path)
    a = await rig.deps.changes.get_attempt(rig.attempt_id)
    await store_model(
        rig.artifacts,
        CodeChangeSteps._scope(a),
        ArtifactKind.DEPENDENCY_LOCK,
        DependencyLockDoc(key="k1", lock_sha256="b" * 64, packages=[]),
    )
    assert (await run(rig)).status is S.COMPLETED


# ----- "Add tests" with packages that cannot be obtained ---------------------------------------


class RefusingPreparer(FakePreparer):
    def __init__(self, root: Path, code: str, detail: str | None) -> None:
        super().__init__(root)
        self.refusal = DependencyPolicyError(code, detail=detail)

    async def prepare(self, requests: Any) -> Any:
        self.calls.append(requests)
        raise self.refusal


UV_SDIST_ONLY = {
    "pyproject.toml": (b'[project]\nname = "x"\nversion = "1"\ndependencies = ["pyspark"]\n'),
    "uv.lock": (
        b'version = 1\n[[package]]\nname = "x"\nversion = "1"\nsource = { virtual = "." }\n'
        b'dependencies = [{ name = "pyspark" }]\n'
        b'[[package]]\nname = "pyspark"\nversion = "3.5.0"\n'
        b'source = { registry = "https://pypi.org/simple" }\n'
        b'sdist = { url = "https://files.pythonhosted.org/p.tar.gz", hash = "sha256:'
        + b"a" * 64
        + b'" }\n'
    ),
}


def assert_reported_untested(rig: Rig, reason: str) -> None:
    (request,) = rig.publisher.requests
    assert request.pull_request is not None
    body = request.pull_request.body
    assert request.pull_request.draft
    assert "TESTS NOT RUN" in body and reason in body and "PASSED" not in body
    assert "did not ask for tests" not in body and "No test was written" not in body
    ((_, text),) = rig.reporter.reports
    assert "TESTS NOT RUN" in text and reason in text and "did not ask for tests" not in text


@pytest.mark.parametrize(
    ("code", "detail", "reason"),
    [
        ("dependency_wheel_unavailable", "no_usable_wheel:pyspark", "wheel_unavailable"),
        ("dependency_wheel_unavailable", "not_on_index:pyspark", "not on the package index"),
        ("dependency_platform_unsupported", "no_linux_wheel:pyspark", "package pyspark"),
        ("dependency_python_unsupported", "requires_python", "python_unsupported"),
    ],
)
async def test_add_tests_with_unobtainable_packages_delivers_a_draft_with_tests_unrun(
    tmp_path: Path, code: str, detail: str, reason: str
) -> None:
    preparer = RefusingPreparer(tmp_path / "deps", code, detail)
    rig = await rig_with(tmp_path, "Add tests", dependencies=preparer)
    _patch_baseline_files(rig, {"requirements.txt": b"pyspark==3.5.0\n"})
    written = workflow.PLAN.tests[0].split(":")[0]
    rig.agent.edits = [{**rig.agent.edits[0], written: b"def test_new() -> None:\n    pass\n"}]
    assert (await run(rig)).status is S.COMPLETED
    assert len(preparer.calls) == 1  # validation never asks again
    assert not ran_tests(rig)
    assert any("py_compile" in c for c in rig.commands)
    report = await latest_report(rig)
    assert report.decision is Decision.NOT_VALIDATED
    assert ArtifactKind.DEPENDENCY_LOCK not in await kinds(rig)
    assert_reported_untested(rig, reason)
    # the test file the agent wrote is delivered
    assert written in {f.path for f in report.changed_files}


async def test_add_tests_with_a_source_only_lock_entry_never_calls_the_preparer(
    tmp_path: Path,
) -> None:
    preparer = FakePreparer(tmp_path / "deps")
    rig = await rig_with(tmp_path, "Add tests", dependencies=preparer)
    _patch_baseline_files(rig, UV_SDIST_ONLY)
    assert (await run(rig)).status is S.COMPLETED
    assert preparer.calls == [] and not ran_tests(rig)
    assert_reported_untested(rig, "package pyspark")


@pytest.mark.parametrize(
    ("code", "detail"),
    [
        ("dependency_hash_mismatch", None),
        ("dependency_bundle_corrupted", None),
        ("dependency_network_error", "timeout"),
        ("dependency_tls_certificate_error", None),
        ("dependency_preparation_timeout", None),
        ("dependency_wheel_unavailable", None),  # not a wheel in the download directory
        ("dependency_wheel_unavailable", "no_matching_distribution"),  # unconfirmed by the index
        ("dependency_something_new", "sdist_only:x"),
    ],
)
async def test_add_tests_still_blocks_on_any_other_preparation_failure(
    tmp_path: Path, code: str, detail: str | None
) -> None:
    preparer = RefusingPreparer(tmp_path / "deps", code, detail)
    rig = await rig_with(tmp_path, "Add tests", dependencies=preparer)
    _patch_baseline_files(rig, {"requirements.txt": b"pyspark==3.5.0\n"})
    a = await run(rig)
    assert (a.status, a.failure_code) == (S.BLOCKED, code)
    assert rig.publisher.requests == []


async def test_packages_that_vanish_after_implementation_still_block(tmp_path: Path) -> None:
    """The agent worked with a bundle: validation never downgrades to unrun tests."""

    class OnlyOnce(FakePreparer):
        async def prepare(self, requests: Any) -> Any:
            if self.calls:
                raise DependencyPolicyError(
                    "dependency_wheel_unavailable", detail="no_usable_wheel:flask"
                )
            return await super().prepare(requests)

    rig = await rig_with(tmp_path, "Add tests", dependencies=OnlyOnce(tmp_path / "deps"))
    _patch_baseline_files(rig, {"requirements.txt": b"flask==3.1.0\n"})
    a = await run(rig)
    assert (a.status, a.failure_code) == (S.BLOCKED, "dependency_wheel_unavailable")


@pytest.mark.parametrize(
    ("pyproject", "reason"),
    [
        (
            b'[project]\nname = "x"\nrequires-python = ">=3.13"\n',
            "dependency_python_unsupported",
        ),
        (
            b'[project]\nname = "x"\n'
            b"[tool.uv]\nrequired-environments = [\"sys_platform == 'darwin'\"]\n",
            "dependency_platform_unsupported",
        ),
    ],
)
async def test_add_tests_with_an_unsupported_target_in_the_manifest_delivers_untested(
    tmp_path: Path, pyproject: bytes, reason: str
) -> None:
    rig = await rig_with(tmp_path, "Add tests")
    _patch_baseline_files(rig, {"pyproject.toml": pyproject})
    assert (await run(rig)).status is S.COMPLETED
    assert not ran_tests(rig)
    assert_reported_untested(rig, reason)


@pytest.mark.parametrize(
    ("detail", "delivered_"),
    [("not_on_index:evil-pkg", False), ("no_usable_wheel:evil-pkg", True)],
)
async def test_a_package_only_the_plan_names_falls_back_only_when_it_exists(
    tmp_path: Path, detail: str, delivered_: bool
) -> None:
    """A name the model invented (or was told to add) is not on the index: that blocks."""
    preparer = RefusingPreparer(tmp_path / "deps", "dependency_wheel_unavailable", detail)
    rig = await rig_with(tmp_path, "Add tests", dependencies=preparer)
    workflow.FakeAgent.plan_result = plan_with(dependencies=["evil-pkg"])
    try:
        a = await run(rig)
    finally:
        workflow.FakeAgent.plan_result = None
    if delivered_:
        assert a.status is S.COMPLETED, a.failure_code
    else:
        assert (a.status, a.failure_code) == (S.BLOCKED, "dependency_wheel_unavailable")
        assert rig.publisher.requests == []


@pytest.mark.parametrize("first_tested", [True, False], ids=["tested-pr", "untested-pr"])
async def test_a_revision_never_adds_unrun_tests_to_a_tested_pull_request(
    tmp_path: Path, first_tested: bool
) -> None:
    """The revision cannot rewrite the pull request body, which may say that tests passed."""
    preparer = RefusingPreparer(
        tmp_path / "deps", "dependency_wheel_unavailable", "not_on_index:pyspark"
    )
    # the first attempt asks for tests; with a manifest its packages are unobtainable
    reader = None if first_tested else StubReader({**workflow.FILES, **PYSPARK})
    ctx = await delivered(tmp_path, dependencies=preparer, reader=reader)
    if first_tested:
        _patch_baseline_files(ctx.rig, PYSPARK)
    revision = await ctx.revise()
    _, second = await ctx.attempts()
    if not first_tested:
        assert revision.status is RevisionStatus.REVISION_DELIVERED, second.failure_code
        return
    assert (second.status, second.failure_code) == (S.BLOCKED, "revision_tests_not_runnable")
    assert ctx.publisher.updates == []
    text = ctx.reporter.reports[-1][1]
    assert "revision_tests_not_runnable" in text and "validated with tests" in text
