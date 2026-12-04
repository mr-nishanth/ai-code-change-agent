"""Real Docker: an allowlisted pytest plugin from a mounted dependency bundle runs an async test
in both the validation container and the agent sandbox. The bundle is built from the installed
pytest-asyncio distribution (pure Python), so no package index is needed.

Run with: uv run pytest -m docker -rs. Missing Docker or image is a SKIP with a reason."""

import dataclasses
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from ai_code_change_agent.application.workspaces.models import (
    ApprovedCommand,
    CommandStatus,
)
from ai_code_change_agent.domain.repositories.command_policy import CommandKind, CommandPolicy
from ai_code_change_agent.execution.docker.process import SubprocessRunner
from ai_code_change_agent.execution.docker.runtime import DockerWorkspaceRuntime
from ai_code_change_agent.execution.docker.sandbox import SandboxLimits, SandboxManager
from tests.support import plugin_site
from tests.unit.execution.fakes import ListBaseline, spec

pytestmark = pytest.mark.docker
IMAGE = os.environ.get("WORKSPACE_IMAGE", "ai-code-change-agent/execution-python:0.2.0")
FILES = {
    "pyproject.toml": b'[tool.pytest.ini_options]\nasyncio_mode = "auto"\n'
    b'required_plugins = ["pytest-asyncio"]\n',
    "tests/test_async.py": b"import pytest_asyncio\n\n\nasync def test_async():\n"
    b"    assert pytest_asyncio.__file__.startswith('/opt/deps/')\n",
}


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed docker argv in a test helper
        ["docker", *args],  # noqa: S607
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


@pytest.fixture(scope="module", autouse=True)
def docker_ready() -> None:
    if shutil.which("docker") is None:
        pytest.skip("docker CLI not found")
    if _docker("version", "--format", "{{.Server.Version}}").returncode != 0:
        pytest.skip("docker daemon not reachable")
    if _docker("image", "inspect", IMAGE).returncode != 0:
        pytest.skip(f"execution image '{IMAGE}' is not built (see docs/GETTING-STARTED.md)")
    if os.getuid() == 0:
        pytest.skip("must not run as root")


async def test_a_bundled_plugin_runs_async_tests_in_validation_and_the_sandbox(
    tmp_path: Path,
) -> None:
    site = tmp_path / "deps" / "k" / "site"
    site.mkdir(parents=True)
    plugin_site.install(site, "pytest-asyncio", "pytest_asyncio")
    runtime = DockerWorkspaceRuntime(
        root=tmp_path / "workspaces",
        images={"python": IMAGE},
        policy=CommandPolicy(),
        dependency_root=tmp_path / "deps",
    )
    manager = SandboxManager(
        image=IMAGE, runner=SubprocessRunner(), limits=SandboxLimits(lifetime_seconds=120)
    )
    handle = await runtime.create(
        dataclasses.replace(spec(), dependency_dir=str(site)), ListBaseline(FILES)
    )
    try:
        command = ApprovedCommand(
            "test", "python", CommandKind.TEST, ("python", "-m", "pytest", "-q"), ".", 60
        )
        result = await runtime.run_command(handle, command)
        output = (result.stdout + result.stderr).decode(errors="replace")
        assert result.status is CommandStatus.PASSED, (result.reason, output[-2000:])
        assert "1 passed" in output

        sandbox = await manager.start(handle, runtime.tree_path(handle, "work"), writable=True)
        try:
            done = sandbox.execute("python -m pytest -q")
            assert done.exit_code == 0, done.output[-2000:]
            assert "1 passed" in done.output
        finally:
            await manager.stop(sandbox)
    finally:
        await runtime.destroy(handle)
