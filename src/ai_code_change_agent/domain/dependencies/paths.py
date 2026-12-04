"""Manifest names, size limits and repository-relative path validation shared by the dependency
selector (``manifests``) and the repository inventory (``inventory``)."""

import re

from ai_code_change_agent.domain.dependencies.policy import (
    DependencyFailureCode,
    DependencyPolicyError,
)

MAX_MANIFEST_BYTES = 1_048_576
MAX_RELPATH_LENGTH = 300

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
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")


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
