"""Guards on the browser release workflow: it publishes and verifies, it never approves or deploys, and the
tested artifact is the pulled-by-digest one. A test is red when a guard would stop holding."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

PATH = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "browser-image-release.yml"
TEXT = PATH.read_text(encoding="utf-8")
WORKFLOW: dict[Any, Any] = yaml.safe_load(TEXT)
JOBS: dict[str, Any] = WORKFLOW["jobs"]
TRIGGERS = WORKFLOW[True]  # YAML 1.1 reads the key `on` as a boolean


def _steps(job: str) -> list[dict[str, Any]]:
    return list(JOBS[job]["steps"])


def test_it_runs_by_hand_and_on_pushes_to_the_one_release_branch_only() -> None:
    # TEMPORARY push trigger: the file is not on the default branch, so it cannot be dispatched.
    # Remove it (and this test's push half) after the first release run.
    assert set(TRIGGERS) == {"workflow_dispatch", "push"}
    assert TRIGGERS["push"] == {"branches": ["feat/browser-runtime-identity"]}  # nothing else


def test_no_permission_by_default_and_publishing_only_in_the_publish_job() -> None:
    assert WORKFLOW["permissions"] == {}
    assert JOBS["publish"]["permissions"] == {"contents": "read", "packages": "write"}
    assert JOBS["verify"]["permissions"] == {"contents": "read", "packages": "read"}
    assert set(JOBS) == {"publish", "verify"}


def test_every_third_party_action_is_pinned_to_a_full_commit_sha() -> None:
    uses = [s["uses"] for job in JOBS for s in _steps(job) if "uses" in s]
    assert uses
    for u in uses:
        assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}( *#.*)?", u), u


def test_checkout_does_not_keep_the_token() -> None:
    for job in JOBS:
        checkout = next(s for s in _steps(job) if s.get("uses", "").startswith("actions/checkout@"))
        assert checkout["with"]["persist-credentials"] is False


def test_the_only_secret_is_the_runs_own_token() -> None:
    assert set(re.findall(r"secrets\.(\w+)", TEXT)) == {"GITHUB_TOKEN"}
    assert "${{ secrets.GITHUB_TOKEN }}" not in re.sub(r"env:\n\s+GITHUB_TOKEN: [^\n]+", "", TEXT)


def test_the_token_goes_through_stdin_and_the_environment_never_an_argument() -> None:
    assert TEXT.count("--password-stdin") == 2
    logins = [ln for ln in TEXT.splitlines() if "docker login" in ln]
    assert len(logins) == 2
    assert not any(re.search(r"\s-p\s|--password[ =]", ln) for ln in logins)
    assert "set -x" not in TEXT and "build-arg" not in TEXT


def test_the_registry_login_is_gone_before_any_test_runs() -> None:
    steps = _steps("verify")
    pull = next(s for s in steps if "docker pull" in s.get("run", ""))
    assert pull["run"].rindex("docker logout") > pull["run"].index("docker pull")
    names = [s.get("name", "") for s in steps]
    assert names.index(pull["name"]) < next(i for i, n in enumerate(names) if "acceptance" in n)


def test_the_image_is_built_once_and_only_in_the_publish_job() -> None:
    assert "check_execution_image.py build --target browser" in TEXT
    assert "docker build" not in TEXT
    assert all("build" not in s.get("run", "") for s in _steps("verify"))


def test_the_tested_artifact_is_pulled_by_an_immutable_digest() -> None:
    assert JOBS["verify"]["needs"] == "publish"
    assert JOBS["verify"]["env"]["REFERENCE"] == "${{ needs.publish.outputs.reference }}"
    verify = "\n".join(s.get("run", "") for s in _steps("verify"))
    assert 'docker pull "$REFERENCE"' in verify
    assert "@sha256:[0-9a-f]{64}" in verify  # a tag is refused before the pull
    assert "BROWSER_IMAGE=$REFERENCE" in verify


def test_the_registry_login_is_removed_even_when_a_command_fails() -> None:
    for job in JOBS:
        run = "\n".join(s.get("run", "") for s in _steps(job))
        if "docker login" in run:
            assert "trap 'docker logout ghcr.io' EXIT" in run


def test_the_pushed_image_is_the_built_one_and_the_digest_is_cross_checked() -> None:
    publish = "\n".join(s.get("run", "") for s in _steps("publish"))
    assert 'docker tag "$built_id"' in publish  # the id that was built and checked, not a name
    assert "digest: " in publish and '"$refs" != "$repository@$pushed"' in publish
    assert JOBS["publish"]["env"]["BUILDX_NO_DEFAULT_ATTESTATIONS"] == "1"  # no index


def test_exactly_one_published_digest_is_required() -> None:
    publish = "\n".join(s.get("run", "") for s in _steps("publish"))
    assert "RepoDigests" in publish and "!= 1" in publish


def test_it_runs_the_existing_harness_unchanged_and_requires_linux() -> None:
    run = "\n".join(s.get("run", "") for s in _steps("verify"))
    assert "uv run --frozen python scripts/linux_sandbox_acceptance.py --require-linux" in run
    assert "--profile browser" in run
    assert "check_execution_image.py check --target browser" in run
    assert "continue-on-error" not in TEXT


def test_the_evidence_is_kept_even_when_a_step_fails() -> None:
    upload = next(
        s for s in _steps("verify") if s.get("uses", "").startswith("actions/upload-artifact@")
    )
    assert upload["if"] == "${{ always() }}"
    assert upload["with"]["if-no-files-found"] == "error"
    assert "browser-image.candidate.json" in upload["with"]["path"]


@pytest.mark.parametrize(
    "needle",
    [".env", "pull_request_target", "docker.sock", "--privileged", "git push", "gh pr", "gh release",
     "terraform", "aws ", "kubectl", "ssh ", "cosign", "release/browser-image.json"],
)  # fmt: skip
def test_it_deploys_nothing_approves_nothing_and_writes_to_no_repository(needle: str) -> None:
    code = "\n".join(line for line in TEXT.splitlines() if not line.lstrip().startswith("#"))
    assert needle not in code
