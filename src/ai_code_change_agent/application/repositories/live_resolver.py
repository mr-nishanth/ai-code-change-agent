"""Live repository resolution: the Story's one `owner/repo`, authorised by the access token.

No registry, no project mapping, no default repository and no LLM. The resolver

1. extracts exactly one `owner/repo` from the Story (domain/repositories/selection.py: explicit
   `Repository:` / `Repo:` markers and the configured Jira repository field);
2. reads it live with the worker's own access token (the RepositoryAccess port, one GET): the
   token's selected repositories ARE the authorisation, so a repository the token was not granted
   is refused by the Git host itself;
3. refuses an archived repository and one whose primary language is not the built-in profile's
   (Python); a repository that reports no language (for example an empty one) is accepted;
4. returns the authorised target with the provider's canonical owner/name casing, its immutable
   id and default branch, and the built-in default profile.

It implements the resolver port (`resolve(ResolutionRequest) -> ResolutionResult`) and never
raises for an expected outcome: failures are results with a fixed `code`, `retryable` (rate
limit, outage) and `advice` for the Jira report.
"""

from collections.abc import Callable
from datetime import UTC, datetime

from ai_code_change_agent.application.git_providers.ports import (
    RepositoryAccess,
    RepositoryAccessError,
)
from ai_code_change_agent.application.jira.models import JiraIssue
from ai_code_change_agent.domain.repositories.resolution import (
    ResolutionOutcome,
    ResolutionRequest,
    ResolutionResult,
)
from ai_code_change_agent.domain.repositories.selection import (
    REPOSITORY_PROFILE_UNSUPPORTED,
    REPOSITORY_REFERENCE_INVALID,
    REPOSITORY_SELECTION_AMBIGUOUS,
    REPOSITORY_SELECTION_REQUIRED,
    RepositoryReference,
    RepositorySelectionError,
    marker_values,
    parse_reference,
    select_repository,
)
from ai_code_change_agent.domain.repositories.target import RepositoryTarget
from ai_code_change_agent.domain.repositories.templates import (
    BUILTIN_PROFILE_LANGUAGE,
    BUILTIN_PROFILE_SHA256,
    BUILTIN_PROFILE_VERSION,
    BUILTIN_PROFILE_VERSION_ID,
)

_FORM = "'Repository: owner/repo' (for example 'Repository: acme/shop-service')"
SELECTION_ADVICE = {
    REPOSITORY_SELECTION_REQUIRED: f"Add exactly one line {_FORM} to the Story description.",
    REPOSITORY_SELECTION_AMBIGUOUS: "The Story names more than one repository; keep exactly one "
    f"line {_FORM} (and make the repository field, if set, name the same repository).",
    REPOSITORY_REFERENCE_INVALID: f"Write the repository as {_FORM}: the owner and repository "
    "name only, no URL, no clone or SSH address, no '.git' suffix, no spaces.",
}
_OUTCOME = {
    REPOSITORY_SELECTION_REQUIRED: ResolutionOutcome.MISSING_REFERENCE,
    REPOSITORY_SELECTION_AMBIGUOUS: ResolutionOutcome.AMBIGUOUS_REFERENCE,
    REPOSITORY_REFERENCE_INVALID: ResolutionOutcome.REFERENCE_INVALID,
}


def story_references(issue: JiraIssue, reference_field: str | None) -> ResolutionRequest:
    """The raw candidate references of a Story, for the live resolver: the configured field's value
    (text or option; every value of a multi-select) and every explicit marker value in the summary
    and description. Nothing is normalised here: `resolve` validates each one strictly."""
    values: list[str] = []
    field = issue.custom_fields.get(reference_field) if reference_field else None
    if field is not None:
        if field.kind in ("text", "option") and field.text:
            values.append(field.text)
        elif field.kind == "options":
            values.extend(field.values)
    for text in (issue.summary or "", issue.description.text if issue.description else ""):
        values.extend(marker_values(text))
    return ResolutionRequest(
        issue_key=issue.key,
        project_key=issue.project.key if issue.project and issue.project.key else "",
        references=tuple(v for v in values if v.strip()),
    )


def _failed(
    outcome: ResolutionOutcome,
    code: str,
    advice: str,
    *,
    detail: str = "",
    retryable: bool = False,
    retry_after_seconds: float | None = None,
) -> ResolutionResult:
    return ResolutionResult(
        outcome=outcome,
        detail=detail or code,
        code=code,
        retryable=retryable,
        retry_after_seconds=retry_after_seconds,
        advice=advice,
    )


class LiveRepositoryResolver:
    def __init__(
        self,
        access: RepositoryAccess,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._access = access
        self._clock = clock

    async def resolve(self, request: ResolutionRequest) -> ResolutionResult:
        try:
            reference = select_repository((), request.references)
        except RepositorySelectionError as exc:
            return _failed(
                _OUTCOME[exc.code], exc.code, SELECTION_ADVICE[exc.code], detail=exc.detail
            )
        return await self.authorise(reference)

    async def recheck(self, stored: RepositoryTarget) -> ResolutionResult:
        """A fresh live check of a stored target (a retried intake): the same owner/name is read
        again; the caller compares the provider id (`RepositoryTarget.same_repository`)."""
        return await self.authorise(parse_reference(stored.full_name))

    async def authorise(self, reference: RepositoryReference) -> ResolutionResult:
        try:
            state = await self._access.read_repository(owner=reference.owner, name=reference.name)
        except RepositoryAccessError as exc:
            return _failed(
                ResolutionOutcome.PROVIDER_UNAVAILABLE
                if exc.retryable
                else ResolutionOutcome.ACCESS_REFUSED,
                exc.code,
                exc.advice,
                detail=reference.full_name,
                retryable=exc.retryable,
                retry_after_seconds=exc.retry_after_seconds,
            )
        full_name = f"{state.owner}/{state.name}"
        if state.archived:
            return _failed(
                ResolutionOutcome.PROFILE_UNSUPPORTED,
                REPOSITORY_PROFILE_UNSUPPORTED,
                "The repository is archived (read-only); unarchive it or name an active one.",
                detail=f"{full_name}: archived",
            )
        language = state.primary_language
        if language is not None and language.lower() != BUILTIN_PROFILE_LANGUAGE.lower():
            return _failed(
                ResolutionOutcome.PROFILE_UNSUPPORTED,
                REPOSITORY_PROFILE_UNSUPPORTED,
                f"ACCA supports {BUILTIN_PROFILE_LANGUAGE} repositories only; this repository's "
                "primary language is reported as another language.",
                detail=f"{full_name}: primary language not {BUILTIN_PROFILE_LANGUAGE}",
            )
        try:
            target = RepositoryTarget(
                provider=state.provider,
                owner=state.owner,
                name=state.name,
                provider_repository_id=state.provider_repository_id,
                default_branch=state.default_branch,
                resolved_at=self._clock(),
            )
        except ValueError:  # the provider answered with an identity ACCA cannot use safely
            return _failed(
                ResolutionOutcome.ACCESS_REFUSED,
                REPOSITORY_REFERENCE_INVALID,
                SELECTION_ADVICE[REPOSITORY_REFERENCE_INVALID],
                detail=reference.full_name,
            )
        return ResolutionResult(
            outcome=ResolutionOutcome.RESOLVED,
            detail="resolved",
            repository_id=target.repository_id,
            repository_key=target.full_name,
            profile_version_id=BUILTIN_PROFILE_VERSION_ID,
            profile_version=BUILTIN_PROFILE_VERSION,
            profile_sha256=BUILTIN_PROFILE_SHA256,
            target=target,
        )
