"""G01 refuses the primary checkout, a public endpoint, and live delivery."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from tests.support.fake_github import FAKE_PAT

from ai_code_change_agent.acceptance.model import GitInfo
from ai_code_change_agent.acceptance.safety import (
    credentials_are_dummy,
    inspect_safety,
    read_git,
)
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError


def _git(root: Path, *, dirty: str = "", primary: Path | None = None) -> GitInfo:
    return GitInfo("feature", "a" * 40, dirty, primary or (root / "other-checkout"))


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "app_env": "development",
        "ACCA_AWS_ENDPOINT_URL": "http://127.0.0.1:4566",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_a_clean_loopback_checkout_may_run(tmp_path: Path) -> None:
    safety = inspect_safety(
        tmp_path, _git(tmp_path), settings=_settings(), credentials=lambda _settings: True
    )
    assert safety.local_only is True
    assert safety.may_run_suite is True
    assert safety.reason is None
    assert safety.dummy_credentials is True


def test_a_dirty_tree_is_local_but_not_a_pass(tmp_path: Path) -> None:
    safety = inspect_safety(
        tmp_path,
        _git(tmp_path, dirty=" M src/app.py\n"),
        settings=_settings(),
        credentials=lambda _settings: True,
    )
    assert safety.local_only is True
    assert safety.may_run_suite is True
    assert safety.reason == "working tree is dirty"


def test_the_primary_worktree_is_forbidden(tmp_path: Path) -> None:
    safety = inspect_safety(tmp_path, _git(tmp_path, primary=tmp_path), settings=_settings())
    assert safety.may_run_suite is False
    assert safety.may_run_static is False
    assert safety.may_write_report is False
    assert safety.local_only is False
    assert safety.reason is not None
    assert "forbidden checkout" in safety.reason


def test_backups_are_forbidden(tmp_path: Path) -> None:
    root = tmp_path / "acca-backups" / "copy"
    root.mkdir(parents=True)
    safety = inspect_safety(root, _git(root), settings=_settings())
    assert safety.may_write_report is False
    assert safety.reason is not None
    assert "backups" in safety.reason


def test_a_worktree_inside_the_primary_checkout_may_run(tmp_path: Path) -> None:
    """No fixed path: the primary checkout comes from git, wherever it lives; a worktree nested
    in it is not the checkout itself."""
    primary = tmp_path / "main-checkout"
    root = primary / ".worktrees" / "feature"
    root.mkdir(parents=True)
    safety = inspect_safety(
        root, _git(root, primary=primary), settings=_settings(), credentials=lambda _s: True
    )
    assert safety.may_run_suite is True and safety.reason is None


def test_the_backups_beside_the_primary_checkout_are_forbidden(tmp_path: Path) -> None:
    primary = tmp_path / "main-checkout"
    root = tmp_path / "acca-backups"  # the folder itself (a copy inside it is refused by name)
    root.mkdir(parents=True)
    safety = inspect_safety(root, _git(root, primary=primary), settings=_settings())
    assert safety.may_run_suite is False and safety.reason is not None
    assert "forbidden checkout" in safety.reason


def test_no_fixed_checkout_path_is_compiled_in() -> None:
    source = Path(inspect_safety.__code__.co_filename).read_text()
    assert "/Users/" not in source and "/home/" not in source


@pytest.mark.parametrize(
    ("configured", "reason"),
    [
        (
            {"github_pat_token": FAKE_PAT, "github_pat_token_owner": "acme"},
            "GitHub credentials are configured",
        ),
        (
            {
                "jira_base_url": "https://tenant.atlassian.net",
                "jira_email": "bot@example.invalid",
                "jira_api_token": "t",
            },
            "Jira REST is configured",
        ),
    ],
)
def test_settings_that_could_write_do_not_start_the_suite(
    tmp_path: Path, configured: dict[str, object], reason: str
) -> None:
    safety = inspect_safety(
        tmp_path, _git(tmp_path), settings=_settings(**configured), credentials=lambda _s: True
    )
    assert safety.may_run_suite is False and safety.local_only is False
    assert safety.reason == reason


def test_delivery_and_bad_credentials_do_not_start_the_suite(tmp_path: Path) -> None:
    safety = inspect_safety(
        tmp_path,
        _git(tmp_path),
        settings=_settings(github_pat_token=FAKE_PAT, github_pat_token_owner="acme"),
        credentials=lambda _settings: False,
    )
    assert safety.may_run_suite is False
    assert safety.local_only is False
    assert safety.may_run_static is True
    assert safety.reason is not None
    assert "GitHub credentials" in safety.reason
    assert "dummy" in safety.reason


def test_a_settings_loader_failure_fails_closed(tmp_path: Path) -> None:
    def boom() -> Settings:
        raise ConfigurationError("endpoint refused")

    safety = inspect_safety(tmp_path, _git(tmp_path), loader=boom)
    assert safety.may_run_suite is False
    assert safety.may_run_static is True
    assert safety.reason == "endpoint refused"


def test_a_developer_profile_is_not_the_session_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_PROFILE", "production-admin")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIA_NOT_USED")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "not-the-dummy-secret")
    settings = _settings()
    assert credentials_are_dummy(settings)


def test_read_git_sees_this_worktree() -> None:
    root = Path(__file__).resolve().parents[3]
    info = read_git(root)
    assert re.fullmatch(r"[0-9a-f]{40}", info.commit)
    assert info.primary_worktree.is_absolute()
    assert info.branch
