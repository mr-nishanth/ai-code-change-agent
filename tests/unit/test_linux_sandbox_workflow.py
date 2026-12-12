"""The Linux acceptance workflow is evidence plumbing: pin what it cannot verify, grant nothing."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / ".github" / "workflows" / "linux-sandbox-acceptance.yml"
TEXT = PATH.read_text()
WORKFLOW: dict[Any, Any] = yaml.safe_load(TEXT)
JOB = WORKFLOW["jobs"]["acceptance"]
STEPS: list[dict[str, Any]] = JOB["steps"]
TRIGGERS = WORKFLOW[True]  # YAML 1.1 reads the key `on` as a boolean


def test_it_is_manual_only() -> None:
    # The temporary push trigger (used for the first acceptance run, GitHub run 48275464662) is
    # gone: nothing starts this workflow except a person.
    assert set(TRIGGERS) == {"workflow_dispatch"}


def test_it_grants_the_token_read_access_to_the_contents_and_nothing_else() -> None:
    assert WORKFLOW["permissions"] == {"contents": "read"}
    assert "permissions" not in JOB  # nothing widens it per job


def test_it_runs_on_a_hosted_ubuntu_runner_with_a_timeout() -> None:
    assert re.fullmatch(r"ubuntu-\d\d\.\d\d", JOB["runs-on"]), JOB["runs-on"]
    assert 0 < JOB["timeout-minutes"] <= 60


def test_every_third_party_action_is_pinned_to_a_full_commit_sha() -> None:
    uses = [s["uses"] for s in STEPS if "uses" in s]
    assert uses
    for u in uses:
        assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}( *#.*)?", u), u


def test_checkout_does_not_keep_the_token() -> None:
    checkout = next(s for s in STEPS if s.get("uses", "").startswith("actions/checkout@"))
    assert checkout["with"]["persist-credentials"] is False


HARNESS = [s for s in STEPS if "scripts/linux_sandbox_acceptance.py" in s.get("run", "")]


def test_it_runs_the_existing_harness_for_both_runtimes_and_requires_linux() -> None:
    assert len(HARNESS) == 2
    for step, profile in zip(HARNESS, ("python", "browser"), strict=True):
        assert "--require-linux" in step["run"] and f"--profile {profile}" in step["run"]
        assert step["run"].count("pytest") == 0  # no custom command bypasses the harness


def test_the_evidence_says_the_images_were_pulled_by_digest() -> None:
    for step in HARNESS:
        assert step["env"] == {"IMAGE_PIN_SOURCE": "pulled-by-digest"}


def test_it_checks_the_boundary_between_the_two_runtimes() -> None:
    step = next(s for s in STEPS if "test_cross_runtime_docker.py" in s.get("run", ""))
    assert step["env"] == {"REQUIRE_DOCKER": "1"}  # it cannot skip there


def test_the_harness_exit_code_is_the_step_exit_code() -> None:
    assert (
        WORKFLOW["defaults"]["run"]["shell"] == "bash"
    )  # bash -e -o pipefail, so tee cannot hide it
    for s in STEPS:
        assert not s.get("continue-on-error"), s
    assert "continue-on-error" not in JOB
    assert "|| true" not in TEXT
    assert "exit 0" not in TEXT


def test_both_approved_images_are_pulled_by_digest_and_never_built() -> None:
    runs = "\n".join(s["run"] for s in STEPS if "run" in s)
    assert "release/execution-image.json" in runs and "release/browser-image.json" in runs
    assert "docker pull" in runs and "sha256:[0-9a-f]{64}" in runs  # validated before the pull
    assert ".image_id" in runs  # the pulled image must be the manifest's, not merely present
    assert "build" not in runs.replace("docker buildx", "")
    # no digest or tag is typed into the workflow: the reviewed manifests are the only source
    assert not re.search(r"sha256:[0-9a-f]{64}", TEXT)
    assert not re.search(r"acca-(execution-python|browser):", TEXT)


def test_it_uploads_the_evidence_even_when_the_run_fails_and_fails_when_it_is_missing() -> None:
    up = next(s for s in STEPS if s.get("uses", "").startswith("actions/upload-artifact@"))
    assert up["if"] == "${{ always() }}"
    assert up["with"]["if-no-files-found"] == "error"
    assert "var/linux-sandbox-evidence.json" in up["with"]["path"]
    assert "var/linux-browser-evidence.json" in up["with"]["path"]


@pytest.mark.parametrize(
    "needle",
    ["secrets.", ".env", "pull_request_target", "docker.sock", "--privileged", "git push",
     "gh pr", "terraform", "aws "],
)  # fmt: skip
def test_it_touches_no_secret_deployment_or_repository_write_path(needle: str) -> None:
    assert needle not in TEXT


def test_the_harness_runs_from_the_locked_environment() -> None:
    for step in HARNESS:
        assert "uv run --frozen python scripts/linux_sandbox_acceptance.py" in step["run"]


def test_the_boundary_step_records_junit_and_a_later_step_rejects_a_skip_or_an_empty_run() -> None:
    names = [s.get("name", "") for s in STEPS]
    boundary = names.index(next(n for n in names if n.startswith("Boundary between")))
    cross = STEPS[boundary]["run"]
    assert "--junitxml=var/cross-runtime-junit.xml" in cross and "-rs" in cross
    check = STEPS[boundary + 1]["run"]
    assert "cross-runtime-junit.xml" in check
    assert 'counts["tests"] == 0' in check and 'counts["skipped"]' in check
    assert "failures" in check and "errors" in check


def test_it_fails_when_a_container_or_network_of_either_runtime_is_left_behind() -> None:
    step = next(s for s in STEPS if s.get("name", "").startswith("Nothing of either runtime"))
    run = step["run"]
    assert "docker ps -aq --filter label=aica.managed=true" in run
    assert "docker network ls -q --filter label=aica.role=browser-net" in run
    assert "docker network ls -q --filter label=aica.managed=true" not in run  # kept resolver net
    assert "exit 1" in run
    assert "if" not in step  # it runs only after every earlier step passed: a failure stops here


def test_the_junit_file_is_part_of_the_evidence() -> None:
    upload = next(s for s in STEPS if "upload-artifact" in s.get("uses", ""))
    assert "var/cross-runtime-junit.xml" in upload["with"]["path"]
