"""Validation report: the engine's decision and the evidence behind it."""

import base64
from enum import StrEnum
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ai_code_change_agent.application.artifacts.redaction import storable_text
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange


class CheckKind(StrEnum):
    CHANGESET_PRESENT = "changeset_present"
    PATH_SAFETY = "path_safety"
    PROTECTED_PATHS = "protected_paths"
    TEST_HARNESS = "test_harness"
    PLAN_SCOPE = "plan_scope"
    CHANGE_LIMITS = "change_limits"
    SECRETS = "secrets"
    REBUILD_INTEGRITY = "rebuild_integrity"
    REQUIRED_TESTS = "required_tests"
    COMMANDS = "commands"
    ACCEPTANCE_EVIDENCE = "acceptance_evidence"  # informational


class CheckStatus(StrEnum):
    """PASSED: proven. FAILED: the change is wrong (actionable, repair eligible). BLOCKED: the check
    could not be completed (environment, runtime, policy, dependency, configuration): no verdict on
    the change, never repaired, never delivered. SKIPPED: not run, with a reason. INFO: evidence
    only (never mandatory)."""

    PASSED = "PASSED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    SKIPPED = "SKIPPED"
    INFO = "INFO"


class Decision(StrEnum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"


DETAIL_MAX = 500
OUTPUT_TAIL_MAX = 8000
REASON_CODE_PATTERN = r"^[a-z][a-z0-9_]*$"


def _reason_code() -> Any:
    """A fixed, lower-case code (validation, runtime, policy or workspace): never free text."""
    return Field(default=None, min_length=1, max_length=64, pattern=REASON_CODE_PATTERN)


class CheckRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: CheckKind
    status: CheckStatus
    detail: str | None = Field(default=None, max_length=DETAIL_MAX)
    mandatory: bool = True
    # Why the check is BLOCKED (required), SKIPPED or FAILED. Absent from reports stored before it.
    reason_code: str | None = _reason_code()

    @field_validator("detail", mode="before")
    @classmethod
    def _storable_detail(cls, value: Any) -> Any:
        """Bounded and redacted, so a stored report always loads again (never rejected)."""
        return storable_text(value, DETAIL_MAX, keep="head") if isinstance(value, str) else value

    @model_validator(mode="after")
    def _reason_required(self) -> Self:
        if self.status is CheckStatus.BLOCKED and self.reason_code is None:
            raise ValueError("a BLOCKED check needs a reason_code")
        if self.status is CheckStatus.SKIPPED and not (self.reason_code or self.detail):
            raise ValueError("a SKIPPED check needs a reason_code or a detail")
        return self


class CommandRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    command_id: str
    kind: str
    status: str  # execution status: PASSED / FAILED / TIMED_OUT / BLOCKED / ERROR
    exit_code: int | None
    duration_ms: int
    output_tail: str = Field(default="", max_length=OUTPUT_TAIL_MAX)
    # Fixed runtime code when the command did not run to completion (container_start_failed,
    # command_not_found, command_timeout...). Absent from reports stored before it existed.
    reason: str | None = Field(default=None, max_length=64)
    # The validation outcome of this result (validation/classification.py) and its reason code.
    # Absent from reports stored before them: such a record is judged by `status` alone.
    outcome: CheckStatus | None = None
    reason_code: str | None = _reason_code()
    # The single "actionable and repair eligible" flag: True exactly when the outcome is FAILED.
    repair_eligible: bool | None = None
    required: bool = True

    @model_validator(mode="after")
    def _consistent_outcome(self) -> Self:
        if self.outcome is CheckStatus.INFO:
            raise ValueError("INFO is not a command outcome")
        if self.outcome is CheckStatus.BLOCKED and self.reason_code is None:
            raise ValueError("a BLOCKED command needs a reason_code")
        if self.repair_eligible is not None and self.repair_eligible != (
            self.outcome is CheckStatus.FAILED
        ):
            raise ValueError("only a FAILED outcome is repair eligible")
        return self


class ChangedFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str
    operation: str
    size: int
    sha256: str | None


class ChangesetFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str
    operation: ChangeOp
    content_b64: str | None = None


class ChangesetDocument(BaseModel):
    """What the implementation phase changed, as extracted by the platform (never by the agent)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    base_commit_sha: str
    files: list[ChangesetFile]

    @classmethod
    def of(cls, base_commit_sha: str, changes: tuple[FileChange, ...]) -> "ChangesetDocument":
        return cls(
            base_commit_sha=base_commit_sha,
            files=[
                ChangesetFile(
                    path=c.path,
                    operation=c.op,
                    content_b64=None
                    if c.content is None
                    else base64.b64encode(c.content).decode("ascii"),
                )
                for c in changes
            ],
        )

    def changes(self) -> tuple[FileChange, ...]:
        return tuple(
            FileChange(
                f.path,
                f.operation,
                None if f.content_b64 is None else base64.b64decode(f.content_b64),
            )
            for f in self.files
        )


class ValidationReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    decision: Decision
    base_commit_sha: str
    validation_policy: str
    changeset_sha256: str
    changed_files: list[ChangedFile]
    checks: list[CheckRecord]
    commands: list[CommandRecord]
    reasons: list[str] = Field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.decision is Decision.PASSED

    def feedback(self) -> str:
        """Text for a bounded repair attempt: failed checks and command output tails only."""
        lines = [
            f"{c.kind.value}: {c.detail or c.status.value}"
            for c in self.checks
            if c.status is CheckStatus.FAILED
        ]
        for cmd in self.commands:
            if cmd.status != "PASSED":
                lines.append(f"command {cmd.command_id} ({cmd.status}):\n{cmd.output_tail[-3000:]}")
        return "\n".join(lines)
