"""Release manifest of the Python execution image: the one reviewed identity ACCA may run in
staging and production, and its verification against the local Docker image.

Three different identifiers are kept apart and never compared with one another:
- `digest`: the registry manifest digest of the published image. `repository@digest` is what a
  pull fetches; Docker records it in the local image's RepoDigests. It is a registry name, not the
  local image id. (Publish a single-platform manifest, no index: an index digest names a list of
  platforms and would not identify one artifact.)
- `platform`: the os/architecture the image was reviewed for. Docker reports it for the local
  image; another platform is refused.
- `image_id`: the local Docker image id (digest of the image config) of that artifact on that
  platform. Containers run by this id, so a tag or reference that moves cannot change what runs.

Nothing here pulls and nothing falls back to another image: a manifest that is missing, malformed
or unverifiable, or a local image that differs, is refused. The manifest changes only through the
repository's review process. A digest says which bytes; it does not say who built them (no signing
or provenance attestation is verified here)."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ai_code_change_agent.execution.docker.process import docker_client_env

_RELEASE_DIR = Path(__file__).resolve().parents[4] / "release"
DEFAULT_MANIFEST = _RELEASE_DIR / "execution-image.json"
DEFAULT_BROWSER_MANIFEST = _RELEASE_DIR / "browser-image.json"

_SHA256 = r"sha256:[0-9a-f]{64}"
_RUN = Callable[..., "subprocess.CompletedProcess[bytes]"]
_REPOSITORY = (
    r"[a-z0-9]+(?:[.-][a-z0-9]+)*\.[a-z0-9]+(?:[.-][a-z0-9]+)*(?::\d{1,5})?"  # registry host
    r"(?:/[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*)+"  # path, no tag, no digest
)


class ManifestError(Exception):
    """A stable code (`manifest_missing`, `manifest_invalid`), never the file's content."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class _ImageManifest(BaseModel):
    """The fields every runtime profile shares: the artifact's identity, never more."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Literal[1]
    repository: str = Field(pattern=f"^{_REPOSITORY}$")
    digest: str = Field(pattern=f"^{_SHA256}$")
    platform: Literal["linux/amd64", "linux/arm64"]
    image_id: str = Field(pattern=f"^{_SHA256}$")
    source_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    build_run: str = Field(pattern=r"^https://github\.com/[\w.-]+/[\w.-]+/actions/runs/\d+$")

    @property
    def reference(self) -> str:
        return f"{self.repository}@{self.digest}"


class ReleaseManifest(_ImageManifest):
    """The Python execution image (release/execution-image.json)."""

    profile: Literal["python"]


class BrowserReleaseManifest(_ImageManifest):
    """The browser runtime image (release/browser-image.json): the same identity plus the
    Playwright client version it carries and the browser build it was verified with."""

    profile: Literal["browser"]
    playwright_version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    browser_version: str = Field(min_length=1, max_length=120, pattern=r"^[\w .()+-]+$")


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:  # two identities in one file: refuse rather than let the last one win
            msg = "duplicate key"
            raise ValueError(msg)
        out[key] = value
    return out


def load_release_manifest(path: Path | None = None) -> ReleaseManifest:
    return _load(path or DEFAULT_MANIFEST, ReleaseManifest)


def load_browser_release_manifest(path: Path | None = None) -> BrowserReleaseManifest:
    return _load(path or DEFAULT_BROWSER_MANIFEST, BrowserReleaseManifest)


def _load[M: _ImageManifest](target: Path, model: type[M]) -> M:
    try:
        text = target.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ManifestError(
            "manifest_missing", f"the execution image release manifest {target.name} does not exist"
        ) from None
    except (OSError, UnicodeDecodeError):
        raise ManifestError(
            "manifest_invalid", f"the execution image release manifest {target.name} is unreadable"
        ) from None
    try:
        loaded = json.loads(text, object_pairs_hook=_no_duplicates)
        return model.model_validate(loaded)
    except (ValueError, ValidationError):  # never echo the content or the validation detail
        raise ManifestError(
            "manifest_invalid", f"the execution image release manifest {target.name} is invalid"
        ) from None


def release_image_state(
    manifest: _ImageManifest, docker: str = "docker", run: _RUN = subprocess.run
) -> str:
    """'verified', 'mismatch', 'platform_mismatch', 'missing' or 'docker_unavailable' for the
    local image with the manifest's id. Verified needs all of: that id, the platform, and the
    reviewed `repository@digest` among the image's RepoDigests. Never pulls."""
    try:
        done = run(
            [
                docker,
                "image",
                "inspect",
                "--format",
                "{{.Id}} {{.Os}}/{{.Architecture}} {{json .RepoDigests}}",
                manifest.image_id,
            ],
            capture_output=True,
            timeout=30,
            check=False,
            env=docker_client_env(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return "docker_unavailable"
    if done.returncode != 0:
        return "missing" if b"no such" in (done.stderr or b"").lower() else "docker_unavailable"
    parts = (done.stdout or b"").decode(errors="replace").strip().split(" ", 2)
    if len(parts) != 3 or parts[0] != manifest.image_id:
        return "mismatch"
    try:
        digests = json.loads(parts[2] or "[]")
    except ValueError:
        return "mismatch"
    if not isinstance(digests, list):
        return "mismatch"
    if parts[1] != manifest.platform:
        return "platform_mismatch"
    return "verified" if manifest.reference in digests else "mismatch"


def image_label(
    image_id: str, label: str, docker: str = "docker", run: _RUN = subprocess.run
) -> str | None:
    """One label of the local image with this id (None: absent, or docker could not say)."""
    try:
        done = run(
            [docker, "image", "inspect", "--format", "{{json .Config.Labels}}", image_id],
            capture_output=True,
            timeout=30,
            check=False,
            env=docker_client_env(),
        )
        labels = json.loads(done.stdout or b"null") if done.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    value = labels.get(label) if isinstance(labels, dict) else None
    return value if isinstance(value, str) else None


__all__ = [
    "DEFAULT_BROWSER_MANIFEST",
    "DEFAULT_MANIFEST",
    "BrowserReleaseManifest",
    "ManifestError",
    "ReleaseManifest",
    "image_label",
    "load_browser_release_manifest",
    "load_release_manifest",
    "release_image_state",
]
