"""The boundary between the two execution runtimes, with both running at once: no shared mount or
network, no Docker socket, and neither can reach the other. Needs Docker and both images: skipped
without them, except where REQUIRE_DOCKER is set (the Linux acceptance workflow)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.execution.browser.session import BrowserSession
from ai_code_change_agent.execution.docker.process import SubprocessRunner
from tests.integration.test_linux_sandbox_acceptance import IMAGE as PYTHON_IMAGE
from tests.integration.test_linux_sandbox_acceptance import Box, finish, started
from tests.support.browser_e2e import IMAGE as BROWSER_IMAGE
from tests.support.browser_e2e import docker, left_over, owned_browser_resources

pytestmark = pytest.mark.docker


@pytest.fixture(scope="module", autouse=True)
def _requirements() -> None:
    if os.environ.get("REQUIRE_DOCKER"):
        return
    cli = shutil.which("docker")
    for image in (PYTHON_IMAGE, BROWSER_IMAGE):
        if (
            cli is None
            or subprocess.run(  # noqa: S603
                [cli, "image", "inspect", image], capture_output=True, check=False, timeout=60
            ).returncode
        ):
            pytest.skip(f"needs Docker and the image {image}")


def inspect(name: str) -> dict[str, Any]:
    data: list[dict[str, Any]] = json.loads(docker("inspect", name))
    return data[0]


def mounts(container: dict[str, Any]) -> set[str]:
    return {m["Source"] for m in container["Mounts"] if m.get("Source")}


def writable_mounts(container: dict[str, Any]) -> set[str]:
    return {m["Source"] for m in container["Mounts"] if m.get("Source") and m.get("RW")}


def networks(container: dict[str, Any]) -> set[str]:
    return set(container["NetworkSettings"]["Networks"])


async def test_the_python_and_browser_runtimes_share_nothing(tmp_path: Path) -> None:
    box = Box(tmp_path / "workspaces")
    handle, sandbox = await started(box)
    try:
        async with BrowserSession.open(image=BROWSER_IMAGE, runner=SubprocessRunner()) as session:
            (name,) = box.mine()
            python = inspect(name)
            browser, proxy = inspect(session.container), inspect(session.proxy_container)

            for other in (browser, proxy):
                assert not mounts(python) & mounts(other)
                assert not any(str(tmp_path) in source for source in mounts(other))
                assert not networks(python) & networks(other)
                python_role = python["Config"]["Labels"]["aica.role"]
                assert other["Config"]["Labels"]["aica.role"] != python_role
            for container in (python, browser, proxy):
                assert not any("docker.sock" in source for source in mounts(container))
                assert not container["HostConfig"]["Privileged"]
                host = container["HostConfig"]
                # no process, IPC, user or network namespace shared with the host or a container
                assert host["PidMode"] in ("", "private")
                assert host["IpcMode"] != "host" and not host["IpcMode"].startswith("container:")
                assert host["UsernsMode"] != "host"  # the engine's own remapping is not asserted
                assert host["NetworkMode"] != "host"
                assert not host["NetworkMode"].startswith("container:")
            assert python["HostConfig"]["NetworkMode"] == "none"

            # the repository code cannot reach the browser's proxy on any of its addresses
            for network in proxy["NetworkSettings"]["Networks"].values():
                reach = (
                    "import socket; socket.create_connection(('"
                    + network["IPAddress"]
                    + "',3128),2)"
                )
                attempt = sandbox.execute(f'python -c "{reach}"')
                assert attempt.exit_code != 0 and "unreachable" in attempt.output.lower()
        assert left_over(session) == []
    finally:
        await finish(box, handle, sandbox)
    assert box.mine() == []


async def test_a_browser_failure_leaves_nothing_of_either_runtime_behind(tmp_path: Path) -> None:
    box = Box(tmp_path / "workspaces")
    handle, sandbox = await started(box)
    session_id = ""
    try:
        with pytest.raises(RuntimeError, match="browser step failed"):
            async with BrowserSession.open(image=BROWSER_IMAGE, runner=SubprocessRunner()) as s:
                session_id = s.id
                raise RuntimeError("browser step failed")
        assert left_over(session_id) == []  # the browser side is gone
        assert len(box.mine()) == 1  # the Python sandbox is its own lifecycle and still runs
    finally:
        await finish(box, handle, sandbox)
    assert box.mine() == []


async def test_a_python_failure_leaves_no_browser_resources_behind(tmp_path: Path) -> None:
    box = Box(tmp_path / "workspaces")
    handle, sandbox = await started(box)
    try:
        with pytest.raises(RuntimeError, match="python step failed"):
            async with BrowserSession.open(image=BROWSER_IMAGE, runner=SubprocessRunner()) as s:
                session_id = s.id
                await finish(box, handle, sandbox)  # the Python side ends while the browser is up
                assert box.mine() == []
                raise RuntimeError("python step failed")
        assert left_over(session_id) == []
    finally:
        await box.runtime.destroy(handle)  # idempotent: nothing is left to remove twice
    assert box.mine() == []


async def test_concurrent_browser_sessions_share_nothing_and_repeats_do_not_accumulate(
    tmp_path: Path,
) -> None:
    box = Box(tmp_path / "workspaces")
    handle, sandbox = await started(box)
    try:
        async with (
            BrowserSession.open(image=BROWSER_IMAGE, runner=SubprocessRunner()) as one,
            BrowserSession.open(image=BROWSER_IMAGE, runner=SubprocessRunner()) as two,
        ):
            first = [inspect(n) for n in (one.container, one.proxy_container)]
            second = [inspect(n) for n in (two.container, two.proxy_container)]
            assert one.id != two.id
            for a in first:
                for b in second:
                    assert not writable_mounts(a) & writable_mounts(b)  # read-only code is shared
                    # only the proxies join the default bridge (their way out); every job's own
                    # network, and the browser containers, are never shared
                    assert not networks(a) & networks(b) - {"bridge"}
        assert not networks(first[0]) & networks(second[0])
        assert left_over(one) == [] and left_over(two) == []

        before = owned_browser_resources()
        for _ in range(3):  # repeated runs end where they began
            async with BrowserSession.open(image=BROWSER_IMAGE, runner=SubprocessRunner()):
                pass
        assert owned_browser_resources() == before
        assert len(box.mine()) == 1
    finally:
        await finish(box, handle, sandbox)
    assert box.mine() == []
