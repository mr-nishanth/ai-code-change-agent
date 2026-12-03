"""Minimum provider contract: the live repository check that authorises a Story's target at run
time.

Deliberately absent: clone, branch, commit, push and pull-request operations.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class ProviderRepositoryState:
    """What the provider says, right now and with the owner's own credential, about one
    repository. Never carries the token or the raw response."""

    provider: str  # the adapter's provider key
    provider_repository_id: str
    owner: str  # canonical casing
    name: str
    default_branch: str
    archived: bool  # archived: read-only, never a target
    primary_language: str | None  # None when the provider reports none (e.g. an empty repo)
    disabled: bool = False  # disabled by the provider: never a target
    fork: bool = False  # a fork is its own repository: the target is the fork, never its source
    # GET /repos `permissions` (the token owner's role on the repository; GitHub exposes no
    # fine-grained token grant here). None when the provider did not say.
    pull: bool | None = None
    push: bool | None = None
    # None when the provider did not say: treated as public (the grant is then proven separately)
    private: bool | None = None


class RepositoryAccessError(Exception):
    """A fixed, provider-specific failure code of the live check; `retryable` for a rate limit or
    an outage (the job is retried), never for a refusal. `advice` tells a person what to fix. The
    message is the code only: never a token, a header or a response body."""

    def __init__(
        self,
        code: str,
        *,
        retryable: bool = False,
        retry_after_seconds: float | None = None,
        advice: str = "",
        reset_at: datetime | None = None,
        hint: str = "",
    ) -> None:
        super().__init__(code)
        self.code = code
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds
        self.advice = advice
        self.reset_at = reset_at  # when a rate limit resets (UTC), for the Jira report
        self.hint = hint  # a short, validated detail (e.g. a repository's new owner/name)


class RepositoryAccess(Protocol):
    async def read_repository(self, *, owner: str, name: str) -> ProviderRepositoryState:
        """Read the repository with its owner's credential, or raise RepositoryAccessError (an
        owner without a credential fails before any request)."""
        ...
