"""Tearing down a sandbox and its workspace survives a second cancellation: a worker shutdown that
cancels the phase twice must not leave a container running (up to the whole sandbox lifetime)."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from ai_code_change_agent.orchestration.steps import drain_teardowns, tear_down


class Sandboxes:
    def __init__(self, gate: asyncio.Event | None = None, error: BaseException | None = None):
        self.gate, self.error = gate, error
        self.stopped: list[Any] = []

    async def stop(self, sandbox: Any) -> None:
        if self.gate is not None:
            await self.gate.wait()
        self.stopped.append(sandbox)
        if self.error is not None:
            raise self.error


class Runtime:
    def __init__(self) -> None:
        self.destroyed: list[Any] = []

    async def destroy(self, handle: Any) -> None:
        self.destroyed.append(handle)


async def test_both_steps_run_in_order() -> None:
    sandboxes, runtime = Sandboxes(), Runtime()
    await tear_down(sandboxes, runtime, "h", "sb")
    assert sandboxes.stopped == ["sb"] and runtime.destroyed == ["h"]


async def test_the_workspace_is_destroyed_even_when_stopping_the_sandbox_fails() -> None:
    sandboxes, runtime = Sandboxes(error=RuntimeError("docker is gone")), Runtime()
    with pytest.raises(RuntimeError):
        await tear_down(sandboxes, runtime, "h", "sb")
    assert runtime.destroyed == ["h"]


async def test_no_sandbox_means_only_the_workspace_is_destroyed() -> None:
    runtime = Runtime()
    await tear_down(Sandboxes(), runtime, "h", None)
    assert runtime.destroyed == ["h"]


async def test_a_second_cancellation_cannot_interrupt_the_teardown() -> None:
    gate = asyncio.Event()
    sandboxes, runtime = Sandboxes(gate), Runtime()
    task = asyncio.create_task(tear_down(sandboxes, runtime, "h", "sb"))
    await asyncio.sleep(0.01)  # the stop is waiting
    task.cancel()
    await asyncio.sleep(0)
    task.cancel()  # a second cancel while the first is still unwinding
    with pytest.raises(asyncio.CancelledError):
        await task
    assert runtime.destroyed == []  # the teardown is still running, not abandoned
    gate.set()
    for _ in range(50):
        if runtime.destroyed:
            break
        await asyncio.sleep(0.01)
    assert sandboxes.stopped == ["sb"] and runtime.destroyed == ["h"]


async def test_a_teardown_cut_off_by_cancellation_can_be_awaited_before_the_loop_closes() -> None:
    gate = asyncio.Event()
    sandboxes, runtime = Sandboxes(gate), Runtime()
    task = asyncio.create_task(tear_down(sandboxes, runtime, "h", "sb"))
    await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    waiting = asyncio.create_task(drain_teardowns(wait_seconds=5))
    await asyncio.sleep(0.01)
    assert not waiting.done()  # the shutdown waits for the running teardown
    gate.set()
    assert await waiting is True
    assert runtime.destroyed == ["h"]


async def test_draining_gives_up_after_the_timeout_and_reports_it() -> None:
    gate = asyncio.Event()
    task = asyncio.create_task(tear_down(Sandboxes(gate), Runtime(), "h", "sb"))
    await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert await drain_teardowns(wait_seconds=0.05) is False  # a hung stop cannot hang the shutdown
    gate.set()
    await drain_teardowns(wait_seconds=5)


async def test_nothing_to_drain_is_immediate() -> None:
    assert await drain_teardowns(wait_seconds=0.01) is True
