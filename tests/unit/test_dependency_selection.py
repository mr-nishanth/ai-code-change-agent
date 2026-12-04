"""Which source the selector provisions from when a repository holds several, and what it warns
about (rulings S1 to S8 of the repository manifest discovery work)."""

import time
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from ai_code_change_agent.domain.dependencies.manifests import (
    ManifestDiscoveryResult,
    discover_dependencies_from_files,
    discover_repository_dependencies,
    safe_policy_detail,
)
from ai_code_change_agent.domain.dependencies.policy import (
    DependencyPolicyError,
    TargetEnvironment,
)

LINUX_X86 = TargetEnvironment(platform_machine="x86_64")
H1 = "1" * 64
Files = Mapping[str, str]
Discover = Callable[[Files], ManifestDiscoveryResult]

REQS = {"requirements.txt": "click==8.1.7\n"}
BUILD_ONLY = '[build-system]\nrequires = ["setuptools"]\nbuild-backend = "setuptools.build_meta"\n'
PEP621 = '[project]\nname = "demo-app"\nversion = "0.1.0"\ndependencies = ["flask>=3.0"]\n'
UV_LOCK = f"""version = 1
requires-python = ">=3.12"

[[package]]
name = "demo-app"
version = "0.1.0"
source = {{ virtual = "." }}
dependencies = [{{ name = "flask" }}]

[[package]]
name = "flask"
version = "3.1.0"
source = {{ registry = "https://pypi.org/simple" }}
wheels = [{{ url = "https://files.pythonhosted.org/flask-3.1.0-py3-none-any.whl", hash = "sha256:{H1}" }}]
"""
POETRY_NO_DEPS = "[tool.poetry]\npackage-mode = false\n"


@pytest.fixture(params=["filesystem", "mapping"])
def discover(request: pytest.FixtureRequest, tmp_path: Path) -> Discover:
    def run(files: Files) -> ManifestDiscoveryResult:
        if request.param == "mapping":
            return discover_dependencies_from_files(
                {k: v.encode() for k, v in files.items()}, target_env=LINUX_X86
            )
        root = tmp_path / "repo"
        root.mkdir()
        for name, content in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(content)
        return discover_repository_dependencies(root, target_env=LINUX_X86)

    return run


def _names(result: ManifestDiscoveryResult) -> list[str]:
    return [r.requirement() for r in result.provisioned]


def _refused(discover: Discover, files: Files) -> DependencyPolicyError:
    with pytest.raises(DependencyPolicyError) as err:
        discover(files)
    return err.value


# --- S1: a pyproject.toml that declares no dependencies does not shadow requirements ------------


@pytest.mark.parametrize(
    "pyproject",
    [
        BUILD_ONLY,
        "[tool.uv]\npackage = false\n",
        '[project]\nname = "demo-app"\nversion = "0.1.0"\n',
        '[project]\nname = "demo-app"\ndynamic = ["dependencies"]\n',
        "[dependency-groups]\n",
    ],
    ids=["build-system", "tool-uv", "metadata", "dynamic", "empty-groups"],
)
def test_a_pyproject_without_dependencies_does_not_shadow_requirements(
    discover: Discover, pyproject: str
) -> None:
    result = discover({"pyproject.toml": pyproject, **REQS})
    assert (result.source_kind, result.sources) == ("requirements.txt", ("requirements.txt",))
    assert _names(result) == ["click==8.1.7"]
    assert "pyproject_declares_no_dependencies" in result.warnings


def test_the_pyproject_build_system_and_requires_python_are_kept(discover: Discover) -> None:
    pyproject = BUILD_ONLY + '[project]\nname = "demo-app"\nrequires-python = ">=3.12"\n'
    result = discover({"pyproject.toml": pyproject, **REQS})
    assert result.requires_python == ">=3.12"
    assert result.build_system == ("setuptools",)


@pytest.mark.parametrize(
    ("pyproject", "source"),
    [(BUILD_ONLY, "pyproject.toml"), ('[project]\nname = "x"\n', "pyproject.toml")],
)
def test_without_a_requirements_file_the_pyproject_result_is_unchanged(
    discover: Discover, pyproject: str, source: str
) -> None:
    result = discover({"pyproject.toml": pyproject})
    assert (result.source_kind, result.provisioned, result.warnings) == (source, (), ())


def test_an_incompatible_requires_python_still_blocks(discover: Discover) -> None:
    pyproject = '[project]\nname = "x"\nrequires-python = ">=3.13"\n'
    error = _refused(discover, {"pyproject.toml": pyproject, **REQS})
    assert error.code == "dependency_python_unsupported"


# --- S2: only extras or groups -----------------------------------------------------------------


def test_requirements_supply_runtime_and_pyproject_test_groups_stay(discover: Discover) -> None:
    pyproject = (
        '[project]\nname = "demo-app"\n'
        '[project.optional-dependencies]\ndocs = ["mkdocs"]\n'
        '[dependency-groups]\ntest = ["pytest>=8.3"]\n'
    )
    result = discover({"pyproject.toml": pyproject, "requirements-dev.txt": "ruff\n", **REQS})
    assert result.source_kind == "requirements.txt"
    assert result.sources == ("requirements.txt", "requirements-dev.txt", "pyproject.toml")
    assert [r.requirement() for r in result.categories.runtime] == ["click==8.1.7"]
    assert [r.requirement() for r in result.categories.test_dev] == ["pytest>=8.3", "ruff"]
    assert list(result.categories.optional) == ["docs"]
    assert _names(result) == ["click==8.1.7", "pytest>=8.3", "ruff"]
    assert result.warnings == ("pyproject_groups_merged_with_requirements",)


def test_a_conflict_between_requirements_and_pyproject_groups_surfaces(
    discover: Discover,
) -> None:
    pyproject = '[dependency-groups]\ntest = ["click==7.0"]\n'
    assert _refused(discover, {"pyproject.toml": pyproject, **REQS}).code == "dependency_conflict"


def test_only_groups_without_requirements_is_unchanged(discover: Discover) -> None:
    result = discover({"pyproject.toml": '[dependency-groups]\ntest = ["pytest"]\n'})
    assert (result.source_kind, _names(result)) == ("pyproject.toml", ["pytest"])


# --- S3: explicit [project].dependencies stays authoritative -----------------------------------


@pytest.mark.parametrize("declared", ['["flask>=3.0"]', "[]"])
def test_explicit_project_dependencies_are_authoritative(discover: Discover, declared: str) -> None:
    result = discover(
        {
            "pyproject.toml": f'[project]\nname = "x"\ndependencies = {declared}\n',
            "requirements-dev.txt": "pytest\n",
            **REQS,
        }
    )
    assert (result.source_kind, result.sources) == ("pyproject.toml", ("pyproject.toml",))
    assert "click" not in " ".join(_names(result)) and "pytest" not in _names(result)
    assert result.warnings == ("requirements_files_not_selected",)


# --- S4: setup.cfg ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "setup_cfg",
    [
        "[flake8]\nmax-line-length = 100\n",
        "[tool:pytest]\ntestpaths = tests\n",
        "[options]\nzip_safe = false\n",
        "",
    ],
)
def test_a_tool_only_setup_cfg_is_not_a_manifest(discover: Discover, setup_cfg: str) -> None:
    result = discover({"setup.cfg": setup_cfg})
    assert (result.source_kind, result.provisioned, result.warnings) == ("none", (), ())


@pytest.mark.parametrize(
    "setup_cfg",
    [
        "[metadata]\nname = x\n",
        "[options]\ninstall_requires =\n    flask\n",
        "[options.extras_require]\ntest = pytest\n",
        "not an ini file\n",
    ],
)
def test_a_dependency_bearing_or_unparseable_setup_cfg_alone_blocks(
    discover: Discover, setup_cfg: str
) -> None:
    error = _refused(discover, {"setup.cfg": setup_cfg})
    assert (error.code, error.detail) == (
        "dependency_manifest_invalid",
        "unsupported_legacy_manifest:setup.cfg",
    )


def test_setup_py_beside_a_tool_only_setup_cfg_still_blocks(discover: Discover) -> None:
    error = _refused(discover, {"setup.cfg": "[flake8]\n", "setup.py": "setup()\n"})
    assert error.detail == "unsupported_legacy_manifest:setup.py"


def test_a_hostile_setup_cfg_line_is_parsed_in_linear_time(discover: Discover) -> None:
    """configparser backtracks quadratically over a long run of blanks inside a line."""
    started = time.monotonic()
    error = _refused(discover, {"setup.cfg": "[flake8]\nx" + " " * 60_000 + "y\n"})
    assert time.monotonic() - started < 3
    assert error.detail == "unsupported_legacy_manifest:setup.cfg"


# --- S5 -----------------------------------------------------------------------------------------


def test_a_regular_file_named_requirements_does_not_block(discover: Discover) -> None:
    assert discover({"requirements": "notes\n"}).source_kind == "none"


def test_a_symlinked_requirements_directory_is_still_refused(tmp_path: Path) -> None:
    (tmp_path / "real").mkdir()
    (tmp_path / "requirements").symlink_to(tmp_path / "real")
    with pytest.raises(DependencyPolicyError) as err:
        discover_repository_dependencies(tmp_path, target_env=LINUX_X86)
    assert err.value.detail == "unsafe_manifest_path"


def test_poetry_without_dependency_tables_does_not_block_requirements(discover: Discover) -> None:
    result = discover({"pyproject.toml": POETRY_NO_DEPS, **REQS})
    assert (result.source_kind, _names(result)) == ("requirements.txt", ["click==8.1.7"])
    assert "pyproject_declares_no_dependencies" in result.warnings


@pytest.mark.parametrize(
    "files",
    [
        {"pyproject.toml": POETRY_NO_DEPS},
        {"pyproject.toml": '[tool.poetry.dependencies]\nflask = "*"\n', **REQS},
        {"pyproject.toml": '[tool.poetry.group.test.dependencies]\npytest = "*"\n', **REQS},
        {"pyproject.toml": '[tool.poetry.dev-dependencies]\npytest = "*"\n', **REQS},
        {"pyproject.toml": POETRY_NO_DEPS, "uv.lock": UV_LOCK, **REQS},
    ],
)
def test_poetry_native_manifests_never_fall_back(discover: Discover, files: Files) -> None:
    error = _refused(discover, files)
    assert (error.code, error.detail) == ("dependency_manifest_invalid", "poetry_without_pep621")


def test_malformed_toml_still_blocks(discover: Discover) -> None:
    error = _refused(discover, {"pyproject.toml": "[project\n", **REQS})
    assert error.detail == "invalid_pyproject_toml"


# --- S6 -----------------------------------------------------------------------------------------

DEEP = "a = " + "[" * 5000 + "]" * 5000 + "\n"


@pytest.mark.parametrize(
    ("files", "detail"),
    [
        ({"pyproject.toml": DEEP}, "invalid_pyproject_toml"),
        ({"uv.lock": DEEP}, "invalid_uv_lock_toml"),
        (
            {
                "pyproject.toml": "[dependency-groups]\n"
                + "".join(f'g{i} = [{{include-group = "g{i + 1}"}}]\n' for i in range(3000))
                + "g3000 = []\n"
            },
            "manifest_nesting_too_deep",
        ),
    ],
)
def test_deeply_nested_manifests_are_refused_as_invalid(
    discover: Discover, files: Files, detail: str
) -> None:
    error = _refused(discover, files)
    assert (error.code, error.detail) == ("dependency_manifest_invalid", detail)


# --- S7: competing lockfiles and unread files ---------------------------------------------------


def test_two_lockfiles_with_poetry_configuration_are_a_conflict(discover: Discover) -> None:
    files = {"pyproject.toml": PEP621 + POETRY_NO_DEPS, "uv.lock": UV_LOCK, "poetry.lock": ""}
    error = _refused(discover, files)
    assert (error.code, error.detail) == ("dependency_manifest_conflict", "uv_lock_and_poetry_lock")


def test_without_poetry_configuration_uv_lock_is_authoritative(discover: Discover) -> None:
    files = {"pyproject.toml": PEP621, "uv.lock": UV_LOCK, "poetry.lock": "", **REQS}
    result = discover(files)
    assert (result.source_kind, _names(result)) == ("uv.lock", ["flask==3.1.0"])
    assert result.warnings == ("requirements_files_not_selected", "unread_poetry_lock")
    assert "uv_lock_and_poetry_lock" in {c.code for c in result.inventory.conflicts}


def test_unread_files_beside_a_selected_source_only_warn(discover: Discover) -> None:
    result = discover(
        {
            "Pipfile": "[packages]\n",
            "Pipfile.lock": "{}",
            "poetry.lock": "",
            "setup.py": "raise SystemExit\n",
            "setup.cfg": "[metadata]\nname = x\n",
            **REQS,
        }
    )
    assert _names(result) == ["click==8.1.7"]
    assert result.warnings == (
        "unread_pipfile",
        "unread_pipfile_lock",
        "unread_poetry_lock",
        "unread_setup_cfg",
        "unread_setup_py",
    )
    assert "multiple_package_managers" in {c.code for c in result.inventory.conflicts}


def test_a_tool_only_setup_cfg_beside_a_source_is_not_unread(discover: Discover) -> None:
    assert discover({"setup.cfg": "[flake8]\n", **REQS}).warnings == ()


def test_no_manifest_is_reported_explicitly(discover: Discover) -> None:
    result = discover({"README.md": "x\n", "services/api/requirements.txt": "flask\n"})
    assert (result.source_kind, result.provisioned) == ("none", ())
    assert {c.code for c in result.inventory.conflicts} == {"nested_manifests_present"}
    empty = discover_dependencies_from_files({})
    assert [c.code for c in empty.inventory.conflicts] == ["no_dependency_manifest"]


# --- S8 -----------------------------------------------------------------------------------------


def test_an_incompatible_python_version_file_only_warns(discover: Discover) -> None:
    result = discover({".python-version": "3.9.1\n", **REQS})
    assert (_names(result), result.requires_python) == (["click==8.1.7"], None)
    assert result.warnings == ("python_version_file_unsupported",)


# --- diagnostics --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("detail", "safe"),
    [
        (None, None),
        ("poetry_without_pep621", "poetry_without_pep621"),
        ("unsupported_legacy_manifest:setup.py", "unsupported_legacy_manifest:setup.py"),
        ("missing_include:reqs/base.txt", "missing_include:reqs/base.txt"),
        ("missing_include:password=hunter2hunter2.txt", "missing_include"),
        ("unsafe_uv_source:private-package", "unsafe_uv_source"),
        ("forbidden_pip_flag:--token=abc", "forbidden_pip_flag"),
        ("private-package", None),
        (">=3.13", None),
    ],
)
def test_only_fixed_codes_and_paths_are_logged(detail: str | None, safe: str | None) -> None:
    assert safe_policy_detail(DependencyPolicyError("dependency_conflict", detail)) == safe
