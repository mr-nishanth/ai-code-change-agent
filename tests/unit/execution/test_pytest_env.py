"""Which pytest plugins the platform loads, and that the agent sandbox and validation agree."""

import dataclasses
import os
import subprocess
import sys
from pathlib import Path

import pytest

from ai_code_change_agent.application.workspaces.models import WorkspaceHandle
from ai_code_change_agent.execution.docker.pytest_env import PLATFORM_PLUGINS, pytest_env
from ai_code_change_agent.execution.docker.sandbox import SandboxLimits, sandbox_run_argv
from ai_code_change_agent.validation.classification import classify
from ai_code_change_agent.validation.schemas import CheckStatus
from tests.support import plugin_site
from tests.unit.execution.fakes import FILES, ListBaseline, make_runtime, spec

BASE = "-p no:cacheprovider --color=no --tb=short"  # classification reads the summary and reports
LOOP_SCOPE = "-o asyncio_default_fixture_loop_scope=function"
NO_PLUGINS = {"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTEST_ADDOPTS": BASE}
ASYNCIO = "[pytest11]\nasyncio = pytest_asyncio.plugin\n"
COV = "[pytest11]\npytest_cov = pytest_cov.plugin\n"
ANYIO = "[pytest11]\nanyio = anyio.pytest_plugin\n"


def dist(site: Path, name: str, entry_points: str | None) -> None:
    info = site / f"{name}-1.0.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(f"Name: {name}\n")
    if entry_points is not None:
        (info / "entry_points.txt").write_text(entry_points)


@pytest.fixture
def site(tmp_path: Path) -> Path:
    path = tmp_path / "site"
    path.mkdir()
    return path


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "repo"
    (path / "tests").mkdir(parents=True)
    return path


def addopts(repo: Path, site: Path) -> str:
    return pytest_env(repo, str(site))["PYTEST_ADDOPTS"]


def test_the_platform_allowlist_is_fixed() -> None:
    assert dict(PLATFORM_PLUGINS) == {
        "anyio": ("anyio", "anyio.pytest_plugin"),
        "pytest-asyncio": ("asyncio", "pytest_asyncio.plugin"),
        "pytest-cov": ("pytest_cov", "pytest_cov.plugin"),
    }


def test_without_a_bundle_no_plugin_is_loaded(repo: Path) -> None:
    assert pytest_env(repo, None) == NO_PLUGINS


def test_only_allowlisted_plugins_in_the_bundle_are_loaded_in_a_fixed_order(
    repo: Path, site: Path
) -> None:
    dist(site, "pytest_cov", COV)
    dist(site, "pytest_asyncio", ASYNCIO)
    dist(site, "anyio", ANYIO + "[console_scripts]\nx = y:z\n")
    dist(site, "pytest_evil", "[pytest11]\nevil = pytest_evil.plugin\n")
    assert pytest_env(repo, str(site)) == {
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        # pytest-asyncio before anyio: anyio's plugin imports the standard library asyncio first
        "PYTEST_ADDOPTS": f"{BASE} -p asyncio -p anyio -p pytest_cov {LOOP_SCOPE}",
        "COVERAGE_FILE": "/tmp/.coverage",  # noqa: S108 - a path inside the container
    }


@pytest.mark.parametrize(
    "entry_points",
    [
        None,  # no entry_points.txt: "-p asyncio" would import the standard library
        "[console_scripts]\nasyncio = pytest_asyncio.plugin\n",
        "[pytest11]\nother = pytest_asyncio.plugin\n",
        "[pytest11]\nasyncio = evil.plugin\n",
        "[pytest11]\nasyncio = pytest_asyncio.plugin:evil\n",
        "[pytest11]\n# asyncio = pytest_asyncio.plugin\n",
        "[pytest11]\nasyncio = pytest_asyncio.plugin\nasyncio = evil.plugin\n",
    ],
)
def test_an_absent_or_spoofed_entry_point_is_not_loaded(
    repo: Path, site: Path, entry_points: str | None
) -> None:
    dist(site, "pytest_asyncio", entry_points)
    assert pytest_env(repo, str(site)) == NO_PLUGINS


def test_another_distribution_cannot_stand_in_for_or_hijack_an_allowlisted_name(
    repo: Path, site: Path
) -> None:
    dist(site, "impostor", ASYNCIO)
    assert pytest_env(repo, str(site)) == NO_PLUGINS
    # pytest loads whichever distribution declaring the name comes first: ambiguity loads nothing
    dist(site, "pytest_asyncio", ASYNCIO)
    dist(site, "anyio", ANYIO)
    assert addopts(repo, site) == f"{BASE} -p anyio"


@pytest.mark.parametrize("bad", ["symlink", "oversized", "binary", "directory"])
def test_unverifiable_bundle_metadata_loads_nothing(
    repo: Path, site: Path, tmp_path: Path, bad: str
) -> None:
    dist(site, "pytest_asyncio", ASYNCIO)
    dist(site, "other", None)
    target = site / "other-1.0.dist-info" / "entry_points.txt"
    if bad == "symlink":
        (tmp_path / "outside.txt").write_text("")
        target.symlink_to(tmp_path / "outside.txt")
    elif bad == "oversized":
        target.write_text("#" * 300_000)
    elif bad == "binary":
        target.write_bytes(b"\xff\xfe")
    else:
        target.mkdir()
    assert pytest_env(repo, str(site)) == NO_PLUGINS


def test_a_missing_bundle_directory_loads_nothing(repo: Path, tmp_path: Path) -> None:
    assert pytest_env(repo, str(tmp_path / "gone")) == NO_PLUGINS


@pytest.mark.parametrize(
    "path",
    [
        "pytest.toml",
        ".pytest.toml",
        "pytest.ini",
        ".pytest.ini",
        "pyproject.toml",
        "tox.ini",
        "setup.cfg",
        "conftest.py",
        "tests/conftest.py",
    ],
)
def test_a_plugin_the_repository_loads_by_module_is_not_loaded_twice(
    repo: Path, site: Path, path: str
) -> None:
    dist(site, "pytest_asyncio", ASYNCIO)
    dist(site, "pytest_cov", COV)
    (repo / path).write_text('pytest_plugins = ["pytest_asyncio.plugin"]\n')
    assert addopts(repo, site) == f"{BASE} -p pytest_cov"


def test_loading_by_entry_point_name_in_the_repository_is_not_a_conflict(
    repo: Path, site: Path
) -> None:
    dist(site, "pytest_asyncio", ASYNCIO)
    (repo / "pytest.ini").write_text("[pytest]\naddopts = -p asyncio\n")
    assert addopts(repo, site) == f"{BASE} -p asyncio {LOOP_SCOPE}"


def test_coverage_data_stays_out_of_the_workspace_even_if_the_repository_loads_cov(
    repo: Path, site: Path
) -> None:
    dist(site, "pytest_cov", COV)
    (repo / "conftest.py").write_text('pytest_plugins = ["pytest_cov.plugin"]\n')
    env = pytest_env(repo, str(site))
    assert env["PYTEST_ADDOPTS"] == BASE
    assert env["COVERAGE_FILE"] == "/tmp/.coverage"  # noqa: S108 - inside the container


@pytest.mark.parametrize("trick", ["file_link", "directory_link", "fifo", "directory", "huge"])
def test_repository_config_is_read_bounded_and_without_following_links(
    repo: Path, site: Path, tmp_path: Path, trick: str
) -> None:
    dist(site, "pytest_asyncio", ASYNCIO)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "conftest.py").write_text('pytest_plugins = ["pytest_asyncio.plugin"]\n')
    if trick == "file_link":
        (repo / "conftest.py").symlink_to(outside / "conftest.py")
    elif trick == "directory_link":
        (repo / "tests").rmdir()
        (repo / "tests").symlink_to(outside, target_is_directory=True)
    elif trick == "fifo":
        os.mkfifo(repo / "conftest.py")
    elif trick == "directory":
        (repo / "conftest.py").mkdir()
    else:
        (repo / "conftest.py").write_text("#" * 2_000_000 + "pytest_asyncio.plugin\n")
    assert addopts(repo, site) == f"{BASE} -p asyncio {LOOP_SCOPE}"


# ----- the two containers -----------------------------------------------------------------------
PYTEST_KEYS = ("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "PYTEST_ADDOPTS", "COVERAGE_FILE", "PYTHONPATH")


def container_env(argv: list[str]) -> dict[str, str]:
    pairs = (argv[i + 1] for i, a in enumerate(argv) if a == "--env")
    found = dict(p.split("=", 1) for p in pairs)
    return {k: v for k, v in found.items() if k in PYTEST_KEYS}


def sandbox_env(work: Path, handle: WorkspaceHandle) -> dict[str, str]:
    return container_env(
        sandbox_run_argv(
            docker="docker",
            name="aica-sbx-12345678-0123456789ab",
            image="img:1",
            work=work,
            handle=handle,
            writable=True,
            limits=SandboxLimits(),
            uid=501,
            gid=20,
        )
    )


@pytest.mark.parametrize("bundle", [True, False])
async def test_the_agent_sandbox_and_validation_get_the_same_pytest_environment(
    tmp_path: Path, bundle: bool
) -> None:
    site = tmp_path / "deps" / "k" / "site"
    site.mkdir(parents=True)
    dist(site, "pytest_asyncio", ASYNCIO)
    dist(site, "pytest_cov", COV)
    runtime, _ = make_runtime(tmp_path, dependency_root=tmp_path / "deps")
    wanted = dataclasses.replace(spec(), dependency_dir=str(site) if bundle else None)
    files = {**FILES, "conftest.py": b"pytest_plugins = ['pytest_cov.plugin']\n"}
    handle = await runtime.create(wanted, ListBaseline(files))
    work = runtime.tree_path(handle, "work")
    validation = container_env(
        runtime._docker_run_argv(
            handle, "aica-x-1", "img:1", work, ["python", "-m", "pytest", "-q"], ".", {}
        )
    )
    assert validation == sandbox_env(work, handle)
    assert validation["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1"
    expected = f"{BASE} -p asyncio {LOOP_SCOPE}" if bundle else BASE
    assert validation["PYTEST_ADDOPTS"] == expected
    assert ("COVERAGE_FILE" in validation) is bundle


async def test_a_command_env_cannot_change_the_platform_pytest_environment(
    tmp_path: Path,
) -> None:
    runtime, _ = make_runtime(tmp_path)
    handle = await runtime.create(spec(), ListBaseline(FILES))
    work = runtime.tree_path(handle, "work")
    hostile = {"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "", "PYTEST_ADDOPTS": "-p evil"}
    env = container_env(
        runtime._docker_run_argv(handle, "aica-x-1", "img:1", work, ["pytest"], ".", hostile)
    )
    assert env == NO_PLUGINS


# ----- a real pytest process --------------------------------------------------------------------
def run_pytest(repo: Path, env: dict[str, str], site: Path, *args: str) -> tuple[int, str]:
    done = subprocess.run(  # noqa: S603 - this interpreter, on a throwaway project
        [sys.executable, "-m", "pytest", "-q", *args],
        cwd=repo,
        env={"PATH": os.environ["PATH"], "HOME": str(repo), "PYTHONPATH": str(site), **env},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    return done.returncode, done.stdout + done.stderr


def async_project(repo: Path, site: Path, config: str = "") -> None:
    (repo / "pyproject.toml").write_text(
        f'[tool.pytest.ini_options]\nasyncio_mode = "auto"\n{config}'
    )
    (repo / "tests" / "test_async.py").write_text(
        "import pytest_asyncio\n\n\n"
        "async def test_async():\n"
        f"    assert pytest_asyncio.__file__.startswith({str(site)!r})\n"
    )


@pytest.mark.parametrize(
    "config",
    [
        "",
        'required_plugins = ["pytest-asyncio"]\n',
        'addopts = "-p asyncio"\n',
        'addopts = "-p pytest_asyncio.plugin"\n',
    ],
)
def test_a_real_async_test_passes_with_the_platform_environment(
    repo: Path, site: Path, config: str
) -> None:
    plugin_site.install(site, "pytest-asyncio", "pytest_asyncio")
    async_project(repo, site, config)
    code, output = run_pytest(repo, pytest_env(repo, str(site)), site)
    assert code == 0, output
    assert "1 passed" in output


def test_a_real_conftest_that_loads_the_module_does_not_collide(repo: Path, site: Path) -> None:
    plugin_site.install(site, "pytest-asyncio", "pytest_asyncio")
    async_project(repo, site)
    (repo / "conftest.py").write_text('pytest_plugins = ["pytest_asyncio.plugin"]\n')
    code, output = run_pytest(repo, pytest_env(repo, str(site)), site)
    assert code == 0, output
    # the skip is what avoids the crash: forcing the platform flag here collides
    forced = {**NO_PLUGINS, "PYTEST_ADDOPTS": f"{BASE} -p asyncio"}
    code, output = run_pytest(repo, forced, site)
    assert code != 0
    assert "Plugin already registered under a different name" in output


def test_without_the_platform_flag_the_real_async_test_does_not_run(repo: Path, site: Path) -> None:
    plugin_site.install(site, "pytest-asyncio", "pytest_asyncio")
    async_project(repo, site)
    code, output = run_pytest(repo, NO_PLUGINS, site)
    assert code == 1, output
    assert "async def functions are not natively supported" in output


def test_real_anyio_and_coverage_plugins_load_from_their_real_metadata(
    repo: Path, site: Path, tmp_path: Path
) -> None:
    plugin_site.install(site, "anyio", "anyio")
    plugin_site.install(site, "pytest-cov", "pytest_cov")
    (repo / "tests" / "test_anyio.py").write_text(
        "import pytest\n\n\n"
        "@pytest.fixture\ndef anyio_backend():\n    return 'asyncio'\n\n\n"
        "@pytest.mark.anyio\nasync def test_anyio():\n    assert True\n"
    )
    env = pytest_env(repo, str(site))
    assert env["PYTEST_ADDOPTS"] == f"{BASE} -p anyio -p pytest_cov"
    data = tmp_path / "coverage.data"  # the container path is /tmp/.coverage
    code, output = run_pytest(repo, {**env, "COVERAGE_FILE": str(data)}, site, "--cov=tests")
    assert code == 0, output
    assert "1 passed" in output
    assert data.is_file()
    assert not (repo / ".coverage").exists()


# ----- load order and the asyncio loop scope (real pytest, filterwarnings = error) ----------------
STRICT_WARNINGS = '[tool.pytest.ini_options]\nfilterwarnings = ["error"]\n'
TESTS = (
    "import pytest\n\n\ndef test_sync():\n    assert True\n\n\n"
    "@pytest.mark.asyncio\nasync def test_async():\n    assert True\n"
)


def test_the_loop_scope_option_never_overrides_the_repository(repo: Path, site: Path) -> None:
    dist(site, "pytest_asyncio", ASYNCIO)
    (repo / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\nasyncio_default_fixture_loop_scope = "session"\n'
    )
    assert addopts(repo, site) == f"{BASE} -p asyncio"


def test_no_loop_scope_option_for_a_pytest_asyncio_that_does_not_know_it(
    repo: Path, tmp_path: Path
) -> None:
    site = tmp_path / "old"
    info = site / "pytest_asyncio-0.23.8.dist-info"
    info.mkdir(parents=True)
    (info / "entry_points.txt").write_text(ASYNCIO)
    assert addopts(repo, site) == f"{BASE} -p asyncio"


@pytest.mark.parametrize("scope", [None, "session"])
def test_asyncio_and_anyio_keep_a_strict_warnings_repository_passing(
    repo: Path, site: Path, scope: str | None
) -> None:
    plugin_site.install(site, "pytest-asyncio", "pytest_asyncio")
    plugin_site.install(site, "anyio", "anyio")
    config = STRICT_WARNINGS + (
        f'asyncio_default_fixture_loop_scope = "{scope}"\n' if scope else ""
    )
    (repo / "pyproject.toml").write_text(config)
    check = (
        "\n\ndef test_scope(pytestconfig):\n"
        f"    assert pytestconfig.getini('asyncio_default_fixture_loop_scope') == {scope or 'function'!r}\n"
    )
    (repo / "tests" / "test_a.py").write_text(TESTS + check)
    code, output = run_pytest(repo, pytest_env(repo, str(site)), site)
    assert code == 0, output
    assert "3 passed" in output


@pytest.mark.parametrize("style", ["no", "line"])
def test_a_repository_traceback_style_cannot_hide_why_a_run_failed(
    tmp_path: Path, style: str
) -> None:
    (tmp_path / "pytest.ini").write_text(f"[pytest]\naddopts = --tb={style}\n")
    (tmp_path / "test_a.py").write_text("async def test_a():\n    assert True\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "COV_", "COVERAGE"))}
    env.update(pytest_env(tmp_path, None))
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=tmp_path,
        capture_output=True,
        timeout=120,
        env=env,
        check=False,
    )
    output = (proc.stdout + b"\n" + proc.stderr).decode()
    result = classify(
        "FAILED", proc.returncode, None, output, ("python", "-m", "pytest", "-q"), (), ()
    )
    assert (result.outcome, result.reason_code) == (
        CheckStatus.BLOCKED,
        "pytest_plugin_unavailable",
    )
