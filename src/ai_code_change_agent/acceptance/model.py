"""Gate results and the technical acceptance decision."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

POLICY_VERSION = "s2128-1"
COVERAGE_MIN = 90.0
LOCAL_ENDPOINT = "http://127.0.0.1:4566"
LOCAL_ACCOUNT = "000000000000"
TechnicalAcceptance = Literal["APPROVED", "BLOCKED", "INCOMPLETE"]


class GateStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    PASSED = "PASSED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class AcceptanceError(Exception):
    """The acceptance command cannot start, or a catalog command is refused."""


class AcceptanceCommandError(AcceptanceError):
    """An argv is outside the local acceptance catalog."""


@dataclass(frozen=True)
class GateSpec:
    gate_id: str
    name: str
    mandatory: bool
    kind: Literal["safety", "junit", "commands", "coverage"]
    expected: str
    selectors: tuple[str, ...] = ()
    commands: tuple[tuple[str, ...], ...] = ()
    entire_suite: bool = False

    @property
    def command_text(self) -> str:
        if self.commands:
            return " && ".join(" ".join(part) for part in self.commands)
        if self.entire_suite:
            return "uv run pytest"
        if self.selectors:
            return "pytest " + " ".join(self.selectors)
        return self.kind


@dataclass(frozen=True)
class GateResult:
    gate_id: str
    name: str
    mandatory: bool
    command: str
    expected: str
    actual: str
    status: GateStatus
    evidence: str
    duration_s: float
    failure_reason: str | None


@dataclass(frozen=True)
class GitInfo:
    branch: str
    commit: str
    porcelain: str
    primary_worktree: Path


@dataclass(frozen=True)
class CommandResult:
    argv: tuple[str, ...]
    exit_code: int
    duration_s: float
    stdout: str
    stderr: str
