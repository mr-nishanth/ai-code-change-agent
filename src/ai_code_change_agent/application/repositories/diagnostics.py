"""Operator guidance for an unresolved repository.

`live_guidance` is the guidance for the live PAT resolution the worker and `make run-story` use:
one fixed fix per failure code (add the `Repository: owner/repo` line, grant the repository to the
token's selected repositories, check GITHUB_PAT_TOKEN). `registration_guidance` is the LEGACY
registry guidance (exact existing CLI command per registry outcome), kept for the multi-repository
path only. Both are pure text from fixed codes and a validated project key; they never register,
enable or authorise anything and never use Story text.
"""

import re

from ai_code_change_agent.domain.repositories.resolution import ResolutionOutcome, ResolutionResult
from ai_code_change_agent.domain.repositories.selection import (
    REPOSITORY_IDENTITY_CHANGED,
    REPOSITORY_PROFILE_UNSUPPORTED,
    REPOSITORY_REFERENCE_INVALID,
    REPOSITORY_SELECTION_AMBIGUOUS,
    REPOSITORY_SELECTION_REQUIRED,
)

_CLI = "uv run ai-code-change"
_PROJECT = re.compile(r"[A-Z][A-Z0-9_]{1,19}")
_VERIFY = (
    f"Verify with: {_CLI} repositories list | {_CLI} repositories show KEY | "
    f"{_CLI} repositories resolve --project PROJECT --reference OWNER/NAME"
)


def _project(project_key: str | None) -> str:
    return project_key if project_key and _PROJECT.fullmatch(project_key) else "PROJECT"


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
    Mentions no registry command: the token's selected repositories are the authority."""
    code = result.code or result.failure_code
    fix = _LIVE_FIX.get(code)
    if fix is None:
        return [result.advice] if result.advice else ["Check the Story's 'Repository:' line."]
    return list(fix)


def registration_guidance(result: ResolutionResult, project_key: str | None) -> list[str]:
    """Lines telling the operator what is missing and which existing command fixes it."""
    project = _project(project_key)
    outcome, detail = result.outcome, result.detail
    register = (
        f"{_CLI} repositories register --from-provider OWNER/NAME --project {project} --enable"
    )
    if outcome is ResolutionOutcome.UNKNOWN_REPOSITORY and detail == "reference_unsupported":
        return [
            "The Story's repository reference is not an owner/name or a supported repository URL.",
            "Fix the 'Repository:' line in the Story, or register the repository and use its name:",
            f"  {register}",
            _VERIFY,
        ]
    if outcome is ResolutionOutcome.UNKNOWN_REPOSITORY:
        return [
            "The repository is not registered (UNKNOWN_REPOSITORY). Register it, once, "
            "as an explicit operator step (nothing is registered from Story text):",
            f"  {register}",
            "If register fails with a provider authorization error (401/403/404), the "
            "configured access token cannot read that repository; check its repository selection.",
            _VERIFY,
        ]
    if outcome is ResolutionOutcome.DISABLED_REPOSITORY:
        return [
            "The repository is registered but DISABLED (DISABLED_REPOSITORY). Enable it:",
            f"  {_CLI} repositories enable KEY",
            _VERIFY,
        ]
    if outcome is ResolutionOutcome.PROJECT_NOT_AUTHORISED:
        if detail == "invalid_project_key":
            return ["The Jira project key of the Story is not valid; nothing can be authorised."]
        return [
            f"Jira project {project} is not authorised for this repository "
            "(PROJECT_NOT_AUTHORISED, no active project mapping). Map it:",
            f"  {_CLI} repositories map-project {project} KEY",
            _VERIFY,
        ]
    if outcome is ResolutionOutcome.PROFILE_MISSING:
        return [
            "The repository has no active profile version (PROFILE_MISSING). Create and publish "
            "the standard profile:",
            f"  {_CLI} repositories init-profile KEY",
            _VERIFY,
        ]
    if outcome in (ResolutionOutcome.MISSING_REFERENCE, ResolutionOutcome.AMBIGUOUS_REFERENCE):
        return [
            "Add exactly one line 'Repository: owner/name' to the Story, or map the project to "
            "one repository:",
            f"  {_CLI} repositories map-project {project} KEY",
            f"  (to register a new one first: {register})",
            _VERIFY,
        ]
    return [_VERIFY]
