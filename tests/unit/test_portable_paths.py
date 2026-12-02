"""Portable path settings (fresh-clone issue 07): relative values resolve against the repository
checkout found from the package location, never the cwd, on any laptop; the private storage-root
checks (absolute, no '..', no symlink, owner, mode 0700) still refuse unsafe roots, now with an
operator note naming the setting and the resolved path."""

import os
import stat
from pathlib import Path

import pytest
from pydantic import ValidationError

from ai_code_change_agent.application.artifacts.errors import ArtifactStorageError
from ai_code_change_agent.core import config
from ai_code_change_agent.core.config import (
    Settings,
    find_repository_root,
    repository_root,
    resolve_path_setting,
)
from ai_code_change_agent.execution.artifacts import ensure_private_root

PYPROJECT = '[project]\nname = "ai-code-change-agent"\nversion = "0.1.0"\n'


def make_checkout(parent: Path, user: str) -> Path:
    """A fake clone under a simulated user's home: pyproject marker and the package path."""
    checkout = parent / "Users" / user / "work" / "ai-code-change-agent"
    (checkout / "src" / "ai_code_change_agent" / "core").mkdir(parents=True)
    (checkout / "pyproject.toml").write_text(PYPROJECT)
    return checkout


def settings(**kw: object) -> Settings:
    return Settings(_env_file=None, **kw)  # type: ignore[arg-type]


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = make_checkout(tmp_path / "disk", "bob")
    monkeypatch.setattr(config, "repository_root", lambda: root)
    elsewhere = tmp_path / "somewhere-else"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)  # the cwd is never the checkout here
    return root


# ---- finding the checkout ----------------------------------------------------------------------
@pytest.mark.parametrize("user", ["alice", "bob.smith", "c_d"])
def test_the_checkout_is_found_from_the_package_location_for_any_user(
    tmp_path: Path, user: str
) -> None:
    root = make_checkout(tmp_path, user)
    module = root / "src" / "ai_code_change_agent" / "core" / "config.py"
    assert find_repository_root(module) == root


def test_another_project_or_no_marker_is_not_a_checkout(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "something-else"\n')
    (tmp_path / "pkg").mkdir()
    assert find_repository_root(tmp_path / "pkg" / "mod.py") is None
    (tmp_path / "pyproject.toml").write_text("not toml [")
    assert find_repository_root(tmp_path / "pkg" / "mod.py") is None


def test_the_real_checkout_is_this_repository_and_symlink_free() -> None:
    root = repository_root()
    assert root is not None
    assert (root / "pyproject.toml").is_file()
    assert Path(__file__).resolve().is_relative_to(root)
    assert Path(os.path.realpath(root)) == root


# ---- resolution ----------------------------------------------------------------------------------
def test_relative_storage_roots_resolve_against_the_checkout_not_the_cwd(checkout: Path) -> None:
    s = settings(workspace_root="./var/workspaces", artifact_root="./var/artifacts")
    assert s.workspace_root == str(checkout / "var" / "workspaces")
    assert s.artifact_root == str(checkout / "var" / "artifacts")
    assert not (Path.cwd() / "var").exists()


def test_a_fresh_clone_gets_a_private_var_and_a_usable_workspace_root(checkout: Path) -> None:
    assert not (checkout / "var").exists()
    s = settings(workspace_root="./var/workspaces")
    var = checkout / "var"
    assert var.is_dir() and stat.S_IMODE(var.stat().st_mode) == 0o700
    assert s.workspace_root is not None
    root = ensure_private_root(Path(s.workspace_root), setting="WORKSPACE_ROOT")
    assert stat.S_IMODE(root.stat().st_mode) == 0o700
    assert settings(workspace_root="./var/workspaces").workspace_root == str(root)  # idempotent


def test_an_existing_var_is_left_as_it_is(checkout: Path) -> None:
    (checkout / "var").mkdir(mode=0o755)
    (checkout / "var").chmod(0o755)
    settings(workspace_root="./var/workspaces")
    assert stat.S_IMODE((checkout / "var").stat().st_mode) == 0o755


def test_deeper_missing_parents_are_never_created(checkout: Path) -> None:
    s = settings(workspace_root="./var/deep/workspaces")
    assert not (checkout / "var").exists()
    assert s.workspace_root is not None
    with pytest.raises(ArtifactStorageError, match="storage_root_parent_missing"):
        ensure_private_root(Path(s.workspace_root), setting="WORKSPACE_ROOT")


def test_var_is_not_created_in_a_checkout_owned_by_someone_else(
    checkout: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_uid = os.getuid()
    monkeypatch.setattr(os, "getuid", lambda: real_uid + 1)
    settings(workspace_root="./var/workspaces")
    assert not (checkout / "var").exists()


def test_absolute_values_are_kept_unchanged(checkout: Path, tmp_path: Path) -> None:
    absolute = str(tmp_path / "abs" / "workspaces")
    assert settings(workspace_root=absolute).workspace_root == absolute
    assert not (tmp_path / "abs").exists()  # never created outside the checkout


@pytest.mark.parametrize("user", ["alice", "bob"])
def test_home_relative_values_follow_the_current_users_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, user: str
) -> None:
    home = tmp_path / "Users" / user
    home.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    s = settings(workspace_root="~/acca/workspaces", llm_pricing_file="~/prices.json")
    assert s.workspace_root == str(home / "acca" / "workspaces")
    assert s.llm_pricing_file == home / "prices.json"


@pytest.mark.parametrize(
    "value",
    [
        "var/workspaces",  # bare relative: ambiguous, must say ./
        "./var/../../etc",
        "/abs/../x",
        "~root/workspaces",  # another user's home
        "~/../x",
    ],
)
def test_unsafe_or_ambiguous_storage_roots_are_refused(checkout: Path, value: str) -> None:
    with pytest.raises(ValidationError, match="WORKSPACE_ROOT"):
        settings(workspace_root=value)
    assert not (checkout / "var").exists()


def test_the_error_names_the_setting_but_never_echoes_the_value(checkout: Path) -> None:
    with pytest.raises(ValidationError) as info:
        settings(artifact_root="./a/../secret-looking-value")
    assert "ARTIFACT_ROOT" in str(info.value)
    assert "secret-looking-value" not in str(info.value)


def test_reference_sources_default_is_found_from_any_cwd(tmp_path: Path) -> None:
    root = repository_root()
    assert root is not None
    assert Path.cwd() != root  # the test fixture runs every test in a tmp cwd
    s = settings()
    assert s.reference_sources_file == root / "config" / "reference_sources.yaml"
    assert s.reference_sources_file.is_file()


def test_llm_pricing_file_relative_empty_and_traversal(checkout: Path) -> None:
    assert settings(llm_pricing_file="config/prices.json").llm_pricing_file == (
        checkout / "config" / "prices.json"
    )
    assert settings(llm_pricing_file="").llm_pricing_file is None
    with pytest.raises(ValidationError, match="LLM_PRICING_FILE"):
        settings(llm_pricing_file="../prices.json")


def test_outside_a_checkout_relative_values_use_the_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "repository_root", lambda: None)
    monkeypatch.chdir(tmp_path)
    assert resolve_path_setting("config/x.yaml", "X") == tmp_path / "config" / "x.yaml"


def test_browser_credentials_stay_absolute_only(checkout: Path) -> None:
    with pytest.raises(ValidationError, match="BROWSER_CREDENTIALS_FILE"):
        settings(browser_credentials_file="./.secrets/creds.json")


@pytest.mark.parametrize("value", ["/etc/ca.pem,env=FOO", "/etc/ca.pem\nx", "~/a,b.pem"])
def test_corporate_ca_file_refuses_a_comma_or_newline(checkout: Path, value: str) -> None:
    with pytest.raises(ValidationError, match="comma or a newline"):
        settings(ACCA_CORPORATE_CA_FILE=value)


def test_an_existing_env_file_is_read_and_never_rewritten(checkout: Path) -> None:
    env = Path.cwd() / ".env"
    env.write_text("WORKSPACE_ROOT=./var/workspaces\nARTIFACT_ROOT=./var/artifacts\n")
    env.chmod(0o600)
    before = (env.read_bytes(), env.stat().st_mtime_ns, stat.S_IMODE(env.stat().st_mode))
    s = Settings()
    assert s.workspace_root == str(checkout / "var" / "workspaces")
    assert (env.read_bytes(), env.stat().st_mtime_ns, stat.S_IMODE(env.stat().st_mode)) == before


# ---- the storage-root checks still refuse, now with a diagnostic note --------------------------
def notes(exc: BaseException) -> str:
    return "\n".join(getattr(exc, "__notes__", []))


def test_parent_missing_names_the_setting_the_path_and_a_migration_hint(tmp_path: Path) -> None:
    root = tmp_path / "Users" / "former-owner" / "ai-code-change-agent" / "var" / "workspaces"
    with pytest.raises(ArtifactStorageError) as info:
        ensure_private_root(root, setting="WORKSPACE_ROOT")
    assert str(info.value) == "storage_root_parent_missing"  # the recorded code is unchanged
    note = notes(info.value)
    assert "WORKSPACE_ROOT" in note and str(root) in note and str(root.parent) in note
    assert "does not exist" in note and "another laptop" in note and "./var/workspaces" in note


def test_a_symlinked_var_in_the_checkout_is_still_refused(checkout: Path, tmp_path: Path) -> None:
    target = tmp_path / "elsewhere-var"
    target.mkdir(mode=0o700)
    (checkout / "var").symlink_to(target)
    s = settings(workspace_root="./var/workspaces")  # not resolve()d: the link stays visible
    assert s.workspace_root == str(checkout / "var" / "workspaces")
    with pytest.raises(ArtifactStorageError, match="storage_root_has_symlink") as info:
        ensure_private_root(Path(s.workspace_root), setting="WORKSPACE_ROOT")
    assert "WORKSPACE_ROOT" in notes(info.value)
    assert not (target / "workspaces").exists()


def test_a_dangling_var_symlink_is_not_replaced(checkout: Path, tmp_path: Path) -> None:
    (checkout / "var").symlink_to(tmp_path / "missing")
    settings(workspace_root="./var/workspaces")
    assert (checkout / "var").is_symlink() and not (tmp_path / "missing").exists()


def test_a_too_open_root_is_still_refused(checkout: Path) -> None:
    (checkout / "var").mkdir(mode=0o700)
    (checkout / "var" / "workspaces").mkdir()
    (checkout / "var" / "workspaces").chmod(0o755)
    s = settings(workspace_root="./var/workspaces")
    assert s.workspace_root is not None
    with pytest.raises(ArtifactStorageError, match="storage_root_permissions_too_open") as info:
        ensure_private_root(Path(s.workspace_root), setting="WORKSPACE_ROOT")
    assert "chmod 700" in notes(info.value)
    assert stat.S_IMODE((checkout / "var" / "workspaces").stat().st_mode) == 0o755  # untouched


def test_a_root_owned_by_another_user_is_still_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "store"
    root.mkdir(mode=0o700)
    real_uid = os.getuid()
    monkeypatch.setattr(os, "getuid", lambda: real_uid + 1)
    with pytest.raises(ArtifactStorageError, match="storage_root_not_owned_directory") as info:
        ensure_private_root(root, setting="ARTIFACT_ROOT")
    assert "ARTIFACT_ROOT" in notes(info.value) and str(root) in notes(info.value)


def test_a_relative_root_reaching_the_check_is_still_refused() -> None:
    with pytest.raises(ArtifactStorageError, match="storage_root_not_absolute") as info:
        ensure_private_root(Path("var/workspaces"))
    assert "the storage root" in notes(info.value)
