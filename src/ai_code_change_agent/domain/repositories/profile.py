"""RepositoryProfile schema v1 (validated, immutable configuration data)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ai_code_change_agent.domain.repositories.catalog import (
    MAX_DIFF_BYTES_CEILING,
    MAX_FILES_CHANGED_CEILING,
    MAX_INDEX_FILE_BYTES_CEILING,
    MAX_RUNTIME_SECONDS_CEILING,
)
from ai_code_change_agent.domain.repositories.command_policy import CommandKind

_ID = r"^[a-z][a-z0-9_-]{1,39}$"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class CommandSpec(_Strict):
    id: str = Field(pattern=_ID)
    kind: CommandKind
    toolchain: str = Field(pattern=_ID)
    argv: tuple[str, ...] = Field(min_length=1, max_length=16)
    cwd: str = Field(default=".", max_length=151)
    timeout_seconds: int = Field(default=600, ge=1, le=3600)
    env: dict[str, str] = Field(default_factory=dict, max_length=5)
    network: Literal["none", "package_registry"] = "none"


class Indexing(_Strict):
    include: tuple[str, ...] = Field(default=(), max_length=50)
    exclude: tuple[str, ...] = Field(default=(), max_length=50)
    max_file_bytes: int = Field(default=1_048_576, ge=1024, le=MAX_INDEX_FILE_BYTES_CEILING)


class Limits(_Strict):
    max_files_changed: int = Field(default=50, ge=1, le=MAX_FILES_CHANGED_CEILING)
    max_diff_bytes: int = Field(default=1_048_576, ge=1024, le=MAX_DIFF_BYTES_CEILING)
    max_runtime_seconds: int = Field(default=3600, ge=60, le=MAX_RUNTIME_SECONDS_CEILING)


class RepositoryProfile(_Strict):
    schema_version: Literal[1]
    repository_key: str = Field(pattern=r"^[a-z][a-z0-9-]{1,62}$")
    languages: tuple[str, ...] = Field(default=(), max_length=20)
    frameworks: tuple[str, ...] = Field(default=(), max_length=20)
    toolchains: tuple[str, ...] = Field(default=(), max_length=10)
    capabilities: tuple[str, ...] = Field(default=(), max_length=10)
    command_policy: str = Field(max_length=40)
    commands: tuple[CommandSpec, ...] = Field(default=(), max_length=40)
    validation_policy: str = Field(max_length=40)
    indexing: Indexing = Field(default_factory=Indexing)
    limits: Limits = Field(default_factory=Limits)
    execution_tier: Literal["small", "medium", "large"] = "small"
