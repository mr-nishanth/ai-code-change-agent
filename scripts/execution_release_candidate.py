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

from ai_code_change_agent.execution.docker.release_manifest import (
    ReleaseManifest,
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


def build_candidate(
    reference: str, env: Mapping[str, str], run: Any = subprocess.run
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
    data = {
        "schema_version": 1,
        "profile": "python",
        "repository": match["repository"],
        "digest": match["digest"],
        "platform": platform,
        "image_id": image_id,
        "source_commit": commit,
        "build_run": f"{server}/{repo}/actions/runs/{run_id}",
    }
    try:
        manifest = ReleaseManifest.model_validate(data)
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
    parser.add_argument("--reference", required=True, help="repository@sha256:<digest>")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        data = build_candidate(args.reference, os.environ if env is None else env, run)
    except CandidateError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"candidate manifest written: {data['repository']}@{data['digest']} ({data['platform']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
