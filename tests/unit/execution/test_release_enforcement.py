"""Staging and production run only the image the reviewed release manifest names: the worker refuses
to start, and no container is ever created, when the manifest or the local image does not hold.
Development keeps its explicit local image (and the optional pin) unchanged."""

from __future__ import annotations

from typing import Any

import pytest

from ai_code_change_agent import composition
from ai_code_change_agent.composition import execution_adapters, require_execution_image
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.execution.docker.release_manifest import (
    ManifestError,
    ReleaseManifest,
)

DIGEST = "sha256:" + "ef" * 32
IMAGE_ID = "sha256:" + "ab" * 32
OTHER = "sha256:" + "cd" * 32
REPO = "ghcr.io/example-org/acca-execution-python"
REF = f"{REPO}@{DIGEST}"
MANIFEST = ReleaseManifest.model_validate(
    {
        "schema_version": 1,
        "profile": "python",
        "repository": REPO,
        "digest": DIGEST,
        "platform": "linux/amd64",
        "image_id": IMAGE_ID,
        "source_commit": "0123456789abcdef0123456789abcdef01234567",
        "build_run": "https://github.com/example-org/acca/actions/runs/1",
    }
)


@pytest.fixture(autouse=True)
def _fresh_manifest_cache() -> None:
    composition._release_manifest.cache_clear()


def _prod(image: str = REF, env: str = "production", **kw: Any) -> Settings:
    s = Settings(_env_file=None, workspace_root="/var/acca-test", workspace_image=image, **kw)
    return s.model_copy(update={"app_env": env})


def _manifest(monkeypatch: pytest.MonkeyPatch, manifest: ReleaseManifest = MANIFEST) -> None:
    monkeypatch.setattr(composition, "load_release_manifest", lambda: manifest)


def _no_manifest(monkeypatch: pytest.MonkeyPatch, code: str = "manifest_missing") -> None:
    def gone() -> ReleaseManifest:
        raise ManifestError(code, "the execution image release manifest x.json is not usable")

    monkeypatch.setattr(composition, "load_release_manifest", gone)


class Probe:
    """Records every call so a test can prove nothing ran after a refusal."""

    def __init__(self, release: str = "verified", pin: str = "verified", check: str = "present"):
        self.release, self.pin, self.check_state = release, pin, check
        self.calls: list[str] = []

    def identity(self, _image: str, _pin: str | None) -> str:
        self.calls.append("identity")
        return self.pin

    def present(self, image: str) -> str:
        self.calls.append(f"present:{image}")
        return self.check_state

    def state(self, _manifest: ReleaseManifest) -> str:
        self.calls.append("release")
        return self.release


def _start(s: Settings, p: Probe) -> None:
    require_execution_image(s, p.present, p.identity, p.state)


@pytest.mark.parametrize("env", ["staging", "production"])
def test_the_approved_image_starts_and_its_id_is_what_is_checked(
    monkeypatch: pytest.MonkeyPatch, env: str
) -> None:
    _manifest(monkeypatch)
    p = Probe()
    _start(_prod(env=env), p)
    assert p.calls[-1] == f"present:{IMAGE_ID}"  # the id from the manifest, not the reference


@pytest.mark.parametrize("env", ["staging", "production"])
@pytest.mark.parametrize("code", ["manifest_missing", "manifest_invalid"])
def test_without_a_usable_manifest_the_worker_does_not_start(
    monkeypatch: pytest.MonkeyPatch, env: str, code: str
) -> None:
    _no_manifest(monkeypatch, code)
    p = Probe()
    with pytest.raises(ConfigurationError, match=code):
        _start(_prod(env=env), p)
    assert not any(c.startswith("present") for c in p.calls)


@pytest.mark.parametrize(
    "image",
    [
        "ai-code-change-agent/execution-python:0.3.0",  # a local, mutable tag
        f"{REPO}:latest",
        f"{REPO}:1.0",
        f"{REPO}@{OTHER}",  # same repository, another digest
        f"evil.example/acca-execution-python@{DIGEST}",  # same digest, another registry
        IMAGE_ID,
    ],
)
def test_only_the_manifest_reference_itself_is_accepted(
    monkeypatch: pytest.MonkeyPatch, image: str
) -> None:
    _manifest(monkeypatch)
    p = Probe(pin="verified")  # the old pin rule alone would let a tag with a matching id through
    s = _prod(image, workspace_image_id=IMAGE_ID) if "@" not in image else _prod(image)
    with pytest.raises(ConfigurationError, match="execution_image_not_approved"):
        _start(s, p)
    assert not any(c.startswith("present") for c in p.calls)


def test_a_pin_that_differs_from_the_manifest_id_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _manifest(monkeypatch)
    p = Probe()
    with pytest.raises(ConfigurationError, match="execution_image_not_approved"):
        _start(_prod(workspace_image_id=OTHER), p)
    _start(_prod(workspace_image_id=IMAGE_ID), Probe())  # the same id is fine


@pytest.mark.parametrize(
    ("state", "code"),
    [
        ("mismatch", "execution_image_mismatch"),
        ("platform_mismatch", "execution_image_platform_mismatch"),
        ("missing", "execution_image_missing"),
        ("docker_unavailable", "execution_image_unverifiable"),
        ("anything-unexpected", "execution_image_unverifiable"),
    ],
)
def test_a_local_image_that_is_not_the_approved_artifact_is_refused(
    monkeypatch: pytest.MonkeyPatch, state: str, code: str
) -> None:
    _manifest(monkeypatch)
    p = Probe(release=state)
    with pytest.raises(ConfigurationError, match=code):
        _start(_prod(), p)
    assert not any(c.startswith("present") for c in p.calls)  # nothing used it


def test_nothing_is_pulled_and_no_other_image_is_tried(monkeypatch: pytest.MonkeyPatch) -> None:
    _manifest(monkeypatch)
    p = Probe(release="missing")
    with pytest.raises(ConfigurationError) as err:
        _start(_prod(), p)
    assert "never pulls" in str(err.value) and "latest" not in str(err.value)
    assert p.calls == ["identity", "release"]


def test_the_message_names_the_reference_but_no_credential(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _manifest(monkeypatch)
    with pytest.raises(ConfigurationError) as err:
        _start(_prod(), Probe(release="mismatch"))
    text = str(err.value)
    assert REF in text and "token" not in text.lower() and "password" not in text.lower()


def test_the_old_pin_rule_still_comes_first_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    _manifest(monkeypatch)
    with pytest.raises(ConfigurationError, match="REQUIRE_PINNED_EXECUTION_IMAGE"):
        _start(_prod("ai-code-change-agent/execution-python:0.3.0"), Probe(pin="unpinned"))


def test_every_production_container_runs_by_the_manifest_image_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _manifest(monkeypatch)
    assert execution_adapters(_prod())["python"].image == IMAGE_ID  # not the movable reference


def test_a_manifest_edited_after_start_does_not_change_what_runs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _manifest(monkeypatch)
    _start(_prod(), Probe())  # verified at start
    other = MANIFEST.model_copy(update={"image_id": OTHER})
    _manifest(monkeypatch, other)  # the file changes on disk afterwards
    assert execution_adapters(_prod())["python"].image == IMAGE_ID  # still what was verified


def test_production_adapters_are_not_built_without_the_manifest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _no_manifest(monkeypatch)
    with pytest.raises(ConfigurationError, match="manifest_missing"):
        execution_adapters(_prod())


def test_development_and_test_are_unchanged_and_never_read_the_manifest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom() -> ReleaseManifest:
        pytest.fail("the manifest is a staging/production rule")

    monkeypatch.setattr(composition, "load_release_manifest", boom)
    for env in ("development", "test"):
        s = _prod("ai-code-change-agent/execution-python:0.3.0", env=env)
        assert (
            execution_adapters(s)["python"].image == "ai-code-change-agent/execution-python:0.3.0"
        )
        require_execution_image(s, lambda _i: "present", lambda _i, _p: "unpinned", None)
