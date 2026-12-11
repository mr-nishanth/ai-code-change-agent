"""Release manifest of the Python execution image: one reviewed identity (registry reference by
immutable digest, platform, local image id, source commit, build run), verified against what Docker
has before any container is created. Fails closed on anything missing, malformed or different."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.execution.docker.release_manifest import (
    ManifestError,
    ReleaseManifest,
    load_release_manifest,
    release_image_state,
)

DIGEST = "sha256:" + "ef" * 32
IMAGE_ID = "sha256:" + "ab" * 32
OTHER = "sha256:" + "cd" * 32
REPO = "ghcr.io/example-org/acca-execution-python"
GOOD: dict[str, Any] = {
    "schema_version": 1,
    "profile": "python",
    "repository": REPO,
    "digest": DIGEST,
    "platform": "linux/amd64",
    "image_id": IMAGE_ID,
    "source_commit": "0123456789abcdef0123456789abcdef01234567",
    "build_run": "https://github.com/example-org/acca/actions/runs/123456789",
}


def _write(tmp_path: Path, data: Any) -> Path:
    path = tmp_path / "execution-image.json"
    path.write_text(data if isinstance(data, str) else json.dumps(data))
    return path


def _load(tmp_path: Path, **changes: Any) -> ReleaseManifest:
    return load_release_manifest(_write(tmp_path, {**GOOD, **changes}))


def test_a_valid_manifest_names_the_immutable_reference(tmp_path: Path) -> None:
    manifest = _load(tmp_path)
    assert manifest.reference == f"{REPO}@{DIGEST}"
    assert manifest.image_id == IMAGE_ID and manifest.platform == "linux/amd64"


def test_a_missing_manifest_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ManifestError) as err:
        load_release_manifest(tmp_path / "nope.json")
    assert err.value.code == "manifest_missing"


@pytest.mark.parametrize("text", ["", "not json", "[]", "null", '{"schema_version": 1'])
def test_unparseable_or_non_object_manifests_are_invalid(tmp_path: Path, text: str) -> None:
    with pytest.raises(ManifestError) as err:
        load_release_manifest(_write(tmp_path, text))
    assert err.value.code == "manifest_invalid"


def test_duplicate_keys_are_a_conflict_not_last_one_wins(tmp_path: Path) -> None:
    text = json.dumps(GOOD).replace('"digest"', '"digest": "' + OTHER + '", "digest"', 1)
    with pytest.raises(ManifestError) as err:
        load_release_manifest(_write(tmp_path, text))
    assert err.value.code == "manifest_invalid"


@pytest.mark.parametrize(
    "changes",
    [
        {"schema_version": 2},
        {"profile": "node"},
        {"digest": "sha256:abc"},
        {"digest": "sha256:" + "EF" * 32},
        {"digest": REPO},  # a name is not a digest
        {"digest": None},
        {"image_id": "latest"},
        {"image_id": DIGEST + "0"},
        {"platform": "linux/arm"},
        {"platform": "darwin/arm64"},
        {"platform": ""},
        {"repository": "ghcr.io/example-org/acca:latest"},  # a tag
        {"repository": f"{REPO}@{DIGEST}"},  # the digest belongs in its own field
        {"repository": "acca-execution-python"},  # no registry
        {"repository": "GHCR.io/Example/acca"},
        {"repository": "ghcr.io/example org/acca"},
        {"source_commit": "main"},
        {"source_commit": "0123abc"},
        {"build_run": "run 12"},
        {"build_run": "http://github.com/o/r/actions/runs/1"},
    ],
)
def test_every_field_is_validated(tmp_path: Path, changes: dict[str, Any]) -> None:
    with pytest.raises(ManifestError) as err:
        _load(tmp_path, **changes)
    assert err.value.code == "manifest_invalid"


def test_missing_and_unexpected_fields_are_invalid(tmp_path: Path) -> None:
    missing = {k: v for k, v in GOOD.items() if k != "digest"}
    with pytest.raises(ManifestError):
        load_release_manifest(_write(tmp_path, missing))
    with pytest.raises(ManifestError):
        _load(tmp_path, registry_password="x")  # nothing outside the schema is accepted


def test_the_error_never_echoes_the_manifest_content(tmp_path: Path) -> None:
    with pytest.raises(ManifestError) as err:
        _load(tmp_path, digest="sha256:SECRET-LOOKING-VALUE")
    assert "SECRET-LOOKING-VALUE" not in str(err.value)


class Docker:
    """A fake `subprocess.run` answering `docker image inspect --format '{{.Id}} {{.Os}}/{{.Architecture}} {{json .RepoDigests}}'`."""

    def __init__(
        self,
        image_id: str = IMAGE_ID,
        platform: str = "linux/amd64",
        digests: list[str] | None = None,
        rc: int = 0,
        stderr: bytes = b"",
        out: bytes | None = None,
    ) -> None:
        self.image_id, self.platform = image_id, platform
        self.digests = [f"{REPO}@{DIGEST}"] if digests is None else digests
        self.rc, self.stderr, self.out = rc, stderr, out
        self.calls: list[list[str]] = []

    def __call__(self, cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        self.calls.append(list(cmd))
        body = (
            self.out
            if self.out is not None
            else f"{self.image_id} {self.platform} {json.dumps(self.digests)}".encode()
        )
        return subprocess.CompletedProcess(cmd, self.rc, b"" if self.rc else body, self.stderr)


def _state(tmp_path: Path, docker: Docker) -> str:
    return release_image_state(_load(tmp_path), run=docker)


def test_the_approved_image_is_verified_by_inspecting_its_id_never_pulling(tmp_path: Path) -> None:
    docker = Docker()
    assert _state(tmp_path, docker) == "verified"
    assert docker.calls[0][-1] == IMAGE_ID  # the id is inspected, never a movable name
    assert "pull" not in docker.calls[0]


def test_a_different_image_id_is_a_mismatch(tmp_path: Path) -> None:
    assert _state(tmp_path, Docker(image_id=OTHER)) == "mismatch"


def test_the_digest_must_be_a_repo_digest_of_exactly_that_repository(tmp_path: Path) -> None:
    assert _state(tmp_path, Docker(digests=[])) == "mismatch"  # built locally, never published
    assert _state(tmp_path, Docker(digests=[f"{REPO}@{OTHER}"])) == "mismatch"  # other digest
    assert (
        _state(tmp_path, Docker(digests=[f"evil.example/x@{DIGEST}"])) == "mismatch"
    )  # other repo
    both = [f"evil.example/x@{DIGEST}", f"{REPO}@{DIGEST}"]
    assert _state(tmp_path, Docker(digests=both)) == "verified"


def test_another_platform_is_refused_even_when_the_id_and_digest_match(tmp_path: Path) -> None:
    assert _state(tmp_path, Docker(platform="linux/arm64")) == "platform_mismatch"
    assert _state(tmp_path, Docker(platform="windows/amd64")) == "platform_mismatch"


def test_a_missing_image_is_missing_and_other_docker_failures_fail_closed(tmp_path: Path) -> None:
    gone = Docker(rc=1, stderr=b"Error: No such image: sha256:x")
    assert _state(tmp_path, gone) == "missing"
    assert _state(tmp_path, Docker(rc=1, stderr=b"Cannot connect to the Docker daemon")) == (
        "docker_unavailable"
    )


def test_docker_not_installed_or_hanging_fails_closed(tmp_path: Path) -> None:
    def no_docker(cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        raise FileNotFoundError

    def hangs(cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        raise subprocess.TimeoutExpired(cmd, 30)

    manifest = _load(tmp_path)
    assert release_image_state(manifest, run=no_docker) == "docker_unavailable"
    assert release_image_state(manifest, run=hangs) == "docker_unavailable"


@pytest.mark.parametrize(
    "out", [b"", b"garbage", b"sha256:zz linux/amd64 []", b"%s linux/amd64 {}" % IMAGE_ID.encode()]
)
def test_garbled_inspect_output_is_never_verified(tmp_path: Path, out: bytes) -> None:
    assert _state(tmp_path, Docker(out=out)) == "mismatch"
