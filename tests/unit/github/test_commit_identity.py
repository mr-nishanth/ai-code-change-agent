"""The configured commit identity: author and committer of every commit ACCA creates, required
for pull request creation, with no default."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from ai_code_change_agent.application.git_providers.delivery import DeliveryOutcome
from ai_code_change_agent.composition import (
    build_delivery_publishers,
    build_github_credentials,
    commit_identity,
)
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.integrations.github.publisher import CommitIdentity
from tests.support.fake_github import FAKE_PAT
from tests.support.publishing import IDENTITY, PublishRig, publish_rig
from tests.unit.github.test_publisher_revision import revision_request

NAME, EMAIL = "Example Committer", "committer@example.invalid"


def settings(**kw: object) -> Settings:
    return Settings(_env_file=None, app_env="test", **kw)  # type: ignore[arg-type]


def commits(rig: PublishRig) -> list[dict[str, Any]]:
    """The payload of every commit creation the fake GitHub received."""
    return [
        json.loads(r.content)
        for r in rig.hub.requests
        if r.method == "POST" and r.url.path.endswith("/git/commits")
    ]


def who(payload: dict[str, Any]) -> list[tuple[str, str]]:
    return [(payload[k]["name"], payload[k]["email"]) for k in ("author", "committer")]


async def test_first_delivery_and_revision_commit_as_the_configured_identity(
    tmp_path: Path,
) -> None:
    rig = publish_rig(tmp_path)
    first = await rig.publish()
    assert first.pr_number and first.commit_sha
    revised = await rig.publisher.update_existing_branch(
        revision_request(rig, first.commit_sha), pr_number=first.pr_number
    )
    assert revised.outcome is DeliveryOutcome.PULL_REQUEST_UPDATED, revised.failure_code
    sent = commits(rig)
    assert len(sent) == 2
    for payload in sent:
        assert who(payload) == [(IDENTITY.name, IDENTITY.email)] * 2
    for sha in (first.commit_sha, revised.commit_sha):
        recorded = rig.hub.git("log", "-1", "--format=%an <%ae> %cn <%ce>", str(sha)).strip()
        expected = f"{IDENTITY.name} <{IDENTITY.email}>"
        assert recorded == f"{expected} {expected}"


async def test_two_repositories_are_committed_as_the_same_identity(tmp_path: Path) -> None:
    rigs = [publish_rig(tmp_path / "one"), publish_rig(tmp_path / "two")]
    for rig in rigs:
        assert (await rig.publish()).failure_code is None
    assert {tuple(who(c)) for rig in rigs for c in commits(rig)} == {
        ((IDENTITY.name, IDENTITY.email),) * 2
    }


def test_there_is_no_default_identity() -> None:
    s = settings()
    assert s.git_commit_identity_name is None and s.git_commit_identity_email is None
    with pytest.raises(ConfigurationError, match="GIT_COMMIT_IDENTITY_NAME"):
        commit_identity(s)


def test_the_identity_is_read_and_trimmed() -> None:
    s = settings(git_commit_identity_name=f"  {NAME} ", git_commit_identity_email=f" {EMAIL} ")
    assert commit_identity(s) == CommitIdentity(NAME, EMAIL)


@pytest.mark.parametrize(
    "name", ["x" * 101, "Ada <ada>", "Ada >", "Ada\nBob"],
    ids=["too-long", "angle-brackets", "closing-bracket", "newline"],
)  # fmt: skip
def test_an_unusable_identity_name_is_refused(name: str) -> None:
    with pytest.raises(ValidationError, match="GIT_COMMIT_IDENTITY_NAME"):
        settings(git_commit_identity_name=name, git_commit_identity_email=EMAIL)


@pytest.mark.parametrize(
    "email", ["ada", "ada@", "@example.com", "ada@localhost", "a b@example.com", "<a@b.com>"]
)
def test_an_invalid_identity_email_is_refused_without_echoing_it(email: str) -> None:
    with pytest.raises(ValidationError, match="GIT_COMMIT_IDENTITY_EMAIL must be an email"):
        settings(git_commit_identity_name=NAME, git_commit_identity_email=email)


@pytest.mark.parametrize(
    "identity",
    [{}, {"git_commit_identity_name": NAME}, {"git_commit_identity_email": EMAIL},
     {"git_commit_identity_name": "", "git_commit_identity_email": ""},
     {"git_commit_identity_name": "   ", "git_commit_identity_email": EMAIL}],
    ids=["missing", "no-email", "no-name", "empty", "blank-name"],
)  # fmt: skip
def test_pull_request_creation_without_a_whole_identity_fails_at_composition(
    identity: dict[str, str],
) -> None:
    with pytest.raises((ConfigurationError, ValidationError), match="GIT_COMMIT_IDENTITY"):
        s = settings(
            github_pat_token=FAKE_PAT,
            github_pat_token_owner="acme",
            github_pr_create_enabled=True,
            **identity,
        )
        build_delivery_publishers(s, build_github_credentials(s))
