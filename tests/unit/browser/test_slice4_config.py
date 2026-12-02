"""S2138 slice 4 settings and the provider wiring built from them."""

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from ai_code_change_agent.application.browser.credentials import MAX_FILE_BYTES
from ai_code_change_agent.composition import build_browser_provider
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError

REPO = Path(__file__).resolve().parents[3]
USER = "alice-unique-7"
PASSWORD = "s3cr3t-pw-Z9"
VALID = {"credentials": {"main": {"username": USER, "password": PASSWORD, "hosts": ["app.corp"]}}}


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in list(os.environ):
        if name.startswith("BROWSER_"):
            monkeypatch.delenv(name)


def settings(**kw: Any) -> Settings:
    return Settings(_env_file=None, **kw)


def write_creds(
    tmp_path: Path, content: object = VALID, *, mode: int = 0o600, dir_mode: int = 0o700
) -> Path:
    directory = tmp_path / "secretdir-xyz"
    directory.mkdir(exist_ok=True)
    os.chmod(directory, dir_mode)
    path = directory / "creds-file-abc.json"
    data = content if isinstance(content, bytes) else json.dumps(content).encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    os.chmod(path, mode)
    return path


# ---- settings ------------------------------------------------------------------------------


def test_defaults() -> None:
    s = settings()
    assert s.browser_credentials_file is None and s.browser_screenshot_enabled is True
    assert (
        s.browser_screenshot_max_bytes == 3_750_000 and s.browser_max_screenshots_per_attempt == 10
    )


def test_an_absolute_credentials_path_is_accepted(tmp_path: Path) -> None:
    path = tmp_path / "creds.json"
    assert settings(browser_credentials_file=str(path)).browser_credentials_file == path


@pytest.mark.parametrize(
    "raw", ["creds.json", "./creds.json", "secrets/creds.json", "~/creds.json"]
)
def test_a_relative_credentials_path_is_refused(raw: str) -> None:
    with pytest.raises(ValidationError, match="absolute path"):
        settings(browser_credentials_file=raw)


@pytest.mark.parametrize("raw", ["/etc/../creds.json", "/a/b/../../c.json", "/.."])
def test_a_credentials_path_with_dotdot_is_refused(raw: str) -> None:
    with pytest.raises(ValidationError, match=r"without '\.\.'"):
        settings(browser_credentials_file=raw)


@pytest.mark.parametrize("raw", ["", "   "])
def test_an_empty_credentials_path_means_unset(raw: str) -> None:
    assert settings(browser_credentials_file=raw).browser_credentials_file is None


def test_the_credentials_path_comes_from_the_real_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("BROWSER_CREDENTIALS_FILE", str(tmp_path / "c.json"))
    assert settings().browser_credentials_file == tmp_path / "c.json"
    monkeypatch.setenv("BROWSER_CREDENTIALS_FILE", "")
    assert settings().browser_credentials_file is None
    monkeypatch.setenv("BROWSER_CREDENTIALS_FILE", "relative.json")
    with pytest.raises(ValidationError):
        settings()


@pytest.mark.parametrize("value", [9_999, 3_750_001, 0, -1, "abc"])
def test_screenshot_max_bytes_outside_its_bounds_is_refused(
    monkeypatch: pytest.MonkeyPatch, value: Any
) -> None:
    with pytest.raises(ValidationError):
        settings(browser_screenshot_max_bytes=value)
    monkeypatch.setenv("BROWSER_SCREENSHOT_MAX_BYTES", str(value))
    with pytest.raises(ValidationError):
        settings()


@pytest.mark.parametrize("value", [10_000, 1_000_000, 3_750_000])
def test_screenshot_max_bytes_within_its_bounds_is_accepted(
    monkeypatch: pytest.MonkeyPatch, value: int
) -> None:
    monkeypatch.setenv("BROWSER_SCREENSHOT_MAX_BYTES", str(value))
    assert settings().browser_screenshot_max_bytes == value


@pytest.mark.parametrize("value", [0, 51, -3, 1000, "x"])
def test_max_screenshots_per_attempt_outside_its_bounds_is_refused(
    monkeypatch: pytest.MonkeyPatch, value: Any
) -> None:
    with pytest.raises(ValidationError):
        settings(browser_max_screenshots_per_attempt=value)
    monkeypatch.setenv("BROWSER_MAX_SCREENSHOTS_PER_ATTEMPT", str(value))
    with pytest.raises(ValidationError):
        settings()


@pytest.mark.parametrize("value", [1, 10, 50])
def test_max_screenshots_per_attempt_within_its_bounds_is_accepted(
    monkeypatch: pytest.MonkeyPatch, value: int
) -> None:
    monkeypatch.setenv("BROWSER_MAX_SCREENSHOTS_PER_ATTEMPT", str(value))
    assert settings().browser_max_screenshots_per_attempt == value


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("true", True), ("1", True), ("false", False), ("0", False), ("no", False), ("YES", True)],
)
def test_the_screenshot_switch_is_a_boolean(
    monkeypatch: pytest.MonkeyPatch, raw: str, expected: bool
) -> None:
    monkeypatch.setenv("BROWSER_SCREENSHOT_ENABLED", raw)
    assert settings().browser_screenshot_enabled is expected


def test_a_non_boolean_screenshot_switch_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BROWSER_SCREENSHOT_ENABLED", "maybe")
    with pytest.raises(ValidationError):
        settings()


# ---- build_browser_provider ----------------------------------------------------------------


def test_a_disabled_browser_builds_nothing_and_never_reads_the_file(tmp_path: Path) -> None:
    s = settings(browser_enabled=False, browser_credentials_file=str(tmp_path / "missing.json"))
    assert build_browser_provider(s) is None


@pytest.mark.parametrize("mode", [0o644, 0o640, 0o660, 0o400, 0o700])
def test_a_credentials_file_with_wrong_permissions_stops_start_up(
    tmp_path: Path, mode: int
) -> None:
    path = write_creds(tmp_path, mode=mode)
    s = settings(browser_enabled=True, browser_credentials_file=str(path))
    with pytest.raises(ConfigurationError) as info:
        build_browser_provider(s)
    message = str(info.value)
    assert "credentials_file_permissions" in message
    for leak in (str(path), path.name, path.parent.name, USER, PASSWORD):
        assert leak not in message
    assert info.value.__cause__ is None and info.value.__suppress_context__


def test_a_group_readable_directory_stops_start_up(tmp_path: Path) -> None:
    path = write_creds(tmp_path, dir_mode=0o755)
    s = settings(browser_enabled=True, browser_credentials_file=str(path))
    with pytest.raises(ConfigurationError, match="credentials_dir_permissions"):
        build_browser_provider(s)
    os.chmod(path.parent, 0o700)


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (b"{not json", "credentials_invalid_json"),
        ({"credentials": {}}, "credentials_invalid_schema"),
        (
            {"credentials": {"main": {"username": "PLACEHOLDER", "password": PASSWORD,
                                       "hosts": ["a.corp"]}}},
            "credentials_placeholder",
        ),
        (
            {"credentials": {"main": {"username": USER, "password": PASSWORD,
                                       "hosts": ["*.corp"]}}},
            "credentials_invalid_host",
        ),
        (b" " * (MAX_FILE_BYTES + 1), "credentials_file_too_large"),
    ],
)  # fmt: skip
def test_every_bad_file_stops_start_up_with_its_code_and_no_value(
    tmp_path: Path, content: object, code: str
) -> None:
    path = write_creds(tmp_path, content)
    s = settings(browser_enabled=True, browser_credentials_file=str(path))
    with pytest.raises(ConfigurationError) as info:
        build_browser_provider(s)
    message = str(info.value)
    assert code in message and "BROWSER_CREDENTIALS_FILE" in message
    for leak in (str(path), path.name, USER, PASSWORD):
        assert leak not in message


def test_a_missing_credentials_file_stops_start_up(tmp_path: Path) -> None:
    s = settings(browser_enabled=True, browser_credentials_file=str(tmp_path / "gone.json"))
    with pytest.raises(ConfigurationError, match="credentials_file_unreadable") as info:
        build_browser_provider(s)
    assert "gone.json" not in str(info.value)


def test_a_valid_file_gives_a_provider_that_knows_the_references(tmp_path: Path) -> None:
    artifacts = object()
    s = settings(
        browser_enabled=True,
        browser_credentials_file=str(write_creds(tmp_path)),
        browser_screenshot_enabled=False,
        browser_screenshot_max_bytes=20_000,
        browser_max_screenshots_per_attempt=3,
    )
    provider = build_browser_provider(s, artifacts)  # type: ignore[arg-type]
    assert provider is not None
    assert provider.credential_refs(["app.corp"]) == ("main",)
    assert provider.credential_refs(["APP.corp."]) == ("main",)
    assert provider.credential_refs(["other.corp"]) == ()
    assert USER not in repr(provider.credential_refs(["app.corp"]))
    assert vars(provider)["_artifacts"] is artifacts
    assert vars(provider)["_screenshots_enabled"] is False
    assert vars(provider)["_screenshot_max_bytes"] == 20_000
    assert vars(provider)["_max_screenshots"] == 3


def test_the_default_limits_reach_the_provider() -> None:
    provider = build_browser_provider(settings(browser_enabled=True))
    assert provider is not None
    attrs = vars(provider)
    assert attrs["_screenshots_enabled"] is True and attrs["_artifacts"] is None
    assert attrs["_screenshot_max_bytes"] == 3_750_000 and attrs["_max_screenshots"] == 10


def test_without_a_credentials_file_there_are_no_credentials() -> None:
    provider = build_browser_provider(settings(browser_enabled=True))
    assert provider is not None
    assert vars(provider)["_credentials"] is None
    assert provider.credential_refs(["app.corp"]) == ()


def test_the_provider_does_not_keep_the_values_in_its_repr(tmp_path: Path) -> None:
    s = settings(browser_enabled=True, browser_credentials_file=str(write_creds(tmp_path)))
    provider = build_browser_provider(s)
    assert provider is not None
    assert USER not in repr(provider) and PASSWORD not in repr(provider)
    assert PASSWORD not in repr(vars(provider)) and USER not in repr(vars(provider))


# ---- repository files ----------------------------------------------------------------------


def test_the_secrets_directory_is_git_ignored() -> None:
    assert ".secrets/" in (REPO / ".gitignore").read_text().splitlines()
    done = subprocess.run(
        ["git", "check-ignore", "-q", ".secrets/browser-credentials.json"],  # noqa: S607
        cwd=REPO,
        check=False,
    )
    assert done.returncode == 0


def test_the_example_file_is_json_with_placeholder_values_only() -> None:
    document = json.loads((REPO / "config" / "browser-credentials.example.json").read_text())
    assert set(document) == {"credentials"} and document["credentials"]
    for ref, entry in document["credentials"].items():
        assert ref and set(entry) <= {"username", "password", "hosts", "allow_http"}
        assert entry["username"] == "PLACEHOLDER" and entry["password"] == "PLACEHOLDER"
        assert all(h.endswith(".example.internal") for h in entry["hosts"])
