"""Operator guidance for an unresolved repository: the exact existing CLI command per outcome.

Pure text from the resolver's outcome and detail code plus a validated Jira project key. It never
registers, enables or authorises anything and never uses Story text, so a Story cannot choose the
command an operator is told to run.
"""

import re

from ai_code_change_agent.domain.repositories.resolution import ResolutionOutcome, ResolutionResult

_CLI = "uv run ai-code-change"
_PROJECT = re.compile(r"[A-Z][A-Z0-9_]{1,19}")
_VERIFY = (
    f"Verify with: {_CLI} repositories list | {_CLI} repositories show KEY | "
    f"{_CLI} repositories resolve --project PROJECT --reference OWNER/NAME"
)


def _project(project_key: str | None) -> str:
    return project_key if project_key and _PROJECT.fullmatch(project_key) else "PROJECT"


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
