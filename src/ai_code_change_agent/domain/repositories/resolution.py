"""Typed outcomes of deterministic repository resolution.

The live resolver (application/repositories/live_resolver.py: the Story's `owner/repo` reference
plus a live check with the access token) returns them for single- and multi-repository Stories.
It fills `code` (a fixed failure code), `retryable`, `advice` and, when resolved, `target`.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from ai_code_change_agent.domain.repositories.target import RepositoryTarget


class ResolutionOutcome(StrEnum):
    RESOLVED = "RESOLVED"
    MISSING_REFERENCE = "MISSING_REFERENCE"
    AMBIGUOUS_REFERENCE = "AMBIGUOUS_REFERENCE"
    REFERENCE_INVALID = "REFERENCE_INVALID"
    ACCESS_REFUSED = "ACCESS_REFUSED"  # the provider refused the token or the repository
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"  # rate limit, outage, timeout: retryable
    PROFILE_UNSUPPORTED = "PROFILE_UNSUPPORTED"  # archived, or not a Python repository


class FollowUp(StrEnum):
    NONE = "NONE"
    CLARIFICATION = "CLARIFICATION"
    OPERATIONS_REVIEW = "OPERATIONS_REVIEW"


FOLLOW_UP: dict[ResolutionOutcome, FollowUp] = {
    ResolutionOutcome.RESOLVED: FollowUp.NONE,
    ResolutionOutcome.MISSING_REFERENCE: FollowUp.CLARIFICATION,
    ResolutionOutcome.AMBIGUOUS_REFERENCE: FollowUp.CLARIFICATION,
    ResolutionOutcome.REFERENCE_INVALID: FollowUp.CLARIFICATION,
    ResolutionOutcome.ACCESS_REFUSED: FollowUp.OPERATIONS_REVIEW,
    ResolutionOutcome.PROVIDER_UNAVAILABLE: FollowUp.NONE,
    ResolutionOutcome.PROFILE_UNSUPPORTED: FollowUp.CLARIFICATION,
}


@dataclass(frozen=True)
class ResolutionRequest:
    """Untrusted inputs from a Jira Story: the project and the configured reference value(s)."""

    issue_key: str
    project_key: str
    references: tuple[str, ...] = ()


PULL_REQUESTS_NOT_OBSERVABLE = "not_observable_before_write"


@dataclass(frozen=True)
class RepositoryVerification:
    """The safe record of one repository's preflight (never a token, a header or a body): which
    owner's credential was used, whether the repository is visible to it and the read/write
    permissions the Git host reports. A token's pull-request grant cannot be read without a
    write, so it is never claimed (ADR-019: write access is never probed); it is re-checked live
    just before the pull request is created."""

    repository: str  # owner/name as selected (canonical once visible)
    owner: str
    owner_access: str  # the owner's credential: "configured", "missing" or "invalid"
    visible: bool
    pull: bool | None = None
    push: bool | None = None
    pull_requests: str = PULL_REQUESTS_NOT_OBSERVABLE
    code: str = ""  # the failure code, or "" when the repository passed

    def as_dict(self) -> dict[str, object]:
        return {
            "repository": self.repository,
            "owner": self.owner,
            "owner_access": self.owner_access,
            "visible": self.visible,
            "pull": self.pull,
            "push": self.push,
            "pull_requests": self.pull_requests,
            "code": self.code,
        }


@dataclass(frozen=True)
class ResolutionResult:
    outcome: ResolutionOutcome
    detail: str
    repository_id: uuid.UUID | None = None
    repository_key: str | None = None
    profile_version_id: uuid.UUID | None = None
    profile_version: int | None = None
    profile_sha256: str | None = None
    # never a token or a provider response body
    target: RepositoryTarget | None = None
    code: str | None = None  # the fixed failure code of an unresolved result
    retryable: bool = False
    retry_after_seconds: float | None = None
    advice: str | None = None  # what to fix, for the Jira report
    reset_at: datetime | None = None  # when a provider rate limit resets (UTC), if known
    verification: RepositoryVerification | None = None  # the per-repository preflight record

    @property
    def failure_code(self) -> str:
        """The fixed code of an unresolved result (else `repository_<outcome>`)."""
        return self.code or f"repository_{self.outcome.value.lower()}"

    @property
    def resolved(self) -> bool:
        return self.outcome is ResolutionOutcome.RESOLVED

    @property
    def follow_up(self) -> FollowUp:
        return FOLLOW_UP[self.outcome]
