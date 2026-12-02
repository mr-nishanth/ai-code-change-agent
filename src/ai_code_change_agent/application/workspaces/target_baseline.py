"""Baselines of the attempt's repository, read through the provider's verified baseline reader.

The repository is the authorised target stored on the attempt at intake (`RepositoryTarget`:
provider, numeric id, canonical owner/name, default branch; never taken from a Story or a model
after intake). An attempt without a stored target fails closed (`repository_target_missing`).
The baseline is read at the exact commit the attempt pinned, and the reader re-checks access live,
by the provider's immutable id, at the start of every pin and read (a revoked grant, a changed id,
a rename or an archived repository stops the step). There is no fallback to another repository.
"""

import uuid
from collections.abc import AsyncIterator

from ai_code_change_agent.application.git_providers.baseline import (
    BaselineReaders,
    ProviderRepository,
    RepositoryBaselineReader,
    VerifiedBaseline,
)
from ai_code_change_agent.application.workspaces.errors import BaselineError
from ai_code_change_agent.application.workspaces.models import BaselineFile
from ai_code_change_agent.application.workspaces.ports import BaselineSource
from ai_code_change_agent.domain.repositories.target import RepositoryTarget


class VerifiedBaselineSource:
    """A BaselineSource over an already verified, immutable set of files."""

    def __init__(self, baseline: VerifiedBaseline) -> None:
        self.baseline = baseline

    async def files(self) -> AsyncIterator[BaselineFile]:
        for f in self.baseline.files:
            yield f


class TargetBaselineProvider:
    def __init__(self, readers: BaselineReaders) -> None:
        self._readers = readers

    def _target(
        self, repository_id: uuid.UUID, target: RepositoryTarget | None
    ) -> tuple[RepositoryBaselineReader, ProviderRepository]:
        if target is None:
            raise BaselineError("repository_target_missing")
        # Its derived id must be the attempt's repository id (keys, seals and workspaces are bound
        # to it).
        if target.repository_id != repository_id:
            raise BaselineError("target_identity_invalid")
        reader = self._readers.get(target.provider)
        if reader is None:
            raise BaselineError("baseline_provider_unavailable")  # no fallback to another
        return reader, ProviderRepository(
            git_provider=target.provider,
            provider_repository_id=target.provider_repository_id,
            owner=target.owner,
            name=target.name,
            default_branch=target.default_branch,
        )

    async def pin(
        self,
        *,
        repository_id: uuid.UUID,
        profile_version_id: uuid.UUID,
        target: RepositoryTarget | None = None,
    ) -> str:
        reader, repository = self._target(repository_id, target)
        return await reader.pin(repository)

    async def read(
        self,
        *,
        repository_id: uuid.UUID,
        profile_version_id: uuid.UUID,
        base_commit_sha: str,
        target: RepositoryTarget | None = None,
    ) -> VerifiedBaseline:
        reader, repository = self._target(repository_id, target)
        baseline = await reader.read(repository, base_commit_sha)
        if baseline.commit_sha != base_commit_sha:
            raise BaselineError("baseline_mismatch")  # a reader must never switch commits
        return baseline

    async def baseline_for(
        self,
        *,
        repository_id: uuid.UUID,
        profile_version_id: uuid.UUID,
        base_commit_sha: str,
        target: RepositoryTarget | None = None,
    ) -> BaselineSource:
        return VerifiedBaselineSource(
            await self.read(
                repository_id=repository_id,
                profile_version_id=profile_version_id,
                base_commit_sha=base_commit_sha,
                target=target,
            )
        )
