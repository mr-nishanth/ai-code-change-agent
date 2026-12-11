"""Execution image identity: a pinned image id or digest is verified before untrusted code runs,
the containers then run by that immutable id, and an unverifiable pin fails closed."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from typing import Any

import pytest

from ai_code_change_agent.composition import execution_adapters, require_execution_image
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.execution.docker.image_identity import image_identity_state

ID = "sha256:" + "ab" * 32
OTHER = "sha256:" + "cd" * 32
DIGEST = "sha256:" + "ef" * 32
TAG = "ai-code-change-agent/execution-python:0.3.0"


class Docker:
    """A fake `subprocess.run` answering `docker image inspect --format '{{.Id}} {{json .RepoDigests}}'`."""

    def __init__(
        self, image_id: str = ID, digests: list[str] | None = None, rc: int = 0, stderr: bytes = b""
    ) -> None:
        self.image_id, self.digests, self.rc, self.stderr = image_id, digests or [], rc, stderr
        self.calls: list[list[str]] = []

    def __call__(self, cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        self.calls.append(list(cmd))
        out = f"{self.image_id} {json.dumps(self.digests)}".encode() if self.rc == 0 else b""
        return subprocess.CompletedProcess(cmd, self.rc, out, self.stderr)


def test_an_image_without_a_pin_is_unpinned_and_docker_is_not_asked() -> None:
    docker = Docker()
    assert image_identity_state(TAG, None, run=docker) == "unpinned"
    assert docker.calls == []


def test_a_matching_image_id_is_verified_by_inspecting_the_id_itself() -> None:
    docker = Docker()
    assert image_identity_state(TAG, ID, run=docker) == "verified"
    assert docker.calls[0][-1] == ID  # the pinned id is inspected, never a movable tag
    assert "pull" not in docker.calls[0]


def test_a_different_image_id_is_a_mismatch() -> None:
    assert image_identity_state(TAG, ID, run=Docker(image_id=OTHER)) == "mismatch"


def test_a_digest_reference_must_be_among_the_local_image_repo_digests() -> None:
    ref = f"registry.example/acca/exec@{DIGEST}"
    good = Docker(digests=[ref])
    assert image_identity_state(ref, None, run=good) == "verified"
    assert image_identity_state(ref, None, run=Docker(digests=[])) == "mismatch"
    assert (
        image_identity_state(ref, None, run=Docker(digests=[f"registry.example/acca/exec@{OTHER}"]))
        == "mismatch"
    )


def test_id_and_digest_must_both_hold_when_both_are_configured() -> None:
    ref = f"registry.example/acca/exec@{DIGEST}"
    assert image_identity_state(ref, ID, run=Docker(digests=[ref])) == "verified"
    assert image_identity_state(ref, ID, run=Docker(image_id=OTHER, digests=[ref])) == "mismatch"
    assert image_identity_state(ref, ID, run=Docker(digests=[])) == "mismatch"


def test_missing_and_unreachable_are_distinct_and_never_verified() -> None:
    gone = Docker(rc=1, stderr=b"Error: No such image: x")
    assert image_identity_state(TAG, ID, run=gone) == "missing"
    down = Docker(rc=1, stderr=b"Cannot connect to the Docker daemon")
    assert image_identity_state(TAG, ID, run=down) == "docker_unavailable"

    def broken(cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        raise FileNotFoundError("docker")

    assert image_identity_state(TAG, ID, run=broken) == "docker_unavailable"


def test_a_null_repo_digest_list_is_an_empty_list_not_a_mismatch_for_an_id_pin() -> None:
    class Null(Docker):
        def __call__(self, cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[bytes]:
            return subprocess.CompletedProcess(cmd, 0, f"{ID} null".encode(), b"")

    assert image_identity_state(TAG, ID, run=Null()) == "verified"  # a locally built image
    ref = f"registry.example/acca/exec@{DIGEST}"
    assert image_identity_state(ref, None, run=Null()) == "mismatch"  # a digest needs a repo digest


def test_the_docker_client_gets_no_secrets_from_the_worker_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_GITHUB_TOKEN", "super-secret")
    monkeypatch.setenv("DOCKER_HOST", "unix:///x.sock")
    seen: dict[str, Any] = {}

    def run(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[bytes]:
        seen.update(kw)
        return subprocess.CompletedProcess(cmd, 0, f"{ID} []".encode(), b"")

    assert image_identity_state(TAG, ID, run=run) == "verified"
    assert "APP_GITHUB_TOKEN" not in seen["env"] and seen["env"]["DOCKER_HOST"] == "unix:///x.sock"


def test_garbled_inspect_output_is_never_verified() -> None:
    class Garbled(Docker):
        def __call__(self, cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[bytes]:
            return subprocess.CompletedProcess(cmd, 0, b"sha256:zz not-json", b"")

    assert image_identity_state(TAG, ID, run=Garbled()) == "mismatch"


def _settings(**kw: Any) -> Settings:
    return Settings(_env_file=None, workspace_root="/var/acca-test", workspace_image=TAG, **kw)


def test_the_pinned_id_is_what_every_container_runs() -> None:
    assert execution_adapters(_settings())["python"].image == TAG  # unpinned: the tag, as before
    assert execution_adapters(_settings(workspace_image_id=ID))["python"].image == ID


def test_the_pin_must_be_a_full_sha256_image_id() -> None:
    for bad in ("latest", "sha256:abc", "sha256:" + "AB" * 32, TAG, ID + "x"):
        with pytest.raises(ValueError):
            _settings(workspace_image_id=bad)
    assert _settings().require_pinned_execution_image is False


def _verdict(state: str) -> Callable[[str, str | None], str]:
    return lambda _image, _pin: state


def test_worker_start_refuses_a_pin_that_does_not_match_the_local_image() -> None:
    s = _settings(workspace_image_id=ID)
    for state in ("mismatch", "missing"):
        with pytest.raises(ConfigurationError, match="WORKSPACE_IMAGE_ID"):
            require_execution_image(s, lambda _i: "present", _verdict(state))
    with pytest.raises(ConfigurationError, match="Docker is not reachable"):
        require_execution_image(s, lambda _i: "present", lambda _i, _p: "docker_unavailable")


def test_worker_start_checks_the_pinned_id_not_the_movable_tag() -> None:
    seen: list[str] = []

    def check(image: str) -> str:
        seen.append(image)
        return "present"

    require_execution_image(_settings(workspace_image_id=ID), check, lambda _i, _p: "verified")
    assert seen == [ID]


def test_staging_and_production_refuse_an_unpinned_tag_without_any_switch() -> None:
    for env in ("staging", "production"):
        s = _settings().model_copy(update={"app_env": env})  # the environment rules need real AWS
        with pytest.raises(ConfigurationError, match="REQUIRE_PINNED_EXECUTION_IMAGE"):
            require_execution_image(s, lambda _i: "present", _verdict("unpinned"))
    require_execution_image(_settings(), lambda _i: "present", _verdict("unpinned"))  # development


def test_the_strict_switch_refuses_an_unpinned_mutable_tag() -> None:
    strict = _settings(require_pinned_execution_image=True)
    with pytest.raises(ConfigurationError, match="REQUIRE_PINNED_EXECUTION_IMAGE"):
        require_execution_image(strict, lambda _i: "present", lambda _i, _p: "unpinned")
    require_execution_image(_settings(), lambda _i: "present", lambda _i, _p: "unpinned")  # default
    pinned = _settings(require_pinned_execution_image=True, workspace_image_id=ID)
    require_execution_image(pinned, lambda _i: "present", lambda _i, _p: "verified")
