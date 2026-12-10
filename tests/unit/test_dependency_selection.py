"""Which source the selector provisions from when a repository holds several, and what it warns
about (rulings S1 to S8 of the repository manifest discovery work)."""

import time
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from ai_code_change_agent.domain.dependencies.manifests import (
    ManifestDiscoveryResult,
    discover_repository_dependencies,
    safe_policy_detail,
)
from ai_code_change_agent.domain.dependencies.policy import (
    DependencyPolicyError,
    TargetEnvironment,
)
from tests.support.dependencies import discover_dependencies_from_files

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
        '[project]\nname = "demo-app"\ndependencies = []\n',  # what `uv init` writes
    ],
    ids=["build-system", "tool-uv", "metadata", "dynamic", "empty-groups", "empty-list"],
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


def test_explicit_project_dependencies_are_authoritative(discover: Discover) -> None:
    result = discover(
        {
            "pyproject.toml": '[project]\nname = "x"\ndependencies = ["flask>=3.0"]\n',
            "requirements-dev.txt": "pytest\n",
            **REQS,
        }
    )
    assert (result.source_kind, result.sources) == ("pyproject.toml", ("pyproject.toml",))
    assert "click" not in " ".join(_names(result)) and "pytest" not in _names(result)
    assert result.warnings == ("requirements_files_not_selected",)


def test_empty_project_dependencies_without_requirements_mean_none(discover: Discover) -> None:
    result = discover({"pyproject.toml": '[project]\nname = "x"\ndependencies = []\n'})
    assert (result.source_kind, _names(result), result.warnings) == ("pyproject.toml", [], ())


# --- empty or missing dependencies beside requirements files (`uv init` in a pip repository) -----

# as written by `uv lock` (0.11) for the pyproject.toml files below
EMPTY_PROJECT = '[project]\nname = "demo-app"\nversion = "0.1.0"\ndependencies = []\n'
STRAY_LOCK = """version = 1
requires-python = ">=3.12"

[[package]]
name = "demo-app"
version = "0.1.0"
source = { virtual = "." }
"""
INICONFIG = f"""
[[package]]
name = "iniconfig"
version = "2.3.1"
source = {{ registry = "https://pypi.org/simple" }}
wheels = [{{ url = "https://files.pythonhosted.org/iniconfig-2.3.1-py3-none-any.whl", hash = "sha256:{H1}" }}]
"""
DEV_ONLY_LOCK = (
    STRAY_LOCK + '\n[package.dev-dependencies]\ndev = [{ name = "iniconfig" }]\n' + INICONFIG
)
WORKSPACE_LOCK = (
    STRAY_LOCK.replace("[[package]]", '[manifest]\nmembers = ["demo-app", "lib"]\n\n[[package]]')
    + INICONFIG
    + '\n[[package]]\nname = "lib"\nversion = "0.1.0"\nsource = { virtual = "lib" }\n'
    + 'dependencies = [{ name = "iniconfig" }]\n'
)
CLICK = ["click==8.1.7"]
COMMENTS = {"requirements.txt": "# nothing yet\n"}


@pytest.mark.parametrize(
    ("files", "source", "names", "warning"),
    [
        pytest.param(
            {"pyproject.toml": EMPTY_PROJECT, "uv.lock": STRAY_LOCK, **REQS},
            "requirements.txt",
            CLICK,
            "uv_lock_not_selected",
            id="1-stray-lock",
        ),
        pytest.param(
            {
                "pyproject.toml": EMPTY_PROJECT.replace("dependencies = []\n", ""),
                "uv.lock": STRAY_LOCK,
                **REQS,
            },
            "requirements.txt",
            CLICK,
            "uv_lock_not_selected",
            id="2-stray-lock-no-key",
        ),
        pytest.param(
            {
                "pyproject.toml": EMPTY_PROJECT + '[dependency-groups]\ndev = ["iniconfig"]\n',
                "uv.lock": DEV_ONLY_LOCK,
                **REQS,
            },
            "requirements.txt",
            [*CLICK, "iniconfig"],
            "uv_lock_not_selected",
            id="3-dev-only-lock",
        ),
        pytest.param(
            {
                "pyproject.toml": EMPTY_PROJECT + '[tool.uv.workspace]\nmembers = ["lib"]\n',
                "uv.lock": WORKSPACE_LOCK,
                **REQS,
            },
            "uv.lock",
            [],
            "requirements_files_not_selected",
            id="4-workspace-root",
        ),
        pytest.param(
            {"pyproject.toml": PEP621, "uv.lock": UV_LOCK, **REQS},
            "uv.lock",
            ["flask==3.1.0"],
            "requirements_files_not_selected",
            id="5-real-dependencies",
        ),
        pytest.param(
            {"pyproject.toml": EMPTY_PROJECT, "uv.lock": STRAY_LOCK},
            "uv.lock",
            [],
            None,
            id="6-no-requirements",
        ),
        pytest.param(
            {"pyproject.toml": EMPTY_PROJECT, **COMMENTS},
            "requirements.txt",
            [],
            None,
            id="7-comments-only",
        ),
        pytest.param(
            {"pyproject.toml": EMPTY_PROJECT, "uv.lock": STRAY_LOCK, **COMMENTS},
            "uv.lock",
            [],
            "requirements_files_not_selected",
            id="7-comments-only-with-lock",
        ),
        pytest.param(
            {"pyproject.toml": EMPTY_PROJECT, "requirements/base.txt": "click==8.1.7\n"},
            "requirements.txt",
            CLICK,
            None,
            id="8-requirements-dir",
        ),
        pytest.param(
            {
                "pyproject.toml": EMPTY_PROJECT,
                "requirements.txt": "-r requirements/pinned.txt\n",
                "requirements/pinned.txt": "click==8.1.7\n",
            },
            "requirements.txt",
            CLICK,
            None,
            id="8-include",
        ),
        pytest.param(
            {"pyproject.toml": EMPTY_PROJECT, "requirements-dev.txt": "pytest\n"},
            "pyproject.toml",
            [],
            "requirements_files_not_selected",
            id="9-dev-requirements-only",
        ),
        pytest.param(
            {"pyproject.toml": EMPTY_PROJECT + POETRY_NO_DEPS, **REQS},
            "requirements.txt",
            CLICK,
            None,
            id="10-poetry-without-dependency-tables",
        ),
        pytest.param(
            {
                "pyproject.toml": '[project]\nname = "demo-app"\ndynamic = ["dependencies"]\n',
                **REQS,
            },
            "requirements.txt",
            CLICK,
            None,
            id="11-dynamic",
        ),
    ],
)
def test_empty_dependencies_beside_requirements(
    discover: Discover, files: Files, source: str, names: list[str], warning: str | None
) -> None:
    result = discover(files)
    assert (result.source_kind, _names(result)) == (source, names)
    assert warning is None or warning in result.warnings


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


# --- review fixes: a dev-only requirements file never displaces the pyproject (G1) -------------

META_DEV = (
    '[project]\nname = "demo-app"\nversion = "0.1.0"\n'
    '[project.optional-dependencies]\ndev = ["pytest"]\n'
)
DYNAMIC_TEST = (
    '[project]\nname = "demo-app"\ndynamic = ["dependencies"]\n'
    '[project.optional-dependencies]\ntest = ["pytest"]\n'
)
DEV_GROUP = '[dependency-groups]\ndev = ["pytest"]\n'


# Without a runtime requirements file each shape must select exactly what 0beb3f7 selected
# (recorded by running that commit's selector on the same files).
@pytest.mark.parametrize(
    ("files", "provisioned"),
    [
        ({"pyproject.toml": META_DEV, "requirements-dev.txt": "-e .[dev]\n"}, ["pytest"]),
        ({"pyproject.toml": META_DEV, "requirements-dev.txt": "black\n"}, ["pytest"]),
        ({"pyproject.toml": BUILD_ONLY, "requirements-dev.txt": "-e .[dev]\n"}, []),
        (
            {
                "pyproject.toml": DEV_GROUP,
                "requirements-dev.txt": "git+https://example.invalid/x\n",
            },
            ["pytest"],
        ),
        (
            {"pyproject.toml": DYNAMIC_TEST + DEV_GROUP, "requirements/dev.txt": "-r base.in\n"},
            ["pytest"],
        ),
        ({"pyproject.toml": DYNAMIC_TEST, "requirements-test.txt": "pytest==8.0\n"}, ["pytest"]),
        ({"pyproject.toml": "[tool.uv]\npackage = false\n", "requirements-test.txt": "x\n"}, []),
        ({"pyproject.toml": '[project]\nname = "x"\n', "requirements/test.txt": "x\n"}, []),
    ],
    ids=[
        "editable-extras",
        "dev-tools",
        "build-only-editable",
        "git-url",
        "missing-include",
        "dynamic-pinned-test",
        "tool-only",
        "requirements-dir-test",
    ],
)
def test_a_dev_only_requirements_file_keeps_the_pyproject_selection(
    discover: Discover, files: Files, provisioned: list[str]
) -> None:
    result = discover(files)
    assert (result.source_kind, result.sources) == ("pyproject.toml", ("pyproject.toml",))
    assert _names(result) == provisioned
    assert "requirements_files_not_selected" in result.warnings


def test_poetry_without_pep621_and_only_dev_requirements_still_blocks(discover: Discover) -> None:
    error = _refused(discover, {"pyproject.toml": POETRY_NO_DEPS, "requirements-dev.txt": "x\n"})
    assert error.detail == "poetry_without_pep621"  # as at 0beb3f7


def test_a_runtime_requirements_directory_still_supplies_the_runtime(discover: Discover) -> None:
    result = discover({"pyproject.toml": DYNAMIC_TEST, "requirements/base.txt": "click\n"})
    assert (result.source_kind, _names(result)) == ("requirements.txt", ["click", "pytest"])


# --- symlinked requirements files (G3) ---------------------------------------------------------


def test_a_symlinked_runtime_requirements_file_blocks(tmp_path: Path) -> None:
    (tmp_path / "real").mkdir()
    (tmp_path / "real" / "requirements.txt").write_text("click\n")
    (tmp_path / "pyproject.toml").write_text(BUILD_ONLY)
    (tmp_path / "requirements.txt").symlink_to("real/requirements.txt")
    with pytest.raises(DependencyPolicyError) as err:
        discover_repository_dependencies(tmp_path, target_env=LINUX_X86)
    assert err.value.detail == "non_regular_manifest_file"


@pytest.mark.parametrize(
    ("link", "target"), [("requirements-dev.txt", "real/dev.txt"), ("requirements", "real")]
)
def test_a_symlinked_dev_requirements_file_or_directory_only_warns(
    tmp_path: Path, link: str, target: str
) -> None:
    (tmp_path / "real").mkdir()
    (tmp_path / "real" / "dev.txt").write_text("black\n")
    (tmp_path / "real" / "base.txt").write_text("click\n")
    (tmp_path / "pyproject.toml").write_text(META_DEV)
    (tmp_path / link).symlink_to(target)
    result = discover_repository_dependencies(tmp_path, target_env=LINUX_X86)
    assert (result.source_kind, _names(result)) == ("pyproject.toml", ["pytest"])
    assert "requirements_file_not_regular" in result.warnings


# --- dynamic dependencies and unread dependency tables (G4, G5) --------------------------------


def test_dynamic_dependencies_without_requirements_are_reported_unread(discover: Discover) -> None:
    pyproject = (
        '[project]\nname = "demo-app"\ndynamic = ["dependencies"]\n'
        '[tool.setuptools.dynamic]\ndependencies = {file = ["deps/runtime.txt"]}\n'
    )
    result = discover({"pyproject.toml": pyproject, "deps/runtime.txt": "flask\n"})
    assert (result.source_kind, result.provisioned) == ("pyproject.toml", ())
    assert result.warnings == ("pyproject_dynamic_dependencies_unread",)
    assert "no_dependency_manifest" not in {c.code for c in result.inventory.conflicts}


def test_a_selected_build_only_pyproject_is_not_reported_absent(discover: Discover) -> None:
    result = discover({"pyproject.toml": BUILD_ONLY})
    assert result.source_kind == "pyproject.toml"
    assert "no_dependency_manifest" not in {c.code for c in result.inventory.conflicts}


@pytest.mark.parametrize(
    ("files", "source", "warning"),
    [
        ({"pdm.lock": ""}, "none", "unread_pdm_lock"),
        ({"environment.yml": "dependencies:\n  - numpy\n"}, "none", "unread_environment_yml"),
        ({"pdm.lock": "", **REQS}, "requirements.txt", "unread_pdm_lock"),
        ({"environment.yml": "name: a\n", **REQS}, "requirements.txt", "unread_environment_yml"),
        (
            {"pyproject.toml": PEP621 + "[tool.pdm]\n", "pdm.lock": ""},
            "pyproject.toml",
            "unread_pdm_lock",
        ),
        ({"setup.cfg": "[options]\ntests_require = pytest\n"}, "none", "unread_setup_cfg"),
    ],
)
def test_unread_pdm_conda_and_tests_require_files_warn(
    discover: Discover, files: Files, source: str, warning: str
) -> None:
    result = discover(files)
    assert result.source_kind == source
    assert result.warnings == (warning,)


@pytest.mark.parametrize(
    "table",
    [
        '[tool.uv]\ndev-dependencies = ["pytest"]\n',
        '[tool.pdm.dev-dependencies]\ntest = ["pytest"]\n',
    ],
)
def test_tool_dev_dependencies_are_reported_not_provisioned(discover: Discover, table: str) -> None:
    result = discover({"pyproject.toml": PEP621 + table})
    assert _names(result) == ["flask>=3.0"]
    assert result.warnings == ("tool_dev_dependencies_unread",)
    (record,) = result.inventory.manifests
    assert record.declares_optional_or_dev
    assert record.warnings == ("tool_dev_dependencies_unread",)


def test_tool_dev_dependencies_also_warn_beside_requirements(discover: Discover) -> None:
    pyproject = '[project]\nname = "x"\n[tool.uv]\ndev-dependencies = ["pytest"]\n'
    result = discover({"pyproject.toml": pyproject, **REQS})
    assert (result.source_kind, _names(result)) == ("requirements.txt", ["click==8.1.7"])
    assert "tool_dev_dependencies_unread" in result.warnings


# --- an included requirements file is selected (G6) --------------------------------------------


def test_an_included_requirements_file_is_recorded_as_selected(discover: Discover) -> None:
    result = discover(
        {"requirements.txt": "-r requirements-prod.txt\n", "requirements-prod.txt": "flask\n"}
    )
    assert result.sources == ("requirements.txt", "requirements-prod.txt")
    included = next(m for m in result.inventory.manifests if m.path == "requirements-prod.txt")
    assert (included.execution_support, included.warnings) == ("supported", ())
    assert result.warnings == ()


# --- hostile TOML keys (G2) --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "detail"),
    [("pyproject.toml", "invalid_pyproject_toml"), ("uv.lock", "invalid_uv_lock_toml")],
)
@pytest.mark.parametrize(
    "body",
    [
        "a" + ".a" * 500_000 + " = 1\n",
        '"a"' + '."a"' * 200_000 + " = 1\n",
        "[a" + ".a" * 500_000 + "]\n",
        "x = {a" + ".a" * 500_000 + " = 1}\n",
    ],
    ids=["dotted-key", "quoted-key", "table-header", "inline-table"],
)
def test_a_huge_dotted_key_is_refused_quickly(
    discover: Discover, name: str, detail: str, body: str
) -> None:
    started = time.monotonic()
    error = _refused(discover, {name: body})
    assert time.monotonic() - started < 2
    assert (error.code, error.detail) == ("dependency_manifest_invalid", detail)
