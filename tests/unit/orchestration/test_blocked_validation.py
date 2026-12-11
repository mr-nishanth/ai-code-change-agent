"""A BLOCKED validation (the checks could not prove anything) ends the attempt BLOCKED with its
reason code: no repair cycle, the repair budget and evidence untouched, no delivery manifest, and
a Jira comment that says validation could not be completed, never that the change is wrong. A
FAILED validation keeps the bounded repair loop."""

import uuid
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.artifacts.hashing import load_verified, store_model
from ai_code_change_agent.application.artifacts.models import ArtifactKind
from ai_code_change_agent.application.delivery.manifest import DeliveryManifest
from ai_code_change_agent.application.jira.comment_lines import BLOCKED_HEADLINE
from ai_code_change_agent.application.workspaces.errors import (
    BaselineError,
    WorkspaceDiskSpaceLowError,
)
from ai_code_change_agent.domain.changes.errors import InvalidTransitionError
from ai_code_change_agent.domain.changes.models import ApprovalDecision, ApprovalGate
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.orchestration.steps import CodeChangeSteps
from ai_code_change_agent.validation.schemas import (
    CheckKind,
    CheckRecord,
    CheckStatus,
    Decision,
    ValidationReport,
)
from tests.support.result_frames import captured, honest
from tests.support.workflow import GOOD, UNTESTED_FILES, Rig, StubReader, make_rig
from tests.unit.execution.fakes import runs_tests

S = AttemptStatus
OK = ProcessResult(0, b"ok", b"", False, False)
NO_TESTS = ProcessResult(5, b"\nno tests ran in 0.01s\n", b"", False, False)
ALL_SKIPPED = captured(0, b"s\n1 skipped in 0.01s\n", outcomes={"passed": 0, "skipped": 1})
FAILING = ProcessResult(
    1,
    b"F\nFAILED tests/test_greeting.py::test_bye - assert 1\n1 failed in 0.01s\n",
    b"",
    False,
    False,
)
IMAGE_GONE = ProcessResult(125, b"", b"Unable to find image 'x:y' locally", False, False)


def on_test(*results: Any) -> Any:
    """The test command returns `results` in order (the last one repeats); others pass. A
    result is a ProcessResult or an answer built from the capture request (result_frames)."""
    queue = list(results)

    def run(cli: list[str]) -> Any:
        if not runs_tests(cli):
            return OK
        return queue.pop(0) if len(queue) > 1 else queue[0]

    return run


def bad() -> dict[str, bytes]:
    """A change outside the approved plan: validation FAILS plan_scope (actionable)."""
    return {"app/greeting.py": b"x = 1\n", "app/extra.py": b"y = 2\n"}


async def rig_with(
    tmp_path: Path, *results: Any, max_repairs: int = 2, files: dict[str, bytes] | None = None
) -> Rig:
    rig = await make_rig(
        tmp_path,
        approval_mode="automatic",
        max_repairs=max_repairs,
        reader=StubReader(files) if files is not None else None,
    )
    rig.deps.runtime._runner.on_run = on_test(*results)  # type: ignore[attr-defined]
    return rig


async def run(rig: Rig) -> Any:
    await rig.runner.start(rig.attempt_id)
    return await rig.deps.changes.get_attempt(rig.attempt_id)


async def kinds(rig: Rig) -> list[ArtifactKind]:
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    return [m.kind for m in await rig.artifacts.list(CodeChangeSteps._scope(att))]


async def assert_blocked_without_delivery(rig: Rig, att: Any, code: str) -> str:
    assert att.status is S.BLOCKED and att.failure_code == code
    assert att.manifest_sha256 is None and rig.publisher.requests == []
    assert ArtifactKind.DELIVERY_MANIFEST not in await kinds(rig)
    assert [a.gate for a in await rig.deps.changes.approvals(rig.attempt_id)] == [ApprovalGate.PLAN]
    ((_, text),) = rig.reporter.reports
    assert "Draft PR" not in text and "Retryable: yes" not in text
    return text


# ----- PASS, FAIL, BLOCKED and the repair budget ----------------------------------------------


async def test_a_pass_spends_no_repair_cycle(tmp_path: Path) -> None:
    rig = await rig_with(tmp_path, honest)
    att = await run(rig)
    assert att.status is S.COMPLETED and att.repair_count == 0 and rig.agent.feedback == [None]


async def test_an_actionable_failure_consumes_exactly_one_cycle(tmp_path: Path) -> None:
    rig = await rig_with(tmp_path, FAILING, honest)
    att = await run(rig)
    assert att.status is S.COMPLETED and att.repair_count == 1
    assert len(rig.agent.feedback) == 2 and "tests/test_greeting.py::test_bye" in str(
        rig.agent.feedback[1]
    )


@pytest.mark.parametrize("max_repairs", [0, 2])
@pytest.mark.parametrize(
    ("result", "code", "exit_code"),
    [(NO_TESTS, "no_tests_found", 5), (ALL_SKIPPED, "no_tests_executed", 0)],
)
async def test_a_blocked_validation_ends_blocked_without_a_cycle(
    tmp_path: Path, result: Any, code: str, exit_code: int, max_repairs: int
) -> None:
    # a repository without any test file: pytest collects nothing (exit 5, no_tests_found)
    rig = await rig_with(tmp_path, result, max_repairs=max_repairs, files=UNTESTED_FILES)
    att = await run(rig)
    text = await assert_blocked_without_delivery(rig, att, code)
    assert att.repair_count == 0 and rig.agent.feedback == [None]  # never a repair run
    assert att.repair_fingerprint is None and att.repair_note is None
    assert BLOCKED_HEADLINE in text
    assert f"Outcome: BLOCKED at the validation stage (attempt {att.number}" in text
    assert f"Reason: {code}\n" in text and f"Hint ({code}): " in text
    assert (
        "Validation detail:" in text
        and f"- blocked command test (exit {exit_code}): {code}" in text
    )
    assert "validation_failed" not in text and "preparation" not in text
    assert "Retryable: no, fix the cause first" in text


async def test_a_blocked_cycle_after_a_repair_spends_nothing_more(tmp_path: Path) -> None:
    """Cycle 1 FAILS (a repair is spent); cycle 2 is BLOCKED: it ends BLOCKED, the count and the
    evidence stay those of the one repair, and the budget left is never used on it."""
    rig = await rig_with(tmp_path, NO_TESTS, max_repairs=2, files=UNTESTED_FILES)
    rig.agent.edits = [bad(), {"app/greeting.py": GOOD}]
    att = await run(rig)
    await assert_blocked_without_delivery(rig, att, "no_tests_found")
    assert att.repair_count == 1 and len(rig.agent.feedback) == 2
    assert att.repair_note is not None and att.repair_note.startswith("cycle 2/3; failed checks:")
    assert "plan_scope" in att.repair_note


async def test_the_budget_and_the_no_progress_guard_still_bound_failures(tmp_path: Path) -> None:
    rig = await rig_with(tmp_path, FAILING, max_repairs=2)
    att = await run(rig)
    assert att.status is S.FAILED and att.failure_code == "repair_no_progress"
    assert att.repair_count == 1 and len(rig.agent.feedback) == 2
    (tmp_path / "budget").mkdir()
    rig = await rig_with(tmp_path / "budget", FAILING, max_repairs=2)
    rig.agent.edits = [{"app/greeting.py": GOOD + bytes([65 + i])} for i in range(5)]
    att = await run(rig)
    assert att.status is S.FAILED and att.failure_code == "validation_failed"
    assert att.repair_count == 2 and len(rig.agent.feedback) == 3


async def test_a_missing_plugin_is_blocked_and_never_advised_as_temporary(tmp_path: Path) -> None:
    """`pytest_plugin_unavailable` contains "unavailable", but it is the repository's missing test
    dependency: fix the cause first, never "an operator must investigate the temporary cause"."""
    no_plugin = ProcessResult(
        1,
        b"F\n=== FAILURES ===\n___ test_x ___\nasync def functions are not natively supported.\n"
        b"=== short test summary info ===\nFAILED tests/test_a.py::test_x - Failed: async def "
        b"functions are not natively supported.\n1 failed in 0.01s\n",
        b"",
        False,
        False,
    )
    rig = await rig_with(tmp_path, no_plugin)
    att = await run(rig)
    text = await assert_blocked_without_delivery(rig, att, "pytest_plugin_unavailable")
    assert att.repair_count == 0 and rig.agent.feedback == [None]
    assert "Hint (pytest_plugin_unavailable): a pytest plugin or marker the tests need" in text
    assert "Retryable: no, fix the cause first" in text and "temporary cause" not in text


# ----- environment blockers keep their own codes, never a cycle ---------------------------------


async def test_a_missing_execution_image_is_infrastructure(tmp_path: Path) -> None:
    rig = await rig_with(tmp_path, IMAGE_GONE)
    att = await run(rig)
    text = await assert_blocked_without_delivery(rig, att, "validation_infrastructure_unavailable")
    assert att.repair_count == 0 and rig.agent.feedback == [None]
    assert BLOCKED_HEADLINE in text and "Hint (validation_infrastructure_unavailable): " in text
    assert "execution_image_missing" in text
    assert "Retryable: not automatically; an operator must investigate the temporary cause" in text


class FailingAfterImplementation:
    """Fails the validation phase only: the switch flips once the implementation run is done."""

    def __init__(self, rig: Rig) -> None:
        self.on = False
        real = rig.agent.implement

        async def implement(*args: Any, **kwargs: Any) -> Any:
            report = await real(*args, **kwargs)
            self.on = True
            return report

        rig.agent.implement = implement  # type: ignore[method-assign]


async def test_a_repository_refusal_while_validating_is_blocked_with_its_code(
    tmp_path: Path,
) -> None:
    """The Git host refuses the baseline read during validation (archived meanwhile): the rebuild
    is BLOCKED, the attempt ends BLOCKED repository_archived, no repair run."""
    rig = await rig_with(tmp_path, honest)
    switch = FailingAfterImplementation(rig)
    real = rig.reader.read

    async def read(*args: Any, **kwargs: Any) -> Any:
        if switch.on:
            raise BaselineError("repository_archived")
        return await real(*args, **kwargs)

    rig.reader.read = read
    att = await run(rig)
    text = await assert_blocked_without_delivery(rig, att, "repository_archived")
    assert att.repair_count == 0 and rig.agent.feedback == [None]
    assert "- blocked check rebuild_integrity (repository_archived)" in text
    assert "Retryable: no, fix the cause first: the repository was archived" in text


async def test_low_host_disk_at_validation_is_a_workspace_limit_without_a_cycle(
    tmp_path: Path,
) -> None:
    rig = await rig_with(tmp_path, honest)
    switch = FailingAfterImplementation(rig)
    real = rig.deps.runtime.create

    async def create(*args: Any, **kwargs: Any) -> Any:
        if switch.on:
            raise WorkspaceDiskSpaceLowError
        return await real(*args, **kwargs)

    rig.deps.runtime.create = create  # type: ignore[method-assign]
    att = await run(rig)
    text = await assert_blocked_without_delivery(rig, att, "workspace_disk_space_low")
    assert att.repair_count == 0 and rig.agent.feedback == [None]
    assert "the worker host is low on disk space" in text


async def test_a_validation_workspace_left_by_a_crashed_run_is_cleaned_before_validating(
    tmp_path: Path,
) -> None:
    """A worker died while validation commands ran: the retried step finds the attempt's stale
    validation workspace. It is destroyed first (as the implement phase does), so the attempt is
    validated normally instead of ending BLOCKED workspace_exists. Only this attempt's directory
    is touched."""
    rig = await rig_with(tmp_path, honest)
    real = rig.agent.implement
    runtime: Any = rig.deps.runtime
    stale = runtime._attempt_dir(rig.attempt_id) / ("ws_" + "0" * 32)
    other = runtime._attempt_dir(uuid.uuid4()) / ("ws_" + "1" * 32)

    async def implement(*args: Any, **kwargs: Any) -> Any:
        report = await real(*args, **kwargs)
        stale.mkdir(parents=True)  # what the crashed validation run left behind
        other.mkdir(parents=True)  # another attempt's workspace
        return report

    rig.agent.implement = implement  # type: ignore[method-assign]
    att = await run(rig)
    assert att.status is S.COMPLETED, att.failure_code
    assert att.repair_count == 0 and not stale.exists() and other.is_dir()


# ----- delivery: only a passed report, whatever the approval -----------------------------------


async def test_a_blocked_attempt_cannot_be_approved_or_delivered_by_a_person(
    tmp_path: Path,
) -> None:
    rig = await make_rig(tmp_path, max_repairs=1)  # manual gates
    rig.deps.runtime._runner.on_run = on_test(NO_TESTS)  # type: ignore[attr-defined]
    await rig.runner.start(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    await rig.deps.changes.decide(
        att.id, ApprovalGate.PLAN, str(att.plan_sha256), ApprovalDecision.APPROVED, "cli:op"
    )
    await rig.runner.resume(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert att.status is S.BLOCKED and att.manifest_sha256 is None
    with pytest.raises(InvalidTransitionError):
        await rig.deps.changes.decide(
            att.id, ApprovalGate.FINAL, "a" * 64, ApprovalDecision.APPROVED, "cli:op"
        )
    assert (await CodeChangeSteps(rig.deps).deliver(att.id)).status == "BLOCKED"
    assert rig.publisher.requests == []


@pytest.mark.parametrize("status", [CheckStatus.BLOCKED, CheckStatus.SKIPPED])
async def test_a_manifest_naming_a_report_that_did_not_pass_never_publishes(
    tmp_path: Path, status: CheckStatus
) -> None:
    """Defence in depth: a manifest naming a BLOCKED report (a mandatory check BLOCKED or
    SKIPPED), even approved by a person, is rejected by the automatic FINAL policy and refused by
    the publish step before any GitHub write."""
    rig = await make_rig(tmp_path, max_repairs=1)
    await rig.runner.start(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    await rig.deps.changes.decide(
        att.id, ApprovalGate.PLAN, str(att.plan_sha256), ApprovalDecision.APPROVED, "cli:op"
    )
    await rig.runner.resume(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert att.status is S.AWAITING_FINAL_APPROVAL
    scope = CodeChangeSteps._scope(att)
    manifest = await load_verified(
        rig.artifacts, scope, str(att.manifest_ref), str(att.manifest_sha256), DeliveryManifest
    )
    real = await load_verified(
        rig.artifacts, scope, manifest.validation_report_ref, manifest.validation_report_sha256,
        ValidationReport,
    )  # fmt: skip
    check = CheckRecord(kind=CheckKind.REQUIRED_TESTS, status=status, reason_code="no_tests_found")
    blocked = await store_model(
        rig.artifacts, scope, ArtifactKind.VALIDATION_REPORT,
        real.model_copy(update={"decision": Decision.BLOCKED, "checks": [*real.checks, check]}),
    )  # fmt: skip
    forged = await store_model(
        rig.artifacts, scope, ArtifactKind.DELIVERY_MANIFEST,
        manifest.model_copy(
            update={"validation_report_ref": blocked.ref, "validation_report_sha256": blocked.sha256}
        ),
    )  # fmt: skip
    rig.changes.force(att.id, manifest_ref=forged.ref, manifest_sha256=forged.sha256)
    forged_att = await rig.deps.changes.get_attempt(att.id)
    assert "independent_validation_not_passed" in await CodeChangeSteps(rig.deps)._final_policy(
        forged_att
    )
    await rig.deps.changes.decide(
        att.id, ApprovalGate.FINAL, forged.sha256, ApprovalDecision.APPROVED, "cli:op"
    )
    await rig.runner.resume(rig.attempt_id)
    after = await rig.deps.changes.get_attempt(att.id)
    assert after.status is S.FAILED and after.failure_code == "validation_not_passed"
    assert rig.publisher.requests == []


async def test_the_final_policy_requires_each_test_outcome_to_have_passed(tmp_path: Path) -> None:
    """A test command that exited 0 but executed nothing has status PASSED and outcome BLOCKED:
    it is not "tests executed and passed"."""
    rig = await make_rig(tmp_path, max_repairs=1)
    await rig.runner.start(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    await rig.deps.changes.decide(
        att.id, ApprovalGate.PLAN, str(att.plan_sha256), ApprovalDecision.APPROVED, "cli:op"
    )
    await rig.runner.resume(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    scope = CodeChangeSteps._scope(att)
    manifest = await load_verified(
        rig.artifacts, scope, str(att.manifest_ref), str(att.manifest_sha256), DeliveryManifest
    )
    real = await load_verified(
        rig.artifacts, scope, manifest.validation_report_ref, manifest.validation_report_sha256,
        ValidationReport,
    )  # fmt: skip
    commands = [
        c.model_copy(
            update={
                "outcome": CheckStatus.BLOCKED,
                "reason_code": "no_tests_executed",
                "repair_eligible": False,
            }
        )
        if c.kind == "test"
        else c
        for c in real.commands
    ]
    odd = await store_model(
        rig.artifacts, scope, ArtifactKind.VALIDATION_REPORT,
        real.model_copy(update={"commands": commands}),
    )  # fmt: skip
    forged = await store_model(
        rig.artifacts, scope, ArtifactKind.DELIVERY_MANIFEST,
        manifest.model_copy(
            update={"validation_report_ref": odd.ref, "validation_report_sha256": odd.sha256}
        ),
    )  # fmt: skip
    rig.changes.force(att.id, manifest_ref=forged.ref, manifest_sha256=forged.sha256)
    reasons = await CodeChangeSteps(rig.deps)._final_policy(
        await rig.deps.changes.get_attempt(att.id)
    )
    assert "tests_not_executed_and_passed" in reasons
