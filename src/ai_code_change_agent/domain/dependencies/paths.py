"""Manifest names, size limits and repository-relative path validation shared by the dependency
selector (``manifests``) and the repository inventory (``inventory``)."""

import re

from ai_code_change_agent.domain.dependencies.policy import (
    DependencyFailureCode,
    DependencyPolicyError,
)

MAX_MANIFEST_BYTES = 1_048_576
MAX_RELPATH_LENGTH = 300
# tomllib spends time and memory quadratic in the parts of one dotted key or table header; real
# manifests use fewer than ten (`tool.poetry.group.dev.dependencies` has five)
MAX_TOML_KEY_PARTS = 16

REQUIREMENTS_RUNTIME_FILES = ("requirements.txt",)
# older layouts: a requirements/ directory (used only when there is no root requirements.txt)
REQUIREMENTS_DIR_RUNTIME_FILES = (
    "requirements/base.txt",
    "requirements/common.txt",
    "requirements/prod.txt",
    "requirements/production.txt",
    "requirements/requirements.txt",
)
REQUIREMENTS_DEV_FILES = (
    "requirements-test.txt",
    "requirements-tests.txt",
    "requirements-testing.txt",
    "requirements-dev.txt",
    "requirements_dev.txt",
    "requirements_test.txt",
    "test-requirements.txt",
    "dev-requirements.txt",
    "requirements/test.txt",
    "requirements/tests.txt",
    "requirements/testing.txt",
    "requirements/dev.txt",
    "requirements/development.txt",
)

_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
# what ends a dotted key or hides a dot from it (strings are skipped whole, comments to line end)
_TOML_SPECIAL_RE = re.compile(r"[.\"'#=,\[\]{}\n]")
_TOML_STRINGS = (
    ('"""', re.compile(r'"""(?:[^"\\]|\\[\s\S]|"(?!""))*"""(?:""?)?')),
    ("'''", re.compile(r"'''[\s\S]*?'''(?:''?)?")),
    ('"', re.compile(r'"(?:[^"\\\n]|\\.)*"')),
    ("'", re.compile(r"'[^'\n]*'")),
)
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")


def toml_keys_too_deep(text: str) -> bool:
    """Whether a key or table header of this TOML text has more than `MAX_TOML_KEY_PARTS` parts.
    One linear pass, run before `tomllib` parses repository text."""
    dots = 0
    found = _TOML_SPECIAL_RE.search(text)
    while found is not None:
        char, end = found.group(), found.end()
        if char == ".":
            dots += 1
            if dots >= MAX_TOML_KEY_PARTS:
                return True
        elif char in "\"'":
            string = next(
                r for opener, r in _TOML_STRINGS if text.startswith(opener, found.start())
            )
            matched = string.match(text, found.start())
            if matched is None:
                return False  # unterminated: tomllib refuses the text when it gets there
            end = matched.end()
        elif char == "#":
            end = text.find("\n", end)
            if end < 0:
                return False
        else:
            dots = 0
        found = _TOML_SPECIAL_RE.search(text, end)
    return False


def validate_manifest_relpath(raw: str, *, base_dir: str = "") -> str:
    """Validate and normalise a repository-relative manifest path, preventing escapes."""
    text = raw.strip()
    if (
        not text
        or len(text) > MAX_RELPATH_LENGTH
        or "://" in text
        or "\\" in text
        or _CONTROL_RE.search(text)
        or text.startswith(("/", "~"))
        or _WINDOWS_DRIVE_RE.match(text)
    ):
        raise DependencyPolicyError(
            DependencyFailureCode.MANIFEST_INVALID, detail="unsafe_manifest_path"
        )
    combined = f"{base_dir}/{text}" if base_dir else text
    stack: list[str] = []
    for part in combined.split("/"):
        if part in {"", "."}:
            continue
        if part == "..":
            if not stack:
                raise DependencyPolicyError(
                    DependencyFailureCode.MANIFEST_INVALID, detail="manifest_path_escape"
                )
            stack.pop()
            continue
        if part == ".git" or part.startswith(".env"):
            raise DependencyPolicyError(
                DependencyFailureCode.MANIFEST_INVALID, detail="unsafe_manifest_path"
            )
        stack.append(part)
    if not stack:
        raise DependencyPolicyError(
            DependencyFailureCode.MANIFEST_INVALID, detail="empty_manifest_path"
        )
    return "/".join(stack)
