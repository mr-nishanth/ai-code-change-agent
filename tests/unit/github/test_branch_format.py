"""GIT_BRANCH_FORMAT: the team's own delivery branch names, exactly as written (a team's GitHub
rules may allow nothing else). Unset keeps ACCA's names byte for byte. The publisher stays strict:
it only writes a safe ref holding the request's issue key, never the default branch, never a
force, and never over a branch that is not this delivery's own result."""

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
from tests.support.fake_github import Fault, later_policy, pat_auth
from tests.support.publishing import PublishRig, publish_rig
from tests.unit.github.test_publisher_revision import revision_request
from tests.unit.github.test_publisher_unit import base_request, posts, publisher, target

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
    ("branch_format", "expected"),
    [
        ("KAN/{key}", "KAN/KAN-67"),
        ("feature/{key}", "feature/KAN-67"),
        ("bugfix/acme/{key}", "bugfix/acme/KAN-67"),
        ("{key}", "KAN-67"),
        ("feature/{key}_{key_lower}", "feature/KAN-67_kan-67"),
        ("team/{key}/try-{attempt}", "team/KAN-67/try-1"),
    ],
)
def test_the_branch_is_exactly_what_the_format_says(branch_format: str, expected: str) -> None:
    assert name(branch_format) == expected
    assert is_delivery_branch(expected, "KAN-67")


def test_a_format_with_the_id_places_it_itself() -> None:
    got = name("feature/{id}/{key}")
    short = got.split("/")[1]
    assert got == f"feature/{short}/KAN-67" and len(short) == 12


def test_only_the_id_or_the_attempt_number_make_each_attempt_its_own_name() -> None:
    for branch_format in ("f/{key}", "f/{key}-{id}", "f/{key}-{attempt}"):
        assert name(branch_format) == name(branch_format)  # a resumed delivery finds its branch
    assert name("f/{key}-{id}") != name("f/{key}-{id}", attempt=OTHER_ATTEMPT)
    assert name("f/{key}-{attempt}") != name("f/{key}-{attempt}", number=2)
    assert name("f/{key}") == name("f/{key}", attempt=OTHER_ATTEMPT, number=2)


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


@pytest.mark.parametrize(
    ("value", "branch"),
    [
        ("KAN/{key}", "KAN/KAN-67"),
        ("feature/{key}", "feature/KAN-67"),
        ("bugfix/acme/{key}", "bugfix/acme/KAN-67"),
        ("", "aica/kan-67-a1-0123456789ab"),
    ],
)
def test_each_team_gets_its_own_names_from_the_environment_variable(
    monkeypatch: pytest.MonkeyPatch, value: str, branch: str
) -> None:
    monkeypatch.setenv("GIT_BRANCH_FORMAT", value)
    assert name(Settings(_env_file=None).git_branch_format) == branch


@pytest.mark.parametrize("value", ["", "   "])
def test_an_empty_setting_is_unset(value: str) -> None:
    assert settings(value).git_branch_format is None


@pytest.mark.parametrize("value", ["KAN/{key}", "f/{key}/{id}", "{key}"])
def test_the_setting_is_read_trimmed_and_nothing_is_added(value: str) -> None:
    assert settings(f" {value} ").git_branch_format == value
    assert checked_branch_format(value) == value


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
        ("{key}/", "not a valid git branch name"),
        ("{key}.lock", "not a valid git branch name"),
        ("refs/heads/{key}", "not a valid git branch name"),
        ("feature{key}", "separate"),
        ("feature/{key}x", "separate"),
        ("feature/{key}{attempt}", "separate"),
        ("x" * MAX_BRANCH_LENGTH + "/{key}", "longer than"),
    ],
)
def test_a_bad_format_stops_the_start_with_the_reason(value: str, reason: str) -> None:
    with pytest.raises(ValidationError, match=f"GIT_BRANCH_FORMAT.*{reason}"):
        settings(value)


# ----- the publisher's guard (the request's issue is SHOP-1) --------------------------------


@pytest.mark.parametrize(
    "branch",
    [
        "main",
        "develop",
        "release/1.0",
        "feature/SHOP-2",  # another issue's
        "feature/SHOP-12",  # another key that starts the same
        "feature/XSHOP-1",
        "feature/shop-1",  # a custom name holds the key as written
        "aica/shop-2-a1-0123456789ab",
        "aica/shop-12-a1-0123456789ab",
        "refs/heads/SHOP-1",
        "feature/../SHOP-1",
        "feature/SHOP-1?x=1",
        "feature/SHOP-1/",
        "x" * MAX_BRANCH_LENGTH + "/SHOP-1",
    ],
)
async def test_a_branch_that_is_not_this_issues_is_never_written(
    tmp_path: Path, branch: str
) -> None:
    assert not is_delivery_branch(branch, "SHOP-1")
    with pytest.raises(DeliveryError) as exc:
        await publisher(tmp_path).publish(base_request(branch=branch))  # nothing is sent
    assert exc.value.code == "delivery_request_invalid"
    with pytest.raises(DeliveryError):
        await publisher(tmp_path).update_existing_branch(
            base_request(branch=branch, pull_request=None), pr_number=1
        )


@pytest.mark.parametrize("key", ["", "main", ".*", "SHOP-1|main"])
async def test_a_request_without_a_real_issue_key_writes_nothing(tmp_path: Path, key: str) -> None:
    with pytest.raises(DeliveryError) as exc:
        await publisher(tmp_path).publish(base_request(issue_key=key, branch="feature/SHOP-1"))
    assert exc.value.code == "delivery_request_invalid"


@pytest.mark.parametrize("branch", ["aica/shop-1-a1-0123456789ab", "feature/SHOP-1", "SHOP-1"])
async def test_the_default_branch_is_never_written_even_if_it_looks_like_ours(
    tmp_path: Path, branch: str
) -> None:
    request = base_request(branch=branch, target=target(default_branch=branch))
    with pytest.raises(DeliveryError) as exc:
        await publisher(tmp_path).publish(request)  # NoNetwork: nothing is sent
    assert exc.value.code == "delivery_request_invalid"


@pytest.mark.parametrize(
    "branch",
    [
        "bugfix/acme/SHOP-1",
        "SHOP-1",
        "aica/shop-1-a1-0123456789ab",  # created before GIT_BRANCH_FORMAT was set
        "feature/SHOP-1-3f9c1a7b2e04",  # created while an id was appended
    ],
)
async def test_a_branch_of_any_format_is_delivered_retried_and_revised(
    tmp_path: Path, branch: str
) -> None:
    rig = publish_rig(tmp_path)
    rig.request = replace(rig.request, branch=branch)
    first = await rig.publish()
    assert first.outcome is DeliveryOutcome.PULL_REQUEST_CREATED, first.failure_code
    assert rig.hub.ref(branch) == first.commit_sha and rig.hub.ref("main") == rig.base
    again = await rig.publish()  # a resumed delivery reconciles with its own branch and PR
    assert again.commit_sha == first.commit_sha and len(rig.hub.pulls) == 1
    assert first.pr_number and first.commit_sha
    revised = await rig.publisher.update_existing_branch(
        revision_request(rig, first.commit_sha), pr_number=first.pr_number
    )
    assert revised.outcome is DeliveryOutcome.PULL_REQUEST_UPDATED, revised.failure_code
    assert rig.hub.ref(branch) == revised.commit_sha
    assert rig.hub.patches == [{"sha": revised.commit_sha, "force": False}]


# ----- the branch name is already taken -----------------------------------------------------

TAKEN = "KAN/SHOP-1"


def someone_elses_branch(tmp_path: Path) -> tuple[PublishRig, str]:
    rig = publish_rig(tmp_path)
    rig.request = replace(rig.request, branch=TAKEN)
    rig.hub.git("update-ref", f"refs/heads/{TAKEN}", rig.base)
    return rig, rig.hub.push(TAKEN, {"src/theirs.py": b"x = 1\n"})


async def test_a_branch_with_someone_elses_commits_is_left_alone(tmp_path: Path) -> None:
    rig, theirs = someone_elses_branch(tmp_path)
    receipt = await rig.publish()
    assert receipt.failure_code == "branch_conflict"
    assert receipt.outcome is DeliveryOutcome.DELIVERY_FAILED and receipt.branch is None
    assert rig.hub.writes() == [] and rig.hub.ref(TAKEN) == theirs and rig.hub.pulls == {}


async def test_a_branch_with_someone_elses_open_pull_request_is_left_alone(
    tmp_path: Path,
) -> None:
    rig, theirs = someone_elses_branch(tmp_path)
    number = rig.hub.add_pull(TAKEN)
    before = dict(rig.hub.pulls[number])
    receipt = await rig.publish()
    assert receipt.failure_code == "branch_conflict"
    assert rig.hub.writes() == [] and rig.hub.ref(TAKEN) == theirs
    assert rig.hub.pulls == {number: before}


async def test_a_branch_taken_between_the_read_and_the_create_is_left_alone(
    tmp_path: Path,
) -> None:
    rig, theirs = someone_elses_branch(tmp_path)
    # the first read does not see it yet; GitHub then refuses to create it (create-only)
    rig.hub.faults.append(
        Fault("GET", rf"/git/ref/heads/{TAKEN}$", status=404, body={"message": "Not Found"})
    )
    receipt = await rig.publish()
    assert receipt.failure_code == "branch_conflict"
    assert rig.hub.ref(TAKEN) == theirs and rig.hub.pulls == {} and rig.hub.patches == []


async def test_old_closed_pull_requests_of_a_deleted_branch_do_not_block_its_reuse(
    tmp_path: Path,
) -> None:
    rig = publish_rig(tmp_path)
    rig.request = replace(rig.request, branch=TAKEN)
    old = rig.hub.add_pull(TAKEN, state="closed", head_sha="f" * 40)  # the branch is gone
    receipt = await rig.publish()
    assert receipt.outcome is DeliveryOutcome.PULL_REQUEST_CREATED, receipt.failure_code
    assert receipt.pr_number != old and rig.hub.pulls[old]["state"] == "closed"


async def test_an_open_pull_request_at_another_commit_is_never_taken_over(tmp_path: Path) -> None:
    rig = publish_rig(tmp_path)
    rig.request = replace(rig.request, branch=TAKEN)
    rig.hub.add_pull(TAKEN, head_sha="f" * 40)
    receipt = await rig.publish()
    assert receipt.failure_code == "pull_request_conflict"
    assert len(rig.hub.pulls) == 1 and posts(rig, r"/pulls$") == []


async def test_only_the_one_revised_branch_can_be_patched() -> None:
    sent: list[str] = []

    def record(request: httpx.Request) -> httpx.Response:
        sent.append(request.url.path)
        return httpx.Response(200, json={})

    base = "/repos/acme/shop-service/git/refs/heads/"
    own = base + "feature/KAN-67"
    async with httpx.AsyncClient(
        base_url="https://api.github.com", transport=httpx.MockTransport(record)
    ) as client:
        api = _Api(client, pat_auth(), later_policy(), fast_forward_path=own)
        for path, force in (
            (base + "main", False),
            (base + "feature/KAN-68", False),
            (base + "aica/shop-1-a1-0123456789ab", False),
            (own.replace("shop-service", "other"), False),
            (own, True),
        ):
            with pytest.raises(DeliveryError):
                await api.call("PATCH", path, json={"sha": "a" * 40, "force": force})
        assert sent == []
        await api.call("PATCH", own, json={"sha": "a" * 40, "force": False})
    assert sent == [own]
