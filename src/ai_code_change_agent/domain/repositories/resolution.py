"""Typed outcomes of deterministic repository resolution.

Two resolvers implement the same port (`resolve(ResolutionRequest) -> ResolutionResult`): the
legacy registry resolver (operator CLI and multi-repository children) and the live resolver that
the single-repository intake uses (Story reference + a live check of the access token). The live
resolver fills `code` (a fixed failure code), `retryable`, `advice` and, when resolved, `target`.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from ai_code_change_agent.domain.repositories.target import RepositoryTarget


class ResolutionOutcome(StrEnum):
    RESOLVED = "RESOLVED"
    MISSING_REFERENCE = "MISSING_REFERENCE"
    UNKNOWN_REPOSITORY = "UNKNOWN_REPOSITORY"
    AMBIGUOUS_REFERENCE = "AMBIGUOUS_REFERENCE"
    DISABLED_REPOSITORY = "DISABLED_REPOSITORY"
    PROJECT_NOT_AUTHORISED = "PROJECT_NOT_AUTHORISED"
    PROFILE_MISSING = "PROFILE_MISSING"
    PROFILE_INVALID = "PROFILE_INVALID"
    # live resolution only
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
    ResolutionOutcome.UNKNOWN_REPOSITORY: FollowUp.CLARIFICATION,
    ResolutionOutcome.AMBIGUOUS_REFERENCE: FollowUp.CLARIFICATION,
    ResolutionOutcome.DISABLED_REPOSITORY: FollowUp.OPERATIONS_REVIEW,
    ResolutionOutcome.PROJECT_NOT_AUTHORISED: FollowUp.OPERATIONS_REVIEW,
    ResolutionOutcome.PROFILE_MISSING: FollowUp.OPERATIONS_REVIEW,
    ResolutionOutcome.PROFILE_INVALID: FollowUp.OPERATIONS_REVIEW,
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
    # live resolution only (never a token or a provider response body)
    target: RepositoryTarget | None = None
    code: str | None = None  # the fixed failure code; None for the legacy registry outcomes
    retryable: bool = False
    retry_after_seconds: float | None = None
    advice: str | None = None  # what to fix, for the Jira report
    reset_at: datetime | None = None  # when a provider rate limit resets (UTC), if known

    @property
    def failure_code(self) -> str:
        """The fixed code of an unresolved result (legacy outcomes keep `repository_<outcome>`)."""
        return self.code or f"repository_{self.outcome.value.lower()}"

    @property
    def resolved(self) -> bool:
        return self.outcome is ResolutionOutcome.RESOLVED

    @property
    def follow_up(self) -> FollowUp:
        return FOLLOW_UP[self.outcome]
