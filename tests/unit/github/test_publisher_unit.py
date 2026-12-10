"""Gate D.1: publisher preflight (no I/O) and remaining remote edge cases."""

import base64
import re
import uuid
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.delivery.errors import DeliveryError
from ai_code_change_agent.application.git_providers.delivery import (
    BaselineEntry,
    DeliveryRequest,
    DeliveryTarget,
    PullRequestSpec,
)
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.integrations.github.authentication import single_owner
from ai_code_change_agent.integrations.github.publisher import GitHubPublisher
from ai_code_change_agent.orchestration.transient import transient_cause
from tests.support.fake_github import FAKE_PAT, Fault, later_policy, pat_auth
from tests.support.publishing import IDENTITY, publish_rig


class NoNetwork:
    def __init__(self) -> None:
        self.calls = 0

    def handle(self, request: Any) -> Any:  # pragma: no cover - must never run
        self.calls += 1
        raise AssertionError("no request expected")


def base_request(**over: Any) -> DeliveryRequest:
    target = DeliveryTarget(
        repository_id=uuid.uuid4(), git_provider="github", provider_repository_id="424242",
        owner="acme", name="shop-service", default_branch="main",
    )  # fmt: skip
    req = DeliveryRequest(
        target=target, base_commit_sha="a" * 40, baseline_tree_hash="1" * 64,
        result_tree_hash="2" * 64, branch="aica/shop-1-a1-0123456789ab",
        changes=(FileChange("src/app.py", ChangeOp.MODIFY, b"x"),), commit_message="m",
        commit_time=datetime(2026, 1, 1, tzinfo=UTC), manifest_sha256="3" * 64,
        baseline=(BaselineEntry("src/app.py", False, "4" * 64),),
        pull_request=PullRequestSpec("t", "b"),
    )  # fmt: skip
    return replace(req, **over)


def publisher(tmp_path: Path) -> GitHubPublisher:
    import httpx

    guard = NoNetwork()
    return GitHubPublisher(
        identity=IDENTITY,
        credentials=single_owner("acme", pat_auth()),
        transport=httpx.MockTransport(guard.handle),
        policy=later_policy(),
    )


def target(**kw: Any) -> DeliveryTarget:
    return replace(base_request().target, **kw)


@pytest.mark.parametrize(
    ("over", "code"),
    [
        ({"target": target(git_provider="gitlab")}, "target_identity_invalid"),
        ({"target": target(owner="a/b")}, "target_identity_invalid"),
        ({"target": target(name="x?y")}, "target_identity_invalid"),
        ({"target": target(provider_repository_id="abc")}, "target_identity_invalid"),
        ({"target": target(default_branch="main..rm")}, "target_identity_invalid"),
        ({"branch": "main"}, "delivery_request_invalid"),
        ({"branch": "refs/heads/main"}, "delivery_request_invalid"),
        ({"base_commit_sha": "a" * 64}, "delivery_request_invalid"),
        ({"pull_request": None}, "delivery_request_invalid"),
        ({"baseline": ()}, "delivery_request_invalid"),
        ({"changes": ()}, "delivery_request_invalid"),
        ({"result_tree_hash": "z"}, "delivery_request_invalid"),
        ({"changes": (FileChange("../etc/passwd", ChangeOp.CREATE, b"x"),)}, "unsafe_path"),
        ({"changes": (FileChange(".github/workflows/x.yml", ChangeOp.CREATE, b"x"),)},
         "protected_path"),
        ({"changes": (FileChange("a.py", ChangeOp.DELETE, b"x"),)}, "delivery_request_invalid"),
        ({"changes": (FileChange("a.py", ChangeOp.CREATE, None),)}, "delivery_request_invalid"),
    ],
)  # fmt: skip
async def test_preflight_refuses_before_any_request(
    tmp_path: Path, over: dict[str, Any], code: str
) -> None:
    with pytest.raises(DeliveryError) as err:
        await publisher(tmp_path).publish(base_request(**over))
    assert err.value.code == code


# ---- end to end against the git-backed fake (no network) ----------------------------------
async def test_a_verified_draft_pull_request_is_created_on_the_pinned_base(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    receipt = await x.publish()
    assert receipt.outcome.value == "PULL_REQUEST_CREATED" and receipt.created
    (pr,) = x.hub.pulls.values()
    assert pr["draft"] is True and pr["base"]["ref"] == "main"
    assert pr["maintainer_can_modify"] is False
    assert "SHOP-1" in pr["title"] and pr["body"] == x.request.pull_request.body  # type: ignore[union-attr]
    assert receipt.base_branch == "main" and receipt.branch == x.request.branch
    assert pr["head"]["sha"] == receipt.commit_sha == receipt.pr_head_sha
    assert x.hub.git("rev-parse", f"{receipt.commit_sha}^") == x.base
    assert (
        x.hub.git("show", f"{receipt.commit_sha}:src/app.py")
        == "def greet():\n    return 'Goodbye'"
    )
    assert x.hub.ref("main") == x.base  # the default branch is never written
    for method, path in x.hub.writes():
        assert method == "POST" and "merge" not in path
    for request in x.hub.requests:  # every call: exactly the PAT headers, never the token in a URL
        assert request.headers["authorization"] == f"Bearer {FAKE_PAT}"
        assert request.headers["accept"] == "application/vnd.github+json"
        assert request.headers["x-github-api-version"] == "2022-11-28"
        assert FAKE_PAT not in str(request.url)
        assert FAKE_PAT.encode() not in request.content  # nor in a commit, tree or PR body
    assert FAKE_PAT not in repr(receipt)


async def test_a_repeated_delivery_reuses_the_branch_and_pull_request(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    first = await x.publish()
    mark = len(x.hub.calls)
    second = await x.publish()
    assert second.outcome.value == "PULL_REQUEST_CREATED" and not second.created
    assert second.pr_number == first.pr_number and len(x.hub.pulls) == 1
    calls = x.hub.calls[mark:]
    assert [p for m, p in calls if m != "GET"] == []  # no write
    steps = [(s.name, s.status) for s in second.progress]
    assert ("ref", "REUSED") in steps and ("pull_request", "REUSED") in steps


async def test_a_repository_removed_from_the_token_is_refused(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    x.hub.accessible = set()
    receipt = await x.publish()
    assert receipt.failure_code == "repository_operation_not_authorized" and x.hub.pulls == {}
    assert x.hub.writes() == []


async def test_a_token_without_write_permission_creates_nothing(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    x.hub.granted["contents"] = "read"
    receipt = await x.publish()
    assert receipt.failure_code == "github_required_permission_missing" and receipt.branch is None
    assert receipt.failure_operation == "contents"
    assert x.hub.ref(x.request.branch) is None and x.hub.pulls == {}


async def test_a_changed_file_whose_remote_bytes_differ_is_refused(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(
        Fault(
            "GET",
            r"/git/blobs/",
            status=200,
            body={
                "encoding": "base64",
                "content": base64.b64encode(b"tampered").decode(),
            },
        )
    )
    receipt = await x.publish()
    assert receipt.failure_code == "baseline_mismatch" and x.hub.pulls == {}


async def test_a_server_error_on_a_write_is_an_unknown_outcome(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(Fault("POST", r"/git/trees$", status=502))
    receipt = await x.publish()
    assert receipt.outcome.value == "DELIVERY_OUTCOME_UNKNOWN"


async def test_a_forbidden_write_is_a_permission_failure(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(Fault("POST", r"/git/blobs$", status=403))
    receipt = await x.publish()
    assert receipt.failure_code == "github_required_permission_missing"
    assert receipt.failure_operation == "contents"


async def test_an_unexpected_status_on_a_read_is_a_definite_failure_not_an_outage(
    tmp_path: Path,
) -> None:
    """A 403 that is not a rate limit is an answer, not a 5xx: its own non-transient code."""
    x = publish_rig(tmp_path)
    x.hub.faults.append(Fault("GET", r"/git/ref/heads/", status=403))
    receipt = await x.publish()
    assert receipt.outcome.value == "DELIVERY_FAILED"
    assert receipt.failure_code == "provider_response_unexpected" and receipt.branch is None
    assert transient_cause(DeliveryError(receipt.failure_code)) is None


async def test_a_ref_created_concurrently_with_the_same_commit_is_reused(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(Fault("GET", r"/git/ref/heads/", status=404))  # looked absent at first
    x.hub.faults.append(Fault("POST", r"/git/refs$", when="after", status=422))
    receipt = await x.publish()
    assert receipt.outcome.value == "PULL_REQUEST_CREATED"


async def test_a_pull_request_that_cannot_be_re_read_is_not_claimed(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(Fault("GET", r"/pulls/\d+$", status=404))
    receipt = await x.publish()
    assert receipt.outcome.value == "DELIVERY_OUTCOME_UNKNOWN"
    assert (await x.publish()).outcome.value == "PULL_REQUEST_CREATED"  # reconciled later


async def test_a_pull_request_url_on_another_host_is_refused(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    original = x.hub._get_pull

    def evil(*args: Any) -> Any:
        response = original(*args)
        body = response.json() | {"html_url": "https://evil.example/acme/shop-service/pull/1"}
        import httpx

        return httpx.Response(200, json=body)

    x.hub._get_pull = evil  # type: ignore[method-assign,assignment]
    receipt = await x.publish()
    assert receipt.outcome.value != "PULL_REQUEST_CREATED" and receipt.failure_code


# ---- write-path edge cases: rate limits, timeouts, reconciliation, auth, rejections ----------
def posts(x: Any, pattern: str) -> list[str]:
    """POSTs to the repository API whose path matches the pattern."""
    return [p for m, p in x.hub.calls if m == "POST" and re.search(pattern, p)]


RATE_LIMITS = [
    pytest.param(403, {"x-ratelimit-remaining": "0"}, id="403-remaining-0"),
    pytest.param(429, {"retry-after": "60"}, id="429-retry-after"),
]


@pytest.mark.parametrize(("status", "headers"), RATE_LIMITS)
async def test_a_rate_limited_ref_creation_is_a_typed_failure_and_writes_no_branch(
    tmp_path: Path, status: int, headers: dict[str, str]
) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(Fault("POST", r"/git/refs$", status=status, headers=headers))
    receipt = await x.publish()
    assert receipt.outcome.value == "DELIVERY_FAILED"  # rejected before applying: not unknown
    assert receipt.failure_code == "provider_rate_limited" and receipt.branch is None
    assert x.hub.ref(x.request.branch) is None and x.hub.pulls == {}
    assert len(posts(x, r"/git/refs$")) == 1 and posts(x, r"/pulls$") == []  # never re-sent
    retry = await x.publish()  # a later delivery creates the branch once
    assert retry.outcome.value == "PULL_REQUEST_CREATED" and len(x.hub.pulls) == 1
    assert x.hub.ref(x.request.branch) == retry.commit_sha


@pytest.mark.parametrize(("status", "headers"), RATE_LIMITS)
async def test_a_rate_limited_pull_request_creation_reports_the_branch_and_no_pull_request(
    tmp_path: Path, status: int, headers: dict[str, str]
) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(Fault("POST", r"/pulls$", status=status, headers=headers))
    receipt = await x.publish()
    assert receipt.outcome.value == "GITHUB_BRANCH_PUBLISHED"
    assert receipt.failure_code == "provider_rate_limited" and receipt.pr_number is None
    assert receipt.branch == x.request.branch and x.hub.pulls == {}
    assert len(posts(x, r"/pulls$")) == 1  # not retried inside the delivery
    retry = await x.publish()
    assert retry.outcome.value == "PULL_REQUEST_CREATED" and retry.created
    assert len(x.hub.pulls) == 1 and len(posts(x, r"/git/refs$")) == 1  # branch reused


@pytest.mark.parametrize("when", ["before", "after"])
async def test_a_timed_out_ref_creation_is_unknown_and_the_retry_looks_before_creating(
    tmp_path: Path, when: str
) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(Fault("POST", r"/git/refs$", when=when, timeout=True))
    receipt = await x.publish()
    assert receipt.outcome.value == "DELIVERY_OUTCOME_UNKNOWN" and receipt.branch is None
    assert [(s.name, s.status) for s in receipt.progress][-1] == ("ref", "UNKNOWN")
    assert x.hub.pulls == {}
    first = len(x.hub.calls)
    retry = await x.publish()
    second = x.hub.calls[first:]
    lookup = second.index(("GET", f"/repos/acme/shop-service/git/ref/heads/{x.request.branch}"))
    assert all(m == "GET" for m, _p in second[:lookup])
    assert retry.outcome.value == "PULL_REQUEST_CREATED" and len(x.hub.pulls) == 1
    ref_posts = [p for m, p in second if m == "POST" and p.endswith("/git/refs")]
    if when == "after":  # GitHub created it: discovered and reused, nothing rewritten
        assert ref_posts == [] and ("ref", "REUSED") in [(s.name, s.status) for s in retry.progress]
        assert not any(m == "POST" and "/git/" in p for m, p in second)
    else:  # it was never created: created exactly once now
        assert len(ref_posts) == 1
    assert x.hub.ref(x.request.branch) == retry.commit_sha


async def test_a_pull_request_created_behind_a_timeout_is_adopted_not_duplicated(
    tmp_path: Path,
) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(Fault("POST", r"/pulls$", when="after", timeout=True))
    receipt = await x.publish()
    assert receipt.outcome.value == "DELIVERY_OUTCOME_UNKNOWN" and receipt.pr_number is None
    assert [(s.name, s.status) for s in receipt.progress][-1] == ("pull_request", "UNKNOWN")
    assert len(x.hub.pulls) == 1  # GitHub did create it
    first = len(x.hub.calls)
    retry = await x.publish()
    second = x.hub.calls[first:]
    assert retry.outcome.value == "PULL_REQUEST_CREATED" and not retry.created
    assert len(posts(x, r"/pulls$")) == 1  # exactly one creation across both runs
    assert [p for m, p in second if m != "GET"] == []
    ((number, pr),) = x.hub.pulls.items()
    assert (
        retry.pr_number == number and ("GET", f"/repos/acme/shop-service/pulls/{number}") in second
    )
    # the fake hub's own state: the PR this run created is a draft. Adoption itself matches on
    # head branch and base only (a human may have marked it ready), so draft is not re-checked.
    assert pr["draft"] is True and pr["base"]["ref"] == "main"
    assert pr["head"]["ref"] == x.request.branch and pr["head"]["sha"] == retry.commit_sha
    assert retry.pr_head_sha == retry.commit_sha and retry.base_branch == "main"


async def test_an_invalid_token_is_refused_before_any_write(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    x.hub.token_valid = False  # revoked or expired: GitHub answers 401
    receipt = await x.publish()
    assert receipt.outcome.value == "DELIVERY_FAILED"
    assert receipt.failure_code == "github_token_invalid" and receipt.branch is None
    assert x.hub.writes() == [] and x.hub.calls == [("GET", "/repos/acme/shop-service")]
    assert (
        transient_cause(DeliveryError(receipt.failure_code)) is None
    )  # never retried as an outage
    assert FAKE_PAT not in repr(receipt)


async def test_a_write_answered_401_is_a_typed_auth_failure_and_not_re_sent(
    tmp_path: Path,
) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(Fault("POST", r"/pulls$", status=401, times=3))
    receipt = await x.publish()
    assert receipt.outcome.value == "GITHUB_BRANCH_PUBLISHED"
    assert receipt.failure_code == "github_token_invalid" and receipt.pr_number is None
    assert len(posts(x, r"/pulls$")) == 1  # a static token: re-sending cannot help
    assert x.hub.pulls == {}


@pytest.mark.parametrize("status", [404, 403])
async def test_a_repository_that_cannot_be_found_is_refused_before_any_write(
    tmp_path: Path, status: int
) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(Fault("GET", r"^/repos/acme/shop-service$", status=status))
    receipt = await x.publish()
    assert receipt.outcome.value == "DELIVERY_FAILED"
    assert receipt.failure_code == "repository_operation_not_authorized" and receipt.branch is None
    assert posts(x, r".") == [] and receipt.progress == ()


async def test_a_pull_request_rejected_by_validation_is_not_claimed(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(
        Fault("POST", r"/pulls$", status=422, body={"message": "Validation Failed"})
    )
    receipt = await x.publish()
    assert receipt.outcome.value == "GITHUB_BRANCH_PUBLISHED"
    assert receipt.failure_code == "pull_request_rejected"
    assert receipt.branch == x.request.branch and receipt.pr_number is None
    assert receipt.pr_url is None and x.hub.pulls == {}
    assert x.hub.ref(x.request.branch) is not None and len(posts(x, r"/pulls$")) == 1
    assert ("ref", "CREATED") in [(s.name, s.status) for s in receipt.progress]


# ---- fresh authorisation at the write boundary (simplified PAT repository resolution) --------
REPO_GET = ("GET", "/repos/acme/shop-service")


async def test_the_repository_is_rechecked_immediately_before_the_pull_request_post(
    tmp_path: Path,
) -> None:
    x = publish_rig(tmp_path)
    receipt = await x.publish()
    assert receipt.outcome.value == "PULL_REQUEST_CREATED"
    assert x.hub.calls.count(REPO_GET) == 2  # before the first write and before the PR POST
    pr_post = x.hub.calls.index(("POST", "/repos/acme/shop-service/pulls"))
    assert x.hub.calls[pr_post - 1] == REPO_GET  # nothing between the check and the POST
    mark = len(x.hub.calls)
    await x.publish()  # a reused branch and pull request: one check only, nothing written
    assert x.hub.calls[mark:].count(REPO_GET) == 1
    assert [c for c in x.hub.calls[mark:] if c[0] != "GET"] == []


async def test_access_revoked_after_the_branch_stops_before_the_pull_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    x = publish_rig(tmp_path)
    create_ref = x.publisher._create_ref

    async def then_revoked(*args: Any, **kwargs: Any) -> None:
        await create_ref(*args, **kwargs)
        # the token's grant is removed between the branch write and the pull request
        x.hub.faults.append(Fault("GET", r"^/repos/acme/shop-service$", status=404))

    monkeypatch.setattr(x.publisher, "_create_ref", then_revoked)
    receipt = await x.publish()
    assert receipt.outcome.value == "GITHUB_BRANCH_PUBLISHED"  # never reported as delivered
    assert receipt.failure_code == "repository_operation_not_authorized"
    assert receipt.pr_number is None and posts(x, r"/pulls$") == [] and x.hub.pulls == {}


async def test_a_token_without_pull_request_write_names_the_missing_operation(
    tmp_path: Path,
) -> None:
    x = publish_rig(tmp_path)
    x.hub.granted["pull_requests"] = "read"
    receipt = await x.publish()
    assert receipt.outcome.value == "GITHUB_BRANCH_PUBLISHED" and receipt.pr_number is None
    assert receipt.failure_code == "github_required_permission_missing"
    assert receipt.failure_operation == "pull_requests" and x.hub.pulls == {}
    assert transient_cause(DeliveryError(receipt.failure_code)) is None  # terminal


async def test_a_token_without_pull_request_read_names_the_missing_operation(
    tmp_path: Path,
) -> None:
    x = publish_rig(tmp_path)
    x.hub.granted["pull_requests"] = "none"
    receipt = await x.publish()
    assert receipt.failure_code == "github_required_permission_missing"
    assert receipt.failure_operation == "pull_requests" and posts(x, r"/pulls$") == []


def test_preflight_accepts_a_default_branch_with_a_slash(tmp_path: Path) -> None:
    publisher(tmp_path)._preflight(base_request(target=target(default_branch="release/1.x")))


# ---- write refusals, conflicts and mismatches (each has its own fixed code) -------------------
@pytest.mark.parametrize("step", ["blobs", "trees", "commits"])
@pytest.mark.parametrize("status", [404, 410, 451])
async def test_a_write_to_a_repository_the_token_lost_is_an_access_failure_not_a_mismatch(
    tmp_path: Path, step: str, status: int
) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(Fault("POST", rf"/git/{step}$", status=status))
    receipt = await x.publish()
    assert receipt.outcome.value == "DELIVERY_FAILED" and receipt.branch is None
    assert receipt.failure_code == "repository_operation_not_authorized"
    assert x.hub.ref(x.request.branch) is None and x.hub.pulls == {}


@pytest.mark.parametrize("step", ["blobs", "trees", "commits"])
async def test_a_write_rejected_as_invalid_is_not_reported_as_a_tree_mismatch(
    tmp_path: Path, step: str
) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(
        Fault("POST", rf"/git/{step}$", status=422, body={"message": "Validation Failed"})
    )
    receipt = await x.publish()
    assert receipt.failure_code == "provider_response_unexpected"
    assert x.hub.ref(x.request.branch) is None and x.hub.pulls == {}


async def test_a_branch_that_exists_with_another_commit_is_never_overwritten(
    tmp_path: Path,
) -> None:
    x = publish_rig(tmp_path)
    x.hub.git("update-ref", f"refs/heads/{x.request.branch}", x.base)  # same name, other commit
    receipt = await x.publish()
    assert receipt.failure_code == "branch_conflict"
    assert receipt.outcome.value == "DELIVERY_FAILED" and x.hub.writes() == []
    assert x.hub.ref(x.request.branch) == x.base and x.hub.pulls == {}


@pytest.mark.parametrize("state", ["closed", "merged"])
async def test_a_closed_or_merged_pull_request_for_the_branch_is_a_conflict(
    tmp_path: Path, state: str
) -> None:
    x = publish_rig(tmp_path)
    assert (await x.publish()).outcome.value == "PULL_REQUEST_CREATED"
    pr = x.hub.pulls[1]
    pr["state"] = "closed"
    if state == "merged":
        pr["merged"], pr["merged_at"] = True, "2026-01-02T00:00:00Z"
    receipt = await x.publish()
    assert receipt.failure_code == "pull_request_conflict"
    assert receipt.outcome.value == "GITHUB_BRANCH_PUBLISHED" and len(x.hub.pulls) == 1
    assert len(posts(x, r"/pulls$")) == 1  # no second pull request is opened


async def test_a_default_branch_changed_since_the_target_was_stored_is_refused(
    tmp_path: Path,
) -> None:
    x = publish_rig(tmp_path)
    x.hub.default_branch = "develop"
    receipt = await x.publish()
    assert receipt.failure_code == "base_branch_not_allowed" and receipt.branch is None
    assert x.hub.writes() == []


async def test_a_commit_with_other_metadata_is_refused_before_any_ref(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    real = x.hub._post_commit

    def other_commit(request: Any, data: dict[str, Any]) -> Any:
        import httpx

        body = real(request, data).json() | {"sha": "f" * 40}
        return httpx.Response(201, json=body)

    x.hub._post_commit = other_commit  # type: ignore[method-assign,assignment]
    receipt = await x.publish()
    assert receipt.failure_code == "commit_mismatch" and receipt.branch is None
    assert x.hub.ref(x.request.branch) is None and posts(x, r"/git/refs$") == []


async def test_a_commit_response_with_another_tree_is_a_tree_mismatch(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(
        Fault("POST", r"/git/commits$", when="after", status=201,
              body={"sha": "f" * 40, "tree": {"sha": "e" * 40}})
    )  # fmt: skip
    receipt = await x.publish()
    assert receipt.failure_code == "delivery_tree_mismatch" and receipt.branch is None
    assert x.hub.ref(x.request.branch) is None


async def test_a_failed_commit_post_creates_no_branch_and_no_pull_request(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    x.hub.faults.append(Fault("POST", r"/git/commits$", status=500))
    receipt = await x.publish()
    assert receipt.outcome.value == "DELIVERY_OUTCOME_UNKNOWN"  # a 5xx write may have applied
    assert [(s.name, s.status) for s in receipt.progress][-1] == ("commit", "UNKNOWN")
    assert x.hub.ref(x.request.branch) is None and x.hub.pulls == {}
    retry = await x.publish()  # the retry reconciles from re-reads and creates everything once
    assert retry.outcome.value == "PULL_REQUEST_CREATED" and len(x.hub.pulls) == 1


async def test_a_default_branch_with_a_slash_is_the_pull_request_base(tmp_path: Path) -> None:
    x = publish_rig(tmp_path)
    x.hub.git("branch", "-m", "main", "release/2025")
    x.hub.default_branch = "release/2025"
    x.request = replace(x.request, target=target(default_branch="release/2025"))
    receipt = await x.publish()
    assert receipt.outcome.value == "PULL_REQUEST_CREATED" and receipt.base_branch == "release/2025"
    (pr,) = x.hub.pulls.values()
    assert pr["base"]["ref"] == "release/2025"
    assert x.hub.ref("release/2025") == x.base  # never written
    again = await x.publish()  # the PR lookup (base=release/2025) adopts it, nothing is written
    assert again.pr_number == receipt.pr_number and not again.created
