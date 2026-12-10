"""The boundary between the two execution runtimes, with both running at once: no shared mount or
network, no Docker socket, and neither can reach the other. Needs Docker and both images: skipped
without them, except where ACCA_REQUIRE_DOCKER is set (the Linux acceptance workflow)."""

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
from tests.support.browser_e2e import docker, left_over

pytestmark = pytest.mark.docker


@pytest.fixture(scope="module", autouse=True)
def _requirements() -> None:
    if os.environ.get("ACCA_REQUIRE_DOCKER"):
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
                assert other["Config"]["Labels"]["aica.role"] != python["Config"]["Labels"].get(
                    "aica.role"
                )
            for container in (python, browser, proxy):
                assert not any("docker.sock" in source for source in mounts(container))
                assert not container["HostConfig"]["Privileged"]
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
