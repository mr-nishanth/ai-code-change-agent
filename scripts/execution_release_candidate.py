"""Turn an image that was pulled by digest into the release manifest a reviewer commits.

Run on the machine that pulled `repository@sha256:<digest>` (the release workflow's verify job):
the local image must carry exactly that reference among its RepoDigests (so it came from the
registry, not a local build), be on a supported platform, and then passes the same check the worker
applies at start. Nothing is pulled here. The output is a candidate: it becomes the approved
identity only when a reviewer commits it as release/execution-image.json."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from ai_code_change_agent.execution.browser.protocol import PLAYWRIGHT_LABEL, PLAYWRIGHT_VERSION
from ai_code_change_agent.execution.docker.release_manifest import (
    BrowserReleaseManifest,
    ReleaseManifest,
    image_label,
    release_image_state,
)

_REFERENCE = re.compile(r"^(?P<repository>[^@:]+(?::\d+)?/[^@]+)@(?P<digest>sha256:[0-9a-f]{64})$")


class CandidateError(Exception):
    pass


def _inspect(reference: str, run: Any) -> tuple[str, str, list[str]]:
    done = run(
        [
            "docker",
            "image",
            "inspect",
            "--format",
            "{{.Id}} {{.Os}}/{{.Architecture}} {{json .RepoDigests}}",
            reference,
        ],
        capture_output=True,
        timeout=30,
        check=False,
    )
    if done.returncode != 0:
        msg = "the image is not available locally (pull it by digest first)"
        raise CandidateError(msg)
    image_id, platform, digests = (done.stdout or b"").decode().strip().split(" ", 2)
    return image_id, platform, list(json.loads(digests or "[]"))


_CHROME_SCRIPT = 'for c in /ms-playwright/chromium-*/chrome-linux*/chrome; do "$c" --version; done'
_CHROME_VERSION = re.compile(r"^[\w .()+-]{1,120}$")


def _browser_runtime(image_id: str, run: Any) -> tuple[str, str]:
    """(Playwright version label, browser build) of the verified image: read with the same
    hardening a session has (no network, read-only root, no capabilities), by the image id."""
    label = image_label(image_id, PLAYWRIGHT_LABEL, run=run)
    if label != PLAYWRIGHT_VERSION:
        msg = (
            f"the image carries Playwright {label or 'unknown'}, this checkout {PLAYWRIGHT_VERSION}"
        )
        raise CandidateError(msg)
    try:
        done = _run_chrome(image_id, run)
    except (OSError, subprocess.TimeoutExpired):
        msg = "the browser build of the image could not be read"
        raise CandidateError(msg) from None
    version = (done.stdout or b"").decode(errors="replace").strip()
    if done.returncode != 0 or not _CHROME_VERSION.fullmatch(version):
        msg = "the browser build of the image could not be read"
        raise CandidateError(msg)
    return label, version


def _run_chrome(image_id: str, run: Any) -> Any:
    return run(
        [
            "docker", "run", "--rm", "--pull", "never", "--network", "none", "--read-only",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--pids-limit", "64",
            "--memory", "256m", "--user", "1001", "--entrypoint", "sh",
            image_id, "-c", _CHROME_SCRIPT,
        ],
        capture_output=True,
        timeout=60,
        check=False,
    )  # fmt: skip


def build_candidate(
    reference: str,
    env: Mapping[str, str],
    run: Any = subprocess.run,
    profile: str = "python",
) -> dict[str, Any]:
    match = _REFERENCE.fullmatch(reference)
    if match is None:
        msg = "the reference must be repository@sha256:<digest> (a tag is not an identity)"
        raise CandidateError(msg)
    image_id, platform, digests = _inspect(reference, run)
    if reference not in digests:
        msg = "the local image does not carry this registry digest (not pulled by digest)"
        raise CandidateError(msg)
    commit, repo, run_id = (
        env.get(k, "") for k in ("GITHUB_SHA", "GITHUB_REPOSITORY", "GITHUB_RUN_ID")
    )
    if not (commit and repo and run_id):
        msg = (
            "GITHUB_SHA, GITHUB_REPOSITORY and GITHUB_RUN_ID are required (run it in the workflow)"
        )
        raise CandidateError(msg)
    server = env.get("GITHUB_SERVER_URL", "https://github.com")
    data: dict[str, Any] = {
        "schema_version": 1,
        "profile": profile,
        "repository": match["repository"],
        "digest": match["digest"],
        "platform": platform,
        "image_id": image_id,
        "source_commit": commit,
        "build_run": f"{server}/{repo}/actions/runs/{run_id}",
    }
    if profile == "browser":
        data["playwright_version"], data["browser_version"] = _browser_runtime(image_id, run)
    try:
        manifest: ReleaseManifest | BrowserReleaseManifest = (
            BrowserReleaseManifest if profile == "browser" else ReleaseManifest
        ).model_validate(data)
    except ValueError:
        msg = "the image does not satisfy the manifest schema (platform, ids or build run)"
        raise CandidateError(msg) from None
    if release_image_state(manifest, run=run) != "verified":
        msg = "the worker's own check does not verify this image"
        raise CandidateError(msg)
    return data


def main(
    argv: Sequence[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    run: Any = subprocess.run,
) -> int:
    parser = argparse.ArgumentParser(prog="execution_release_candidate", description=__doc__)
    parser.add_argument("--profile", choices=("python", "browser"), default="python")
    parser.add_argument("--reference", required=True, help="repository@sha256:<digest>")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        data = build_candidate(
            args.reference, os.environ if env is None else env, run, args.profile
        )
    except CandidateError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"candidate manifest written: {data['repository']}@{data['digest']} ({data['platform']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
