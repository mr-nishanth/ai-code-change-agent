"""Operator guidance for an unresolved repository.

`live_guidance` is the guidance for the live resolution the worker and `make run-issue` use: one
fixed fix per failure code (fix the Summary's repository keywords or their mapping, set the
token, give the token access to the repository). It is pure text from fixed codes; it never
authorises anything and never uses Story text.
"""

from ai_code_change_agent.application.repositories.live_resolver import SELECTION_ADVICE
from ai_code_change_agent.domain.repositories.resolution import ResolutionResult
from ai_code_change_agent.domain.repositories.selection import (
    REPOSITORY_IDENTITY_CHANGED,
    REPOSITORY_PROFILE_UNSUPPORTED,
)

_GRANT = (
    "Give the token access to this repository. Fine-grained token (git host: Settings > Developer "
    "settings > Fine-grained tokens): add it to 'Only select repositories' with Metadata read, "
    "Contents read and write and Pull requests read and write; an organisation may also need to "
    "approve the token."
)
_LIVE_FIX: dict[str, tuple[str, ...]] = {
    **{code: (advice,) for code, advice in SELECTION_ADVICE.items()},
    "github_not_configured": ("Set APP_GITHUB_TOKEN in .env.",),
    "github_credential_invalid": (
        "The git host rejected APP_GITHUB_TOKEN (expired, revoked or mistyped?); issue a new "
        "token.",
    ),
    "github_access_denied": (
        "The git host refused access to this repository.",
        _GRANT,
    ),
    "github_grant_unverifiable": (
        "The repository is public and the token's repository list could not be read, so its "
        "grant cannot be proven; check the token (organisation approval, SSO).",
    ),
    "github_push_permission_missing": (
        "The token's user has no write (push) permission on this repository; grant it.",
    ),
    "repository_not_accessible": (
        "The repository does not exist under this name or the token has no access to it. "
        "Check the keyword's mapping, then:",
        _GRANT,
    ),
    "github_rate_limited": ("The git host's rate limit was reached; wait a little and run again.",),
    "github_unavailable": ("The git host could not be reached; check the network and run again.",),
    REPOSITORY_PROFILE_UNSUPPORTED: (
        "ACCA works on active (not archived) Python repositories only: support for other "
        "languages is not built yet. Choose another repository.",
    ),
    REPOSITORY_IDENTITY_CHANGED: ("The name now points to another repository; file a new issue.",),
}


def live_guidance(result: ResolutionResult) -> list[str]:
    """What to fix for a failed live resolution, from its fixed code (never from Story text).
    What the token may access is the authority."""
    code = result.code or result.failure_code
    fix = _LIVE_FIX.get(code)
    if fix is None:
        return [result.advice] if result.advice else ["Check the Summary's repository keywords."]
    return list(fix)
