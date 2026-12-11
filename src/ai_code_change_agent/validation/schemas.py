"""Validation report: the engine's decision and the evidence behind it."""

import base64
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ai_code_change_agent.application.artifacts.redaction import storable_text
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.domain.dependencies.policy import Unobtainable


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
    # added lines that can manipulate pytest's results or the platform's capture (R5)
    TEST_EVIDENCE_INTEGRITY = "test_evidence_integrity"
    # a changed source file is imported by a passing test, and its technology can be validated
    SOURCE_COVERAGE = "source_coverage"
    # the Story's test-file task options (Jira), when it has one: a static, repairable rule
    TASK_OPTIONS = "task_options"  # no test file touched (a Story without "Add tests")
    SYNTAX = "syntax"  # the changed source files compile (a Story without "Add tests")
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
    """NOT_VALIDATED: the Story did not ask for tests; the changed files compile, every static
    check passed and no test ran. Never a pass: `ValidationReport.passed` is False for it, and
    only the explicit no-tests branch of delivery eligibility can deliver it."""

    PASSED = "PASSED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    NOT_VALIDATED = "NOT_VALIDATED"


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
    # Why the check is BLOCKED (required), SKIPPED or FAILED.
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


EVIDENCE_SCHEMA_VERSION: Literal[1] = 1
# The report-level evidence version: a report without it (0) is never deliverable
# (validation/eligibility).
REPORT_EVIDENCE_VERSION = 1
SAMPLE_MAX = 5
SAMPLE_CHARS = 200
_COUNT = Field(ge=0, le=10_000_000)


class RunnerCounts(BaseModel):
    """What pytest reported from inside the run (through the platform plugin): self-reported by
    the process under test, never stronger than an honest run (docs/SECURITY.md)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    exitstatus: int | None
    collected: int = _COUNT
    passed: int = _COUNT
    failed: int = _COUNT
    errors: int = _COUNT
    skipped: int = _COUNT
    xfailed: int = _COUNT
    xpassed: int = _COUNT
    not_run: int = _COUNT
    deselected: int = _COUNT
    session_complete: bool
    interrupted: bool
    stopped_early: bool = False


class ChangesetTests(BaseModel):
    """The change's own tests (R4): counts only, plus a few redacted node ids that did not pass."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    # baseline: new ids found against a collect-only run of the baseline tree; created_files: only
    # created test files; unavailable: baseline collection failed; not_required: no test file
    attribution: Literal["baseline", "created_files", "unavailable", "not_required"]
    test_files_created: int = _COUNT
    test_files_modified: int = _COUNT
    test_files_deleted: int = _COUNT
    introduced: int = _COUNT
    introduced_passed: int = _COUNT
    removed: int = _COUNT
    not_passed_samples: list[str] = Field(default_factory=list, max_length=SAMPLE_MAX)

    @field_validator("not_passed_samples", mode="before")
    @classmethod
    def _storable_samples(cls, value: Any) -> Any:
        if isinstance(value, list):
            return [
                storable_text(v, SAMPLE_CHARS, keep="head") if isinstance(v, str) else v
                for v in value[:SAMPLE_MAX]
            ]
        return value


class EvidenceBinding(BaseModel):
    """Worker-side facts that bind one captured result to one execution."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    job_id: str | None = Field(default=None, max_length=64)
    attempt_id: str = Field(max_length=64)
    command_id: str = Field(max_length=64)
    execution_id: str | None = Field(default=None, max_length=64)
    argv_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    changeset_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    started_at: datetime
    ended_at: datetime


class ResultEvidence(BaseModel):
    """Platform-captured evidence of one test command (docs/architecture/LLD.md, "Platform test
    result capture"). Process facts come from the kernel through Docker; runner facts from the
    platform pytest plugin inside the run (attestation "in_process"); the verification is the
    worker's own."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = EVIDENCE_SCHEMA_VERSION
    exit_code: int | None
    process_status: str = Field(max_length=16)
    timed_out: bool
    output_truncated: bool
    runner: RunnerCounts | None = None
    # verified: exit 0 and complete, consistent platform evidence; rejected: a valid frame that
    # proves no pass (reason_code); missing / invalid: no usable frame; not_evaluated: the process
    # did not exit 0, so the exit-code classifier decided; unsupported: not a pytest command
    verification: Literal[
        "verified", "rejected", "missing", "invalid", "not_evaluated", "unsupported"
    ]
    reason_code: str | None = Field(default=None, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    detail: str | None = Field(default=None, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    attestation: Literal["in_process"] | None = None
    frame_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    binding: EvidenceBinding
    changeset_tests: ChangesetTests | None = None

    @model_validator(mode="after")
    def _verified_needs_evidence(self) -> Self:
        if self.verification == "verified" and not (
            self.attestation == "in_process"
            and self.runner is not None
            and self.frame_sha256 is not None
            and self.exit_code == 0
        ):
            raise ValueError("verified evidence needs a frame, runner facts and exit 0")
        return self

    @property
    def verified(self) -> bool:
        return self.verification == "verified"


class CommandRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    command_id: str
    kind: str
    status: str  # execution status: PASSED / FAILED / TIMED_OUT / BLOCKED / ERROR
    exit_code: int | None
    duration_ms: int
    output_tail: str = Field(default="", max_length=OUTPUT_TAIL_MAX)
    # Fixed runtime code when the command did not run to completion (container_start_failed,
    # command_not_found, command_timeout...).
    reason: str | None = Field(default=None, max_length=64)
    # The validation outcome of this result (validation/classification.py) and its reason code.
    outcome: CheckStatus
    reason_code: str | None = _reason_code()
    # The single "actionable and repair eligible" flag: True exactly when the outcome is FAILED.
    repair_eligible: bool | None = None
    required: bool = True
    # Platform-captured test evidence (test commands only). A test record without it is never
    # deliverable.
    evidence: ResultEvidence | None = None
    output_truncated: bool = False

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
    # 0 = no platform-captured test evidence: never deliverable
    evidence_version: int = Field(default=0, ge=0, le=100)
    # The attempt's task-option snapshot (TaskOption values) the report was judged with, and the
    # attempt it was written for.
    task_options: list[str] = Field(default_factory=list, max_length=8)
    attempt_id: str | None = Field(default=None, max_length=64)
    # "Add tests", but the repository's packages cannot be obtained: the tests were not run
    unobtainable: Unobtainable | None = None

    @property
    def passed(self) -> bool:
        return self.decision is Decision.PASSED

    @property
    def tests_not_run(self) -> bool:
        """No test ran: the Story did not ask for tests, or its packages cannot be obtained
        (`unobtainable`). Never a pass."""
        return self.decision is Decision.NOT_VALIDATED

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
