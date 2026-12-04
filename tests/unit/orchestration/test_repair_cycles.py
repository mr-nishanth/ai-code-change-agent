"""Bounded agent self-correction (AGENT_MAX_REPAIR_CYCLES = 3, the first cycle included): which
failures spend a cycle, the no-progress guard, the repair feedback, the durable counters, and that
a failed cycle never reaches delivery."""

from pathlib import Path
from typing import Any

import pytest
from langgraph.checkpoint.memory import MemorySaver

from ai_code_change_agent.agents.coding.agent import (
    MODEL_CALL_LIMIT_CODE,
    RECURSION_LIMIT_CODE,
    TOOL_CALL_LIMIT_CODE,
    AgentRunError,
    AgentRunUsage,
)
from ai_code_change_agent.application.artifacts.models import ArtifactKind
from ai_code_change_agent.application.workspaces.errors import BaselineError
from ai_code_change_agent.domain.changes.models import ApprovalDecision, ApprovalGate
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.orchestration.langgraph.graph import build_graph
from ai_code_change_agent.orchestration.langgraph.runner import WorkflowRunner
from ai_code_change_agent.orchestration.repair import REPAIR_NO_PROGRESS
from ai_code_change_agent.orchestration.steps import CodeChangeSteps, TransientStepError
from tests.support.workflow import GOOD, Rig, make_rig

S = AttemptStatus
CYCLES = 3


def bad(extra: str = "app/extra.py", content: bytes = b"y = 2\n") -> dict[str, bytes]:
    """A change outside the approved plan: validation fails plan_scope."""
    return {"app/greeting.py": b"x = 1\n", extra: content}


async def automatic(tmp_path: Path, **kw: Any) -> Rig:
    return await make_rig(tmp_path, approval_mode="automatic", max_repairs=CYCLES - 1, **kw)


async def run(rig: Rig) -> Any:
    await rig.runner.start(rig.attempt_id)
    return await rig.deps.changes.get_attempt(rig.attempt_id)


async def kinds(rig: Rig) -> list[ArtifactKind]:
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    return [m.kind for m in await rig.artifacts.list(CodeChangeSteps._scope(att))]


def assert_not_delivered(rig: Rig, att: Any, status: AttemptStatus = S.FAILED) -> None:
    assert att.status is status and att.manifest_sha256 is None
    assert rig.publisher.requests == []
    ((_, text),) = rig.reporter.reports
    assert "could not complete" in text and "Draft PR" not in text


async def test_a_change_that_passes_first_time_spends_no_repair_cycle(tmp_path: Path) -> None:
    rig = await automatic(tmp_path)
    att = await run(rig)
    assert att.status is S.COMPLETED and att.repair_count == 0
    assert rig.agent.feedback == [None]
    assert att.repair_fingerprint is None and att.repair_note is None


async def test_a_failure_then_a_pass_completes_in_cycle_two(tmp_path: Path) -> None:
    rig = await automatic(tmp_path)
    rig.agent.edits = [bad(), {"app/greeting.py": GOOD}]
    att = await run(rig)
    assert att.status is S.COMPLETED and att.repair_count == 1
    assert len(rig.publisher.requests) == 1
    feedback = str(rig.agent.feedback[1])
    assert feedback.startswith("Repair cycle 2 of 3 (1 more after this one")
    assert "- plan_scope:" in feedback
    assert "Files the failed cycle changed: app/extra.py (create), app/greeting.py (modify)" in (
        feedback
    )
    assert "Your summary of the failed cycle: done" in feedback
    assert att.repair_note is not None and att.repair_note.startswith("cycle 2/3; failed checks:")
    assert att.repair_fingerprint is not None and att.repair_changeset_sha256 is not None


async def test_two_failures_then_a_pass_completes_in_cycle_three(tmp_path: Path) -> None:
    rig = await automatic(tmp_path)
    rig.agent.edits = [bad("app/extra.py"), bad("app/other.py"), {"app/greeting.py": GOOD}]
    att = await run(rig)
    assert att.status is S.COMPLETED and att.repair_count == 2
    assert [f is None for f in rig.agent.feedback] == [True, False, False]
    assert str(rig.agent.feedback[2]).startswith("Repair cycle 3 of 3 (0 more after this one")
    assert att.repair_note is not None and att.repair_note.startswith("cycle 3/3")
    assert len(rig.publisher.requests) == 1


async def test_three_failed_cycles_fail_the_attempt_and_deliver_nothing(tmp_path: Path) -> None:
    rig = await automatic(tmp_path)
    rig.agent.edits = [bad("app/a.py"), bad("app/b.py"), bad("app/c.py")]
    att = await run(rig)
    assert att.failure_code == "validation_failed" and att.repair_count == CYCLES - 1
    assert len(rig.agent.feedback) == CYCLES  # never a fourth implementation run
    assert_not_delivered(rig, att)
    assert ArtifactKind.DELIVERY_MANIFEST not in await kinds(rig)
    assert [a.gate for a in await rig.deps.changes.approvals(rig.attempt_id)] == [ApprovalGate.PLAN]


async def test_an_identical_failure_with_an_identical_change_stops_without_a_blind_loop(
    tmp_path: Path,
) -> None:
    rig = await automatic(tmp_path)
    rig.agent.edits = [bad()]  # the same change every cycle
    att = await run(rig)
    assert att.failure_code == REPAIR_NO_PROGRESS and att.repair_count == 1
    assert len(rig.agent.feedback) == 2  # the third cycle never ran
    assert_not_delivered(rig, att)
    ((_, text),) = rig.reporter.reports
    assert "repair_no_progress" in text and "plan_scope" in text  # validation detail shown
    assert "Retryable: no, the agent's correction produced the same change" in text


async def test_the_same_failure_with_a_changed_change_keeps_its_cycles(tmp_path: Path) -> None:
    """Progress is judged on the change too: a different changeset failing the same check is a new
    try, bounded by the cycle budget."""
    rig = await automatic(tmp_path)
    rig.agent.edits = [bad(content=b"y = 2\n"), bad(content=b"y = 3\n"), bad(content=b"y = 4\n")]
    att = await run(rig)
    assert att.failure_code == "validation_failed" and att.repair_count == 2
    assert "failed in exactly the same way" in str(rig.agent.feedback[2])


@pytest.mark.parametrize(
    "code", [MODEL_CALL_LIMIT_CODE, TOOL_CALL_LIMIT_CODE, RECURSION_LIMIT_CODE]
)
async def test_an_agent_budget_stop_ends_the_attempt_without_a_repair_cycle(
    tmp_path: Path, code: str
) -> None:
    """A per-run budget (model calls, tool calls, graph steps) is permanent: no cycle, no job
    retry, nothing delivered."""
    rig = await automatic(tmp_path)
    rig.agent.edits = [bad(), {"app/greeting.py": GOOD}]
    real = rig.agent.implement
    runs = 0

    async def implement(*args: Any, **kwargs: Any) -> Any:
        nonlocal runs
        runs += 1
        if runs == 2:  # the repair run exhausts its budget
            raise AgentRunError(code)
        return await real(*args, **kwargs)

    rig.agent.implement = implement  # type: ignore[method-assign]
    att = await run(rig)
    assert att.failure_code == code and att.repair_count == 1 and runs == 2
    assert_not_delivered(rig, att)


async def test_a_permanent_validation_failure_stops_at_once(tmp_path: Path) -> None:
    """A missing executable cannot be fixed in the sandbox: no cycle is spent on it."""
    rig = await automatic(tmp_path)
    rig.deps.runtime._runner.on_run = lambda cli: ProcessResult(  # type: ignore[attr-defined]
        127, b"", b"not found", False, False
    )
    att = await run(rig)
    assert att.failure_code == "validation_command_not_found" and att.repair_count == 0
    assert len(rig.agent.feedback) == 1
    assert_not_delivered(rig, att, S.BLOCKED)  # it could not validate: never a verdict


async def test_an_infrastructure_failure_does_not_spend_a_cycle(tmp_path: Path) -> None:
    rig = await automatic(tmp_path)
    rig.deps.runtime._runner.on_run = lambda cli: ProcessResult(  # type: ignore[attr-defined]
        125, b"", b"docker: error", False, False
    )
    att = await run(rig)
    assert att.failure_code == "validation_infrastructure_unavailable" and att.repair_count == 0
    assert len(rig.agent.feedback) == 1
    assert_not_delivered(rig, att, S.BLOCKED)


async def test_a_transient_failure_in_a_repair_run_is_a_job_retry_not_a_cycle(
    tmp_path: Path,
) -> None:
    rig = await automatic(tmp_path)
    rig.agent.edits = [bad(), {"app/greeting.py": GOOD}]
    real = rig.agent.implement
    runs = 0

    async def implement(*args: Any, **kwargs: Any) -> Any:
        nonlocal runs
        runs += 1
        if runs == 2:
            raise BaselineError("provider_unavailable")
        return await real(*args, **kwargs)

    rig.agent.implement = implement  # type: ignore[method-assign]
    with pytest.raises(TransientStepError):
        await rig.runner.start(rig.attempt_id)
    mid = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert mid.status is S.IMPLEMENTING and mid.repair_count == 1
    att = await run(rig)  # the job's retry re-enters the repair run with the same count
    assert att.status is S.COMPLETED and att.repair_count == 1 and runs == 3


async def test_agent_usage_and_repair_evidence_persist_across_a_resume(tmp_path: Path) -> None:
    """Manual gates pause the workflow; a new runner (a new worker) resumes it from the
    checkpoint and the attempt's counters are still those of the earlier runs."""
    rig = await make_rig(tmp_path, max_repairs=CYCLES - 1)
    rig.agent.usage_per_run = AgentRunUsage(model_calls=4, tool_calls=7)
    rig.agent.edits = [bad(), {"app/greeting.py": GOOD}]
    saver = MemorySaver()
    first = WorkflowRunner(build_graph(CodeChangeSteps(rig.deps), saver))
    await first.start(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert att.status is S.AWAITING_PLAN_APPROVAL
    assert (att.model_call_count, att.tool_call_count) == (4, 7)  # the planning run
    await rig.deps.changes.decide(
        att.id, ApprovalGate.PLAN, att.plan_sha256 or "", ApprovalDecision.APPROVED, "cli:op"
    )
    second = WorkflowRunner(build_graph(CodeChangeSteps(rig.deps), saver))
    await second.resume(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert att.status is S.AWAITING_FINAL_APPROVAL and att.repair_count == 1
    assert (att.model_call_count, att.tool_call_count) == (12, 21)  # plan + two implementations
    evidence = (att.repair_fingerprint, att.repair_changeset_sha256, att.repair_note)
    await rig.deps.changes.decide(
        att.id, ApprovalGate.FINAL, att.manifest_sha256 or "", ApprovalDecision.APPROVED, "cli:op"
    )
    third = WorkflowRunner(build_graph(CodeChangeSteps(rig.deps), saver))
    await third.resume(rig.attempt_id)
    done = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert done.status is S.COMPLETED and done.repair_count == 1
    assert (done.model_call_count, done.tool_call_count) == (12, 21)
    assert (done.repair_fingerprint, done.repair_changeset_sha256, done.repair_note) == evidence


async def test_a_failed_run_still_records_its_usage(tmp_path: Path) -> None:
    rig = await automatic(tmp_path)
    rig.agent.usage_per_run = AgentRunUsage(model_calls=80, tool_calls=3)

    async def implement(*args: Any, **kwargs: Any) -> Any:
        raise AgentRunError(MODEL_CALL_LIMIT_CODE)

    rig.agent.implement = implement  # type: ignore[method-assign]
    att = await run(rig)
    assert att.failure_code == MODEL_CALL_LIMIT_CODE
    assert (att.model_call_count, att.tool_call_count) == (160, 6)  # planning + failed run
