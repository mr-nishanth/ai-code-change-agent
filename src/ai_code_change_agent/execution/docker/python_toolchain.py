"""The Python container toolchain: the environment and launcher argv of today's Python image.

Moved unchanged from runtime.py and sandbox.py (execution adapter foundation)."""

from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath

from ai_code_change_agent.application.workspaces.models import LAUNCHER_PATH, LAUNCHER_PYTHON
from ai_code_change_agent.execution.docker.pytest_env import BASE_ADDOPTS, pytest_env

# Fixed by the platform, never by a repository or a model. Tool caches go to the container's
# tmpfs so they neither count against the workspace quota nor appear as changed files.
_CONTAINER_TMP = "/tmp"  # noqa: S108 - a path inside the container
COMMAND_FIXED_ENV = {
    "HOME": _CONTAINER_TMP,
    "PYTHONDONTWRITEBYTECODE": "1",
    "MYPY_CACHE_DIR": f"{_CONTAINER_TMP}/.mypy_cache",
    "RUFF_CACHE_DIR": f"{_CONTAINER_TMP}/.ruff_cache",
    "PYTEST_ADDOPTS": BASE_ADDOPTS,
}
SANDBOX_FIXED_ENV = {
    "HOME": "/tmp",  # noqa: S108 - a path inside the container
    "PYTHONDONTWRITEBYTECODE": "1",
    "PIP_NO_INDEX": "1",  # no network anyway; make the intent explicit to package tools
    "MYPY_CACHE_DIR": "/tmp/.mypy_cache",  # noqa: S108
    "RUFF_CACHE_DIR": "/tmp/.ruff_cache",  # noqa: S108
}


def runs_pytest(argv: Sequence[str]) -> bool:
    """True for `pytest` / `py.test` and `python -m pytest`. Other commands are left alone."""
    if not argv:
        return False
    head = PurePosixPath(argv[0]).name
    if head in {"pytest", "py.test"}:
        return True
    return len(argv) >= 3 and head.startswith("python") and argv[1] == "-m" and argv[2] == "pytest"


def launcher_argv(argv: Sequence[str]) -> list[str] | None:
    """A pytest command run through the image's result launcher with the same pytest arguments
    ("-P -s": the workspace is not on sys.path while pytest and the plugin load); None when the
    command is not pytest."""
    if not runs_pytest(argv):
        return None
    start = 1 if PurePosixPath(argv[0]).name in {"pytest", "py.test"} else 3
    return [LAUNCHER_PYTHON, "-P", "-s", LAUNCHER_PATH, *argv[start:]]


def container_env(
    argv: Sequence[str], env: Mapping[str, str], work: Path, dependency_dir: str | None
) -> dict[str, str]:
    merged = {**COMMAND_FIXED_ENV, **env}
    if runs_pytest(argv):
        # After the profile env, so a command cannot turn plugin autoload back on or choose
        # which plugins load.
        merged.update(pytest_env(work, dependency_dir))
    return merged


class PythonContainerToolchain:
    """`ContainerToolchain` of the Python execution image."""

    def sandbox_env(self, work: Path, dependency_dir: str | None) -> dict[str, str]:
        # The same pytest variables as validation, from the tree and bundle as they are at start.
        return {**SANDBOX_FIXED_ENV, **pytest_env(work, dependency_dir)}

    def command_env(
        self,
        argv: Sequence[str],
        env: Mapping[str, str],
        work: Path,
        dependency_dir: str | None,
    ) -> dict[str, str]:
        return container_env(argv, env, work, dependency_dir)

    def capture_argv(self, argv: Sequence[str]) -> list[str] | None:
        return launcher_argv(argv)


PYTHON_CONTAINER = PythonContainerToolchain()
