"""Live repository resolution doubles (unit tests only): a scripted RepositoryAccess and a Jira
Story that names its repository."""

from typing import Any

from ai_code_change_agent.application.git_providers.ports import (
    ProviderRepositoryState,
    RepositoryAccessError,
)
from ai_code_change_agent.application.jira.models import JiraCustomField, JiraIssue, JiraRichText
from ai_code_change_agent.application.repositories.live_resolver import LiveRepositoryResolver
from ai_code_change_agent.domain.changes.multirepo import (
    RepositoryDeclaration,
    annotations,
    declarations_for,
)
from tests.support.workflow import FakeJira


def repo_state(
    owner: str = "acme",
    name: str = "shop-service",
    *,
    repo_id: int = 424242,
    default_branch: str = "main",
    archived: bool = False,
    language: str | None = "Python",
) -> ProviderRepositoryState:
    return ProviderRepositoryState(
        provider="github",
        provider_repository_id=str(repo_id),
        owner=owner,
        name=name,
        default_branch=default_branch,
        archived=archived,
        primary_language=language,
    )


class ScriptedAccess:
    """Answers per lower-cased `owner/name` with a state or raises an access error; anything
    else is inaccessible. Records every read."""

    def __init__(self, *answers: ProviderRepositoryState, **errors: RepositoryAccessError) -> None:
        self.answers: dict[str, ProviderRepositoryState | RepositoryAccessError] = {
            f"{s.owner}/{s.name}".lower(): s for s in answers
        }
        self.calls: list[tuple[str, str]] = []

    def set(self, full_name: str, answer: ProviderRepositoryState | RepositoryAccessError) -> None:
        self.answers[full_name.lower()] = answer

    async def read_repository(self, *, owner: str, name: str) -> ProviderRepositoryState:
        self.calls.append((owner, name))
        answer = self.answers.get(f"{owner}/{name}".lower())
        if answer is None:
            raise RepositoryAccessError("repository_not_accessible", advice="grant it")
        if isinstance(answer, RepositoryAccessError):
            raise answer
        return answer


def live_resolver(*answers: ProviderRepositoryState) -> LiveRepositoryResolver:
    return LiveRepositoryResolver(ScriptedAccess(*answers))


def declare(story: str) -> list[RepositoryDeclaration]:
    """Test convenience: a Story whose Jira field selects exactly the repositories its
    description annotates, in that order (the worker reads the field; see declarations_for)."""
    return declarations_for([a.reference for a in annotations(story)], story)


def selected(story: str) -> dict[str, JiraCustomField]:
    """Test convenience: the mapped field selecting the repositories `story` annotates."""
    return repository_field(*[a.reference for a in annotations(story)])


FIELD_ID = "customfield_10067"  # the synthetic "Target Repositories" multi-select


def repository_field(*values: str) -> dict[str, JiraCustomField]:
    """The mapped Jira field (logical name `repository`) selecting these option values."""
    return {
        "repository": JiraCustomField(
            field_id=FIELD_ID, kind="options", values=values, select_options=True
        )
    }


class RepositoryJira(FakeJira):
    """The workflow Story whose Target Repositories field selects its repository
    (`acme/shop-service` by default; several values make a multi-repository Story)."""

    def __init__(self, reference: str = "acme/shop-service", *more: str, text: str = "") -> None:
        self.reference = reference
        self.references = (reference, *more)
        # a decoy description line that must never be read as a repository
        self.text = text or (
            "Repository: evil/decoy-repo\nAcceptance criteria:\n- greet returns Goodbye"
        )

    async def get_issue(self, issue_ref: str) -> JiraIssue:
        issue = await super().get_issue(issue_ref)
        return issue.model_copy(
            update={
                "description": JiraRichText(text=self.text),
                "custom_fields": repository_field(*self.references),
            }
        )

    async def get_comments(self, issue_ref: str) -> Any:  # pragma: no cover - unused
        raise NotImplementedError
