"""The sandbox and the workspace are destroyed however an agent phase ends, and an agent-created
symlink or special file fails the attempt closed (step level; no Docker)."""

import asyncio
import os
from pathlib import Path
from typing import Any

import pytest
from langgraph.errors import NodeCancelledError

from ai_code_change_agent.agents.coding.agent import AgentRunError
from ai_code_change_agent.domain.changes.models import ApprovalDecision, ApprovalGate
from ai_code_change_agent.domain.changes.states import AttemptStatus
from tests.support.workflow import FakeAgent, make_rig

S = AttemptStatus


def _workspaces(root: Path) -> list[Path]:
    return [p for p in root.glob("*/ws_*") if p.is_dir()]


async def _to_implementation(rig: Any) -> None:
    await rig.runner.start(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    await rig.deps.changes.decide(
        att.id, ApprovalGate.PLAN, att.plan_sha256, ApprovalDecision.APPROVED, "cli:op"
    )


class _Raises(FakeAgent):
    def __init__(self, error: BaseException) -> None:
        super().__init__()
        self.error = error

    async def implement(self, *a: Any, **k: Any) -> Any:
        raise self.error


class _PlantsEntry(FakeAgent):
    """The agent's tool leaves a symlink (or a FIFO) in the work tree."""

    def __init__(self, kind: str) -> None:
        super().__init__()
        self.kind = kind

    async def implement(self, story: Any, plan: Any, sandbox: Any, **k: Any) -> Any:
        report = await super().implement(story, plan, sandbox, **k)
        target = sandbox.work / "app" / "planted"
        if self.kind == "symlink":
            os.symlink("/etc/passwd", target)
        else:
            os.mkfifo(target)
        return report


async def test_the_sandbox_and_workspace_are_cleaned_when_the_agent_raises(tmp_path: Path) -> None:
    rig = await make_rig(tmp_path)
    rig.deps.agent = _Raises(AgentRunError("agent_run_failed"))
    await _to_implementation(rig)
    await rig.runner.resume(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert att.status is S.FAILED
    assert rig.sandboxes.stopped == len(rig.sandboxes.started) == 2
    assert _workspaces(tmp_path) == []


async def test_the_sandbox_and_workspace_are_cleaned_when_the_phase_is_cancelled(
    tmp_path: Path,
) -> None:
    rig = await make_rig(tmp_path)
    rig.deps.agent = _Raises(asyncio.CancelledError())
    await _to_implementation(rig)
    with pytest.raises(NodeCancelledError):  # LangGraph re-raises the cancelled node this way
        await rig.runner.resume(rig.attempt_id)
    assert rig.sandboxes.stopped == len(rig.sandboxes.started) == 2
    assert _workspaces(tmp_path) == []


@pytest.mark.parametrize("kind", ["symlink", "fifo"])
async def test_an_agent_created_link_or_special_file_fails_the_attempt_closed(
    tmp_path: Path, kind: str
) -> None:
    rig = await make_rig(tmp_path)
    rig.deps.agent = _PlantsEntry(kind)
    await _to_implementation(rig)
    await rig.runner.resume(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert att.status is S.FAILED and att.failure_code
    assert att.repair_count == 0 and rig.publisher.requests == []  # nothing repaired or delivered
    assert rig.sandboxes.stopped == len(rig.sandboxes.started)
    assert _workspaces(tmp_path) == []
