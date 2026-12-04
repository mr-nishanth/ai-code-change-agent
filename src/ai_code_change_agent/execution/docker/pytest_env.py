"""The pytest environment of the agent sandbox and of validation containers (one function, so a
test that passes in one runs the same way in the other).

Plugin autoload stays disabled: a dependency wheel must not register pytest plugins just by being
installed. A short platform allow-list is loaded explicitly instead, by entry-point name, and only
when the verified dependency bundle really declares that entry point for that distribution. Nothing
here comes from a model, a Story or a command profile.
"""

import os
import re
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

from ai_code_change_agent.application.workspaces.errors import WorkspaceError
from ai_code_change_agent.execution import fs

# distribution -> (pytest11 entry-point name, module). Extended only by review.
PLATFORM_PLUGINS: Mapping[str, tuple[str, str]] = MappingProxyType(
    {
        "anyio": ("anyio", "anyio.pytest_plugin"),
        "pytest-asyncio": ("asyncio", "pytest_asyncio.plugin"),
        "pytest-cov": ("pytest_cov", "pytest_cov.plugin"),
    }
)
BASE_ADDOPTS = "-p no:cacheprovider"
_COVERAGE_FILE = "/tmp/.coverage"  # noqa: S108 - a path inside the container, off the workspace
# Where a repository can load a plugin by module name itself. Loading it a second time by
# entry-point name makes pytest abort ("Plugin already registered under a different name").
_REPOSITORY_FILES = (
    "pytest.toml",
    ".pytest.toml",
    "pytest.ini",
    ".pytest.ini",
    "pyproject.toml",
    "tox.ini",
    "setup.cfg",
    "conftest.py",
    "tests/conftest.py",
)
_MAX_REPOSITORY_FILE_BYTES = 1024 * 1024
_MAX_ENTRY_POINTS_BYTES = 256 * 1024


def pytest_env(workspace: Path, dependency_dir: str | None) -> dict[str, str]:
    """The platform's pytest variables for a container over `workspace` (the host tree) with the
    verified bundle `dependency_dir` mounted (None: no bundle, so no plugin)."""
    bundled = _bundled_plugins(Path(dependency_dir)) if dependency_dir else set()
    options = [BASE_ADDOPTS]
    for distribution in sorted(bundled):
        entry, module = PLATFORM_PLUGINS[distribution]
        if not _repository_mentions(workspace, module):
            options.append(f"-p {entry}")
    env = {"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTEST_ADDOPTS": " ".join(options)}
    if "pytest-cov" in bundled:  # also when the repository loads it itself
        env["COVERAGE_FILE"] = _COVERAGE_FILE
    return env


def _bundled_plugins(site: Path) -> set[str]:
    """The allow-listed distributions whose entry-point name is declared in the bundle exactly
    once, by their own dist-info, for the expected module. `-p <name>` loads whichever
    distribution declares the name first, and imports a module of that name when none does
    (`asyncio`: the standard library), so anything else loads nothing. Fails closed: metadata
    that cannot be read safely means no plugin at all."""
    declared: dict[str, list[tuple[str, str]]] = {}  # entry name -> [(distribution, module)]
    try:
        for info in os.listdir(site):
            stem, _, suffix = info.rpartition(".")
            if suffix.lower() not in {"dist-info", "egg-info"}:
                continue
            relative = f"{info}/entry_points.txt"
            if not os.path.lexists(site / relative):
                continue
            text = fs.read_file(site, relative, _MAX_ENTRY_POINTS_BYTES).decode()
            distribution = re.sub(r"[-_.]+", "-", stem.split("-")[0]).lower()
            for name, module in _pytest11(text):
                declared.setdefault(name, []).append((distribution, module))
    except (OSError, ValueError, WorkspaceError):
        return set()
    return {
        distribution
        for distribution, (entry, module) in PLATFORM_PLUGINS.items()
        if declared.get(entry) == [(distribution, module)]
    }


def _pytest11(text: str) -> list[tuple[str, str]]:
    """The `name = value` lines of the [pytest11] section, read as importlib.metadata reads them
    (duplicates kept, so they can be refused)."""
    found: list[tuple[str, str]] = []
    section = ""
    for line in map(str.strip, text.splitlines()):
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line.strip("[]")
        elif section == "pytest11" and "=" in line:
            name, _, value = line.partition("=")
            found.append((name.strip(), value.strip()))
    return found


def _repository_mentions(workspace: Path, module: str) -> bool:
    """Bounded reads, no symlink followed; a file that cannot be read mentions nothing."""
    needle = module.encode()
    for relative in _REPOSITORY_FILES:
        try:
            if needle in fs.read_file(workspace, relative, _MAX_REPOSITORY_FILE_BYTES):
                return True
        except (OSError, WorkspaceError):
            continue
    return False
