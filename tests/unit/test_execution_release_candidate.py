"""The release candidate script turns a pulled-by-digest image into the exact manifest a reviewer
commits, and refuses anything that is not that artifact. Docker is injected; nothing is pulled."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from scripts import execution_release_candidate as cand

from ai_code_change_agent.execution.docker.release_manifest import ReleaseManifest

DIGEST = "sha256:" + "ef" * 32
IMAGE_ID = "sha256:" + "ab" * 32
REPO = "ghcr.io/example-org/acca-execution-python"
REF = f"{REPO}@{DIGEST}"
ENV = {
    "GITHUB_SHA": "0123456789abcdef0123456789abcdef01234567",
    "GITHUB_REPOSITORY": "example-org/acca",
    "GITHUB_RUN_ID": "987654",
    "GITHUB_SERVER_URL": "https://github.com",
}


def docker(
    image_id: str = IMAGE_ID,
    platform: str = "linux/amd64",
    digests: list[str] | None = None,
    rc: int = 0,
) -> Any:
    shown = [REF] if digests is None else digests

    def run(cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        body = f"{image_id} {platform} {json.dumps(shown)}".encode()
        return subprocess.CompletedProcess(
            cmd, rc, b"" if rc else body, b"No such image" * bool(rc)
        )

    return run


def test_a_pulled_image_becomes_the_exact_manifest() -> None:
    data = cand.build_candidate(REF, ENV, run=docker())
    manifest = ReleaseManifest.model_validate(data)
    assert manifest.reference == REF and manifest.image_id == IMAGE_ID
    assert manifest.platform == "linux/amd64"
    assert manifest.source_commit == ENV["GITHUB_SHA"]
    assert manifest.build_run == "https://github.com/example-org/acca/actions/runs/987654"


@pytest.mark.parametrize(
    "reference",
    [f"{REPO}:latest", REPO, f"{REPO}:1@{DIGEST}", "x@sha256:abc", f"{REPO}@sha1:{'a' * 40}"],
)
def test_only_a_digest_reference_is_accepted(reference: str) -> None:
    with pytest.raises(cand.CandidateError):
        cand.build_candidate(reference, ENV, run=docker())


def test_an_image_not_pulled_from_that_digest_is_refused() -> None:
    with pytest.raises(cand.CandidateError):
        cand.build_candidate(REF, ENV, run=docker(digests=[]))  # built locally, not the registry's
    with pytest.raises(cand.CandidateError):
        cand.build_candidate(REF, ENV, run=docker(rc=1))


def test_an_unsupported_platform_is_refused() -> None:
    with pytest.raises(cand.CandidateError):
        cand.build_candidate(REF, ENV, run=docker(platform="linux/s390x"))


@pytest.mark.parametrize("missing", ["GITHUB_SHA", "GITHUB_REPOSITORY", "GITHUB_RUN_ID"])
def test_the_source_commit_and_build_run_are_required(missing: str) -> None:
    env = {k: v for k, v in ENV.items() if k != missing}
    with pytest.raises(cand.CandidateError):
        cand.build_candidate(REF, env, run=docker())


def test_main_writes_the_manifest_and_reports_failure_with_a_nonzero_exit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "execution-image.json"
    assert cand.main(["--reference", REF, "--output", str(out)], env=ENV, run=docker()) == 0
    assert json.loads(out.read_text())["digest"] == DIGEST
    bad = tmp_path / "bad.json"
    assert cand.main(["--reference", f"{REPO}:latest", "--output", str(bad)], env=ENV) == 2
    assert not bad.exists()  # no partial manifest on failure
    assert "digest" in capsys.readouterr().err
