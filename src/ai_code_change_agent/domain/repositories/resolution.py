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
