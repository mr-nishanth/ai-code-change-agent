"""GIT_BRANCH_FORMAT: the team's own delivery branch names. Unset keeps ACCA's names byte for
byte; a custom name is still unique per attempt, and the publisher stays as strict: it only writes
a name ACCA could have generated, never the default branch, never a force."""

import uuid
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from ai_code_change_agent.application.delivery.errors import DeliveryError
from ai_code_change_agent.application.git_providers.delivery import DeliveryOutcome
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.domain.repositories.branch import (
    MAX_BRANCH_LENGTH,
    branch_name,
    checked_branch_format,
    is_delivery_branch,
)
from ai_code_change_agent.integrations.github.publisher import _Api
from tests.support.fake_github import later_policy, pat_auth
from tests.support.publishing import publish_rig
from tests.unit.github.test_publisher_revision import revision_request
from tests.unit.github.test_publisher_unit import base_request, publisher, target

ATTEMPT = uuid.UUID("11111111-1111-4111-8111-111111111111")
OTHER_ATTEMPT = uuid.UUID("22222222-2222-4222-8222-222222222222")
CHANGESET = "0123456789abcdef" * 4


def name(branch_format: str | None, *, attempt: uuid.UUID = ATTEMPT, number: int = 1) -> str:
    return branch_name("KAN-67", attempt, number, CHANGESET, branch_format=branch_format)


def settings(value: str) -> Settings:
    return Settings(_env_file=None, git_branch_format=value)


# ----- names -------------------------------------------------------------------------------


def test_without_a_format_the_name_is_unchanged() -> None:
    assert name(None) == "aica/kan-67-a1-0123456789ab"
    assert name(None, attempt=OTHER_ATTEMPT, number=3) == "aica/kan-67-a3-0123456789ab"


@pytest.mark.parametrize(
    ("branch_format", "prefix"),
    [
        ("feature/{key}", "feature/KAN-67-"),
        ("bugfix/acme/{key}", "bugfix/acme/KAN-67-"),
        ("feature/{key}_{key_lower}", "feature/KAN-67_kan-67-"),
        ("team/{key}/try-{attempt}", "team/KAN-67/try-1-"),
    ],
)
def test_the_short_id_is_appended_when_the_format_has_none(branch_format: str, prefix: str) -> None:
    got = name(branch_format)
    assert got.startswith(prefix)
    short = got.removeprefix(prefix)
    assert len(short) == 12 and set(short) <= set("0123456789abcdef")
    assert is_delivery_branch(got)


def test_a_format_with_the_id_places_it_itself() -> None:
    got = name("feature/{id}/{key}")
    short = got.split("/")[1]
    assert got == f"feature/{short}/KAN-67" and len(short) == 12


@pytest.mark.parametrize("branch_format", ["feature/{key}", "feature/{key}-{attempt}"])
def test_the_name_is_deterministic_per_attempt_and_unique_across_attempts(
    branch_format: str,
) -> None:
    assert name(branch_format) == name(branch_format)
    # the same changeset again in a new attempt never collides with the earlier branch
    assert name(branch_format) != name(branch_format, attempt=OTHER_ATTEMPT)


@pytest.mark.parametrize(
    "key",
    ["kan-67", "KAN-67/../main", "KAN-67 x", "{id}", "KAN-67\n", "main", "", "KAN-"],
)
def test_jira_text_that_is_not_an_issue_key_is_never_put_into_a_name(key: str) -> None:
    with pytest.raises(ValueError, match="branch_name_invalid"):
        branch_name(key, ATTEMPT, 1, CHANGESET, branch_format="feature/{key}")


def test_a_key_too_long_for_the_limit_is_refused() -> None:
    with pytest.raises(ValueError, match="branch_name_invalid"):
        branch_name("A" * 64 + "-1", ATTEMPT, 1, CHANGESET, branch_format="x" * 60 + "/{key}")


# ----- the setting ---------------------------------------------------------------------------


@pytest.mark.parametrize("value", ["", "   "])
def test_an_empty_setting_is_unset(value: str) -> None:
    assert settings(value).git_branch_format is None


def test_the_setting_is_read_trimmed_and_completed_with_the_id() -> None:
    assert settings(" feature/{key} ").git_branch_format == "feature/{key}-{id}"
    assert settings("f/{key}/{id}").git_branch_format == "f/{key}/{id}"


@pytest.mark.parametrize(
    ("value", "reason"),
    [
        ("main", r"\{key\} is required"),
        ("feature/{key_lower}", r"\{key\} is required"),
        ("feature/{key}/{summary}", r"unknown placeholder \{summary\}"),
        ("feature/{key}/{}", "unknown placeholder"),
        ("feature/{key", "only letters, digits"),
        ("feature/{key} x", "only letters, digits"),
        ("feature/{key}~1", "only letters, digits"),
        ("feature/{key}:main", "only letters, digits"),
        ("feature/{key};rm", "only letters, digits"),
        ("feature/${HOME}/{key}", "unknown placeholder"),
        ("/feature/{key}", "not a valid git branch name"),
        ("-feature/{key}", "not a valid git branch name"),
        (".feature/{key}", "not a valid git branch name"),
        ("feature//{key}", "not a valid git branch name"),
        ("feature/../{key}", "not a valid git branch name"),
        ("feature/.x/{key}", "not a valid git branch name"),
        ("x.lock/{key}", "not a valid git branch name"),
        ("{id}/{key}/", "not a valid git branch name"),
        ("{id}/{key}.lock", "not a valid git branch name"),
        ("refs/heads/{key}", "not a valid git branch name"),
        ("feature{key}", "separate"),
        ("feature/{key}x{id}", "separate"),
        ("feature/{key}-{id}0", "separate"),
        ("x" * MAX_BRANCH_LENGTH + "/{key}", "longer than"),
    ],
)
def test_a_bad_format_stops_the_start_with_the_reason(value: str, reason: str) -> None:
    with pytest.raises(ValidationError, match=f"GIT_BRANCH_FORMAT.*{reason}"):
        settings(value)


def test_checking_a_checked_format_changes_nothing() -> None:
    once = checked_branch_format("feature/{key}")
    assert checked_branch_format(once) == once


# ----- the publisher's guard -----------------------------------------------------------------


@pytest.mark.parametrize(
    "branch",
    [
        "main",
        "develop",
        "release/1.0",
        "feature/KAN-67",  # a person's branch: no ACCA id
        "feature/0123456789ab",  # no issue key
        "feature/KAN-67-0123456789abc",
        "refs/heads/KAN-67-0123456789ab",
        "feature/../KAN-67-0123456789ab",
        "feature/KAN-67-0123456789ab?x=1",
        "feature/KAN-67-0123456789ab/",
    ],
)
async def test_a_name_acca_could_not_have_generated_is_never_written(
    tmp_path: Path, branch: str
) -> None:
    assert not is_delivery_branch(branch)
    with pytest.raises(DeliveryError) as exc:
        await publisher(tmp_path).publish(base_request(branch=branch))
    assert exc.value.code == "delivery_request_invalid"
    with pytest.raises(DeliveryError):
        await publisher(tmp_path).update_existing_branch(
            base_request(branch=branch, pull_request=None), pr_number=1
        )


@pytest.mark.parametrize("branch", ["aica/shop-1-a1-0123456789ab", "feature/SHOP-1-0123456789ab"])
async def test_the_default_branch_is_never_written_even_if_it_looks_like_ours(
    tmp_path: Path, branch: str
) -> None:
    request = base_request(branch=branch, target=target(default_branch=branch))
    with pytest.raises(DeliveryError) as exc:
        await publisher(tmp_path).publish(request)  # NoNetwork: nothing is sent
    assert exc.value.code == "delivery_request_invalid"


async def test_a_custom_branch_is_delivered_retried_and_revised(tmp_path: Path) -> None:
    rig = publish_rig(tmp_path)
    branch = branch_name("SHOP-1", ATTEMPT, 1, CHANGESET, branch_format="bugfix/acme/{key}")
    rig.request = replace(rig.request, branch=branch)
    first = await rig.publish()
    assert first.outcome is DeliveryOutcome.PULL_REQUEST_CREATED, first.failure_code
    assert rig.hub.ref(branch) == first.commit_sha and rig.hub.ref("main") == rig.base
    again = await rig.publish()  # a resumed delivery reuses its branch and pull request
    assert again.commit_sha == first.commit_sha and len(rig.hub.pulls) == 1
    assert first.pr_number and first.commit_sha
    revised = await rig.publisher.update_existing_branch(
        revision_request(rig, first.commit_sha), pr_number=first.pr_number
    )
    assert revised.outcome is DeliveryOutcome.PULL_REQUEST_UPDATED, revised.failure_code
    assert rig.hub.ref(branch) == revised.commit_sha
    assert rig.hub.patches == [{"sha": revised.commit_sha, "force": False}]


async def test_only_the_one_revised_branch_can_be_patched() -> None:
    sent: list[str] = []

    def record(request: httpx.Request) -> httpx.Response:
        sent.append(request.url.path)
        return httpx.Response(200, json={})

    base = "/repos/acme/shop-service/git/refs/heads/"
    own = base + "feature/KAN-67-0123456789ab"
    async with httpx.AsyncClient(
        base_url="https://api.github.com", transport=httpx.MockTransport(record)
    ) as client:
        api = _Api(client, pat_auth(), later_policy(), fast_forward_path=own)
        for path, force in (
            (base + "main", False),
            (base + "feature/KAN-68-0123456789ab", False),
            (base + "aica/shop-1-a1-0123456789ab", False),
            (own.replace("shop-service", "other"), False),
            (own, True),
        ):
            with pytest.raises(DeliveryError):
                await api.call("PATCH", path, json={"sha": "a" * 40, "force": force})
        assert sent == []
        await api.call("PATCH", own, json={"sha": "a" * 40, "force": False})
    assert sent == [own]
