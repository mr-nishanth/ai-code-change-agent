"""The source-coverage check: a changed Python source file must be imported (statically,
transitively) by a test file that has a PASSED test in the verified evidence of a required test
command; a deleted one must leave no dangling import; anything the platform cannot validate
(JavaScript, TypeScript, Java, a Node build manifest, an unknown extension) is BLOCKED. Runs the
real engine on a scripted docker client whose frames report which test files passed."""

import json
import threading
import uuid
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.agents.coding.schemas import ImplementationPlan
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.validation import source_coverage
from ai_code_change_agent.validation.eligibility import delivery_refusals
from ai_code_change_agent.validation.engine import ValidationEngine, ValidationInput
from ai_code_change_agent.validation.schemas import (
    CheckKind,
    CheckRecord,
    CheckStatus,
    Decision,
    ValidationReport,
)
from tests.support.changes import ADD_TESTS, python_profile
from tests.support.result_frames import focus, honest_response, launcher_module, payload
from tests.unit.execution.fakes import FakeRunner, ListBaseline, make_runtime, runs_tests

B, F, P, SK = CheckStatus.BLOCKED, CheckStatus.FAILED, CheckStatus.PASSED, CheckStatus.SKIPPED
FILES = {
    "app/__init__.py": b"",
    "app/greeting.py": b"def greet():\n    return 'Hello'\n",
    "app/helper.py": b"def helper():\n    return 1\n",
    "app/facade.py": b"from .greeting import greet\n\ndef hello():\n    return greet()\n",
    "app/orphan.py": b"X = 1\n",
    "src/shop/__init__.py": b"",
    "src/shop/core.py": b"def core():\n    return 1\n",
    "tests/test_greeting.py": (
        b"from app.greeting import greet\n\ndef test_greet():\n    assert greet()\n"
    ),
    "tests/test_facade.py": b"import app.facade\n\ndef test_hello():\n    assert app.facade\n",
    "tests/test_core.py": b"from shop.core import core\n\ndef test_core():\n    assert core()\n",
    "tests/test_unrelated.py": b"def test_nothing():\n    assert True\n",
    "tests/conftest.py": b"from app import helper  # noqa\n",
    "other/test_plain.py": b"def test_plain():\n    assert True\n",
    "README.md": b"# Shop\n",
}
TEST_ONLY = RepositoryProfile.model_validate(
    python_profile(commands=[python_profile()["commands"][0]])
)
WITH_LINT = RepositoryProfile.model_validate(python_profile())


def mod(path: str, content: bytes = b"# changed\n") -> FileChange:
    return FileChange(path, ChangeOp.MODIFY, FILES[path] + content)


def new(path: str, content: bytes = b"x = 1\n") -> FileChange:
    return FileChange(path, ChangeOp.CREATE, content)


def delete(path: str) -> FileChange:
    return FileChange(path, ChangeOp.DELETE, None)


def passing(*files: str) -> Any:
    """A scripted docker answer: an honest launcher frame whose per-file counts list one passed
    test in each of `files` (and in each of the change's own test files)."""

    def run(cli: list[str]) -> Any:
        if not runs_tests(cli):
            return ProcessResult(0, b"ok", b"", False, False)

        def answer(stdin: bytes | None) -> ProcessResult:
            request = json.loads((stdin or b"{}").split(b"\n", 1)[0] or b"{}")
            if request.get("collect_only"):
                return ProcessResult(0, honest_response(stdin), b"", False, False)
            own = list(request.get("focus", []))
            listed = sorted({*files, *own})
            body = payload(
                outcomes={"passed": max(len(listed), 1)},
                files=[[f, 1, 1] for f in listed],
                **focus(*((f"{f}::test_change", f, "passed") for f in own)),
            )
            out = launcher_module().encode_frame(request["nonce"], body)
            return ProcessResult(0, b".\n" + out, b"", False, False)

        return answer

    return run


def plan(changes: tuple[FileChange, ...]) -> ImplementationPlan:
    return ImplementationPlan.model_validate(
        {
            "summary": "s",
            "acceptance_criteria": ["a"],
            "changes": [{"path": c.path, "operation": c.op.value, "purpose": "p"} for c in changes],
            "tests": [],
        }
    )


async def validate(
    tmp_path: Path,
    changes: tuple[FileChange, ...],
    on_run: Any = None,
    profile: RepositoryProfile = TEST_ONLY,
    files: dict[str, bytes] | None = None,
) -> tuple[ValidationReport, uuid.UUID]:
    runner = FakeRunner()
    if on_run is not None:
        runner.on_run = on_run
    runtime, _ = make_runtime(tmp_path, runner)
    attempt = uuid.uuid4()

    async def baseline() -> ListBaseline:
        return ListBaseline(dict(files or FILES))

    report = await ValidationEngine(runtime).validate(
        ValidationInput(
            uuid.uuid4(), attempt, uuid.uuid4(), uuid.uuid4(), "c" * 40, profile,
            plan(changes), changes, baseline, task_options=ADD_TESTS,
        )
    )  # fmt: skip
    return report, attempt


def coverage(report: ValidationReport) -> CheckRecord:
    (check,) = [c for c in report.checks if c.kind is CheckKind.SOURCE_COVERAGE]
    return check


# ----- Python source linkage ------------------------------------------------------------------


async def test_a_changed_module_imported_by_a_passing_test_passes(tmp_path: Path) -> None:
    report, attempt = await validate(
        tmp_path, (mod("app/greeting.py"),), passing("tests/test_greeting.py")
    )
    assert report.decision is Decision.PASSED, report.reasons
    check = coverage(report)
    assert check.status is P and check.mandatory
    changes = (mod("app/greeting.py"),)
    assert (
        delivery_refusals(report, attempt_id=attempt, changes=changes, base_commit_sha="c" * 40)
        == []
    )


async def test_only_an_unrelated_passing_test_blocks_the_source_change(tmp_path: Path) -> None:
    report, attempt = await validate(
        tmp_path, (mod("app/greeting.py"),), passing("other/test_plain.py")
    )
    check = coverage(report)
    assert (check.status, check.reason_code) == (B, "source_change_unvalidated")
    assert check.detail is not None and "app/greeting.py" in check.detail
    assert report.decision is Decision.BLOCKED
    refused = delivery_refusals(
        report, attempt_id=attempt, changes=(mod("app/greeting.py"),), base_commit_sha="c" * 40
    )
    assert "validation_not_passed" in refused


async def test_a_frame_that_lists_no_passed_file_blocks_the_source_change(tmp_path: Path) -> None:
    report, _ = await validate(tmp_path, (mod("app/greeting.py"),), passing())
    assert coverage(report).reason_code == "source_change_unvalidated"
    assert report.decision is Decision.BLOCKED


async def test_a_test_that_imports_the_module_but_did_not_pass_does_not_count(
    tmp_path: Path,
) -> None:
    # test_greeting.py imports the module but has no passed test in the frame
    def run(cli: list[str]) -> Any:
        inner = passing("other/test_plain.py")(cli)
        if not callable(inner):
            return inner

        def answer(stdin: bytes | None) -> ProcessResult:
            request = json.loads((stdin or b"{}").split(b"\n", 1)[0])
            body = payload(
                outcomes={"passed": 1, "skipped": 1},
                files=[["other/test_plain.py", 1, 1], ["tests/test_greeting.py", 1, 0]],
            )
            out = launcher_module().encode_frame(request["nonce"], body)
            return ProcessResult(0, out, b"", False, False)

        return answer

    report, _ = await validate(tmp_path, (mod("app/greeting.py"),), run)
    assert coverage(report).reason_code == "source_change_unvalidated"


async def test_a_transitive_and_relative_import_links_the_module(tmp_path: Path) -> None:
    # tests/test_facade.py -> app.facade -> (relative) .greeting
    report, _ = await validate(tmp_path, (mod("app/greeting.py"),), passing("tests/test_facade.py"))
    assert coverage(report).status is P, report.reasons


async def test_a_conftest_in_an_ancestor_directory_links_what_it_imports(tmp_path: Path) -> None:
    report, _ = await validate(
        tmp_path, (mod("app/helper.py"),), passing("tests/test_unrelated.py")
    )
    assert coverage(report).status is P, report.reasons
    # a conftest the test file is not under does not count
    (tmp_path / "b").mkdir()
    report, _ = await validate(
        tmp_path / "b", (mod("app/helper.py"),), passing("other/test_plain.py")
    )
    assert coverage(report).reason_code == "source_change_unvalidated"


async def test_a_src_layout_module_is_linked(tmp_path: Path) -> None:
    report, _ = await validate(tmp_path, (mod("src/shop/core.py"),), passing("tests/test_core.py"))
    assert coverage(report).status is P, report.reasons


async def test_a_package_init_is_linked_by_importing_a_submodule(tmp_path: Path) -> None:
    report, _ = await validate(tmp_path, (mod("app/__init__.py"),), passing("other/test_plain.py"))
    assert coverage(report).reason_code == "source_change_unvalidated"
    (tmp_path / "b").mkdir()
    report, _ = await validate(
        tmp_path / "b", (mod("app/__init__.py"),), passing("tests/test_greeting.py")
    )
    assert coverage(report).status is P, report.reasons


async def test_a_new_module_with_its_own_new_test_passes(tmp_path: Path) -> None:
    changes = (
        new("app/extra.py", b"def extra():\n    return 2\n"),
        new("tests/test_extra.py", b"from app.extra import extra\n\ndef test_extra():\n    assert extra()\n"),
    )  # fmt: skip
    report, _ = await validate(tmp_path, changes, passing())
    assert report.decision is Decision.PASSED, report.reasons


async def test_an_unparsable_test_file_is_not_followed(tmp_path: Path) -> None:
    files = {**FILES, "tests/test_greeting.py": b"from app.greeting import greet\ndef (:\n"}
    report, _ = await validate(
        tmp_path, (mod("app/greeting.py"),), passing("tests/test_greeting.py"), files=files
    )
    assert coverage(report).reason_code == "source_change_unvalidated"


async def test_deleting_a_module_nothing_imports_passes(tmp_path: Path) -> None:
    report, _ = await validate(tmp_path, (delete("app/orphan.py"),), passing("other/test_plain.py"))
    assert coverage(report).status is P, report.reasons
    assert report.decision is Decision.PASSED


async def test_deleting_a_module_that_is_still_imported_is_blocked(tmp_path: Path) -> None:
    report, _ = await validate(
        tmp_path, (delete("app/greeting.py"),), passing("other/test_plain.py")
    )
    check = coverage(report)
    assert (check.status, check.reason_code) == (B, "source_change_unvalidated")
    assert check.detail is not None and "app/greeting.py" in check.detail


# ----- when the tests themselves did not pass --------------------------------------------------


async def test_failing_tests_stay_failed_and_repairable(tmp_path: Path) -> None:
    def run(cli: list[str]) -> Any:
        if not runs_tests(cli):
            return ProcessResult(0, b"ok", b"", False, False)
        return ProcessResult(
            1, b"F\nFAILED tests/test_greeting.py::test_greet - assert 0\n1 failed in 0.01s\n",
            b"", False, False,
        )  # fmt: skip

    report, _ = await validate(tmp_path, (mod("app/greeting.py"),), run)
    assert report.decision is Decision.FAILED
    assert coverage(report).status is SK


async def test_blocked_tests_keep_their_own_reason(tmp_path: Path) -> None:
    def run(cli: list[str]) -> Any:
        return ProcessResult(0, b"ok\n", b"", False, False)  # exit 0 without a frame

    report, _ = await validate(tmp_path, (mod("app/greeting.py"),), run)
    assert report.decision is Decision.BLOCKED
    assert coverage(report).status is SK
    test = next(c for c in report.checks if c.kind is CheckKind.REQUIRED_TESTS)
    assert test.reason_code == "test_result_missing"


# ----- technologies the platform cannot validate -------------------------------------------


@pytest.mark.parametrize(
    "paths",
    [
        ("web/app.ts",),
        ("web/app.js",),
        ("src/main/java/App.java",),
        ("app/greeting.py", "web/app.ts"),
        ("app/greeting.py", "src/main/java/App.java"),
        ("tools/thing.weird",),
        ("package.json",),
        ("tsconfig.build.json",),
        ("Makefile",),
    ],
    ids=["ts", "js", "java", "py_ts", "py_java", "unknown", "package_json", "tsconfig", "makefile"],
)
async def test_unsupported_technology_is_blocked(tmp_path: Path, paths: tuple[str, ...]) -> None:
    changes = tuple(mod(p) if p in FILES else new(p) for p in paths)
    report, _ = await validate(tmp_path, changes, passing("tests/test_greeting.py"))
    check = coverage(report)
    assert (check.status, check.reason_code) == (B, "unsupported_source_technology")
    assert report.decision is Decision.BLOCKED
    assert check.detail is not None and paths[-1] in check.detail


async def test_unsupported_technology_is_blocked_even_when_tests_fail(tmp_path: Path) -> None:
    def run(cli: list[str]) -> Any:
        if not runs_tests(cli):
            return ProcessResult(0, b"ok", b"", False, False)
        return ProcessResult(1, b"F\n1 failed in 0.01s\n", b"", False, False)

    report, _ = await validate(tmp_path, (new("web/app.ts"),), run)
    assert coverage(report).reason_code == "unsupported_source_technology"


async def test_lint_failure_with_unsupported_technology_keeps_the_block(tmp_path: Path) -> None:
    def run(cli: list[str]) -> Any:
        if "ruff" in cli:
            return ProcessResult(1, b"E501 line too long\n", b"", False, False)
        return passing("tests/test_greeting.py")(cli)

    changes = (mod("app/greeting.py"), new("web/app.ts"))
    report, _ = await validate(tmp_path, changes, run, profile=WITH_LINT)
    assert report.decision is Decision.FAILED  # lint failed ...
    assert coverage(report).reason_code == "unsupported_source_technology"  # ... and BLOCKED


# ----- docs and data -------------------------------------------------------------------------


async def test_a_docs_only_change_still_passes(tmp_path: Path) -> None:
    changes = (mod("README.md"), new("docs/guide.rst"), new("data/x.yaml"), new("LICENSE"))
    report, _ = await validate(tmp_path, changes, passing("other/test_plain.py"))
    assert report.decision is Decision.PASSED, report.reasons
    assert coverage(report).status is P


# ----- classification (pure) ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "kind"),
    [
        ("tests/test_x.py", "test"),
        ("pkg/tests/x_test.py", "test"),
        ("pkg/x_test.py", "python"),  # not under a test directory, not collected
        ("tests/conftest.py", "test"),
        ("app/x.py", "python"),
        ("tools/run.pyw", "python"),
        ("tests/helpers.py", "python"),
        ("README.md", "exempt"),
        ("docs/a.rst", "exempt"),
        ("stubs/a.pyi", "exempt"),
        ("uv.lock", "exempt"),
        ("config/settings.yaml", "exempt"),
        ("CODEOWNERS", "exempt"),
        ("LICENSE", "exempt"),
        ("pyproject.toml", "exempt"),
        ("package.json", "unsupported"),
        ("web/package-lock.json", "unsupported"),
        ("npm-shrinkwrap.json", "unsupported"),
        ("pnpm-lock.yaml", "unsupported"),
        ("yarn.lock", "unsupported"),
        ("tsconfig.json", "unsupported"),
        ("jsconfig.base.json", "unsupported"),
        ("web/a.tsx", "unsupported"),
        ("build.gradle", "unsupported"),
        ("pom.xml", "unsupported"),
        ("run.sh", "unsupported"),
        ("db/m.sql", "unsupported"),
        ("templates/a.html", "unsupported"),
        ("Dockerfile", "unsupported"),
    ],
)
def test_paths_are_classified(path: str, kind: str) -> None:
    assert source_coverage.classify(path) == kind


def test_at_most_five_unsupported_paths_are_listed() -> None:
    changes = tuple(new(f"web/f{i}.ts") for i in range(8))
    check = source_coverage.evaluate(changes, None)
    assert check.status is B and check.detail is not None
    assert sum(f"web/f{i}.ts" in check.detail for i in range(8)) == 5


# ----- review follow-ups ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "kind"),
    [
        (".github/workflows/ci.yml", "unsupported"),
        (".github/CODEOWNERS", "unsupported"),
        (".gitlab-ci.yml", "unsupported"),
        ("docker-compose.yml", "unsupported"),
        ("docker-compose.override.yaml", "unsupported"),
        ("compose.yaml", "unsupported"),
        ("compose.yml", "unsupported"),
        ("Cargo.toml", "unsupported"),
        ("composer.json", "unsupported"),
        ("deno.json", "unsupported"),
        ("deno.jsonc", "unsupported"),
        (".yarnrc.yml", "unsupported"),
        ("pnpm-workspace.yaml", "unsupported"),
        (".gitignore", "exempt"),
        (".gitattributes", "exempt"),
        (".editorconfig", "exempt"),
        (".flake8", "exempt"),
        (".python-version", "exempt"),
        ("pkg/py.typed", "exempt"),
        ("MANIFEST.in", "exempt"),
        ("COPYING", "exempt"),
        ("CONTRIBUTING", "exempt"),
        ("requirements.in", "exempt"),
        ("requirements-dev.in", "exempt"),
        ("app/MODULE.PY", "unsupported"),  # Python never imports it: not silently exempt
        ("scripts/test_tool.py", "python"),  # not under a test directory, not collected
        ("test/test_a.py", "test"),
        ("pkg/tests/unit/a_test.py", "test"),
    ],
)
def test_more_paths_are_classified(path: str, kind: str) -> None:
    assert source_coverage.classify(path) == kind


def test_a_test_named_file_the_run_collected_is_a_test() -> None:
    assert (
        source_coverage.classify("scripts/test_tool.py", frozenset({"scripts/test_tool.py"}))
        == "test"
    )


def test_type_checking_imports_are_not_followed() -> None:
    text = (
        b"import typing\nfrom typing import TYPE_CHECKING\n"
        b"if TYPE_CHECKING:\n    import app.a\nelse:\n    import app.b\n"
        b"if typing.TYPE_CHECKING:\n    import app.c\n"
    )
    targets = source_coverage.import_targets("tests/test_x.py", text)
    assert targets is not None
    assert "app/b.py" in targets
    assert "app/a.py" not in targets and "app/c.py" not in targets


def test_nested_src_and_lib_layouts_are_roots() -> None:
    targets = source_coverage.import_targets(
        "services/api/tests/test_x.py", b"import shop.core\nimport util.x\n"
    )
    assert targets is not None
    assert "services/api/src/shop/core.py" in targets
    assert "services/api/lib/util/x.py" in targets


def test_an_unused_import_in_a_changed_test_file_does_not_link() -> None:
    tree = source_coverage.Tree(
        {
            "app/greeting.py": FILES["app/greeting.py"],
            "tests/test_new.py": b"import app.greeting  # noqa\n\ndef test_x():\n    assert True\n",
            "tests/test_used.py": b"from app import greeting\n\ndef test_x():\n    assert greeting\n",
        },
        complete=True,
    )
    strict = frozenset({"tests/test_new.py", "tests/test_used.py"})
    assert "app/greeting.py" not in source_coverage.reachable(tree, ["tests/test_new.py"], strict)
    assert "app/greeting.py" in source_coverage.reachable(tree, ["tests/test_used.py"], strict)
    # an unchanged file keeps every import edge
    assert "app/greeting.py" in source_coverage.reachable(tree, ["tests/test_new.py"])


async def test_an_unused_import_added_to_a_passing_test_does_not_fake_coverage(
    tmp_path: Path,
) -> None:
    unused = FileChange(
        "tests/test_unrelated.py",
        ChangeOp.MODIFY,
        b"import app.greeting  # noqa: F401\n\n" + FILES["tests/test_unrelated.py"],
    )
    report, _ = await validate(
        tmp_path, (mod("app/greeting.py"), unused), passing("tests/test_unrelated.py")
    )
    # tests/conftest.py imports app (package) only; greeting stays unlinked
    assert coverage(report).reason_code == "source_change_unvalidated"


async def test_a_github_workflow_change_is_blocked(tmp_path: Path) -> None:
    report, _ = await validate(
        tmp_path, (new(".github/workflows/ci.yml", b"on: push\n"),), passing("other/test_plain.py")
    )
    # protected paths may refuse it first; either way it never passes
    assert report.decision is not Decision.PASSED


async def test_a_created_package_init_beside_a_passing_test_is_covered(tmp_path: Path) -> None:
    # pytest imports the __init__.py of a test file's ancestor packages implicitly
    changes = (new("tests/__init__.py", b""),)
    report, _ = await validate(tmp_path, changes, passing("tests/test_unrelated.py"))
    assert coverage(report).status is P


def test_ancestor_package_inits_of_a_passed_test_are_reached() -> None:
    tree = source_coverage.Tree(
        {
            "tests/__init__.py": b"",
            "tests/unit/__init__.py": b"",
            "tests/unit/test_a.py": b"def test_a():\n    pass\n",
            "tests/other/__init__.py": b"",
        },
        complete=True,
    )
    reached = source_coverage.reachable(tree, ["tests/unit/test_a.py"])
    assert {"tests/__init__.py", "tests/unit/__init__.py"} <= reached
    assert "tests/other/__init__.py" not in reached


async def test_an_unused_import_in_a_created_test_package_init_does_not_link(
    tmp_path: Path,
) -> None:
    init = new("tests/__init__.py", b"import app.greeting  # noqa: F401\n")
    report, _ = await validate(
        tmp_path, (mod("app/greeting.py"), init), passing("tests/test_unrelated.py")
    )
    assert coverage(report).reason_code == "source_change_unvalidated"


@pytest.mark.parametrize(
    ("path", "kind"),
    [
        ("bun.lock", "unsupported"),
        ("web/bun.lock", "unsupported"),
        (".circleci/config.yml", "unsupported"),
        (".gitlab/ci/build.yml", "unsupported"),
        ("azure-pipelines.yml", "unsupported"),
        ("ci/azure-pipelines.yaml", "unsupported"),
        ("angular.json", "unsupported"),
        (".babelrc", "unsupported"),
        (".babelrc.json", "unsupported"),
        ("Tests/test_x.py", "test"),
        ("TEST/x_test.py", "test"),
        (".coveragerc", "exempt"),
    ],
)
def test_ci_node_and_case_variants_are_classified(path: str, kind: str) -> None:
    assert source_coverage.classify(path) == kind


TOO_DEEP = b"x = " + b"1+" * 110_000 + b"1\n"


def test_a_file_too_deep_to_parse_is_not_followed() -> None:
    assert source_coverage.import_targets("app/deep.py", TOO_DEEP) is None


@pytest.mark.parametrize("error", [RecursionError, MemoryError])
def test_a_parser_resource_error_is_not_followed(
    monkeypatch: pytest.MonkeyPatch, error: type[BaseException]
) -> None:
    def boom(*a: Any, **k: Any) -> Any:
        raise error

    monkeypatch.setattr("ast.parse", boom)
    assert source_coverage.import_targets("app/x.py", b"import app\n") is None


async def test_the_python_tree_is_capped_in_total_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(source_coverage, "MAX_TREE_BYTES", 10, raising=False)
    report, _ = await validate(
        tmp_path, (mod("app/greeting.py"),), passing("tests/test_greeting.py")
    )
    assert coverage(report).reason_code == "source_change_unvalidated"


async def test_the_import_walk_runs_off_the_event_loop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    threads: list[threading.Thread] = []
    real = source_coverage.reachable

    def spy(*a: Any, **k: Any) -> set[str]:
        threads.append(threading.current_thread())
        return real(*a, **k)

    monkeypatch.setattr(source_coverage, "reachable", spy)
    await validate(tmp_path, (mod("app/greeting.py"),), passing("tests/test_greeting.py"))
    assert threads and threading.main_thread() not in threads


async def test_a_re_export_through_a_production_package_init_is_covered(tmp_path: Path) -> None:
    test = b"from app import hi\n\ndef test_hi():\n    assert hi()\n"
    changes = (
        mod("app/__init__.py", b"from .greeting import greet as hi\n"),
        mod("app/greeting.py"),
    )
    report, _ = await validate(
        tmp_path,
        changes,
        passing("app/tests/test_a.py"),
        files={**FILES, "app/tests/test_a.py": test},
    )
    assert coverage(report).status is P


def test_a_production_package_init_is_not_reached_implicitly() -> None:
    tree = source_coverage.Tree(
        {
            "app/__init__.py": b"",
            "app/tests/__init__.py": b"",
            "app/tests/test_a.py": b"def test_a():\n    pass\n",
        },
        complete=True,
    )
    reached = source_coverage.reachable(tree, ["app/tests/test_a.py"])
    assert "app/tests/__init__.py" in reached
    assert "app/__init__.py" not in reached


async def test_a_changed_production_init_nobody_imports_is_not_covered(tmp_path: Path) -> None:
    report, _ = await validate(
        tmp_path,
        (mod("app/__init__.py"),),
        passing("app/tests/test_a.py"),
        files={**FILES, "app/tests/test_a.py": b"def test_a():\n    pass\n"},
    )
    assert coverage(report).reason_code == "source_change_unvalidated"


# ----- literal launches as evidence, through the engine and the delivery guard ---------------

CLI_FILES = {
    **FILES,
    "app/cli.py": b"def main():\n    return 0\n",
    "tests/test_cli.py": (
        b"import subprocess\nimport sys\n\ndef test_cli():\n"
        b'    subprocess.run([sys.executable, "-m", "app.cli"], check=True)\n'
    ),
}


@pytest.mark.parametrize(
    ("passed", "decision"),
    [
        ("tests/test_cli.py", Decision.PASSED),  # the launching test passed
        ("tests/test_unrelated.py", Decision.BLOCKED),  # it exists but did not pass
    ],
)
async def test_a_launched_module_is_delivered_only_with_the_launching_test_passed(
    tmp_path: Path, passed: str, decision: Decision
) -> None:
    changes = (FileChange("app/cli.py", ChangeOp.MODIFY, CLI_FILES["app/cli.py"] + b"# c\n"),)
    report, attempt = await validate(tmp_path, changes, passing(passed), files=CLI_FILES)
    assert report.decision is decision, report.reasons
    refused = delivery_refusals(
        report, attempt_id=attempt, changes=changes, base_commit_sha="c" * 40
    )
    assert (refused == []) is (decision is Decision.PASSED)
