"""The authorised target repository of a Story: the canonical identity the Git host returned.

Stored on the request and on every attempt (never the access token). A retried intake reuses it
and re-checks it live; later steps read it instead of a registry row. `repository_id` is derived
deterministically from the provider's own numeric id, so the existing UUID-keyed records (the
active-attempt guard, the approval seal, workspace labels, the usage ledger) keep working without
a registry, and a rename or transfer of the repository keeps the same id.
"""

import re
import uuid
from dataclasses import dataclass
from datetime import datetime

from ai_code_change_agent.domain.repositories.selection import valid_name, valid_owner

# Fixed namespace of every derived repository id (never change it: stored ids depend on it).
REPOSITORY_ID_NAMESPACE = uuid.UUID("5d0f3c2e-8a4b-5c1e-9f3a-6b7d2e4c1a90")
_PROVIDER = re.compile(r"[a-z][a-z0-9-]{0,19}")
_PROVIDER_ID = re.compile(r"[1-9][0-9]{0,19}")
_BRANCH = re.compile(r"[^\x00-\x20\x7f~^:?*\[\\]{1,255}")


def valid_default_branch(branch: str) -> bool:
    """A git-ref-safe branch name (git check-ref-format rules that matter for a URL or refspec)."""
    return (
        _BRANCH.fullmatch(branch) is not None
        and not branch.startswith(("-", "/", "."))
        and not branch.endswith(("/", ".", ".lock"))
        and ".." not in branch
        and "@{" not in branch
        and "//" not in branch
        and "/." not in branch
        and ".lock/" not in branch
        and branch != "@"
    )


def repository_uuid(provider: str, provider_repository_id: str) -> uuid.UUID:
    """uuid5(fixed namespace, "<provider>:<provider repository id>")."""
    return uuid.uuid5(REPOSITORY_ID_NAMESPACE, f"{provider}:{provider_repository_id}")


@dataclass(frozen=True)
class RepositoryTarget:
    provider: str  # the provider key of the adapter that verified it
    owner: str  # canonical casing, as the provider returned it
    name: str
    provider_repository_id: str  # the provider's immutable numeric id
    default_branch: str
    resolved_at: datetime  # when the live check authorised it (timezone-aware)

    def __post_init__(self) -> None:
        if not (
            _PROVIDER.fullmatch(self.provider)
            and valid_owner(self.owner)
            and valid_name(self.name)
            and _PROVIDER_ID.fullmatch(self.provider_repository_id)
            and valid_default_branch(self.default_branch)
            and self.resolved_at.utcoffset() is not None
        ):
            raise ValueError("repository_target_invalid")

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"

    @property
    def repository_id(self) -> uuid.UUID:
        return repository_uuid(self.provider, self.provider_repository_id)

    def same_repository(self, other: "RepositoryTarget") -> bool:
        """The provider's immutable id decides, never the (renameable) owner/name."""
        return (self.provider, self.provider_repository_id) == (
            other.provider,
            other.provider_repository_id,
        )
