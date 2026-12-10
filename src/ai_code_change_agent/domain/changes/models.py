"""Code change requests, attempts and hash-bound approvals. Pure Python, no framework imports.

Safety guarantees kept from the previous platform:
- one Jira Story is one request; duplicate deliveries never create another request or attempt;
- one non-terminal attempt per request at a time;
- status changes only through `CodeChangeAttempt.transition`;
- an approval binds a gate to the exact artifact hash; recording a different plan or manifest
  makes every earlier approval for that gate invalid (it no longer matches);
- the baseline commit is pinned once and never changes;
- `actor_verified` is true only when STS GetCallerIdentity supplied `caller_identity`.
  That records who ran the CLI. It does not authenticate the caller.
- when an `ApprovalAuthority` is configured, a row counts only if its HMAC seal matches.
  A table writer who does not hold the key cannot forge that seal.
"""

import re
import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from ai_code_change_agent.domain.changes.errors import (
    ApprovalRequiredError,
    ChangeValidationError,
    InvalidTransitionError,
    StaleApprovalError,
)
from ai_code_change_agent.domain.changes.states import TERMINAL, AttemptStatus, can_transition
from ai_code_change_agent.domain.repositories.target import RepositoryTarget

SHA256 = re.compile(r"[0-9a-f]{64}")
COMMIT_SHA = re.compile(r"[0-9a-f]{40}")
ACTOR = re.compile(r"[a-z]{2,16}:[A-Za-z0-9_.@-]{1,64}")
# STS Arn, or the explicit unverified identity recorded when STS is down in development/test.
CALLER_IDENTITY = re.compile(r"arn:[A-Za-z0-9:/=+\-_.@,]{1,2048}|unverified:[A-Za-z0-9_.@-]{1,64}")
AUTOMATIC_ACTOR = "policy:automatic"  # the automatic approval mode's decisions, never an operator
REASON_MAX = 500
# One line of printable text: no C0/C1 controls, no zero-width, bidi-override or isolate marks and
# no line or paragraph separators (they could reorder or hide text in a Jira comment).
_UNSAFE = r"\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2028\u2029\u2066-\u2069\ufeff"
REASON = re.compile(rf"[^{_UNSAFE}]{{1,{REASON_MAX}}}")
S = AttemptStatus


class TaskOption(StrEnum):
    """A Story's task option (the Jira options field, JIRA_OPTIONS_FIELD), as snapshotted on the
    attempt. Declaration order is the snapshot's canonical order."""

    SKIP_VALIDATION = "skip_validation"
    NO_NEW_TESTS = "no_new_tests"
    NO_NEW_TEST_FILES = "no_new_test_files"
    NO_TEST_FILE_CHANGES = "no_test_file_changes"


class ApprovalGate(StrEnum):
    PLAN = "PLAN"
    FINAL = "FINAL"


class ApprovalDecision(StrEnum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


@dataclass(frozen=True)
class Approval:
    attempt_id: uuid.UUID
    gate: ApprovalGate
    artifact_sha256: str
    decision: ApprovalDecision
    actor: str
    actor_verified: bool = False
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    decided_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    reason: str | None = None  # an operator's optional reason for a rejection (one line)
    caller_identity: str | None = None  # STS Arn, or unverified:<os user>; absent on old rows
    repository_id: uuid.UUID | None = None  # bound into the seal; absent on unsigned rows
    expires_at: datetime | None = None
    seal: str | None = None  # HMAC-SHA256 hex; absent when no signing key is configured

    def __post_init__(self) -> None:
        if not SHA256.fullmatch(self.artifact_sha256):
            raise ChangeValidationError("approval_hash_invalid")
        if not ACTOR.fullmatch(self.actor):
            raise ChangeValidationError("actor_invalid")
        if self.caller_identity is not None and not CALLER_IDENTITY.fullmatch(self.caller_identity):
            raise ChangeValidationError("caller_identity_invalid")
        if self.actor_verified and (
            self.caller_identity is None or not self.caller_identity.startswith("arn:")
        ):
            raise ChangeValidationError("actor_verified_without_arn")
        if self.reason is not None and (
            self.decision is not ApprovalDecision.REJECTED or not REASON.fullmatch(self.reason)
        ):
            raise ChangeValidationError("reason_invalid")
        if self.seal is not None and not SHA256.fullmatch(self.seal):
            raise ChangeValidationError("approval_seal_invalid")
        if self.expires_at is not None and (
            self.expires_at.tzinfo is None or self.expires_at.utcoffset() is None
        ):
            raise ChangeValidationError("approval_expiry_invalid")


@dataclass(frozen=True)
class CodeChangeRequest:
    id: uuid.UUID
    jira_issue_id: str
    jira_issue_key: str
    jira_project_key: str
    repository_id: uuid.UUID | None = None
    profile_version_id: uuid.UUID | None = None
    current_attempt_id: uuid.UUID | None = None
    status: str = "RECEIVED"  # projection of the current attempt
    # The live-resolved target (canonical identity, never a credential); None for
    # multi-repository parents (each child carries its own).
    target: RepositoryTarget | None = None
    # The repository resolution snapshot (domain/repositories/mapping.py), written once after the
    # live authorisation and never replaced.
    resolution: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class RepairEvidence:
    """Why a failed validation starts another implementation cycle (recorded with the
    VALIDATING -> IMPLEMENTING transition): the failure's fingerprint, the hash of the changeset
    that failed and a one-line note."""

    fingerprint: str
    changeset_sha256: str
    note: str

    def __post_init__(self) -> None:
        if not SHA256.fullmatch(self.fingerprint) or not SHA256.fullmatch(self.changeset_sha256):
            raise ChangeValidationError("repair_evidence_invalid")
        if not REASON.fullmatch(self.note):
            raise ChangeValidationError("repair_note_invalid")


@dataclass(frozen=True)
class CodeChangeAttempt:
    id: uuid.UUID
    request_id: uuid.UUID
    number: int
    repository_id: uuid.UUID
    profile_version_id: uuid.UUID
    status: AttemptStatus = S.PENDING
    base_commit_sha: str | None = None
    plan_ref: str | None = None
    plan_sha256: str | None = None
    manifest_ref: str | None = None
    manifest_sha256: str | None = None
    repair_count: int = 0
    failure_code: str | None = None
    row_version: int = 1
    target: RepositoryTarget | None = None  # copied from the request; never changes
    # Durable agent-loop counters (additive; absent on older items = 0 / None). Model and tool
    # calls are summed over every agent phase run of this attempt (planning, implementation and
    # repairs, a run a crash repeated included). The repair evidence is the last repair cycle's:
    # the failure fingerprint, the changeset it judged and the why-another-cycle note.
    model_call_count: int = 0
    tool_call_count: int = 0
    repair_fingerprint: str | None = None
    repair_changeset_sha256: str | None = None
    repair_note: str | None = None
    # Same-PR review revision (ADR-022; additive, absent on older items = None). A revision attempt
    # is a new attempt linked to the attempt that delivered the pull request; its baseline
    # (base_commit_sha) is that pull request's head at the time the revision started.
    parent_attempt_id: uuid.UUID | None = None
    revision_id: uuid.UUID | None = None
    revision_number: int | None = None
    # The draft pull request: recorded at delivery (`record_delivery`), and copied onto a
    # revision attempt when it starts (the pull request it may update; head = its baseline).
    pr_number: int | None = None
    pr_url: str | None = None
    pr_branch: str | None = None
    pr_head_sha: str | None = None
    # The Story's task options, snapshotted once before the first agent run (additive; None = not
    # recorded yet, also on older items; () = recorded, no option). Every later job reads this,
    # never Jira again; a new attempt (revision, retry) records its own.
    task_options: tuple[TaskOption, ...] | None = None

    @property
    def is_revision(self) -> bool:
        return self.revision_id is not None

    @property
    def terminal(self) -> bool:
        return self.status in TERMINAL

    def _artifact(self, gate: ApprovalGate) -> str | None:
        return self.plan_sha256 if gate is ApprovalGate.PLAN else self.manifest_sha256

    def valid_approval(self, gate: ApprovalGate, approvals: list[Approval]) -> Approval | None:
        """The latest decision for this gate on the *current* artifact, if it is an approval."""
        current = self._artifact(gate)
        matching = [
            a
            for a in approvals
            if a.attempt_id == self.id and a.gate is gate and a.artifact_sha256 == current
        ]
        if current is None or not matching:
            return None
        latest = max(matching, key=lambda a: a.decided_at)
        return latest if latest.decision is ApprovalDecision.APPROVED else None

    def transition(
        self,
        target: AttemptStatus,
        approvals: list[Approval] = (),  # type: ignore[assignment]
        *,
        max_repairs: int = 0,
        failure_code: str | None = None,
        repair: RepairEvidence | None = None,
    ) -> "CodeChangeAttempt":
        if not can_transition(self.status, target):
            raise InvalidTransitionError(f"{self.status.value}->{target.value}")
        repairs = self.repair_count
        if self.status is S.PREPARING and target is S.PLANNING and self.base_commit_sha is None:
            raise ChangeValidationError("baseline_not_pinned")
        if (
            self.status is S.PLANNING
            and target is S.AWAITING_PLAN_APPROVAL
            and not self.plan_sha256
        ):
            raise ChangeValidationError("plan_missing")
        if (
            target is S.IMPLEMENTING
            and self.status is S.AWAITING_PLAN_APPROVAL
            and self.valid_approval(ApprovalGate.PLAN, list(approvals)) is None
        ):
            raise ApprovalRequiredError("plan_approval_required")
        evidence = (
            self.repair_fingerprint,
            self.repair_changeset_sha256,
            self.repair_note,
        )
        if target is S.IMPLEMENTING and self.status is S.VALIDATING:
            if repairs >= max_repairs:
                raise InvalidTransitionError("repair_budget_exhausted")
            repairs += 1
            if repair is not None:
                evidence = (repair.fingerprint, repair.changeset_sha256, repair.note)
        if target is S.AWAITING_FINAL_APPROVAL and not self.manifest_sha256:
            raise ChangeValidationError("manifest_missing")
        if (
            target is S.DELIVERING
            and self.valid_approval(ApprovalGate.FINAL, list(approvals)) is None
        ):
            raise ApprovalRequiredError("final_approval_required")
        if target in (S.FAILED, S.BLOCKED) and not failure_code:
            raise ChangeValidationError("failure_code_required")
        return replace(
            self,
            status=target,
            repair_count=repairs,
            failure_code=failure_code if target in (S.FAILED, S.BLOCKED) else self.failure_code,
            repair_fingerprint=evidence[0],
            repair_changeset_sha256=evidence[1],
            repair_note=evidence[2],
            row_version=self.row_version + 1,
        )

    def record_usage(self, model_calls: int, tool_calls: int) -> "CodeChangeAttempt":
        """Add one agent phase run's model and tool calls to the durable counters."""
        if self.terminal:
            raise InvalidTransitionError("attempt_immutable")
        if model_calls < 0 or tool_calls < 0:
            raise ChangeValidationError("usage_invalid")
        return replace(
            self,
            model_call_count=self.model_call_count + model_calls,
            tool_call_count=self.tool_call_count + tool_calls,
            row_version=self.row_version + 1,
        )

    def record_task_options(self, options: Iterable[TaskOption]) -> "CodeChangeAttempt":
        """Snapshot the Story's task options, once. Recording the same set again is idempotent;
        a different set (a Jira edit after the snapshot) is refused."""
        if self.terminal:
            raise InvalidTransitionError("attempt_immutable")
        chosen = set()
        for option in options:
            try:
                chosen.add(TaskOption(option))
            except ValueError:
                raise ChangeValidationError("task_option_invalid") from None
        snapshot = tuple(o for o in TaskOption if o in chosen)
        if self.task_options is not None and self.task_options != snapshot:
            raise ChangeValidationError("task_options_already_recorded")
        return replace(self, task_options=snapshot, row_version=self.row_version + 1)

    def record_delivery(
        self, *, pr_number: int, pr_url: str, branch: str, head_sha: str
    ) -> "CodeChangeAttempt":
        """The durable pointer to the pull request this attempt delivered (its number, URL, branch
        and head commit). Only while delivering or reporting; a revision attempt may only record
        the pull request it was started for."""
        if self.status not in (S.DELIVERING, S.REPORTING):
            raise InvalidTransitionError("delivery_recorded_only_while_delivering")
        if isinstance(pr_number, bool) or not isinstance(pr_number, int) or pr_number < 1:
            raise ChangeValidationError("pull_request_number_invalid")
        if not COMMIT_SHA.fullmatch(head_sha) or not pr_url.startswith("https://") or not branch:
            raise ChangeValidationError("pull_request_pointer_invalid")
        if self.pr_number is not None and self.pr_number != pr_number:
            raise ChangeValidationError("pull_request_changed")
        if self.pr_branch is not None and self.pr_branch != branch:
            raise ChangeValidationError("pull_request_changed")
        return replace(
            self,
            pr_number=pr_number,
            pr_url=pr_url,
            pr_branch=branch,
            pr_head_sha=head_sha,
            row_version=self.row_version + 1,
        )

    def pin_baseline(self, commit_sha: str) -> "CodeChangeAttempt":
        if self.status is not S.PREPARING:
            raise InvalidTransitionError("baseline_pinned_only_while_preparing")
        if not COMMIT_SHA.fullmatch(commit_sha):
            raise ChangeValidationError("commit_sha_invalid")
        if self.base_commit_sha is not None and self.base_commit_sha != commit_sha:
            raise StaleApprovalError("baseline_already_pinned")  # never switches commits
        return replace(self, base_commit_sha=commit_sha, row_version=self.row_version + 1)

    def record_plan(self, ref: str, sha256: str) -> "CodeChangeAttempt":
        if self.status is not S.PLANNING:
            raise InvalidTransitionError("plan_recorded_only_while_planning")
        if not SHA256.fullmatch(sha256):
            raise ChangeValidationError("plan_hash_invalid")
        return replace(self, plan_ref=ref, plan_sha256=sha256, row_version=self.row_version + 1)

    def record_manifest(self, ref: str, sha256: str) -> "CodeChangeAttempt":
        if self.status is not S.VALIDATING:
            raise InvalidTransitionError("manifest_recorded_only_while_validating")
        if not SHA256.fullmatch(sha256):
            raise ChangeValidationError("manifest_hash_invalid")
        return replace(
            self, manifest_ref=ref, manifest_sha256=sha256, row_version=self.row_version + 1
        )

    def decide(
        self,
        gate: ApprovalGate,
        artifact_sha256: str,
        decision: ApprovalDecision,
        actor: str,
        *,
        reason: str | None = None,
        caller_identity: str | None = None,
        actor_verified: bool = False,
    ) -> Approval:
        """An operator decision. Only for the gate the attempt is waiting at and only for the
        artifact it currently holds: a decision about any other hash is refused as stale."""
        waiting = (
            S.AWAITING_PLAN_APPROVAL if gate is ApprovalGate.PLAN else S.AWAITING_FINAL_APPROVAL
        )
        if self.status is not waiting:
            raise InvalidTransitionError("not_awaiting_this_approval")
        if artifact_sha256 != self._artifact(gate):
            raise StaleApprovalError("artifact_changed")
        return Approval(
            self.id,
            gate,
            artifact_sha256,
            decision,
            actor,
            actor_verified=actor_verified,
            reason=reason,
            caller_identity=caller_identity,
        )
