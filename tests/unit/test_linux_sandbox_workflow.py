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


def test_it_runs_by_hand_and_on_pushes_to_the_one_acceptance_branch_only() -> None:
    # TEMPORARY push trigger: a workflow_dispatch workflow is not runnable until its file is on
    # the default branch. Remove it (and this test's push half) after the acceptance run.
    assert set(TRIGGERS) == {"workflow_dispatch", "push"}
    assert TRIGGERS["push"] == {"branches": ["ci/linux-sandbox-acceptance"]}  # nothing else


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


def test_it_runs_the_existing_harness_and_requires_linux() -> None:
    runs = [s["run"] for s in STEPS if "run" in s]
    harness = [r for r in runs if "scripts/linux_sandbox_acceptance.py" in r]
    assert len(harness) == 1
    assert "--require-linux" in harness[0]
    assert harness[0].count("pytest") == 0  # no custom command bypasses the harness


def test_the_evidence_says_the_pin_was_built_in_this_run() -> None:
    step = next(s for s in STEPS if "linux_sandbox_acceptance.py" in s.get("run", ""))
    assert step["env"] == {"ACCA_IMAGE_PIN_SOURCE": "built-in-this-run"}


def test_the_harness_exit_code_is_the_step_exit_code() -> None:
    assert (
        WORKFLOW["defaults"]["run"]["shell"] == "bash"
    )  # bash -e -o pipefail, so tee cannot hide it
    for s in STEPS:
        assert not s.get("continue-on-error"), s
    assert "continue-on-error" not in JOB
    assert "|| true" not in TEXT
    assert "exit 0" not in TEXT


def test_the_image_is_built_by_the_project_script_and_pinned_by_its_id_not_its_tag() -> None:
    runs = "\n".join(s["run"] for s in STEPS if "run" in s)
    assert "scripts/check_execution_image.py build" in runs
    assert re.search(r"WORKSPACE_IMAGE_ID=\$\{?\w+\}?\"? *>> *\"?\$GITHUB_ENV", runs)
    assert "sha256:[0-9a-f]{64}" in runs  # the captured id is validated before it is used
    assert not re.search(
        r"sha256:[0-9a-f]{64}\b(?!\])", re.sub(r"sha256:\[0-9a-f\]\{64\}", "", TEXT)
    )
    assert "docker pull" not in TEXT


def test_it_uploads_the_evidence_even_when_the_run_fails_and_fails_when_it_is_missing() -> None:
    up = next(s for s in STEPS if s.get("uses", "").startswith("actions/upload-artifact@"))
    assert up["if"] == "${{ always() }}"
    assert up["with"]["if-no-files-found"] == "error"
    assert "var/linux-sandbox-evidence.json" in up["with"]["path"]


@pytest.mark.parametrize(
    "needle",
    ["secrets.", ".env", "pull_request_target", "docker.sock", "--privileged", "git push",
     "gh pr", "terraform", "aws "],
)  # fmt: skip
def test_it_touches_no_secret_deployment_or_repository_write_path(needle: str) -> None:
    assert needle not in TEXT


def test_the_harness_runs_from_the_locked_environment() -> None:
    step = next(s for s in STEPS if "linux_sandbox_acceptance.py" in s.get("run", ""))
    assert "uv run --frozen python scripts/linux_sandbox_acceptance.py" in step["run"]
