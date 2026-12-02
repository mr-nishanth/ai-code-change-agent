"""Minimum provider contracts: describing a repository for the registry (operator CLI) and the
live repository check that authorises a Story's target at run time.

Deliberately absent: clone, branch, commit, push and pull-request operations.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class ProviderRepositoryInfo:
    provider_repository_id: str
    owner: str
    name: str
    default_branch: str


class GitProviderClient(Protocol):
    async def describe_repository(
        self, *, owner: str, name: str, access_reference: str
    ) -> ProviderRepositoryInfo:
        """Return the provider's own identity for the repository."""
        ...


@dataclass(frozen=True)
class ProviderRepositoryState:
    """What the provider says, right now and with the worker's own access token, about one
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
        """Read the repository with the worker's token, or raise RepositoryAccessError."""
        ...


class GitProviderRegistry:
    """Maps an opaque provider key to its adapter. Built in the composition root."""

    def __init__(self, clients: dict[str, GitProviderClient] | None = None) -> None:
        self._clients = dict(clients or {})

    def register(self, key: str, client: GitProviderClient) -> None:
        self._clients[key] = client

    def get(self, key: str) -> GitProviderClient | None:
        return self._clients.get(key)

    @property
    def keys(self) -> tuple[str, ...]:
        return tuple(sorted(self._clients))
