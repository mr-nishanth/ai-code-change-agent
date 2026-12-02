"""Live repository resolution doubles (unit tests only): a scripted RepositoryAccess and a Jira
Story that names its repository."""

from typing import Any

from ai_code_change_agent.application.git_providers.ports import (
    ProviderRepositoryState,
    RepositoryAccessError,
)
from ai_code_change_agent.application.jira.models import JiraIssue, JiraRichText
from ai_code_change_agent.application.repositories.live_resolver import LiveRepositoryResolver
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
            raise RepositoryAccessError("github_repository_inaccessible", advice="grant it")
        if isinstance(answer, RepositoryAccessError):
            raise answer
        return answer


def live_resolver(*answers: ProviderRepositoryState) -> LiveRepositoryResolver:
    return LiveRepositoryResolver(ScriptedAccess(*answers))


class RepositoryJira(FakeJira):
    """The workflow Story naming its repository (`Repository: acme/shop-service` by default)."""

    def __init__(self, reference: str = "acme/shop-service") -> None:
        self.reference = reference

    async def get_issue(self, issue_ref: str) -> JiraIssue:
        issue = await super().get_issue(issue_ref)
        text = f"Repository: {self.reference}\nAcceptance criteria:\n- greet returns Goodbye"
        return issue.model_copy(update={"description": JiraRichText(text=text)})

    async def get_comments(self, issue_ref: str) -> Any:  # pragma: no cover - unused
        raise NotImplementedError
