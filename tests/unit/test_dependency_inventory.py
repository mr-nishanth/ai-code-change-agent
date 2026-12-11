"""Bounded, read-only repository inventory: manifests, lockfiles, python and test configuration."""

import dataclasses
import json
import os
import time
import tomllib
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from ai_code_change_agent.application.artifacts.redaction import find_secrets
from ai_code_change_agent.domain.dependencies import inventory as inv
from ai_code_change_agent.domain.dependencies.inventory import (
    InventoryNotice,
    LockfileRecord,
    ManifestRecord,
    PythonDeclaration,
    RepositoryInventory,
    TestConfigKind,
    TestConfigRecord,
)
from ai_code_change_agent.domain.dependencies.manifests import (
    MAX_MANIFEST_BYTES,
    discover_repository_dependencies,
    inventory_repository_tree,
)
from ai_code_change_agent.domain.dependencies.paths import toml_keys_too_deep
from ai_code_change_agent.domain.dependencies.policy import TargetEnvironment
from tests.support.dependencies import MappingRepoReader, discover_dependencies_from_files

LINUX_X86 = TargetEnvironment(platform_machine="x86_64")
Files = Mapping[str, str | bytes]
Scan = Callable[[Files], RepositoryInventory]


def _bytes(files: Files) -> dict[str, bytes]:
    return {k: v.encode() if isinstance(v, str) else v for k, v in files.items()}


def inventory_dependency_files(files: Mapping[str, bytes]) -> RepositoryInventory:
    """The inventory of an in-memory file map (the reader planning uses on stored baselines)."""
    return inv.scan_repository(MappingRepoReader(files), LINUX_X86)


def _write(root: Path, files: Files) -> None:
    for name, content in _bytes(files).items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)


@pytest.fixture(params=["filesystem", "mapping"])
def scan(request: pytest.FixtureRequest, tmp_path: Path) -> Scan:
    def run(files: Files) -> RepositoryInventory:
        if request.param == "mapping":
            return inventory_dependency_files(_bytes(files))
        root = tmp_path / "repo"
        root.mkdir()
        _write(root, files)
        return inventory_repository_tree(root, target_env=LINUX_X86)

    return run


def _manifest(result: RepositoryInventory, path: str) -> ManifestRecord:
    return next(m for m in result.manifests if m.path == path)


def _lock(result: RepositoryInventory, path: str) -> LockfileRecord:
    return next(m for m in result.lockfiles if m.path == path)


def _config(result: RepositoryInventory, path: str) -> TestConfigRecord:
    return next(m for m in result.test_configs if m.path == path)


def _codes(notices: tuple[InventoryNotice, ...]) -> set[tuple[str, str]]:
    return {(n.code, n.root) for n in notices}


def _excluded(result: RepositoryInventory) -> dict[str, str]:
    return {e.path: e.reason for e in result.excluded}


def _dump(result: RepositoryInventory) -> str:
    return json.dumps(dataclasses.asdict(result), sort_keys=True)


# --- manifest formats ---------------------------------------------------------------------------


def test_pep621_pyproject_with_optional_groups_and_build_system(scan: Scan) -> None:
    result = scan(
        {
            "pyproject.toml": '[build-system]\nbuild-backend = "hatchling.build"\n'
            '[project]\nname = "svc"\ndependencies = ["flask"]\n'
            '[dependency-groups]\ndev = ["pytest"]\n[tool.ruff]\nline-length = 100\n'
        }
    )
    record = _manifest(result, "pyproject.toml")
    assert record == ManifestRecord(
        path="pyproject.toml",
        type="pyproject",
        project_root=".",
        package_manager="pip",
        language="python",
        declares_dependencies=True,
        declares_optional_or_dev=True,
        declares_build_system=True,
        declares_tool_config=True,
        parseable=True,
        confidence="high",
        execution_support="supported",
        warnings=(),
    )


@pytest.mark.parametrize(
    ("body", "manager", "declares", "optional", "support"),
    [
        (
            '[build-system]\nrequires = ["setuptools"]\n',
            "unknown",
            False,
            False,
            "not_a_dependency_source",
        ),
        ("[tool.ruff]\nline-length = 1\n", "unknown", False, False, "not_a_dependency_source"),
        ("[tool.uv]\npackage = false\n", "uv", False, False, "not_a_dependency_source"),
        ('[project]\nname = "a"\ndependencies = []\n', "pip", True, False, "supported"),
        (
            '[project]\nname = "a"\n[project.optional-dependencies]\nx = ["y"]\n',
            "pip",
            False,
            True,
            "supported",
        ),
        (
            '[tool.poetry.dependencies]\npython = "^3.12"\nflask = "*"\n',
            "poetry",
            True,
            False,
            "unsupported",
        ),
        (
            '[tool.poetry.group.dev.dependencies]\npytest = "*"\n',
            "poetry",
            False,
            True,
            "unsupported",
        ),
        (
            "[tool.poetry]\npackage-mode = false\n",
            "poetry",
            False,
            False,
            "not_a_dependency_source",
        ),
        (
            '[tool.pdm]\n[project]\nname = "a"\ndependencies = ["x"]\n',
            "pdm",
            True,
            False,
            "supported",
        ),
    ],
)
def test_pyproject_declarations_are_separate_from_tool_config(
    scan: Scan, body: str, manager: str, declares: bool, optional: bool, support: str
) -> None:
    record = _manifest(scan({"pyproject.toml": body}), "pyproject.toml")
    assert (
        record.package_manager,
        record.declares_dependencies,
        record.declares_optional_or_dev,
        record.execution_support,
    ) == (manager, declares, optional, support)


def test_dynamic_dependencies_are_warned_not_counted(scan: Scan) -> None:
    record = _manifest(
        scan({"pyproject.toml": '[project]\nname = "a"\ndynamic = ["dependencies"]\n'}),
        "pyproject.toml",
    )
    assert not record.declares_dependencies
    assert record.warnings == ("dynamic_dependencies",)


def test_requirements_files_runtime_dev_and_references(scan: Scan) -> None:
    result = scan(
        {
            "requirements.txt": "-r requirements/base.txt\n-c constraints.txt\nflask\n",
            "requirements-dev.txt": "--requirement=requirements.txt\npytest\n",
            "requirements/base.txt": "click==8.1.7 \\\n    --hash=sha256:" + "1" * 64 + "\n",
            "requirements/docs.txt": "sphinx\n-r ../../outside.txt\n-r gone.txt\n",
            "constraints.txt": "flask<4\n",
        }
    )
    runtime = _manifest(result, "requirements.txt")
    assert (runtime.type, runtime.package_manager) == ("requirements", "pip")
    assert runtime.declares_dependencies and not runtime.declares_optional_or_dev
    assert runtime.references == ("constraints.txt", "requirements/base.txt")
    assert runtime.execution_support == "supported"
    dev = _manifest(result, "requirements-dev.txt")
    assert dev.declares_optional_or_dev and not dev.declares_dependencies
    assert dev.references == ("requirements.txt",)
    base = _manifest(result, "requirements/base.txt")
    assert (base.project_root, base.execution_support, base.warnings) == (".", "supported", ())
    docs = _manifest(result, "requirements/docs.txt")
    assert docs.declares_optional_or_dev
    assert docs.references == ()
    assert docs.execution_support == "unsupported"
    assert docs.warnings == (
        "include_target_missing",
        "include_target_unsafe",
        "requirements_file_not_selected",
    )


def test_requirements_option_and_url_lines_become_fixed_codes(scan: Scan) -> None:
    result = scan(
        {
            "requirements.txt": "--index-url https://example.invalid/s\nhttps://example.invalid/a.whl\n!!!\n"
        }
    )
    record = _manifest(result, "requirements.txt")
    assert record.warnings == (
        "invalid_requirement_line",
        "pip_option_line",
        "url_or_path_requirement",
    )
    assert "example.invalid" not in _dump(result)


def test_legacy_and_other_formats(scan: Scan) -> None:
    result = scan(
        {
            "setup.py": "raise SystemExit('never run')\nsetup(install_requires=['x'])\n",
            "setup.cfg": "[metadata]\nname = a\n[options]\ninstall_requires =\n    x\n[flake8]\nmax-line-length = 1\n",
            "Pipfile": '[packages]\nflask = "*"\n[dev-packages]\npytest = "*"\n',
            "Pipfile.lock": '{"default": {"flask": {"hashes": ["sha256:a"]}}, "develop": {}}',
            "environment.yml": "name: a\ndependencies:\n  - numpy\n",
            ".python-version": "3.12\n",
            "package.json": "{}",
        }
    )
    summary = {
        m.path: (
            m.type,
            m.package_manager,
            m.language,
            m.declares_dependencies,
            m.execution_support,
        )
        for m in result.manifests
    }
    assert summary == {
        ".python-version": (
            "python_version",
            "unknown",
            "python",
            False,
            "not_a_dependency_source",
        ),
        "Pipfile": ("pipfile", "pipenv", "python", True, "unsupported"),
        "Pipfile.lock": ("pipfile_lock", "pipenv", "python", True, "unsupported"),
        "environment.yml": ("environment_yml", "conda", "python", True, "unsupported"),
        "package.json": ("package_json", "npm", "javascript", False, "not_a_dependency_source"),
        "setup.cfg": ("setup_cfg", "setuptools", "python", True, "unsupported"),
        "setup.py": ("setup_py", "setuptools", "python", True, "unsupported"),
    }
    assert [m.path for m in result.manifests] == sorted(summary)
    setup_py = _manifest(result, "setup.py")
    assert (setup_py.confidence, setup_py.warnings) == ("low", ("not_statically_evaluated",))
    assert _manifest(result, "setup.cfg").declares_tool_config
    assert _manifest(result, "Pipfile").declares_optional_or_dev


@pytest.mark.parametrize(
    ("body", "support"),
    [
        ("[flake8]\nmax-line-length = 1\n", "not_a_dependency_source"),
        ("[options]\npackages = find:\n", "not_a_dependency_source"),
        ("[metadata]\nname = a\n", "unsupported"),
        ("[options.extras_require]\ntest = pytest\n", "unsupported"),
    ],
)
def test_setup_cfg_tool_config_is_not_a_dependency_source(
    scan: Scan, body: str, support: str
) -> None:
    assert _manifest(scan({"setup.cfg": body}), "setup.cfg").execution_support == support


# --- lockfiles ------------------------------------------------------------------------------------


def test_lockfile_records_and_verified_relation(scan: Scan) -> None:
    result = scan(
        {
            "pyproject.toml": '[project]\nname = "Demo_App"\ndependencies = []\n',
            "uv.lock": 'version = 1\n[[package]]\nname = "demo-app"\nversion = "1"\n'
            '[[package]]\nname = "x"\nversion = "1"\nwheels = [{ hash = "sha256:a" }]\n',
            "svc/pyproject.toml": '[tool.poetry.dependencies]\nflask = "*"\n',
            "svc/poetry.lock": '[[package]]\nname = "flask"\nversion = "1"\nfiles = [{file = "f", hash = "sha256:a"}]\n',
            "p/pyproject.toml": '[project]\nname = "p"\ndependencies = []\n[tool.pdm]\n',
            "p/pdm.lock": '[[package]]\nname = "x"\nversion = "1"\n',
            "e/Pipfile": "[packages]\n",
            "e/Pipfile.lock": '{"default": {}}',
            "alone/uv.lock": "version = 1\n",
            "other/pyproject.toml": '[project]\nname = "other"\n',
            "other/uv.lock": 'version = 1\n[[package]]\nname = "nope"\nversion = "1"\n',
            "plain/pyproject.toml": '[project]\nname = "plain"\n',
            "plain/poetry.lock": "",
        }
    )
    assert _lock(result, "uv.lock") == LockfileRecord(
        path="uv.lock",
        project_root=".",
        format="uv_lock",
        package_manager="uv",
        installer_supported=True,
        has_hashes=True,
        manifest_relation_verified=True,
    )
    facts = {
        r.path: (
            r.package_manager,
            r.installer_supported,
            r.has_hashes,
            r.manifest_relation_verified,
        )
        for r in result.lockfiles
    }
    assert facts["svc/poetry.lock"] == ("poetry", False, True, True)
    assert facts["p/pdm.lock"] == ("pdm", False, False, True)
    assert facts["e/Pipfile.lock"] == ("pipenv", False, False, True)
    assert facts["alone/uv.lock"] == ("uv", False, False, False)
    assert facts["other/uv.lock"] == ("uv", False, False, False)
    assert facts["plain/poetry.lock"] == ("poetry", False, False, False)
    assert _manifest(result, "uv.lock").execution_support == "supported"
    assert _manifest(result, "svc/poetry.lock").execution_support == "not_provisioned_nested"


# --- nesting, exclusions, limits, hostile content -------------------------------------------------


def test_nested_projects_are_inventoried_never_provisioned(scan: Scan) -> None:
    result = scan({"services/api/requirements/base.txt": "flask\n", "libs/a/setup.py": ""})
    assert [(m.path, m.project_root, m.execution_support) for m in result.manifests] == [
        ("libs/a/setup.py", "libs/a", "not_provisioned_nested"),
        ("services/api/requirements/base.txt", "services/api", "not_provisioned_nested"),
    ]
    assert ("nested_manifests_present", ".") in _codes(result.conflicts)
    assert ("no_dependency_manifest", ".") not in _codes(result.conflicts)


def test_excluded_directories_and_environment_files_are_recorded(scan: Scan) -> None:
    names = [
        ".git", ".hg", ".venv", "venv", "env", "node_modules", "build", "dist", "__pycache__",
        ".tox", ".nox", ".mypy_cache", ".pytest_cache", ".ruff_cache", "site-packages", ".eggs",
    ]  # fmt: skip
    files: dict[str, str] = {f"{name}/requirements.txt": "flask\n" for name in names}
    files["x.egg-info/requires.txt"] = "flask\n"
    files[".env"] = "NOT_READ=1\n"
    files[".env.local/requirements.txt"] = "flask\n"
    result = scan(files)
    assert result.manifests == ()
    excluded = _excluded(result)
    assert {excluded[name] for name in names} == {"excluded_directory"}
    assert excluded["x.egg-info"] == "excluded_directory"
    assert excluded[".env"] == excluded[".env.local"] == "environment_file"
    assert ("no_dependency_manifest", ".") in _codes(result.conflicts)


def test_depth_limit(scan: Scan) -> None:
    deep = "/".join("abcdef")
    result = scan({f"{deep}/requirements.txt": "x\n", f"{deep}/g/requirements.txt": "x\n"})
    assert [m.path for m in result.manifests] == [f"{deep}/requirements.txt"]
    assert _excluded(result)[f"{deep}/g"] == "max_depth"
    assert ("scan_truncated_depth", ".") in _codes(result.warnings)


def test_entry_limit(scan: Scan, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(inv, "MAX_INVENTORY_ENTRIES", 3)
    result = scan({"a.txt": "", "b.txt": "", "requirements.txt": "x\n", "z/setup.py": "", "zz": ""})
    assert result.entries_visited == 3
    assert [m.path for m in result.manifests] == ["requirements.txt"]
    assert ("scan_truncated_entries", ".") in _codes(result.warnings)


def test_default_limits() -> None:
    assert (inv.MAX_INVENTORY_DEPTH, inv.MAX_INVENTORY_ENTRIES, inv.MAX_INVENTORY_MANIFESTS) == (
        6,
        5000,
        200,
    )
    assert inv.MAX_INVENTORY_BYTES == 5 * 1024 * 1024


def test_manifest_exclusion_and_config_limits(scan: Scan, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(inv, "MAX_INVENTORY_MANIFESTS", 2)
    monkeypatch.setattr(inv, "MAX_INVENTORY_EXCLUSIONS", 1)
    files = {f"p{i}/requirements.txt": "x\n" for i in range(4)}
    files |= {f"p{i}/conftest.py": "" for i in range(4)}
    files |= {"venv/a": "", "dist/a": ""}
    result = scan(files)
    assert len(result.manifests) == 2 and len(result.test_configs) == 2
    assert len(result.excluded) == 1
    assert _codes(result.warnings) >= {
        ("manifest_limit_reached", "."),
        ("test_config_limit_reached", "."),
        ("exclusion_list_truncated", "."),
    }


def test_byte_budget_is_separate_from_the_selector(
    scan: Scan, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(inv, "MAX_INVENTORY_BYTES", 10)
    result = scan({"requirements.txt": "flask\n", "svc/requirements.txt": "click==8.1.7\n"})
    assert _manifest(result, "requirements.txt").parseable
    skipped = _manifest(result, "svc/requirements.txt")
    assert (skipped.parseable, skipped.confidence, skipped.warnings) == (
        False,
        "low",
        ("not_read_byte_budget",),
    )
    assert ("byte_budget_exhausted", ".") in _codes(result.warnings)
    selected = discover_dependencies_from_files({"requirements.txt": b"flask\n"})
    assert [r.name for r in selected.provisioned] == ["flask"]


@pytest.mark.parametrize(
    ("name", "content", "code"),
    [
        ("pyproject.toml", b"\xff\xfe\x00", "invalid_utf8"),
        ("requirements.txt", b"flask\x00\x01", "binary_content"),
        ("requirements.txt", b"a" * (MAX_MANIFEST_BYTES + 1), "oversized"),
        ("pyproject.toml", b"[project\n", "malformed"),
        ("pyproject.toml", b"a=" + b"[" * 100_000, "malformed"),
        ("uv.lock", b"a=" + b"[" * 100_000, "malformed"),
        ("Pipfile.lock", b"[" * 200_000, "malformed"),
        ("setup.cfg", b"no section\n", "malformed"),
    ],
)
def test_hostile_files_become_warnings(scan: Scan, name: str, content: bytes, code: str) -> None:
    result = scan({f"svc/{name}": content, "requirements.txt": "x\n"})
    record = _manifest(result, f"svc/{name}")
    assert (record.parseable, record.confidence) == (False, "low")
    assert code in record.warnings
    assert _manifest(result, "requirements.txt").parseable


def test_symlinks_are_never_followed_and_loops_terminate(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    _write(outside, {"requirements.txt": "stolen\n"})
    root = tmp_path / "repo"
    _write(root, {"a/requirements.txt": "flask\n"})
    os.symlink(outside, root / "escape")
    os.symlink(outside / "requirements.txt", root / "requirements.txt")
    os.symlink(root, root / "a" / "loop")
    os.symlink("nowhere", root / "dangling")
    os.mkfifo(root / "setup.py")
    result = inventory_repository_tree(root, target_env=LINUX_X86)
    assert [m.path for m in result.manifests] == ["a/requirements.txt"]
    assert _excluded(result) == {
        "a/loop": "symlink",
        "dangling": "symlink",
        "escape": "symlink",
        "requirements.txt": "symlink",
        "setup.py": "special_file",
    }
    assert "stolen" not in _dump(result)


def test_unreadable_file_and_directory(tmp_path: Path) -> None:
    _write(tmp_path, {"requirements.txt": "x\n", "locked/requirements.txt": "x\n"})
    (tmp_path / "requirements.txt").chmod(0)
    (tmp_path / "locked").chmod(0)
    try:
        result = inventory_repository_tree(tmp_path, target_env=LINUX_X86)
    finally:
        (tmp_path / "requirements.txt").chmod(0o644)
        (tmp_path / "locked").chmod(0o755)
    assert _manifest(result, "requirements.txt").warnings == ("unreadable",)
    assert _excluded(result) == {"locked": "unreadable_directory"}


def test_invalid_root_never_raises(tmp_path: Path) -> None:
    result = inventory_repository_tree(tmp_path / "missing", target_env=LINUX_X86)
    assert _codes(result.warnings) == {("inventory_failed", ".")}
    assert result.conflicts == ()


def test_unexpected_failure_never_raises(scan: Scan, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_: object) -> None:
        raise KeyError("boom")

    monkeypatch.setattr(inv, "_scan", boom)
    assert _codes(scan({"requirements.txt": ""}).warnings) == {("inventory_failed", ".")}


def test_secret_like_strings_are_never_stored(scan: Scan) -> None:
    token = "ghp_" + "a1B2" * 10
    key = "AKIA" + "ABCDEFGH12345678"
    result = scan(
        {
            "pyproject.toml": f'[project]\nname = "{token}"\nrequires-python = "{token}"\n'
            f'[tool.pytest.ini_options]\ntestpaths = ["{token}", "tests"]\n'
            f'python_files = "password=hunter2hunter2 test_*.py"\n'
            f'required_plugins = ["{key}"]\naddopts = "-p {token} -p xdist"\n',
            ".python-version": f"{key}\n",
            "requirements.txt": f"-r {token}.txt\n{token}\n",
            f"{token}.txt": "x\n",
            f"{token}/requirements.txt": "x\n",
            "password=hunter2hunter2/requirements.txt": "x\n",
            "conftest.py": f'pytest_plugins = ["{token}", "anyio"]\n',
        }
    )
    text = _dump(result)
    assert find_secrets(text) == []
    assert token not in text and key not in text and "hunter2" not in text
    config = _config(result, "pyproject.toml")
    assert (config.testpaths, config.python_files, config.plugins) == (
        ("tests",),
        ("test_*.py",),
        ("xdist",),
    )
    assert "test_config_value_omitted" in config.warnings
    assert _config(result, "conftest.py").plugins == ("anyio",)
    assert ("unstorable_path_omitted", ".") in _codes(result.warnings)
    declared = {d.source: d for d in result.python_declarations}
    assert declared["pyproject.toml"].text is None
    assert declared["pyproject.toml"].warnings == ("python_text_withheld",)
    assert declared[".python-version"].text is None


def test_inventory_is_deterministic_and_equal_for_both_readers(tmp_path: Path) -> None:
    files = {
        "pyproject.toml": '[project]\nname = "a"\ndependencies = []\nrequires-python = ">=3.12"\n',
        "z/requirements.txt": "x\n",
        "a/pytest.ini": "[pytest]\n",
        "a/tests/test_a.py": "",
        "venv/x": "",
    }
    _write(tmp_path, files)
    first = inventory_repository_tree(tmp_path, target_env=LINUX_X86)
    reversed_files = dict(reversed(list(_bytes(files).items())))
    assert first == inventory_dependency_files(reversed_files)
    assert first == inventory_repository_tree(tmp_path, target_env=LINUX_X86)


# --- python declarations --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "body", "text", "status"),
    [
        ("pyproject.toml", '[project]\nrequires-python = ">=3.12"\n', ">=3.12", "compatible"),
        ("pyproject.toml", '[project]\nrequires-python = "<3.12"\n', "<3.12", "unsupported"),
        ("pyproject.toml", '[project]\nrequires-python = "three"\n', None, "malformed"),
        ("pyproject.toml", '[project]\nrequires-python = "3.12"\n', "3.12", "malformed"),
        ("pyproject.toml", "[project]\nrequires-python = 3\n", None, "malformed"),
        ("setup.cfg", "[options]\npython_requires = >=3.8, <4\n", ">=3.8, <4", "compatible"),
        ("Pipfile", '[requires]\npython_version = "3.11"\n', "3.11", "unsupported"),
        ("Pipfile", '[requires]\npython_version = "3.12"\n', "3.12", "compatible"),
        ("Pipfile", '[requires]\npython_full_version = "3.12.1"\n', "3.12.1", "unsupported"),
        ("Pipfile", '[requires]\npython_version = "*"\n', "*", "unknown"),
        (".python-version", "# c\n3.12.16\n", "3.12.16", "compatible"),
        (".python-version", "# c\n3.12.3\n", "3.12.3", "unsupported"),
        (".python-version", "3\n", "3", "compatible"),
        (".python-version", "3.9.1\n", "3.9.1", "unsupported"),
        (".python-version", "pypy3.10-7.3\n", "pypy3.10-7.3", "unsupported"),
        (".python-version", "my-env\n", None, "unknown"),
        (".python-version", "3..\n", None, "malformed"),
        (".python-version", "\n", None, "malformed"),
    ],
)
def test_python_declarations(
    scan: Scan, name: str, body: str, text: str | None, status: str
) -> None:
    (declaration,) = scan({name: body}).python_declarations
    assert (declaration.root, declaration.source, declaration.text, declaration.status) == (
        ".",
        name,
        text,
        status,
    )


def test_missing_python_declaration_records_nothing(scan: Scan) -> None:
    assert scan({"requirements.txt": "x\n"}).python_declarations == ()


@pytest.mark.parametrize(
    ("files", "conflicting"),
    [
        (
            {
                "pyproject.toml": '[project]\nrequires-python = ">=3.12"\n',
                ".python-version": "3.12\n",
            },
            False,
        ),
        (
            {
                "pyproject.toml": '[project]\nrequires-python = ">=3.12"\n',
                ".python-version": "3.11\n",
            },
            True,
        ),
        (
            {
                "pyproject.toml": '[project]\nrequires-python = ">=3.12"\n',
                "setup.cfg": "[options]\npython_requires = >=3.9\n",
            },
            True,
        ),
        ({".python-version": "3.12\n", "Pipfile": '[requires]\npython_version = "3.11"\n'}, True),
        ({".python-version": "3.12\n", "svc/.python-version": "3.11\n"}, False),
    ],
)
def test_conflicting_python_declarations(scan: Scan, files: Files, conflicting: bool) -> None:
    result = scan(files)
    assert (("conflicting_python_declarations", ".") in _codes(result.conflicts)) is conflicting
    assert all(isinstance(d, PythonDeclaration) for d in result.python_declarations)
    assert len(result.python_declarations) == 2


# --- test configuration ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "body", "kind"),
    [
        (
            "pytest.ini",
            "[pytest]\ntestpaths = tests unit\npython_files = check_*.py\n",
            "pytest.ini",
        ),
        (
            ".pytest.ini",
            "[pytest]\ntestpaths = tests unit\npython_files = check_*.py\n",
            ".pytest.ini",
        ),
        (
            "pytest.toml",
            '[pytest]\ntestpaths = ["tests", "unit"]\npython_files = ["check_*.py"]\n',
            "pytest.toml",
        ),
        (
            ".pytest.toml",
            '[pytest]\ntestpaths = ["tests", "unit"]\npython_files = ["check_*.py"]\n',
            ".pytest.toml",
        ),
        (
            "pyproject.toml",
            '[tool.pytest.ini_options]\ntestpaths = ["tests", "unit"]\npython_files = "check_*.py"\n',
            "pyproject",
        ),
        (
            "tox.ini",
            "[pytest]\ntestpaths =\n    tests\n    unit\npython_files = check_*.py\n",
            "tox.ini",
        ),
        (
            "setup.cfg",
            "[tool:pytest]\ntestpaths = tests unit\npython_files = check_*.py\n",
            "setup.cfg",
        ),
    ],
)
def test_test_configuration_kinds(scan: Scan, name: str, body: str, kind: TestConfigKind) -> None:
    config = _config(scan({name: body, "requirements-dev.txt": "pytest\n"}), name)
    assert config == TestConfigRecord(
        path=name,
        scope="root",
        root=".",
        framework="pytest",
        kind=kind,
        parseable=True,
        testpaths=("tests", "unit"),
        python_files=("check_*.py",),
        plugins=(),
        warnings=(),
    )


def test_files_without_pytest_sections_are_not_test_configuration(scan: Scan) -> None:
    result = scan(
        {"tox.ini": "[tox]\n", "setup.cfg": "[flake8]\n", "pyproject.toml": "[tool.ruff]\n"}
    )
    assert result.test_configs == ()


def test_plugins_are_read_statically(scan: Scan) -> None:
    result = scan(
        {
            "pytest.ini": "[pytest]\nrequired_plugins = pytest-xdist>=2 anyio\naddopts = -ra -p myplugin -pother -p no:cacheprovider\n",
            "conftest.py": 'raise RuntimeError("never imported")\npytest_plugins = ["a.b", "c"]\n',
            "tests/conftest.py": 'pytest_plugins = "d"\n',
            "tests/unit/conftest.py": 'pytest_plugins: list[str] = ("e",)\n',
            "pkg/conftest.py": "pytest_plugins = make()\n",
            "bad/conftest.py": "def (:\n",
            "deep/conftest.py": "x = " + "(" * 100_000,
            "requirements.txt": "pytest\n",
        }
    )
    assert _config(result, "pytest.ini").plugins == ("anyio", "myplugin", "other", "pytest-xdist")
    assert _config(result, "conftest.py").plugins == ("a.b", "c")
    assert _config(result, "conftest.py").warnings == ()
    assert _config(result, "tests/conftest.py").warnings == ()
    nested = _config(result, "tests/unit/conftest.py")
    assert (nested.scope, nested.root, nested.plugins) == ("nested", ".", ("e",))
    assert nested.warnings == ("nested_conftest_plugins_not_scanned",)
    assert _config(result, "pkg/conftest.py").warnings == (
        "dynamic_pytest_plugins",
        "nested_conftest_plugins_not_scanned",
    )
    for path in ("bad/conftest.py", "deep/conftest.py"):
        assert not _config(result, path).parseable
        assert _config(result, path).warnings == ("malformed",)


def test_multiple_configurations_and_missing_pytest_dependency(scan: Scan) -> None:
    result = scan(
        {"pytest.ini": "[pytest]\n", "tox.ini": "[pytest]\n", "requirements.txt": "flask\n"}
    )
    for config in result.test_configs:
        assert config.warnings == ("config_without_pytest_dependency", "multiple_test_configs")


def test_unparseable_ini_config(scan: Scan) -> None:
    config = _config(scan({"pytest.ini": "junk\n", "requirements.txt": "pytest\n"}), "pytest.ini")
    assert (config.parseable, config.warnings) == (False, ("malformed",))


def test_test_files_without_configuration(scan: Scan) -> None:
    result = scan(
        {
            "tests/test_a.py": "",
            "svc/pytest.ini": "[pytest]\n",
            "svc/tests/b_test.py": "",
            "svc/requirements.txt": "pytest\n",
        }
    )
    assert {n for n in _codes(result.warnings) if n[0] == "test_files_without_configuration"} == {
        ("test_files_without_configuration", ".")
    }
    config = _config(result, "svc/pytest.ini")
    assert (config.scope, config.root, config.warnings) == ("nested", "svc", ())


# --- project level conflicts and attachment to discovery ------------------------------------------


def test_multiple_managers_and_lock_conflict(scan: Scan) -> None:
    result = scan({"uv.lock": "version = 1\n", "poetry.lock": "", "requirements.txt": "x\n"})
    assert _codes(result.conflicts) == {
        ("multiple_package_managers", "."),
        ("uv_lock_and_poetry_lock", "."),
    }


def test_setup_py_with_requirements_is_one_manager(scan: Scan) -> None:
    assert scan({"setup.py": "", "requirements.txt": "x\n"}).conflicts == ()


@pytest.mark.parametrize("files", [{}, {"setup.cfg": "[flake8]\n", "package.json": "{}"}])
def test_absent_manifest_is_explicit(scan: Scan, files: Files) -> None:
    assert _codes(scan(files).conflicts) == {("no_dependency_manifest", ".")}


def test_discovery_carries_the_inventory_and_selection_is_unchanged(tmp_path: Path) -> None:
    files = {"requirements.txt": "flask\n", "svc/pyproject.toml": "a=" + "[" * 100_000}
    _write(tmp_path, files)
    for result in (
        discover_repository_dependencies(tmp_path, target_env=LINUX_X86),
        discover_dependencies_from_files(_bytes(files), target_env=LINUX_X86),
    ):
        assert (result.source_kind, result.sources) == ("requirements.txt", ("requirements.txt",))
        assert result.inventory == inventory_dependency_files(_bytes(files))


def test_hostile_requirement_lines_and_references_are_bounded(scan: Scan) -> None:
    result = scan(
        {
            "requirements.txt": "-r base.txt\n" * 25 + "-r" + "=" * 500_000 + " x y\n",
            "base.txt": "",
        }
    )
    record = _manifest(result, "requirements.txt")
    assert record.references == ("base.txt",)
    assert record.warnings == ("invalid_requirement_line", "references_truncated")


def test_long_hash_continuations_are_still_one_requirement(scan: Scan) -> None:
    hashes = " \\\n    --hash=sha256:" + "1" * 64
    record = _manifest(scan({"requirements.txt": "flask==1" + hashes * 40}), "requirements.txt")
    assert (record.declares_dependencies, record.warnings) == (True, ())


def test_notices_are_bounded(scan: Scan, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(inv, "MAX_INVENTORY_NOTICES", 2)
    files = {f"p{i}/requirements.txt": "" for i in range(4)}
    files |= {f"p{i}/test_a.py": "" for i in range(4)}
    result = scan(files)
    assert len(result.warnings) == 3
    assert ("notice_list_truncated", ".") in _codes(result.warnings)


# --- review fixes ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "body",
    [
        "a" + ".a" * 500_000 + " = 1\n",
        "[a" + ".a" * 500_000 + "]\n",
        "x = {a" + ".a" * 500_000 + " = 1}\n",
    ],
    ids=["dotted-key", "table-header", "inline-table"],
)
@pytest.mark.parametrize("name", ["pyproject.toml", "uv.lock", "Pipfile", "pdm.lock"])
def test_huge_dotted_keys_are_unparseable_not_slow(scan: Scan, name: str, body: str) -> None:
    started = time.monotonic()
    result = scan({f"svc/{name}": body, "svc/pytest.toml": body, "requirements.txt": "x\n"})
    assert time.monotonic() - started < 2
    record = _manifest(result, f"svc/{name}")
    assert (record.parseable, record.warnings) == (False, ("malformed",))
    config = _config(result, "svc/pytest.toml")
    assert (config.parseable, "malformed" in config.warnings) == (False, True)


def test_the_toml_guard_accepts_normal_toml() -> None:
    project = Path(__file__).resolve().parents[2]
    for name in ("pyproject.toml", "uv.lock"):
        assert not toml_keys_too_deep((project / name).read_text())
    normal = (
        'description = "a.b.c.d.e.f.g.h.i.j.k.l.m.n.o.p.q.r.s.t.u.v.w.x.y.z"\n'
        "urls = ['https://a.b.c.d.e.f.g.h.i.j.k.l.m.n.o.p.q.example/x.y.z']\n"
        'notes = """\na.b.c.d.e.f.g.h.i.j.k.l.m.n.o.p.q.r "quoted" \\""" # not a comment\n"""\n'
        "raw = '''a.b.c.d.e.f.g.h.i.j.k.l.m.n.o.p.q.r'''\n"
        "version = 1.5 # a.b.c.d.e.f.g.h.i.j.k.l.m.n.o.p.q.r\n"
        "[a.b.c.d.e.f.g.h.i.j.k.l.m.n.o.p]\n"
        'x = {"a.b.c.d.e.f.g.h.i.j.k.l.m.n.o.p.q" = 1, a.b = 2}\n'
        '"a.b.c.d.e.f.g.h.i.j.k.l.m.n.o.p.q".x = 3\n'
    )
    assert tomllib.loads(normal)["notes"].count("quoted") == 1
    assert not toml_keys_too_deep(normal)
    assert toml_keys_too_deep("[a.b.c.d.e.f.g.h.i.j.k.l.m.n.o.p.q]\n")
    assert toml_keys_too_deep('x = 1\n"a" . b.c.d.e.f.g.h.i.j.k.l.m.n.o.p.q = 1\n')


@pytest.mark.parametrize(
    "text",
    [
        'x = "' + "a." * 300_000 + '"\n',
        "x = [" + '"a.b", ' * 150_000 + "]\n",
        "," * 1_000_000,
        "#" + "." * 1_000_000,
        ("[a.b.c.d.e.f.g.h.i.j.k.l.m.n.o]\n" * 30_000),
    ],
    ids=["one-string", "many-strings", "separators", "comment", "deep-headers"],
)
def test_the_toml_guard_is_linear(text: str) -> None:
    started = time.monotonic()
    toml_keys_too_deep(text)
    assert time.monotonic() - started < 1


def test_each_toml_file_is_parsed_once(scan: Scan, monkeypatch: pytest.MonkeyPatch) -> None:
    parsed: list[str] = []
    real = tomllib.loads

    def counting(text: str) -> dict[str, object]:
        parsed.append(text)
        return real(text)

    monkeypatch.setattr(tomllib, "loads", counting)
    scan({"pyproject.toml": '[project]\nname = "a"\n[tool.pytest.ini_options]\n'})
    assert len(parsed) == 1


def test_dynamic_dependencies_make_the_pyproject_a_low_confidence_source(scan: Scan) -> None:
    result = scan({"pyproject.toml": '[project]\nname = "a"\ndynamic = ["dependencies"]\n'})
    record = _manifest(result, "pyproject.toml")
    assert (record.execution_support, record.confidence) == ("supported", "low")
    assert "no_dependency_manifest" not in {c.code for c in result.conflicts}


@pytest.mark.parametrize(
    "body",
    [
        '[tool.uv]\ndev-dependencies = ["pytest"]\n',
        '[tool.pdm.dev-dependencies]\ntest = ["pytest"]\n',
    ],
)
def test_tool_dev_dependencies_are_recorded(scan: Scan, body: str) -> None:
    record = _manifest(scan({"pyproject.toml": body}), "pyproject.toml")
    assert (record.declares_optional_or_dev, record.execution_support) == (True, "unsupported")
    assert record.warnings == ("tool_dev_dependencies_unread",)


@pytest.mark.parametrize(
    ("value", "text", "status"),
    [
        ('"~3.9"', "~3.9", "unknown"),
        ('"^3.12"', "^3.12", "unknown"),
        ('">=3.9,<3.13"', ">=3.9,<3.13", "compatible"),
        ('"<3.12"', "<3.12", "unsupported"),
        ('{ version = "^3.9" }', None, "unknown"),
    ],
)
def test_the_poetry_python_constraint_is_recorded(
    scan: Scan, value: str, text: str | None, status: str
) -> None:
    body = f'[tool.poetry.dependencies]\npython = {value}\nflask = "*"\n'
    (declaration,) = scan({"pyproject.toml": body}).python_declarations
    assert (declaration.source, declaration.text, declaration.status) == (
        "pyproject.toml",
        text,
        status,
    )


@pytest.mark.parametrize(
    ("body", "text", "status", "warnings"),
    [
        ("3.12.16  # prod\n", "3.12.16", "compatible", ()),
        ("3.11.9\n3.12.16\n", "3.12.16", "compatible", ("additional_python_versions",)),
        ("3.11.9\n# 3.12\n3.10\n", "3.11.9", "unsupported", ("additional_python_versions",)),
        ("3.12.1\n", "3.12.1", "unsupported", ()),
        ("3.12t\n", "3.12t", "unsupported", ()),
        ("3.12.x\n", "3.12.x", "compatible", ()),
    ],
)
def test_python_version_files(
    scan: Scan, body: str, text: str, status: str, warnings: tuple[str, ...]
) -> None:
    (declaration,) = scan({".python-version": body}).python_declarations
    assert (declaration.text, declaration.status, declaration.warnings) == (text, status, warnings)


@pytest.mark.parametrize(
    ("files", "conflicting"),
    [
        (
            {
                ".python-version": "3.12.1\n",
                "pyproject.toml": '[project]\nrequires-python = "==3.12.1"\n',
            },
            False,
        ),
        (
            {
                ".python-version": "3.12.1\n",
                "Pipfile": '[requires]\npython_full_version = "3.12.2"\n',
            },
            True,
        ),
        (
            {".python-version": "3.12.1\n", "Pipfile": '[requires]\npython_version = "3.12"\n'},
            False,
        ),
        ({".python-version": "3.11.9\n3.12.16\n"}, False),
    ],
)
def test_python_conflicts_compare_patch_versions(
    scan: Scan, files: Files, conflicting: bool
) -> None:
    result = scan(files)
    assert (("conflicting_python_declarations", ".") in _codes(result.conflicts)) is conflicting


def test_root_files_are_inventoried_when_the_walk_truncates(
    scan: Scan, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(inv, "MAX_INVENTORY_ENTRIES", 3)
    files = {
        "a.txt": "",
        "b.txt": "",
        "c.txt": "",
        "requirements.txt": "x\n",
        "pytest.ini": "[pytest]\n",
    }
    result = scan(files)
    assert ("scan_truncated_entries", ".") in _codes(result.warnings)
    assert [m.path for m in result.manifests] == ["requirements.txt"]
    assert [c.path for c in result.test_configs] == ["pytest.ini"]
    assert "no_dependency_manifest" not in {c.code for c in result.conflicts}


@pytest.mark.parametrize("limit", ["MAX_INVENTORY_ENTRIES", "MAX_INVENTORY_MANIFESTS"])
def test_a_truncated_scan_never_claims_absence(
    scan: Scan, monkeypatch: pytest.MonkeyPatch, limit: str
) -> None:
    monkeypatch.setattr(inv, limit, 2)
    files = {f"apps/p{i}/package.json": "{}" for i in range(3)} | {"a": "", "b": "", "c": ""}
    result = scan(files | {"svc/a/b/requirements.txt": "x\n"})  # walked after package.json
    assert "no_dependency_manifest" not in {c.code for c in result.conflicts}


def test_package_json_content_is_never_read(scan: Scan, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(inv, "MAX_INVENTORY_BYTES", 20)
    result = scan({"package.json": '{"a": 1, "b": 22}', "requirements.txt": "flask\n"})
    assert _manifest(result, "requirements.txt").parseable
    assert ("byte_budget_exhausted", ".") not in _codes(result.warnings)


@pytest.mark.parametrize("name", ["pytest.ini", ".pytest.toml", "tox.ini"])
def test_test_configuration_under_an_unstorable_directory_is_reported(
    scan: Scan, name: str
) -> None:
    result = scan({f"password=x/{name}": "[pytest]\n"})
    assert result.test_configs == ()
    assert ("unstorable_path_omitted", ".") in _codes(result.warnings)
