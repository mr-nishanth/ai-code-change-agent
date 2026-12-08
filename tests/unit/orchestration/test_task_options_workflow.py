"""The Story's Jira task options through the workflow: snapshotted once before the first agent
run, carried to every prompt and to validation, never re-read from Jira; the skip-validation
opt-out behind its two keys (the Story's option and ALLOW_UNVALIDATED_DELIVERY)."""

from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.agents.coding.schemas import ImplementationPlan
from ai_code_change_agent.application.artifacts.hashing import load_verified
from ai_code_change_agent.application.artifacts.models import ArtifactKind
from ai_code_change_agent.application.jira.models import JiraCustomField, JiraIssue
from ai_code_change_agent.domain.changes.models import (
    ApprovalDecision,
    ApprovalGate,
    TaskOption,
)
from ai_code_change_agent.domain.changes.revisions import RevisionStatus
from ai_code_change_agent.domain.changes.states import AttemptStatus as S
from ai_code_change_agent.orchestration.steps import CodeChangeSteps
from ai_code_change_agent.validation.schemas import Decision, ValidationReport
from tests.support import workflow
from tests.support.workflow import FakeJira, Rig, make_rig
from tests.unit.execution.fakes import runs_tests
from tests.unit.orchestration.test_revision_flow import delivered
from tests.unit.orchestration.test_revision_slots import used

FIELD_ID = "customfield_10099"


class OptionsJira(FakeJira):
    """The Story with the task-options checkbox field (None: the field is absent)."""

    def __init__(self, *labels: str, kind: str = "options") -> None:
        self.labels: tuple[str, ...] | None = labels
        self.kind = kind

    async def get_issue(self, issue_ref: str) -> JiraIssue:
        issue = await super().get_issue(issue_ref)
        fields: dict[str, Any] = {}
        if self.labels is not None:
            fields["task_options"] = JiraCustomField(
                field_id=FIELD_ID,
                kind=self.kind,
                values=self.labels,
                select_options=self.kind == "options",
            )
        return issue.model_copy(update={"custom_fields": fields, "issue_type": "Story"})


async def rig_with(tmp_path: Path, *labels: str, allow: bool = False, **kw: Any) -> Rig:
    rig = await make_rig(tmp_path, **({"approval_mode": "automatic"} | kw))
    rig.deps.jira = OptionsJira(*labels)
    rig.deps.allow_unvalidated_delivery = allow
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


# ----- parsing and the snapshot ------------------------------------------------------------


async def test_no_options_field_keeps_todays_behaviour(tmp_path: Path) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    a = await run(rig)
    assert a.status is S.COMPLETED and a.task_options == ()
    assert all(s.task_options == () for s in rig.agent.stories)
    assert (await latest_report(rig)).decision is Decision.PASSED


async def test_an_unrecognised_option_blocks_before_any_agent_run(tmp_path: Path) -> None:
    for labels, kind in ((("Skip tests please",), "options"), (("Skip validation",), "text")):
        (tmp_path / kind).mkdir()
        rig = await rig_with(tmp_path / kind, *labels)
        rig.deps.jira.kind = kind  # type: ignore[attr-defined]
        a = await run(rig)
        assert a.status is S.BLOCKED and a.failure_code == "task_option_unrecognised"
        assert rig.agent.stories == [] and a.task_options is None
        ((_, text),) = rig.reporter.reports
        assert "task_option_unrecognised" in text and "planning stage" in text
        assert "Validation could not be completed" not in text


async def test_options_reach_every_prompt_and_survive_a_jira_edit_and_repair(
    tmp_path: Path,
) -> None:
    rig = await rig_with(tmp_path, "No test file changes", approval_mode="manual")
    await rig.runner.start(rig.attempt_id)
    a = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert a.status is S.AWAITING_PLAN_APPROVAL
    assert a.task_options == (TaskOption.NO_TEST_FILE_CHANGES,)
    rig.deps.jira.labels = ("Skip validation", "Bogus")  # type: ignore[attr-defined]
    # the first implementation changes a test file: FAILED, repaired with the option's feedback
    rig.agent.edits = [
        {"app/greeting.py": workflow.GOOD, "tests/test_greeting.py": b"# a new test file\n"},
        {"app/greeting.py": workflow.GOOD},
    ]
    assert a.plan_sha256
    await rig.deps.changes.decide(
        a.id, ApprovalGate.PLAN, a.plan_sha256, ApprovalDecision.APPROVED, "cli:operator"
    )
    await rig.runner.resume(rig.attempt_id)
    a = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert a.status is S.AWAITING_FINAL_APPROVAL, a.failure_code
    assert a.task_options == (TaskOption.NO_TEST_FILE_CHANGES,) and a.repair_count == 1
    assert [s.task_options for s in rig.agent.stories] == [(TaskOption.NO_TEST_FILE_CHANGES,)] * 3
    assert "No test file changes" in (rig.agent.feedback[1] or "")
    report = await latest_report(rig)
    assert report.passed and report.task_options == ["no_test_file_changes"]
    assert a.manifest_sha256
    await rig.deps.changes.decide(
        a.id, ApprovalGate.FINAL, a.manifest_sha256, ApprovalDecision.APPROVED, "cli:operator"
    )
    await rig.runner.resume(rig.attempt_id)
    assert (await rig.deps.changes.get_attempt(rig.attempt_id)).status is S.COMPLETED


async def test_a_plan_that_would_violate_a_file_option_is_refused_by_the_plan_policy(
    tmp_path: Path,
) -> None:
    rig = await rig_with(tmp_path, "No test file changes")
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


async def test_a_violated_test_file_option_is_a_failed_repairable_change(tmp_path: Path) -> None:
    rig = await rig_with(tmp_path, "No new test files")
    rig.agent.edits = [
        {
            "app/greeting.py": workflow.GOOD,
            "tests/test_greeting.py": b"from app.greeting import greet\n\n\ndef test_bye():\n"
            b"    assert greet() == 'Goodbye'\n",
        }
    ]
    a = await run(rig)
    assert a.status is S.FAILED and rig.publisher.requests == []
    assert "No new test files: tests/test_greeting.py" in (rig.agent.feedback[1] or "")


# ----- skip validation -----------------------------------------------------------------------


async def test_skip_validation_without_the_switch_blocks_before_any_agent_run(
    tmp_path: Path,
) -> None:
    rig = await rig_with(tmp_path, "Skip validation", allow=False)
    a = await run(rig)
    assert a.status is S.BLOCKED and a.failure_code == "validation_opt_out_not_enabled"
    assert rig.agent.stories == [] and rig.publisher.requests == []
    assert a.task_options == (TaskOption.SKIP_VALIDATION,)
    ((_, text),) = rig.reporter.reports
    assert "ALLOW_UNVALIDATED_DELIVERY" in text and "PASSED" not in text


async def test_skip_validation_with_the_switch_delivers_a_not_validated_draft(
    tmp_path: Path,
) -> None:
    rig = await rig_with(tmp_path, "Skip validation", allow=True)
    a = await run(rig)
    assert a.status is S.COMPLETED, a.failure_code
    assert not ran_tests(rig)
    report = await latest_report(rig)
    assert report.decision is Decision.NOT_VALIDATED and not report.passed
    (published,) = rig.publisher.requests
    pr = published.pull_request
    assert pr is not None and pr.draft
    assert "NOT VALIDATED: validation was skipped on request of Jira issue SHOP-1" in pr.body
    assert "PASSED" not in pr.body
    ((_, text),) = rig.reporter.reports
    assert "NOT VALIDATED" in text and "SHOP-1" in text and "PASSED" not in text
    approvals = await rig.deps.changes.approvals(rig.attempt_id)
    assert [(p.gate, p.decision) for p in approvals] == [
        (ApprovalGate.PLAN, ApprovalDecision.APPROVED),
        (ApprovalGate.FINAL, ApprovalDecision.APPROVED),
    ]


async def test_turning_the_switch_off_before_publish_refuses_delivery(tmp_path: Path) -> None:
    rig = await rig_with(tmp_path, "Skip validation", allow=True, manual_final_approval=True)
    await rig.runner.start(rig.attempt_id)
    a = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert a.status is S.AWAITING_FINAL_APPROVAL and a.manifest_sha256
    rig.deps.allow_unvalidated_delivery = False
    await rig.deps.changes.decide(
        a.id, ApprovalGate.FINAL, a.manifest_sha256, ApprovalDecision.APPROVED, "cli:operator"
    )
    await rig.runner.resume(rig.attempt_id)
    a = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert a.status is S.FAILED and a.failure_code == "validation_opt_out_not_enabled"
    assert rig.publisher.requests == []
    assert "PASSED" not in rig.reporter.reports[-1][1]


async def test_turning_the_switch_off_before_the_automatic_final_gate_rejects(
    tmp_path: Path,
) -> None:
    rig = await rig_with(tmp_path, "Skip validation", allow=True, approval_mode="manual")
    await rig.runner.start(rig.attempt_id)
    a = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert a.plan_sha256
    await rig.deps.changes.decide(
        a.id, ApprovalGate.PLAN, a.plan_sha256, ApprovalDecision.APPROVED, "cli:operator"
    )
    rig.deps.approval_mode = "automatic"
    rig.deps.allow_unvalidated_delivery = False
    await rig.runner.resume(rig.attempt_id)
    a = await rig.deps.changes.get_attempt(rig.attempt_id)
    # validation itself refuses to write a manifest for it
    assert a.status is S.BLOCKED and a.failure_code == "validation_opt_out_not_enabled"
    assert rig.publisher.requests == []


async def test_a_static_failure_still_blocks_an_opted_out_change(tmp_path: Path) -> None:
    rig = await rig_with(tmp_path, "Skip validation", allow=True)
    rig.agent.edits = [{"app/greeting.py": workflow.GOOD, "app/unplanned.py": b"x = 1\n"}]
    a = await run(rig)
    assert a.status is S.FAILED and rig.publisher.requests == []
    assert not ran_tests(rig)
    assert (await latest_report(rig)).decision is Decision.FAILED


# ----- revisions ------------------------------------------------------------------------------


async def test_a_revision_asking_to_skip_validation_is_blocked_without_spending_a_slot(
    tmp_path: Path,
) -> None:
    for allow, code in (
        (True, "validation_opt_out_not_supported_for_revision"),
        (False, "validation_opt_out_not_enabled"),
    ):
        (tmp_path / str(allow)).mkdir()
        ctx = await delivered(tmp_path / str(allow))
        ctx.rig.deps.jira = OptionsJira("Skip validation")
        ctx.rig.deps.allow_unvalidated_delivery = allow
        plans = len(ctx.agent.stories)
        revision = await ctx.revise()
        _, second = await ctx.attempts()
        assert second.status is S.BLOCKED and second.failure_code == code
        assert len(ctx.agent.stories) == plans and ctx.publisher.updates == []
        assert used(ctx) == [] and revision.agent_started_at is None
        assert revision.slot_released_at and revision.status is RevisionStatus.REVISION_FAILED
        text = ctx.reporter.reports[-1][1]
        assert code in text and "No revision slot was used" in text


async def test_a_revision_snapshots_its_own_options(tmp_path: Path) -> None:
    ctx = await delivered(tmp_path)
    ctx.rig.deps.jira = OptionsJira("No new tests")
    revision = await ctx.revise()
    first, second = await ctx.attempts()
    assert revision.status is RevisionStatus.REVISION_DELIVERED, second.failure_code
    assert first.task_options == () and second.task_options == (TaskOption.NO_NEW_TESTS,)
    assert ctx.agent.stories[-1].task_options == (TaskOption.NO_NEW_TESTS,)


@pytest.mark.parametrize(
    ("entry", "refused"),
    [
        ("tests/test_existing.py: cover the new greeting", True),
        ("tests/test_existing.py::test_greet - extend it", True),
        ("tests/test_existing.py", True),
        ("tests/data/greetings.json::bye - expected value", True),
        ("web/greeting.spec.ts: cover the greeting", True),
        ("tests/test_existing.py: unchanged", False),
        ("app/greeting.py: exercised by the existing tests", False),
    ],
)
async def test_the_plan_policy_also_reads_the_paths_of_planned_tests(
    tmp_path: Path, entry: str, refused: bool
) -> None:
    rig = await rig_with(tmp_path, "No test file changes")
    rig.agent.plan_result = ImplementationPlan.model_validate(
        workflow.PLAN.model_dump() | {"tests": [entry]}
    )
    await run(rig)
    assert (len(rig.agent.stories) == 1) is refused  # refused: never implemented
    text = " ".join(t for _, t in rig.reporter.reports)
    path = entry.split(":", 1)[0]
    assert (f"plan_violates_task_option:{path}" in text) is refused
