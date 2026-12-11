"""The browser runtime runs only the image the reviewed browser release manifest names in staging and
production: same fail-closed rules as the Python execution image, a separate manifest and profile, plus
the Playwright version compatibility of the image. Development keeps its explicit local image."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent import composition
from ai_code_change_agent.composition import build_browser_provider, require_browser_image
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.execution.browser import protocol
from ai_code_change_agent.execution.docker.release_manifest import (
    BrowserReleaseManifest,
    ManifestError,
    load_browser_release_manifest,
    load_release_manifest,
)

DIGEST = "sha256:" + "ef" * 32
IMAGE_ID = "sha256:" + "ab" * 32
OTHER = "sha256:" + "cd" * 32
REPO = "ghcr.io/example-org/acca-browser"
REF = f"{REPO}@{DIGEST}"
GOOD: dict[str, Any] = {
    "schema_version": 1,
    "profile": "browser",
    "repository": REPO,
    "digest": DIGEST,
    "platform": "linux/amd64",
    "image_id": IMAGE_ID,
    "source_commit": "0123456789abcdef0123456789abcdef01234567",
    "build_run": "https://github.com/example-org/acca/actions/runs/1",
    "playwright_version": protocol.PLAYWRIGHT_VERSION,
    "browser_version": "Google Chrome for Testing 156.0.8078.4",
}
MANIFEST = BrowserReleaseManifest.model_validate(GOOD)


def _write(tmp_path: Path, **changes: Any) -> Path:
    path = tmp_path / "browser-image.json"
    path.write_text(json.dumps({**GOOD, **changes}))
    return path


def test_a_valid_browser_manifest_names_the_reference_and_the_runtime_versions(
    tmp_path: Path,
) -> None:
    manifest = load_browser_release_manifest(_write(tmp_path))
    assert manifest.reference == REF and manifest.playwright_version == protocol.PLAYWRIGHT_VERSION
    assert manifest.browser_version.startswith("Google Chrome for Testing")


def test_a_missing_browser_manifest_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ManifestError) as err:
        load_browser_release_manifest(tmp_path / "nope.json")
    assert err.value.code == "manifest_missing"


@pytest.mark.parametrize(
    "changes",
    [
        {"profile": "python"},
        {"playwright_version": "latest"},
        {"playwright_version": "1.64"},
        {"playwright_version": None},
        {"browser_version": ""},
        {"browser_version": "x" * 200},
        {"digest": "sha256:abc"},
        {"repository": f"{REPO}:latest"},
        {"platform": "darwin/arm64"},
    ],
)
def test_every_browser_manifest_field_is_validated(tmp_path: Path, changes: dict[str, Any]) -> None:
    with pytest.raises(ManifestError) as err:
        load_browser_release_manifest(_write(tmp_path, **changes))
    assert err.value.code == "manifest_invalid"


def test_the_two_profiles_never_load_each_others_manifest(tmp_path: Path) -> None:
    with pytest.raises(ManifestError):
        load_release_manifest(_write(tmp_path))  # a browser manifest is not a python one
    python = {k: v for k, v in GOOD.items() if k not in ("playwright_version", "browser_version")}
    path = tmp_path / "py.json"
    path.write_text(json.dumps({**python, "profile": "python"}))
    with pytest.raises(ManifestError):
        load_browser_release_manifest(path)


# ---- worker start ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _fresh_cache() -> None:
    composition._browser_manifest.cache_clear()


def _settings(env: str = "production", image: str | None = REF, enabled: bool = True) -> Settings:
    s = Settings(_env_file=None, browser_enabled=enabled, browser_image=image)
    return s.model_copy(update={"app_env": env})


def _manifest(monkeypatch: pytest.MonkeyPatch, manifest: BrowserReleaseManifest = MANIFEST) -> None:
    monkeypatch.setattr(composition, "load_browser_release_manifest", lambda: manifest)


class Probe:
    def __init__(self, state: str = "verified", label: str | None = protocol.PLAYWRIGHT_VERSION):
        self.state, self.label = state, label
        self.calls: list[str] = []

    def release(self, _m: Any) -> str:
        self.calls.append("release")
        return self.state

    def labels(self, _image_id: str) -> str | None:
        self.calls.append("label")
        return self.label


def _image_of(provider: object) -> str:
    return str(vars(provider)["_image"])


def _start(s: Settings, p: Probe) -> None:
    require_browser_image(s, p.release, p.labels)


@pytest.mark.parametrize("env", ["staging", "production"])
def test_the_approved_browser_image_starts(monkeypatch: pytest.MonkeyPatch, env: str) -> None:
    _manifest(monkeypatch)
    p = Probe()
    _start(_settings(env), p)
    assert p.calls == ["release", "label"]


@pytest.mark.parametrize("code", ["manifest_missing", "manifest_invalid"])
def test_without_a_usable_manifest_the_browser_does_not_start(
    monkeypatch: pytest.MonkeyPatch, code: str
) -> None:
    def gone() -> BrowserReleaseManifest:
        raise ManifestError(code, "the manifest is not usable")

    monkeypatch.setattr(composition, "load_browser_release_manifest", gone)
    p = Probe()
    with pytest.raises(ConfigurationError, match=f"browser_image_{code}"):
        _start(_settings(), p)
    assert p.calls == []


@pytest.mark.parametrize(
    "image",
    [None, "ai-code-change-agent/browser:0.2.0", f"{REPO}:latest", f"{REPO}@{OTHER}",
     f"evil.example/acca-browser@{DIGEST}", IMAGE_ID],
)  # fmt: skip
def test_only_the_manifest_reference_is_accepted_and_nothing_defaults(
    monkeypatch: pytest.MonkeyPatch, image: str | None
) -> None:
    _manifest(monkeypatch)
    p = Probe()
    with pytest.raises(ConfigurationError, match="browser_image_not_approved"):
        _start(_settings(image=image), p)  # an unset BROWSER_IMAGE never falls back to the default
    assert p.calls == []


@pytest.mark.parametrize(
    ("state", "code"),
    [
        ("mismatch", "browser_image_mismatch"),
        ("platform_mismatch", "browser_image_platform_mismatch"),
        ("missing", "browser_image_missing"),
        ("docker_unavailable", "browser_image_unverifiable"),
        ("odd", "browser_image_unverifiable"),
    ],
)
def test_a_local_image_that_is_not_the_approved_artifact_is_refused(
    monkeypatch: pytest.MonkeyPatch, state: str, code: str
) -> None:
    _manifest(monkeypatch)
    p = Probe(state=state)
    with pytest.raises(ConfigurationError, match=code) as err:
        _start(_settings(), p)
    assert "never pulls" in str(err.value) and p.calls == ["release"]


@pytest.mark.parametrize("label", [None, "1.63.0", "latest", ""])
def test_an_image_built_with_another_playwright_version_is_refused(
    monkeypatch: pytest.MonkeyPatch, label: str | None
) -> None:
    _manifest(monkeypatch)
    with pytest.raises(ConfigurationError, match="browser_runtime_version_mismatch"):
        _start(_settings(), Probe(label=label))


def test_a_manifest_for_another_playwright_than_the_client_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _manifest(monkeypatch, MANIFEST.model_copy(update={"playwright_version": "1.63.0"}))
    with pytest.raises(ConfigurationError, match="browser_runtime_version_mismatch"):
        _start(_settings(), Probe(label="1.63.0"))


def test_development_and_a_disabled_browser_never_read_the_manifest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom() -> BrowserReleaseManifest:
        pytest.fail("the manifest is a staging/production rule for an enabled browser")

    monkeypatch.setattr(composition, "load_browser_release_manifest", boom)
    p = Probe()
    for env in ("development", "test"):
        _start(_settings(env, image=None), p)
    _start(_settings("production", enabled=False), p)
    assert p.calls == []


def test_every_production_browser_container_runs_by_the_manifest_image_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _manifest(monkeypatch)
    provider = build_browser_provider(_settings(), artifacts=None)
    assert provider is not None and _image_of(provider) == IMAGE_ID


def test_a_manifest_edited_after_start_does_not_change_what_runs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _manifest(monkeypatch)
    _start(_settings(), Probe())
    _manifest(monkeypatch, MANIFEST.model_copy(update={"image_id": OTHER}))
    provider = build_browser_provider(_settings(), artifacts=None)
    assert provider is not None and _image_of(provider) == IMAGE_ID


@pytest.mark.parametrize("image", [None, "ai-code-change-agent/browser:0.2.0", f"{REPO}@{OTHER}"])
def test_the_provider_itself_refuses_an_unapproved_image_in_production(
    monkeypatch: pytest.MonkeyPatch, image: str | None
) -> None:
    _manifest(monkeypatch)  # a caller that skipped worker start still cannot build a provider
    with pytest.raises(ConfigurationError, match="browser_image_not_approved"):
        build_browser_provider(_settings(image=image), artifacts=None)


def test_development_keeps_the_explicit_local_image() -> None:
    s = _settings("development", image="local/browser:dev")
    provider = build_browser_provider(s, artifacts=None)
    assert provider is not None and _image_of(provider) == "local/browser:dev"
    default = build_browser_provider(_settings("development", image=None), artifacts=None)
    assert default is not None and _image_of(default) == protocol.DEFAULT_IMAGE
