"""Live repository resolution: each repository the Story's Jira field selects, authorised by the
credential of its owner.

No project mapping, no default repository, no description marker and no LLM. The resolver

1. takes the Story's repositories ONLY from the configured Jira multi-select field
   (`field_references`, domain/repositories/selection.py `select_from_field`): one value is a
   single-repository run, several a multi-repository fan-out in selection order;
2. reads each one live with its owner's own credential (the RepositoryAccess port; an owner
   without a credential is refused before any request). A private repository the token was not
   granted is refused by the Git host itself (404); a public one is readable by any token, so the
   adapter also requires it in the token's grant list (the Git host adapter; the exact grant
   semantics of that list for fine-grained tokens are LIVE_ENVIRONMENT_UNVERIFIED);
3. refuses an archived or disabled repository, one the token user cannot write to
   (`permissions.push` false) and one whose primary language is not allowed (setting
   ACCA_REPOSITORY_LANGUAGES, default Python); a repository that reports no language is accepted;
4. returns the authorised target with the provider's canonical owner/name casing, its immutable
   id and default branch, the built-in default profile, and a safe verification record.

It never raises for an expected outcome: failures are results with a fixed `code`, `retryable`
(rate limit, outage) and `advice` for the Jira report.
"""

from collections.abc import Callable, Iterable
from datetime import UTC, datetime

from ai_code_change_agent.application.git_providers.ports import (
    RepositoryAccess,
    RepositoryAccessError,
)
from ai_code_change_agent.application.jira.models import JiraIssue
from ai_code_change_agent.domain.repositories.resolution import (
    RepositoryVerification,
    ResolutionOutcome,
    ResolutionRequest,
    ResolutionResult,
)
from ai_code_change_agent.domain.repositories.selection import (
    REPOSITORY_ARCHIVED,
    REPOSITORY_DISABLED,
    REPOSITORY_FIELD_EMPTY,
    REPOSITORY_FIELD_INVALID_TYPE,
    REPOSITORY_FIELD_MISSING,
    REPOSITORY_PROFILE_UNSUPPORTED,
    REPOSITORY_REFERENCE_DUPLICATE,
    REPOSITORY_REFERENCE_INVALID,
    REPOSITORY_SELECTION_AMBIGUOUS,
    REPOSITORY_SELECTION_REQUIRED,
    RepositoryReference,
    RepositorySelectionError,
    parse_reference,
    select_from_field,
)
from ai_code_change_agent.domain.repositories.target import RepositoryTarget
from ai_code_change_agent.domain.repositories.templates import (
    BUILTIN_PROFILE_LANGUAGE,
    BUILTIN_PROFILE_SHA256,
    BUILTIN_PROFILE_VERSION,
    BUILTIN_PROFILE_VERSION_ID,
)

_FIELD = "the Story's repository field (JIRA_REPOSITORY_FIELD, for example 'Target Repositories')"
_FORM = "owner/repo (for example acme/shop-service)"
SELECTION_ADVICE = {
    REPOSITORY_FIELD_MISSING: f"Jira did not return {_FIELD} for this Story: check that the field "
    "id is right and that the field is on the Story's screen and context, then select the "
    "target repositories in it.",
    REPOSITORY_FIELD_INVALID_TYPE: f"{_FIELD} must be a multi-select (or select) list whose "
    f"option values are {_FORM}.",
    REPOSITORY_FIELD_EMPTY: f"Choose at least one repository in {_FIELD}. ACCA never reads "
    "repositories from the description and has no default repository.",
    REPOSITORY_SELECTION_REQUIRED: f"Choose at least one repository in {_FIELD}.",
    REPOSITORY_SELECTION_AMBIGUOUS: f"{_FIELD} selects more repositories than one Story may "
    "change; select fewer.",
    REPOSITORY_REFERENCE_INVALID: f"Each option value of {_FIELD} must be exactly {_FORM}: the "
    "owner and repository name only, no URL, no clone or SSH address, no '.git' suffix, no other "
    "separator, no spaces. A Jira administrator must fix the option.",
    REPOSITORY_REFERENCE_DUPLICATE: f"{_FIELD} selects the same repository twice (names are "
    "compared case-insensitively); select it once.",
}
_OUTCOME = {
    REPOSITORY_FIELD_MISSING: ResolutionOutcome.MISSING_REFERENCE,
    REPOSITORY_FIELD_INVALID_TYPE: ResolutionOutcome.REFERENCE_INVALID,
    REPOSITORY_FIELD_EMPTY: ResolutionOutcome.MISSING_REFERENCE,
    REPOSITORY_SELECTION_REQUIRED: ResolutionOutcome.MISSING_REFERENCE,
    REPOSITORY_SELECTION_AMBIGUOUS: ResolutionOutcome.AMBIGUOUS_REFERENCE,
    REPOSITORY_REFERENCE_INVALID: ResolutionOutcome.REFERENCE_INVALID,
    REPOSITORY_REFERENCE_DUPLICATE: ResolutionOutcome.AMBIGUOUS_REFERENCE,
}
GITHUB_PUSH_PERMISSION_MISSING = "github_push_permission_missing"
_CREDENTIAL = {"github_owner_not_configured": "missing", "github_credential_invalid": "invalid"}


def story_text(issue: JiraIssue) -> str:
    """The Story text the description's per-repository annotations (role, dependencies) are read
    from (summary, then description). Never a repository selection."""
    return f"{issue.summary or ''}\n{issue.description.text if issue.description else ''}"


def field_references(issue: JiraIssue, field: str) -> tuple[RepositoryReference, ...]:
    """The repositories the Story's Jira field selects, in selection order (the field's option
    values; ids are never used). Raises RepositorySelectionError with a fixed code: field missing,
    not a select field, empty, a malformed value or a duplicate. Never a description fallback."""
    value = issue.custom_fields.get(field)
    if value is None:
        raise RepositorySelectionError(REPOSITORY_FIELD_MISSING)
    if value.kind == "null" or (value.kind == "options" and not value.values):
        raise RepositorySelectionError(REPOSITORY_FIELD_EMPTY)
    if not value.select_options:  # labels, users, versions, components, text: never a selection
        raise RepositorySelectionError(REPOSITORY_FIELD_INVALID_TYPE)
    if value.kind == "options":
        return select_from_field(value.values)
    if value.kind == "option" and value.text is not None:
        return select_from_field((value.text,))
    raise RepositorySelectionError(REPOSITORY_FIELD_INVALID_TYPE)


def selection_failure(exc: RepositorySelectionError) -> ResolutionResult:
    """A refused field selection as a resolution result (code, detail, advice)."""
    return _failed(_OUTCOME.get(exc.code, ResolutionOutcome.REFERENCE_INVALID), exc.code,
                   SELECTION_ADVICE.get(exc.code, ""), detail=exc.detail)  # fmt: skip


def _failed(
    outcome: ResolutionOutcome,
    code: str,
    advice: str,
    *,
    detail: str = "",
    retryable: bool = False,
    retry_after_seconds: float | None = None,
    reset_at: datetime | None = None,
    verification: RepositoryVerification | None = None,
) -> ResolutionResult:
    return ResolutionResult(
        outcome=outcome,
        detail=detail or code,
        code=code,
        retryable=retryable,
        retry_after_seconds=retry_after_seconds,
        advice=advice,
        reset_at=reset_at,
        verification=verification,
    )


class LiveRepositoryResolver:
    def __init__(
        self,
        access: RepositoryAccess,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        languages: Iterable[str] = (BUILTIN_PROFILE_LANGUAGE,),
    ) -> None:
        self._access = access
        self._clock = clock
        self._languages = {language.strip().lower() for language in languages if language.strip()}
        if not self._languages:
            raise ValueError("at least one repository language must be allowed")
        self._language_text = ", ".join(sorted(language.strip() for language in languages))

    async def resolve(self, request: ResolutionRequest) -> ResolutionResult:
        """Exactly one field value, validated strictly, then authorised live."""
        try:
            references = select_from_field(request.references)
        except RepositorySelectionError as exc:
            return selection_failure(exc)
        if len(references) != 1:
            return selection_failure(RepositorySelectionError(REPOSITORY_SELECTION_AMBIGUOUS))
        return await self.authorise(references[0])

    async def recheck(self, stored: RepositoryTarget) -> ResolutionResult:
        """A fresh live check of a stored target (a retried intake): the same owner/name is read
        again; the caller compares the provider id (`RepositoryTarget.same_repository`)."""
        return await self.authorise(parse_reference(stored.full_name))

    async def authorise(self, reference: RepositoryReference) -> ResolutionResult:
        def record(code: str, **seen: object) -> RepositoryVerification:
            return RepositoryVerification(
                repository=str(seen.pop("repository", reference.full_name)),
                owner=reference.owner,
                owner_access=_CREDENTIAL.get(code, "configured"),
                code=code,
                **seen,  # type: ignore[arg-type]
            )

        try:
            state = await self._access.read_repository(owner=reference.owner, name=reference.name)
        except RepositoryAccessError as exc:
            hint = (
                f" (now {exc.hint})"
                if exc.hint and "/" in exc.hint
                else (f" ({exc.hint})" if exc.hint else "")
            )
            return _failed(
                ResolutionOutcome.PROVIDER_UNAVAILABLE
                if exc.retryable
                else ResolutionOutcome.ACCESS_REFUSED,
                exc.code,
                exc.advice,
                detail=f"{reference.full_name}{hint}",
                retryable=exc.retryable,
                retry_after_seconds=exc.retry_after_seconds,
                reset_at=exc.reset_at,
                verification=record(exc.code, visible=False),
            )
        full_name = f"{state.owner}/{state.name}"
        seen: dict[str, object] = {
            "repository": full_name, "visible": True, "pull": state.pull, "push": state.push,
        }  # fmt: skip
        if state.push is False:
            return _failed(
                ResolutionOutcome.ACCESS_REFUSED,
                GITHUB_PUSH_PERMISSION_MISSING,
                "The Git host reports no write (push) permission on this repository for the "
                "owner's token user, so ACCA could not publish a branch. Grant write access (and "
                "the token's Contents and Pull requests write), then file the Story again.",
                detail=f"{full_name}: no push permission",
                verification=record(GITHUB_PUSH_PERMISSION_MISSING, **seen),
            )
        if state.archived or state.disabled:
            which = "archived" if state.archived else "disabled"
            return _failed(
                ResolutionOutcome.PROFILE_UNSUPPORTED,
                REPOSITORY_ARCHIVED if state.archived else REPOSITORY_DISABLED,
                f"The repository is {which} on the Git host (read-only); "
                + ("unarchive it" if state.archived else "ask an owner to re-enable it")
                + " or name an active one.",
                detail=f"{full_name}: {which}",
                verification=record(
                    REPOSITORY_ARCHIVED if state.archived else REPOSITORY_DISABLED, **seen
                ),
            )
        language = state.primary_language
        if language is not None and language.lower() not in self._languages:
            return _failed(
                ResolutionOutcome.PROFILE_UNSUPPORTED,
                REPOSITORY_PROFILE_UNSUPPORTED,
                f"ACCA accepts repositories whose primary language is {self._language_text} "
                "(ACCA_REPOSITORY_LANGUAGES); this repository's primary language is reported as "
                "another language.",
                detail=f"{full_name}: primary language not {self._language_text}",
                verification=record(REPOSITORY_PROFILE_UNSUPPORTED, **seen),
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
            verification=record("", **seen),
        )
