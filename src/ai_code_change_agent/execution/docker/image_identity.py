"""Execution image identity: verify, before untrusted code runs, that the local image is the one the
operator pinned. A tag is a movable name, not an identity; the pin is the image id
(`WORKSPACE_IMAGE_ID`, the digest of the image config) or a `name@sha256:...` digest reference.

Nothing is pulled and nothing falls back to another image: an image that is missing, different or
not verifiable is refused. Once verified, the containers run by the image id itself
(composition.execution image), so a tag that moves afterwards cannot change what runs."""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Callable
from typing import Any

_ID = re.compile(r"sha256:[0-9a-f]{64}")
_DIGEST_REF = re.compile(r"@(sha256:[0-9a-f]{64})$")
_FORMAT = "{{.Id}} {{json .RepoDigests}}"

Run = Callable[..., "subprocess.CompletedProcess[bytes]"]


def image_identity_state(
    image: str,
    expected_id: str | None,
    docker: str = "docker",
    run: Run = subprocess.run,
) -> str:
    """'unpinned' (no id and no digest configured: nothing was verified, docker is not asked),
    'verified', 'mismatch', 'missing' or 'docker_unavailable'. Never pulls."""
    digest_match = _DIGEST_REF.search(image)
    if expected_id is None and digest_match is None:
        return "unpinned"
    target = expected_id or image
    try:
        done = run(
            [docker, "image", "inspect", "--format", _FORMAT, target],
            capture_output=True,
            timeout=30,
            check=False,
            env=_docker_env(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return "docker_unavailable"
    if done.returncode != 0:
        err = (done.stderr or b"").lower()
        return "missing" if b"no such" in err else "docker_unavailable"
    found_id, digests = _parse(done.stdout)
    if found_id is None:
        return "mismatch"
    if expected_id is not None and found_id != expected_id:
        return "mismatch"
    if digest_match is not None and not _has_digest(digests, image, digest_match.group(1)):
        return "mismatch"
    return "verified"


def _docker_env() -> dict[str, str]:
    """The docker client sees only what it needs to find its engine, never the worker's secrets."""
    keep = ("PATH", "HOME", "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG")
    return {k: v for k, v in os.environ.items() if k in keep}


def _parse(stdout: bytes | None) -> tuple[str | None, list[str]]:
    text = (stdout or b"").decode(errors="replace").strip()
    image_id, _, rest = text.partition(" ")
    if not _ID.fullmatch(image_id):
        return None, []
    try:
        loaded: Any = json.loads(rest or "[]")
    except ValueError:
        return None, []
    if loaded is None:  # a locally built image has no repo digests: {{json .RepoDigests}} is null
        loaded = []
    if not isinstance(loaded, list):
        return None, []
    return image_id, [d for d in loaded if isinstance(d, str)]


def _has_digest(digests: list[str], reference: str, digest: str) -> bool:
    """The local image must carry exactly this reference (repository and digest)."""
    name = reference.rpartition("@")[0]
    last = name.rsplit("/", 1)[-1]
    if ":" in last:  # name:tag@digest: the digest is the identity, the tag is only a hint
        name = name[: len(name) - len(last)] + last.split(":", 1)[0]
    return f"{name}@{digest}" in digests


__all__ = ["image_identity_state"]
