"""The repository profile an attempt runs with: the built-in default profile, by its version id.

There is no other profile source. The id is derived from the built-in document's content, so an
attempt that stored the id of an earlier default fails closed instead of silently switching."""

import uuid
from dataclasses import dataclass

from ai_code_change_agent.application.errors import WorkflowPreconditionError
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.domain.repositories.templates import (
    BUILTIN_PROFILE_SHA256,
    BUILTIN_PROFILE_VERSION,
    BUILTIN_PROFILE_VERSION_ID,
    builtin_profile,
)


@dataclass(frozen=True)
class LoadedProfile:
    version_id: uuid.UUID
    version: int
    sha256: str
    profile: RepositoryProfile


class ProfileReader:
    async def get(self, version_id: uuid.UUID) -> LoadedProfile:
        if version_id != BUILTIN_PROFILE_VERSION_ID:
            # an id this build does not know: a request stored by an earlier release, or a
            # built-in profile that changed since
            raise WorkflowPreconditionError("profile_version_unknown_rerun_the_story")
        return LoadedProfile(
            version_id, BUILTIN_PROFILE_VERSION, BUILTIN_PROFILE_SHA256, builtin_profile()
        )
