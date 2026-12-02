"""Operator guidance for an unresolved repository.

`live_guidance` is the guidance for the live PAT resolution the worker and `make run-story` use:
one fixed fix per failure code (add the `Repository: owner/repo` line, grant the repository to the
token's selected repositories, check GITHUB_PAT_TOKEN). It is pure text from fixed codes; it never
authorises anything and never uses Story text.
"""

from ai_code_change_agent.domain.repositories.resolution import ResolutionResult
from ai_code_change_agent.domain.repositories.selection import (
    REPOSITORY_IDENTITY_CHANGED,
    REPOSITORY_PROFILE_UNSUPPORTED,
    REPOSITORY_REFERENCE_INVALID,
    REPOSITORY_SELECTION_AMBIGUOUS,
    REPOSITORY_SELECTION_REQUIRED,
)

_GRANT = (
    "Add the repository to the token's 'Only select repositories' list (git host: Settings > "
    "Developer settings > Fine-grained tokens), with Metadata read, Contents read and write and "
    "Pull requests read and write; an organisation may also need to approve the token."
)
_LIVE_FIX: dict[str, tuple[str, ...]] = {
    REPOSITORY_SELECTION_REQUIRED: (
        "Add the line 'Repository: owner/repo' (for example 'Repository: acme/shop-service') to "
        "the Story description.",
    ),
    REPOSITORY_SELECTION_AMBIGUOUS: (
        "The Story names more than one repository; keep exactly one 'Repository: owner/repo' line "
        "(and make the repository field, if configured, name the same repository).",
    ),
    REPOSITORY_REFERENCE_INVALID: (
        "Write the repository as 'Repository: owner/repo': owner and name only, no URL, no clone "
        "or SSH address, no '.git' suffix, no spaces.",
    ),
    "github_authentication_failed": (
        "The git host rejected the access token, or none is set. Check GITHUB_PAT_TOKEN in .env "
        "(expired, revoked or mistyped?) and issue a new fine-grained token if needed.",
    ),
    "github_access_denied": (
        "The git host refused access to this repository.",
        _GRANT,
    ),
    "github_repository_inaccessible": (
        "The repository does not exist under this name or is not granted to the token. Check the "
        "'Repository: owner/repo' line, then:",
        _GRANT,
    ),
    "github_rate_limited": ("The git host's rate limit was reached; wait a little and run again.",),
    "github_unavailable": ("The git host could not be reached; check the network and run again.",),
    REPOSITORY_PROFILE_UNSUPPORTED: (
        "ACCA supports active (not archived) Python repositories only; name another repository.",
    ),
    REPOSITORY_IDENTITY_CHANGED: ("The name now points to another repository; file a new Story.",),
}


def live_guidance(result: ResolutionResult) -> list[str]:
    """What to fix for a failed live resolution, from its fixed code (never from Story text).
    The token's selected repositories are the authority."""
    code = result.code or result.failure_code
    fix = _LIVE_FIX.get(code)
    if fix is None:
        return [result.advice] if result.advice else ["Check the Story's 'Repository:' line."]
    return list(fix)
