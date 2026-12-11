"""Path rules shared by every workspace operation and by plan validation."""

import hashlib
import re
from collections.abc import Iterable
from pathlib import PurePosixPath

from ai_code_change_agent.application.workspaces.errors import UnsafePathError

MAX_PATH_CHARS = 300
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_DRIVE = re.compile(r"^[A-Za-z]:")

# Files that carry platform, CI, container or credential authority. A model may never change them
# (the platform policy decides; there is no per-change override in 05B). The rule is generic:
# every hidden file or directory (names starting with ".": CI definitions, tool and credential
# configuration, VCS metadata) plus the container, pipeline and key-material patterns below.
_PROTECTED_NAMES = frozenset(
    {"jenkinsfile", "id_rsa", "id_ed25519", "known_hosts", "authorized_keys"}
)
_PROTECTED_PREFIXES = ("dockerfile", "docker-compose", "compose.")
_PROTECTED_SUFFIXES = (
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".keystore",
    ".jks",
    "-ci.yml",
    "-ci.yaml",
    "pipelines.yml",
    "pipelines.yaml",
)


def validate_relative_path(value: str) -> str:
    """A repository-relative POSIX path: no absolute form, no traversal, no control characters."""
    path = value.strip()
    parts = path.split("/")
    if (
        not path
        or len(path) > MAX_PATH_CHARS
        or path.startswith(("/", "~"))
        or "\\" in path
        or _CONTROL.search(path)
        or _DRIVE.match(path)
        or any(p in {"", ".", ".."} for p in parts)
    ):
        raise UnsafePathError
    return path


# The configuration files pytest 9.2 discovers by name, in its precedence order
# (_pytest.config.findpaths.CONFIG_LOADERS_BY_NAME; a unit test keeps the two equal). The dotted
# names are protected paths, so a change can never touch them.
PYTEST_CONFIG_NAMES = (
    "pytest.toml",
    ".pytest.toml",
    "pytest.ini",
    ".pytest.ini",
    "pyproject.toml",
    "tox.ini",
    "setup.cfg",
)

# Test-harness files a changeset may touch only when the approved plan names that exact path.
# Not part of is_protected: a plan that lists one is allowed to change it.
_HARNESS_CONTROL_NAMES = frozenset(
    {n for n in PYTEST_CONFIG_NAMES if not n.startswith(".")} | {"conftest.py", "noxfile.py"}
)


def is_test_harness_control(path: str) -> bool:
    """conftest.py at any depth, and the named pytest/tox/nox/packaging control files."""
    return PurePosixPath(path).name.lower() in _HARNESS_CONTROL_NAMES


def is_protected(path: str) -> bool:
    parts = [p.lower() for p in PurePosixPath(path).parts]
    name = parts[-1]
    return (
        any(p.startswith(".") for p in parts)
        or name in _PROTECTED_NAMES
        or name.startswith(_PROTECTED_PREFIXES)
        or name.endswith(_PROTECTED_SUFFIXES)
    )


_TEST_ENTRY_NEGATION = re.compile(
    r"\b(?:do not|don't|must not|should not|never|without|unchanged|untouched)\b|n't\b",
    re.IGNORECASE,
)


def plan_test_path(entry: str) -> str | None:
    """The repository-relative file a `plan.tests` entry names: its leading token when that is a
    safe, unprotected path whose last component has an extension, followed by a colon, whitespace
    or the end (`tests/test_x.py: known values`, `tests/test_x.py - edge cases`). A negated
    entry, a descriptive entry without a leading path, and traversal, absolute or protected
    paths yield None."""
    parts = entry.strip().split(None, 1)
    if not parts or _TEST_ENTRY_NEGATION.search(entry):
        return None
    token = parts[0].rstrip(":,;")
    try:
        path = validate_relative_path(token)
    except UnsafePathError:
        return None
    if "." not in PurePosixPath(path).name.strip(".") or is_protected(path):
        return None
    return path


def tree_hash(entries: Iterable[tuple[str, bool, str]]) -> str:
    """SHA-256 over sorted (path, executable, content hash): independent of Git and timestamps."""
    digest = hashlib.sha256()
    for path, executable, sha in sorted(entries):
        digest.update(f"{path}\0{int(executable)}\0{sha}\n".encode())
    return digest.hexdigest()
