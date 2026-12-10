"""ADR-022: the publisher's one ref update, a same-PR review revision (`update_existing_branch`).

A real Git repository behind the fake GitHub: the first delivery creates the branch and the draft
pull request; a revision adds ONE commit whose parent is the pull request's head and fast-forwards
the branch with `force: false`. Never a second pull request, never a force, never an overwrite of
a moved branch, nothing at all for a closed pull request or a revoked token."""

import hashlib
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from ai_code_change_agent.application.delivery.errors import DeliveryError
from ai_code_change_agent.application.git_providers.delivery import (
    BaselineEntry,
    DeliveryOutcome,
    DeliveryRequest,
)
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.application.workspaces.paths import tree_hash
from ai_code_change_agent.integrations.github.authentication import single_owner
from ai_code_change_agent.integrations.github.publisher import GitHubPublisher, _Api
from tests.support.fake_github import Fault, later_policy, pat_auth
from tests.support.github_repos import blob_bytes
from tests.support.publishing import IDENTITY, PublishRig, publish_rig

FIX = (FileChange("src/app.py", ChangeOp.MODIFY, b"def greet():\n    return 'Bye'\n"),)


async def delivered(tmp_path: Path) -> tuple[PublishRig, int, str]:
    rig = publish_rig(tmp_path)
    receipt = await rig.publish()
    assert receipt.outcome is DeliveryOutcome.PULL_REQUEST_CREATED and receipt.pr_number
    assert receipt.commit_sha
    return rig, receipt.pr_number, receipt.commit_sha


def revision_request(rig: PublishRig, head: str, changes=FIX) -> DeliveryRequest:  # type: ignore[no-untyped-def]
    files = blob_bytes(rig.hub.bare, head)
    platform = {p: (x, hashlib.sha256(c).hexdigest()) for p, (c, x) in files.items()}
    for c in changes:
        assert c.content is not None
        platform[c.path] = (
            platform.get(c.path, (False, ""))[0],
            hashlib.sha256(c.content).hexdigest(),
        )
    return replace(
        rig.request,
        base_commit_sha=head,
        baseline=tuple(
            BaselineEntry(p, x, hashlib.sha256(c).hexdigest()) for p, (c, x) in files.items()
        ),
        result_tree_hash=tree_hash((p, x, h) for p, (x, h) in platform.items()),
        changes=changes,
        commit_message="AI Code Change: SHOP-1 (attempt 2, review revision 1)\n",
        commit_time=datetime(2026, 1, 2, tzinfo=UTC),
        pull_request=None,
    )


async def test_a_revision_fast_forwards_the_same_branch_and_never_opens_a_second_pr(
    tmp_path: Path,
) -> None:
    rig, number, head = await delivered(tmp_path)
    before = list(rig.hub.writes())
    receipt = await rig.publisher.update_existing_branch(
        revision_request(rig, head), pr_number=number
    )
    assert receipt.outcome is DeliveryOutcome.PULL_REQUEST_UPDATED, receipt.failure_code
    new = rig.hub.ref(rig.request.branch)
    assert new == receipt.commit_sha == receipt.pr_head_sha and new != head
    assert rig.hub.git("rev-list", "--parents", "-n1", str(new)).split()[1:] == [head]
    assert len(rig.hub.pulls) == 1 and rig.hub.pulls[number]["head"]["sha"] == new
    writes = rig.hub.writes()[len(before) :]
    assert ("POST", "/repos/acme/shop-service/pulls") not in writes
    assert [w for w in writes if w[0] == "PATCH"] == [
        ("PATCH", f"/repos/acme/shop-service/git/refs/heads/{rig.request.branch}")
    ]
    assert rig.hub.patches == [{"sha": new, "force": False}]  # never a force
    assert receipt.pr_url == f"https://github.com/acme/shop-service/pull/{number}"


async def test_a_retried_revision_reconciles_with_its_own_commit(tmp_path: Path) -> None:
    rig, number, head = await delivered(tmp_path)
    request = revision_request(rig, head)
    first = await rig.publisher.update_existing_branch(request, pr_number=number)
    again = await rig.publisher.update_existing_branch(request, pr_number=number)
    assert again.outcome is DeliveryOutcome.PULL_REQUEST_UPDATED
    assert again.commit_sha == first.commit_sha and len(rig.hub.patches) == 1


async def test_a_branch_moved_by_someone_else_is_pr_head_changed_and_never_overwritten(
    tmp_path: Path,
) -> None:
    rig, number, head = await delivered(tmp_path)
    human = rig.hub.push(rig.request.branch, {"src/app.py": b"human edit\n"})
    receipt = await rig.publisher.update_existing_branch(
        revision_request(rig, head), pr_number=number
    )
    assert receipt.outcome is DeliveryOutcome.DELIVERY_FAILED
    assert receipt.failure_code == "pr_head_changed"
    assert rig.hub.ref(rig.request.branch) == human and rig.hub.patches == []


async def test_a_head_that_moves_between_the_read_and_the_update_is_refused(
    tmp_path: Path,
) -> None:
    """GitHub refuses a non-fast-forward with 422 (force false); the branch keeps the other push."""
    rig, number, head = await delivered(tmp_path)
    real = rig.hub._patch_ref
    pushed: list[str] = []

    def racing(r, data, branch):  # type: ignore[no-untyped-def]
        pushed.append(rig.hub.push(branch, {"src/race.py": b"x\n"}))
        return real(r, data, branch)

    rig.hub._patch_ref = racing  # type: ignore[method-assign]
    receipt = await rig.publisher.update_existing_branch(
        revision_request(rig, head), pr_number=number
    )
    assert receipt.failure_code == "pr_head_changed"
    assert rig.hub.ref(rig.request.branch) == pushed[0]


@pytest.mark.parametrize("state", ["closed", "merged"])
async def test_a_closed_or_merged_pull_request_gets_no_write(tmp_path: Path, state: str) -> None:
    rig, number, head = await delivered(tmp_path)
    before = len(rig.hub.writes())
    if state == "merged":
        rig.hub.pulls[number].update({"state": "closed", "merged": True, "merged_at": "2026-01-01"})
    else:
        rig.hub.pulls[number]["state"] = "closed"
    receipt = await rig.publisher.update_existing_branch(
        revision_request(rig, head), pr_number=number
    )
    assert receipt.failure_code == "revision_pr_closed"
    assert len(rig.hub.writes()) == before


async def test_a_revoked_token_stops_before_any_write(tmp_path: Path) -> None:
    rig, number, head = await delivered(tmp_path)
    before = len(rig.hub.writes())
    rig.hub.token_valid = False
    receipt = await rig.publisher.update_existing_branch(
        revision_request(rig, head), pr_number=number
    )
    assert receipt.failure_code == "github_token_invalid"
    assert len(rig.hub.writes()) == before


async def test_a_grant_removed_from_the_owner_token_stops_before_any_write(
    tmp_path: Path,
) -> None:
    rig, number, head = await delivered(tmp_path)
    before = len(rig.hub.writes())
    rig.hub.accessible = set()
    receipt = await rig.publisher.update_existing_branch(
        revision_request(rig, head), pr_number=number
    )
    assert receipt.failure_code == "repository_operation_not_authorized"
    assert len(rig.hub.writes()) == before


async def test_an_owner_without_a_credential_is_refused(tmp_path: Path) -> None:
    rig, number, head = await delivered(tmp_path)
    other = GitHubPublisher(
        identity=IDENTITY,
        credentials=single_owner("someone-else", pat_auth()),
        transport=rig.hub.transport(),
        policy=later_policy(),
    )
    receipt = await other.update_existing_branch(revision_request(rig, head), pr_number=number)
    assert receipt.failure_code == "github_owner_not_configured"


async def test_an_unknown_ref_update_outcome_is_reported_unknown(tmp_path: Path) -> None:
    rig, number, head = await delivered(tmp_path)
    rig.hub.faults.append(Fault("PATCH", r"/git/refs/heads/", when="after", timeout=True))
    receipt = await rig.publisher.update_existing_branch(
        revision_request(rig, head), pr_number=number
    )
    assert receipt.outcome is DeliveryOutcome.DELIVERY_OUTCOME_UNKNOWN
    retry = await rig.publisher.update_existing_branch(
        revision_request(rig, head), pr_number=number
    )
    assert retry.outcome is DeliveryOutcome.PULL_REQUEST_UPDATED  # the retry reconciles


async def test_the_default_branch_is_never_a_revision_target(tmp_path: Path) -> None:
    """Refused by the local preflight, before any request (as for a first delivery)."""
    rig, number, head = await delivered(tmp_path)
    calls = len(rig.hub.calls)
    with pytest.raises(DeliveryError) as exc:
        await rig.publisher.update_existing_branch(
            replace(revision_request(rig, head), branch="main"), pr_number=number
        )
    assert exc.value.code == "delivery_request_invalid"
    assert rig.hub.patches == [] and len(rig.hub.calls) == calls


async def test_the_pull_request_reader_reports_the_live_state(tmp_path: Path) -> None:
    rig, number, head = await delivered(tmp_path)
    state = await rig.publisher.pull_request(rig.request.target, number)
    assert state.open and state.head_sha == head and state.head_ref == rig.request.branch
    assert state.base_ref == "main" and state.head_repository_id == "424242"
    rig.hub.token_valid = False
    with pytest.raises(DeliveryError) as exc:
        await rig.publisher.pull_request(rig.request.target, number)
    assert exc.value.code == "github_token_invalid"


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/repos/acme/shop-service/git/refs/heads/aica/shop-1-a1-0123456789ab",
         {"sha": "a" * 40, "force": True}),
        ("/repos/acme/shop-service/git/refs/heads/main", {"sha": "a" * 40, "force": False}),
        ("/repos/acme/shop-service/git/refs/heads/aica/shop-1-a1-0123456789ab",
         {"sha": "a" * 40}),
        ("/repos/acme/shop-service/pulls/1", {"sha": "a" * 40, "force": False}),
    ],
)  # fmt: skip
async def test_no_other_patch_can_leave_the_adapter(path: str, body: dict[str, object]) -> None:
    def refuse(request: httpx.Request) -> httpx.Response:  # pragma: no cover - never sent
        raise AssertionError("request sent")

    async with httpx.AsyncClient(
        base_url="https://api.github.com", transport=httpx.MockTransport(refuse)
    ) as client:
        api = _Api(client, pat_auth(), later_policy())
        with pytest.raises(DeliveryError) as exc:
            await api.call("PATCH", path, json=body)
    assert exc.value.code == "delivery_request_invalid"
