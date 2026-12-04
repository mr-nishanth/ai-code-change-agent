"""A workspace limit breach stops the running phase at once, fails the attempt with its own code
(permanent, never retried, never a pull request) and reports a plain-language hint."""

import asyncio
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.workspaces import errors as e
from ai_code_change_agent.domain.changes.states import AttemptStatus as S
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.orchestration.transient import transient_cause
from tests.support.workflow import make_rig


def small(rig: Any, **limits: Any) -> None:
    runtime = rig.deps.runtime
    runtime._limits = replace(runtime._limits, monitor_interval_seconds=0.02, **limits)


async def test_a_breach_during_implementation_cancels_the_agent_and_fails_the_attempt(
    tmp_path: Path,
) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    small(rig, max_workspace_bytes=2_000_000)
    cancelled: list[bool] = []

    async def runaway(story: Any, plan: Any, sandbox: Any, **_kw: Any) -> Any:
        try:
            for i in range(10_000):  # writes far past the limit and would never stop by itself
                (sandbox.work / f"blob{i}").write_bytes(b"x" * 200_000)
                await asyncio.sleep(0.005)
        except asyncio.CancelledError:
            cancelled.append(True)
            raise
        raise AssertionError("the monitor did not stop the phase")

    rig.agent.implement = runaway  # type: ignore[method-assign]
    await rig.runner.start(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert (att.status, att.failure_code) == (S.FAILED, "workspace_limit_exceeded")
    assert cancelled == [True] and rig.publisher.requests == []
    ((_, text),) = rig.reporter.reports
    assert "workspace_limit_exceeded" in text and "WORKSPACE_DISK_LIMIT_MB" in text
    assert str(tmp_path) not in text  # no host path in the report
    assert not list((tmp_path / "ws" / str(att.id)).iterdir())  # the workspace is gone


async def test_a_validation_command_over_the_entry_cap_fails_without_a_repair(
    tmp_path: Path,
) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic", max_repairs=1)
    small(rig, max_entries=200)
    runner: Any = rig.deps.runtime._runner  # type: ignore[attr-defined]

    def flood(argv: list[str]) -> ProcessResult:
        mount = next(a for a in argv if a.startswith("type=bind,src=") and "/work" in a)
        work = Path(mount.split("src=", 1)[1].split(",", 1)[0])
        for i in range(300):
            (work / f"f{i}").touch()
        return ProcessResult(0, b"", b"", False, False)

    runner.on_run = flood
    await rig.runner.start(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert (att.status, att.failure_code) == (S.BLOCKED, "workspace_file_count_exceeded")
    assert att.repair_count == 0 and rig.publisher.requests == []
    ((_, text),) = rig.reporter.reports
    assert "WORKSPACE_MAX_ENTRIES" in text


@pytest.mark.parametrize(
    "error", [e.WorkspaceLimitError(), e.WorkspaceFileCountError(), e.WorkspaceDiskSpaceLowError()]
)
def test_limit_codes_are_permanent(error: e.WorkspaceLimitError) -> None:
    assert transient_cause(error) is None
    wrapped = RuntimeError("x")
    wrapped.__cause__ = error
    assert transient_cause(wrapped) is None


async def test_a_breach_reported_as_the_plan_finishes_never_yields_a_plan(tmp_path: Path) -> None:
    from ai_code_change_agent.execution.docker.workspace_monitor import LimitBreach

    rig = await make_rig(tmp_path, approval_mode="automatic")
    real_plan = rig.agent.plan

    async def plan_then_breach(story: Any, sandbox: Any, **kw: Any) -> Any:
        result = await real_plan(story, sandbox, **kw)
        sandbox.breach = LimitBreach("workspace_disk_space_low", "free_space", 1, 0)
        return result

    rig.agent.plan = plan_then_breach  # type: ignore[method-assign]
    await rig.runner.start(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert (att.status, att.failure_code) == (S.FAILED, "workspace_disk_space_low")
