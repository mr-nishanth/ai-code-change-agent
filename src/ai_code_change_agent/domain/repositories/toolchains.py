"""The one rule that selects a profile's execution toolchain (prepare, the sandbox, dependency
handling and the validation engine all use it)."""

from collections.abc import Collection

from ai_code_change_agent.domain.repositories.profile import RepositoryProfile


def single_toolchain(profile: RepositoryProfile, registered: Collection[str]) -> str | None:
    """The profile's toolchain when it names exactly one and that one is registered; else None
    (no toolchain, several, or one without an execution adapter: never a silent default)."""
    if len(profile.toolchains) != 1 or profile.toolchains[0] not in registered:
        return None
    return profile.toolchains[0]
