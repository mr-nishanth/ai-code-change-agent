"""Operator guidance for an unresolved repository.

`live_guidance` is the guidance for the live resolution the worker and `make run-story` use: one
fixed fix per failure code (select the repositories in the Story's Jira repository field, add a
token for the repository's owner to GITHUB_PAT_TOKENS, grant the repository to that token's
selected repositories). It is pure text from fixed codes; it never authorises anything and never
uses Story text.
"""

from ai_code_change_agent.domain.repositories.resolution import ResolutionResult
from ai_code_change_agent.domain.repositories.selection import (
    REPOSITORY_FIELD_EMPTY,
    REPOSITORY_FIELD_INVALID_TYPE,
    REPOSITORY_FIELD_MISSING,
    REPOSITORY_IDENTITY_CHANGED,
    REPOSITORY_PROFILE_UNSUPPORTED,
    REPOSITORY_REFERENCE_DUPLICATE,
    REPOSITORY_REFERENCE_INVALID,
    REPOSITORY_SELECTION_AMBIGUOUS,
    REPOSITORY_SELECTION_REQUIRED,
)

_FIELD = "the Story's repository field (JIRA_REPOSITORY_FIELD, e.g. 'Target Repositories')"
_GRANT = (
    "Add the repository to the owner's token 'Only select repositories' list (git host: Settings > "
    "Developer settings > Fine-grained tokens; resource owner = the repository's owner), with "
    "Metadata read, Contents read and write and Pull requests read and write; an organisation may "
    "also need to approve the token."
)
_LIVE_FIX: dict[str, tuple[str, ...]] = {
    REPOSITORY_FIELD_MISSING: (
        f"Jira did not return {_FIELD}: check the field id in JIRA_REPOSITORY_FIELD and that the "
        "field is on the Story's screen and context.",
    ),
    REPOSITORY_FIELD_INVALID_TYPE: (f"{_FIELD} must be a select list of owner/repo options.",),
    REPOSITORY_FIELD_EMPTY: (f"Choose at least one repository in {_FIELD}.",),
    REPOSITORY_SELECTION_REQUIRED: (f"Choose at least one repository in {_FIELD}.",),
    REPOSITORY_SELECTION_AMBIGUOUS: (f"{_FIELD} selects too many repositories; choose fewer.",),
    REPOSITORY_REFERENCE_INVALID: (
        f"Every option of {_FIELD} must be exactly owner/repo: no URL, no clone or SSH address, "
        "no '.git' suffix, no other separator, no spaces.",
    ),
    REPOSITORY_REFERENCE_DUPLICATE: (f"{_FIELD} selects the same repository twice.",),
    "github_owner_not_configured": (
        "No Git host credential is configured for this repository's owner. Add a fine-grained "
        'token created for that owner to GITHUB_PAT_TOKENS ({"owner": "github_pat_..."}) in .env.',
    ),
    "github_owner_configured_twice": (
        "The same owner is configured in GITHUB_PAT_TOKENS and as GITHUB_PAT_TOKEN's owner; "
        "keep one.",
    ),
    "github_credential_invalid": (
        "The git host rejected the owner's access token. Check that owner's entry in "
        "GITHUB_PAT_TOKENS (expired, revoked or mistyped?) and issue a new fine-grained token.",
    ),
    "github_access_denied": (
        "The git host refused access to this repository.",
        _GRANT,
    ),
    "github_grant_unverifiable": (
        "The repository is public and the owner's token's repository list could not be read, so "
        "its grant cannot be proven; check the token (organisation approval, SSO).",
    ),
    "github_push_permission_missing": (
        "The owner's token user has no write (push) permission on this repository; grant it.",
    ),
    "repository_not_accessible": (
        "The repository does not exist under this name or is not granted to the owner's token. "
        "Check the selected option, then:",
        _GRANT,
    ),
    "github_rate_limited": ("The git host's rate limit was reached; wait a little and run again.",),
    "github_unavailable": ("The git host could not be reached; check the network and run again.",),
    REPOSITORY_PROFILE_UNSUPPORTED: (
        "ACCA supports active (not archived) Python repositories only; choose another repository.",
    ),
    REPOSITORY_IDENTITY_CHANGED: ("The name now points to another repository; file a new Story.",),
}


def live_guidance(result: ResolutionResult) -> list[str]:
    """What to fix for a failed live resolution, from its fixed code (never from Story text).
    The owner's token's selected repositories are the authority."""
    code = result.code or result.failure_code
    fix = _LIVE_FIX.get(code)
    if fix is None:
        return [result.advice] if result.advice else [f"Check {_FIELD}."]
    return list(fix)
