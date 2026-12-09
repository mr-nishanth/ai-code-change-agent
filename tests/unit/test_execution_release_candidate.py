"""The release candidate script turns a pulled-by-digest image into the exact manifest a reviewer
commits, and refuses anything that is not that artifact. Docker is injected; nothing is pulled."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from scripts import execution_release_candidate as cand

from ai_code_change_agent.execution.docker.release_manifest import (
    BrowserReleaseManifest,
    ReleaseManifest,
)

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


# ---- the browser profile ------------------------------------------------------------------------

BROWSER_REPO = "ghcr.io/example-org/acca-browser"
BROWSER_REF = f"{BROWSER_REPO}@{DIGEST}"
CHROME = "Google Chrome for Testing 156.0.8078.4"


def browser_docker(label: str | None = "1.64.1", chrome: str = CHROME, rc_run: int = 0) -> Any:
    def run(cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        if "run" in cmd[:2]:
            return subprocess.CompletedProcess(cmd, rc_run, b"" if rc_run else chrome.encode(), b"")
        if "{{json .Config.Labels}}" in cmd:
            labels = {} if label is None else {"ai-code-change-agent.playwright-version": label}
            return subprocess.CompletedProcess(cmd, 0, json.dumps(labels).encode(), b"")
        body = f"{IMAGE_ID} linux/amd64 {json.dumps([BROWSER_REF])}".encode()
        return subprocess.CompletedProcess(cmd, 0, body, b"")

    return run


def test_a_pulled_browser_image_becomes_the_browser_manifest() -> None:
    data = cand.build_candidate(BROWSER_REF, ENV, run=browser_docker(), profile="browser")
    manifest = BrowserReleaseManifest.model_validate(data)
    assert manifest.reference == BROWSER_REF and manifest.image_id == IMAGE_ID
    assert manifest.playwright_version == "1.64.1" and manifest.browser_version == CHROME


def test_the_browser_version_is_read_with_the_same_hardening_as_a_session() -> None:
    seen: list[list[str]] = []
    inner = browser_docker()

    def spy(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[bytes]:
        seen.append(cmd)
        done: subprocess.CompletedProcess[bytes] = inner(cmd, **kw)
        return done

    cand.build_candidate(BROWSER_REF, ENV, run=spy, profile="browser")
    run = next(c for c in seen if "run" in c[:2])
    for flag in ("--network", "none", "--read-only", "--cap-drop", "ALL", "--pull", "never",
                 "--pids-limit", "--memory", "--user"):  # fmt: skip
        assert flag in run
    assert IMAGE_ID in run  # by the image id that was just verified, never a name


def test_a_hanging_browser_version_read_is_refused() -> None:
    inner = browser_docker()

    def hangs(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[bytes]:
        if "run" in cmd[:2]:
            raise subprocess.TimeoutExpired(cmd, 60)
        done: subprocess.CompletedProcess[bytes] = inner(cmd, **kw)
        return done

    with pytest.raises(cand.CandidateError):
        cand.build_candidate(BROWSER_REF, ENV, run=hangs, profile="browser")


@pytest.mark.parametrize("label", [None, "1.63.0", "latest"])
def test_a_browser_image_with_another_playwright_version_is_refused(label: str | None) -> None:
    with pytest.raises(cand.CandidateError):
        cand.build_candidate(BROWSER_REF, ENV, run=browser_docker(label=label), profile="browser")


@pytest.mark.parametrize("chrome", ["", "not a version \n with newline", "x" * 500])
def test_an_unreadable_browser_version_is_refused(chrome: str) -> None:
    with pytest.raises(cand.CandidateError):
        cand.build_candidate(BROWSER_REF, ENV, run=browser_docker(chrome=chrome), profile="browser")
    with pytest.raises(cand.CandidateError):
        cand.build_candidate(BROWSER_REF, ENV, run=browser_docker(rc_run=1), profile="browser")


def test_main_selects_the_profile(tmp_path: Path) -> None:
    out = tmp_path / "browser-image.json"
    args = ["--profile", "browser", "--reference", BROWSER_REF, "--output", str(out)]
    assert cand.main(args, env=ENV, run=browser_docker()) == 0
    assert json.loads(out.read_text())["profile"] == "browser"
