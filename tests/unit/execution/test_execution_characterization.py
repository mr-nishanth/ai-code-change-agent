# ruff: noqa: S108 - container paths in pinned docker argv, never host temp files
"""Characterization of the Python execution path (execution adapter foundation, step 1).

Pinned before the execution adapter refactor and unchanged after it: the built-in profile's
identity, the result launcher argv, the validation container environment, the agent sandbox's
environment and argv, and the composition's image map. Only import paths may move."""

import dataclasses
import re
import uuid
from pathlib import Path

from ai_code_change_agent.application.workspaces.models import (
    ApprovedCommand,
    ResultCapture,
    WorkspaceHandle,
)
from ai_code_change_agent.composition import execution_adapters
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.domain.repositories.command_policy import CommandKind
from ai_code_change_agent.domain.repositories.templates import (
    BUILTIN_PROFILE_SHA256,
    BUILTIN_PROFILE_VERSION,
    BUILTIN_PROFILE_VERSION_ID,
)
from ai_code_change_agent.execution.docker.runtime import workspace_root_label
from ai_code_change_agent.execution.docker.sandbox import SandboxLimits, sandbox_run_argv
from tests.unit.execution.fakes import FILES, IMAGE, ListBaseline, make_runtime, spec

_NAME = re.compile(r"aica-[0-9a-f]{8}-[0-9a-f]{10}")
SANDBOX_NAME = "aica-sbx-12345678-0123456789ab"


def normalise(argv: list[str], handle: WorkspaceHandle, tmp_path: Path) -> list[str]:
    """The argv with the run's random or host-specific parts replaced by fixed markers."""
    out = []
    for arg in argv:
        arg = arg.replace(str(handle.attempt_id), "<ATTEMPT>").replace(handle.id, "<WS>")
        arg = arg.replace(workspace_root_label(tmp_path / "ws"), "<ROOT>")
        arg = arg.replace(str(tmp_path.resolve()), "<TMP>").replace(str(tmp_path), "<TMP>")
        out.append(_NAME.sub("<NAME>", arg))
    return out


def _command(*argv: str, kind: CommandKind = CommandKind.TEST) -> ApprovedCommand:
    return ApprovedCommand("test", "python", kind, tuple(argv), ".", 120)


CASES: dict[str, tuple[ApprovedCommand, ResultCapture | None]] = {
    "module_pytest_captured": (_command("python", "-m", "pytest", "-q"), ResultCapture("n" * 32)),
    "script_pytest_captured": (_command("pytest", "-q", "tests"), ResultCapture("n" * 32)),
    "module_pytest_plain": (_command("python", "-m", "pytest", "-q"), None),
    "ruff_plain": (_command("ruff", "check", "app", kind=CommandKind.LINT), None),
}


async def docker_run(tmp_path: Path, case: str, *, bundle: bool = False) -> list[str]:
    """The normalised `docker run` argv of one validation command (a fake docker client)."""
    deps = tmp_path / "deps"
    site = deps / "k1" / "site"
    site.mkdir(parents=True, exist_ok=True)
    runtime, fake = make_runtime(tmp_path, dependency_root=deps)
    base = spec(uuid.UUID(int=7))
    handle = await runtime.create(
        dataclasses.replace(base, dependency_dir=str(site) if bundle else None),
        ListBaseline(FILES),
    )
    command, capture = CASES[case]
    await runtime.run_command(handle, command, capture=capture)
    return normalise(fake.runs()[-1], handle, tmp_path)


async def sandbox_argv(tmp_path: Path, *, writable: bool) -> list[str]:
    runtime, _ = make_runtime(tmp_path)
    handle = await runtime.create(spec(uuid.UUID(int=7)), ListBaseline(FILES))
    argv = sandbox_run_argv(
        docker="docker",
        name=SANDBOX_NAME,
        image=IMAGE,
        work=runtime.tree_path(handle, "work"),
        handle=handle,
        writable=writable,
        limits=SandboxLimits(),
        uid=501,
        gid=20,
    )
    return normalise(argv, handle, tmp_path)


def test_the_builtin_profile_identity_is_pinned() -> None:
    assert (
        BUILTIN_PROFILE_SHA256 == "c68705a68d01fedfbc8b27c7cb26b49610b01992a19540dc3d02255dece307db"
    )
    assert str(BUILTIN_PROFILE_VERSION_ID) == "71a5c278-85df-5cf8-a7f0-ca23241312bb"
    assert BUILTIN_PROFILE_VERSION == 1


def test_the_composition_image_map_is_python_only() -> None:
    settings = Settings(_env_file=None, workspace_root="/var/acca-test", workspace_image="img:1")
    assert {f: a.image for f, a in execution_adapters(settings).items()} == {"python": "img:1"}


async def test_golden_validation_container_argv(tmp_path: Path) -> None:
    for case, tail in RUN_TAILS.items():
        root = tmp_path / case
        root.mkdir()
        assert await docker_run(root, case) == [*RUN_HEAD, *tail], case


async def test_golden_validation_container_argv_with_a_bundle(tmp_path: Path) -> None:
    argv = await docker_run(tmp_path, "module_pytest_captured", bundle=True)
    assert argv == [*RUN_HEAD, *BUNDLE_TAIL]


async def test_golden_sandbox_argv(tmp_path: Path) -> None:
    (tmp_path / "rw").mkdir()
    (tmp_path / "ro").mkdir()
    assert await sandbox_argv(tmp_path / "rw", writable=True) == SANDBOX_RW
    read_only = [
        a + ",readonly" if a == "type=bind,src=<TMP>/ws/<ATTEMPT>/<WS>/work,dst=/workspace" else a
        for a in SANDBOX_RW
    ]
    assert await sandbox_argv(tmp_path / "ro", writable=False) == read_only


# The hardened `docker run` prefix of every validation container, through the work tree mount.
RUN_HEAD = [
    "docker",
    "run",
    "--rm",
    "--pull",
    "never",
    "--name",
    "<NAME>",
    "--label",
    "aica.managed=true",
    "--label",
    "aica.attempt=<ATTEMPT>",
    "--label",
    "aica.workspace=<WS>",
    "--label",
    "aica.root=<ROOT>",
    "--network",
    "none",
    "--read-only",
    "--cap-drop",
    "ALL",
    "--security-opt",
    "no-new-privileges",
    "--pids-limit",
    "128",
    "--memory",
    "512m",
    "--memory-swap",
    "512m",
    "--cpus",
    "1.0",
    "--ulimit",
    "nofile=1024:1024",
    "--ulimit",
    "fsize=52428800:52428800",
    "--user",
    "1000:1000",
    "--tmpfs",
    "/tmp:rw,noexec,nosuid,size=64m",
    "--mount",
    "type=bind,src=<TMP>/ws/<ATTEMPT>/<WS>/work,dst=/workspace",
]
# What follows the mount, per command: the environment, then the image and the command run.
RUN_TAILS: dict[str, list[str]] = {
    "module_pytest_captured": [
        "--workdir",
        "/workspace",
        "--env",
        "HOME=/tmp",
        "--env",
        "PYTHONDONTWRITEBYTECODE=1",
        "--env",
        "MYPY_CACHE_DIR=/tmp/.mypy_cache",
        "--env",
        "RUFF_CACHE_DIR=/tmp/.ruff_cache",
        "--env",
        "PYTEST_ADDOPTS=-p no:cacheprovider --color=no --tb=short",
        "--env",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
        "--interactive",
        "ai-code-change-workspace-python:test",
        "/usr/local/bin/python3",
        "-P",
        "-s",
        "/opt/acca/acca_pytest_launcher.py",
        "-q",
    ],
    "script_pytest_captured": [
        "--workdir",
        "/workspace",
        "--env",
        "HOME=/tmp",
        "--env",
        "PYTHONDONTWRITEBYTECODE=1",
        "--env",
        "MYPY_CACHE_DIR=/tmp/.mypy_cache",
        "--env",
        "RUFF_CACHE_DIR=/tmp/.ruff_cache",
        "--env",
        "PYTEST_ADDOPTS=-p no:cacheprovider --color=no --tb=short",
        "--env",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
        "--interactive",
        "ai-code-change-workspace-python:test",
        "/usr/local/bin/python3",
        "-P",
        "-s",
        "/opt/acca/acca_pytest_launcher.py",
        "-q",
        "tests",
    ],
    "module_pytest_plain": [
        "--workdir",
        "/workspace",
        "--env",
        "HOME=/tmp",
        "--env",
        "PYTHONDONTWRITEBYTECODE=1",
        "--env",
        "MYPY_CACHE_DIR=/tmp/.mypy_cache",
        "--env",
        "RUFF_CACHE_DIR=/tmp/.ruff_cache",
        "--env",
        "PYTEST_ADDOPTS=-p no:cacheprovider --color=no --tb=short",
        "--env",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
        "ai-code-change-workspace-python:test",
        "python",
        "-m",
        "pytest",
        "-q",
    ],
    "ruff_plain": [
        "--workdir",
        "/workspace",
        "--env",
        "HOME=/tmp",
        "--env",
        "PYTHONDONTWRITEBYTECODE=1",
        "--env",
        "MYPY_CACHE_DIR=/tmp/.mypy_cache",
        "--env",
        "RUFF_CACHE_DIR=/tmp/.ruff_cache",
        "--env",
        "PYTEST_ADDOPTS=-p no:cacheprovider --color=no --tb=short",
        "ai-code-change-workspace-python:test",
        "ruff",
        "check",
        "app",
    ],
}
BUNDLE_TAIL = [
    "--mount",
    "type=bind,src=<TMP>/deps/k1/site,dst=/opt/deps,readonly",
    "--env",
    "PYTHONPATH=/opt/deps",
    "--env",
    "PATH=/opt/deps/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin",
    "--workdir",
    "/workspace",
    "--env",
    "HOME=/tmp",
    "--env",
    "PYTHONDONTWRITEBYTECODE=1",
    "--env",
    "MYPY_CACHE_DIR=/tmp/.mypy_cache",
    "--env",
    "RUFF_CACHE_DIR=/tmp/.ruff_cache",
    "--env",
    "PYTEST_ADDOPTS=-p no:cacheprovider --color=no --tb=short",
    "--env",
    "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
    "--interactive",
    "ai-code-change-workspace-python:test",
    "/usr/local/bin/python3",
    "-P",
    "-s",
    "/opt/acca/acca_pytest_launcher.py",
    "-q",
]
SANDBOX_RW = [
    "docker",
    "run",
    "--detach",
    "--pull",
    "never",
    "--name",
    "aica-sbx-12345678-0123456789ab",
    "--label",
    "aica.managed=true",
    "--label",
    "aica.attempt=<ATTEMPT>",
    "--label",
    "aica.workspace=<WS>",
    "--label",
    "aica.role=agent-sandbox",
    "--network",
    "none",
    "--read-only",
    "--cap-drop",
    "ALL",
    "--security-opt",
    "no-new-privileges",
    "--pids-limit",
    "256",
    "--memory",
    "2048m",
    "--memory-swap",
    "2048m",
    "--cpus",
    "1.0",
    "--ulimit",
    "nofile=1024:1024",
    "--ulimit",
    "fsize=1073741824:1073741824",
    "--user",
    "501:20",
    "--tmpfs",
    "/tmp:rw,nosuid,nodev,size=256m",
    "--mount",
    "type=bind,src=<TMP>/ws/<ATTEMPT>/<WS>/work,dst=/workspace",
    "--workdir",
    "/workspace",
    "--env",
    "HOME=/tmp",
    "--env",
    "PYTHONDONTWRITEBYTECODE=1",
    "--env",
    "PIP_NO_INDEX=1",
    "--env",
    "MYPY_CACHE_DIR=/tmp/.mypy_cache",
    "--env",
    "RUFF_CACHE_DIR=/tmp/.ruff_cache",
    "--env",
    "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
    "--env",
    "PYTEST_ADDOPTS=-p no:cacheprovider --color=no --tb=short",
    "--init",
    "ai-code-change-workspace-python:test",
    "sleep",
    "7200",
]
