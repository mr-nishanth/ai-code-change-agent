"""The standard Python repository profile and the built-in default profile built from it.

Every live-resolved repository runs with the built-in default profile; nothing is configured per
repository."""

import hashlib
import json
import uuid
from typing import Any

from ai_code_change_agent.domain.repositories.profile import RepositoryProfile

# The platform's standard test command per toolchain (must be allowed by CommandPolicy).
DEFAULT_TEST_COMMANDS: dict[str, tuple[str, ...]] = {
    "python": ("python", "-m", "pytest", "-q"),
}
DEFAULT_LANGUAGES: dict[str, str] = {"python": "Python"}


def standard_profile(
    repository_key: str,
    toolchain: str = "python",
    test_argv: tuple[str, ...] | None = None,
    *,
    max_files_changed: int = 50,
    test_timeout_seconds: int = 300,
) -> dict[str, Any]:
    if toolchain not in DEFAULT_TEST_COMMANDS:
        msg = f"no standard profile for toolchain '{toolchain}'"
        raise ValueError(msg)
    argv = list(test_argv or DEFAULT_TEST_COMMANDS[toolchain])
    return {
        "schema_version": 1,
        "repository_key": repository_key,
        "languages": [DEFAULT_LANGUAGES[toolchain]],
        "frameworks": [],
        "toolchains": [toolchain],
        "capabilities": ["test_run"],
        "command_policy": "default-v1",
        "execution_tier": "small",
        "validation_policy": "standard",
        "indexing": {"include": [], "exclude": [], "max_file_bytes": 1048576},
        "limits": {
            "max_files_changed": max_files_changed,
            "max_diff_bytes": 1048576,
            "max_runtime_seconds": 3600,
        },
        "commands": [
            {
                "id": "test",
                "kind": "test",
                "toolchain": toolchain,
                "argv": argv,
                "cwd": ".",
                "env": {},
                "network": "none",
                "timeout_seconds": test_timeout_seconds,
            }
        ],
    }


# The built-in default profile every live-resolved repository runs with: the
# standard Python profile. Its version id is derived from its content, so the id an attempt stores
# always names exactly this document; a changed default gets a new id (and an attempt that stored
# the old one fails closed with profile_version_unknown_rerun_the_story, never silently switches).
BUILTIN_PROFILE_KEY = "default-python"
BUILTIN_PROFILE_LANGUAGE = DEFAULT_LANGUAGES["python"]  # the primary language it supports
BUILTIN_PROFILE_VERSION = 1
_BUILTIN_NAMESPACE = uuid.UUID("0b6f2a4d-3c1e-5f7a-8d9b-2e4c6a8f1b3d")


def builtin_profile_document() -> dict[str, Any]:
    return standard_profile(BUILTIN_PROFILE_KEY, "python")


BUILTIN_PROFILE_SHA256 = hashlib.sha256(
    json.dumps(builtin_profile_document(), sort_keys=True, separators=(",", ":")).encode()
).hexdigest()
BUILTIN_PROFILE_VERSION_ID = uuid.uuid5(_BUILTIN_NAMESPACE, f"profile:{BUILTIN_PROFILE_SHA256}")


def builtin_profile() -> RepositoryProfile:
    return RepositoryProfile.model_validate(builtin_profile_document())
