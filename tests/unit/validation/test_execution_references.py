"""Literal dynamic references the source-coverage check follows (importlib, runpy, a subprocess
of this interpreter, a script loaded from a path), and the look-alikes it must not follow."""

import time

import pytest

from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.validation import source_coverage
from ai_code_change_agent.validation.schemas import CheckRecord, CheckStatus

B, P, SK = CheckStatus.BLOCKED, CheckStatus.PASSED, CheckStatus.SKIPPED
TEST = "tests/test_a.py"
MIGRATION = "app/migrations/0002_fill.py"
BASE = {
    "app/__init__.py": "",
    "app/cli.py": "def main():\n    return 0\n",
    "app/tool/__init__.py": "",
    "app/tool/__main__.py": "print(1)\n",
    "app/plugin.py": "X = 1\n",
    "app/migrations/__init__.py": "",
    MIGRATION: "X = 1\n",
    "scripts/report.py": "print(1)\n",
}
TAIL = "\ndef test_a():\n    assert True\n"


def check(
    test_source: str,
    changed: str,
    *,
    extra: dict[str, str] | None = None,
    op: ChangeOp = ChangeOp.MODIFY,
    test_changed: bool = False,
) -> CheckRecord:
    files = {**BASE, TEST: test_source + TAIL, **(extra or {})}
    tree = {path: content.encode() for path, content in files.items()}
    changes = [FileChange(changed, op, None if op is ChangeOp.DELETE else tree[changed])]
    if op is ChangeOp.DELETE:
        del tree[changed]
    if test_changed:
        changes.append(FileChange(TEST, ChangeOp.MODIFY, tree[TEST]))
    evidence = source_coverage.Evidence(
        source_coverage.Tree(tree, complete=True), frozenset({TEST}), frozenset({TEST})
    )
    return source_coverage.evaluate(changes, evidence)


def run(body: str) -> str:
    return f"import subprocess\nimport sys\n\ndef test_run():\n    {body}\n"


@pytest.mark.parametrize(
    ("source", "changed"),
    [
        ('import importlib\nm = importlib.import_module("app.migrations.0002_fill")\n', MIGRATION),
        ('from importlib import import_module as load\nm = load("app.plugin")\n', "app/plugin.py"),
        ('m = __import__("app.plugin")\n', "app/plugin.py"),
        ('import runpy\nrunpy.run_module("app.tool")\n', "app/tool/__main__.py"),
        ('import runpy\nrunpy.run_path("scripts/report.py")\n', "scripts/report.py"),
        (
            "import importlib.util\n"
            'spec = importlib.util.spec_from_file_location("r", "scripts/report.py")\n'
            "module = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(module)\n",
            "scripts/report.py",
        ),
        (run('subprocess.run([sys.executable, "-m", "app.cli"], check=True)'), "app/cli.py"),
        (run('subprocess.check_output(["python", "-m", "app.tool"])'), "app/tool/__main__.py"),
        (run('subprocess.check_call([sys.executable, "scripts/report.py"])'), "scripts/report.py"),
        (
            run(
                'r = subprocess.run([sys.executable, "-m", "app.cli"])\n    assert r.returncode == 0'
            ),
            "app/cli.py",
        ),
        (run('assert subprocess.call([sys.executable, "-m", "app.cli"]) == 0'), "app/cli.py"),
        (
            run('assert subprocess.run([sys.executable, "-m", "app.cli"]).returncode == 0'),
            "app/cli.py",
        ),
        (
            run('r = subprocess.run([sys.executable, "-m", "app.cli"])\n    r.check_returncode()'),
            "app/cli.py",
        ),
    ],
)
def test_a_literal_dynamic_reference_links_the_module(source: str, changed: str) -> None:
    assert check(source, changed).status is P


@pytest.mark.parametrize(
    ("source", "changed"),
    [
        # computed or ambiguous names
        (
            'import importlib\nn = "plugin"\nm = importlib.import_module("app." + n)\n',
            "app/plugin.py",
        ),
        ('import importlib\nm = importlib.import_module(".plugin", "app")\n', "app/plugin.py"),
        # not the standard library function
        ('from registry import import_module\nm = import_module("app.plugin")\n', "app/plugin.py"),
        ('m = loader.import_module("app.plugin")\n', "app/plugin.py"),
        # a patch target is usually stubbed out, not exercised
        ('from unittest import mock\np = mock.patch("app.plugin.X")\n', "app/plugin.py"),
        # a failure nobody looks at
        (run('subprocess.run([sys.executable, "-m", "app.cli"])'), "app/cli.py"),
        (run('r = subprocess.run([sys.executable, "-m", "app.cli"])'), "app/cli.py"),
        (run('subprocess.Popen([sys.executable, "-m", "app.cli"])'), "app/cli.py"),
        # not this interpreter, a shell string, a path under another working directory
        (run('subprocess.check_call(["echo", "-m", "app.cli"])'), "app/cli.py"),
        (run('subprocess.check_call("python -m app.cli", shell=True)'), "app/cli.py"),
        (
            run('subprocess.check_call([sys.executable, "scripts/report.py"], cwd="/tmp")'),
            "scripts/report.py",
        ),
        ('import runpy\nrunpy.run_path("../scripts/report.py")\n', "scripts/report.py"),
        # a spec that is never executed
        (
            "import importlib.util\n"
            'spec = importlib.util.spec_from_file_location("r", "scripts/report.py")\nprint(spec)\n',
            "scripts/report.py",
        ),
        # never runs
        (
            "from typing import TYPE_CHECKING\nimport importlib\n"
            'if TYPE_CHECKING:\n    m = importlib.import_module("app.plugin")\n',
            "app/plugin.py",
        ),
        # a skip hides a module that does not load
        ('import pytest\nm = pytest.importorskip("app.plugin")\n', "app/plugin.py"),
        # a result that is looked at but not for success
        (run('assert subprocess.run([sys.executable, "-m", "app.cli"])'), "app/cli.py"),
        (
            run(
                'r = subprocess.run([sys.executable, "-m", "app.cli"])\n    assert r.returncode != 0'
            ),
            "app/cli.py",
        ),
        (
            run('r = subprocess.run([sys.executable, "-m", "app.cli"])')
            + "\ndef test_b(r):\n    assert r.returncode == 0\n",
            "app/cli.py",
        ),
        # nothing refers to it
        ("", "scripts/report.py"),
    ],
)
def test_ambiguous_or_unexecuted_references_stay_blocked(source: str, changed: str) -> None:
    record = check(source, changed)
    assert (record.status, record.reason_code) == (B, "source_change_unvalidated")


def test_an_application_registry_with_literal_names_is_followed() -> None:
    registry = 'from importlib import import_module\nCSV = import_module("app.plugin")\n'
    record = check("from app import reg\n", "app/plugin.py", extra={"app/reg.py": registry})
    assert record.status is P


def test_application_code_launching_a_process_is_not_test_evidence() -> None:
    launcher = (
        "import subprocess\nimport sys\n\ndef go():\n"
        '    subprocess.check_call([sys.executable, "-m", "app.cli"])\n'
    )
    record = check("from app import go\n", "app/cli.py", extra={"app/go.py": launcher})
    assert record.status is B


def test_a_test_helper_that_runs_the_command_counts() -> None:
    helper = (
        "import subprocess\nimport sys\n\ndef cli(*args):\n"
        '    return subprocess.run([sys.executable, "-m", "app.cli", *args], check=True)\n'
    )
    record = check(
        "from tests.helpers import cli\n", "app/cli.py", extra={"tests/helpers.py": helper}
    )
    assert record.status is P


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ('import importlib\nimportlib.import_module("app.plugin")\n', B),
        ('import importlib\nm = importlib.import_module("app.plugin")\n', B),
        ('import importlib\nm = importlib.import_module("app.plugin")\nassert m.X\n', P),
    ],
)
def test_a_written_test_file_must_use_what_it_loads(source: str, expected: CheckStatus) -> None:
    assert check(source, "app/plugin.py", test_changed=True).status is expected


def test_a_deleted_module_still_loaded_by_name_is_blocked() -> None:
    source = 'import importlib\nm = importlib.import_module("app.plugin")\n'
    assert check(source, "app/plugin.py", op=ChangeOp.DELETE).status is B


@pytest.mark.parametrize(
    ("source", "changed", "extra", "hint"),
    [
        ("", MIGRATION, {}, "importlib.import_module"),
        ("", "setup.py", {"setup.py": "x = 1\n"}, "builds the package"),
        ("import importlib\nm = importlib.import_module(NAME)\n", "app/plugin.py", {}, "computed"),
    ],
)
def test_the_blocked_detail_says_why(
    source: str, changed: str, extra: dict[str, str], hint: str
) -> None:
    detail = check(source, changed, extra=extra).detail or ""
    assert detail.startswith(f"no passing test imports: {changed}")
    assert hint in detail


def test_project_configuration_needs_no_test_import() -> None:
    record = check("", "pyproject.toml", extra={"pyproject.toml": "[project]\n"})
    assert record.status is P


@pytest.mark.parametrize(
    "mark",
    [
        "pytest.mark.skip",
        "pytest.mark.skipif(True, reason='x')",
        "pytest.mark.xfail",
        "unittest.skipIf(True, 'x')",
        "unittest.skipUnless(False, 'x')",
        "unittest.expectedFailure",
    ],
)
def test_a_launch_inside_a_test_that_cannot_pass_is_not_evidence(mark: str) -> None:
    source = (
        "import pytest\nimport subprocess\nimport sys\n\n"
        f"@{mark}\ndef test_run():\n"
        '    subprocess.check_call([sys.executable, "-m", "app.cli"])\n'
    )
    assert check(source, "app/cli.py").status is B


@pytest.mark.parametrize(
    "source",
    [
        'import runpy\nrunpy.run_path("scripts/report.py")\n',
        run('subprocess.check_call([sys.executable, "scripts/report.py"])'),
        'import importlib\nm: object = importlib.import_module("scripts.report")\n',
    ],
)
def test_a_written_test_file_must_look_at_what_it_runs(source: str) -> None:
    assert check(source, "scripts/report.py", test_changed=True).status is B


def test_a_written_test_that_asserts_the_output_links_the_script() -> None:
    source = run('assert subprocess.check_output([sys.executable, "scripts/report.py"])')
    assert check(source, "scripts/report.py", test_changed=True).status is P


def test_a_very_long_dotted_name_is_not_followed() -> None:
    name = ".".join(["a"] * 5000)
    assert source_coverage.import_targets(TEST, f"import {name}\n".encode()) == set()
    load = f'import importlib\nm = importlib.import_module("{name}")\n'.encode()
    targets = source_coverage.import_targets(TEST, load) or set()
    assert not any(t.startswith("a/") for t in targets)


@pytest.mark.parametrize(
    "body",
    [
        "with pytest.raises(subprocess.CalledProcessError):\n"
        '        subprocess.run([sys.executable, "-m", "app.cli"], check=True)',
        "with pytest.raises(AssertionError):\n"
        '        assert subprocess.call([sys.executable, "-m", "app.cli"]) == 0',
        "with contextlib.suppress(Exception):\n"
        '        subprocess.check_call([sys.executable, "-m", "app.cli"])',
        'with self.assertRaises(Exception):\n        runpy.run_module("app.cli")',
        "try:\n"
        '        m = importlib.import_module("app.cli")\n'
        "    except ImportError:\n        pass",
    ],
)
def test_a_load_whose_failure_is_expected_or_swallowed_is_not_evidence(body: str) -> None:
    source = "import contextlib, importlib, runpy, subprocess, sys\nimport pytest\n" + run(body)
    assert check(source, "app/cli.py").status is B


def test_a_try_with_only_finally_still_counts() -> None:
    body = (
        "try:\n"
        '        subprocess.check_call([sys.executable, "-m", "app.cli"])\n'
        "    finally:\n        pass"
    )
    assert check(run(body), "app/cli.py").status is P


def test_many_unchecked_launches_are_scanned_once() -> None:
    line = 'r = subprocess.run([sys.executable, "-m", "app.cli"])\n'
    source = ("import subprocess, sys\n" + line * 4000).encode()
    started = time.monotonic()
    source_coverage.import_targets(TEST, source, runs=True)
    assert time.monotonic() - started < 5


@pytest.mark.parametrize(
    "body",
    [
        'r = subprocess.run([sys.executable, "-m", "app.cli"])\n'
        "    with pytest.raises(AssertionError):\n        assert r.returncode == 0",
        'r = subprocess.run([sys.executable, "-m", "app.cli"])\n'
        "    try:\n        assert r.returncode == 0\n"
        "    except AssertionError:\n        pass",
        'r = subprocess.run([sys.executable, "-m", "app.cli"])\n'
        "    with contextlib.suppress(Exception):\n        r.check_returncode()",
        "with expect(subprocess.CalledProcessError):\n"
        '        subprocess.run([sys.executable, "-m", "app.cli"], check=True)',
        'with quiet(Exception):\n        subprocess.check_call([sys.executable, "-m", "app.cli"])',
    ],
)
def test_a_hidden_assertion_or_an_aliased_block_is_not_evidence(body: str) -> None:
    source = (
        "import contextlib, subprocess, sys\nimport pytest\n"
        "from contextlib import suppress as quiet\nfrom pytest import raises as expect\n"
    )
    assert check(source + run(body), "app/cli.py").status is B
