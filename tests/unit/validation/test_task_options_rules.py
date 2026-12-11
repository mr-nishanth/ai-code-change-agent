"""Without the "Add tests" task option no test file may be touched: the deterministic rule."""

import pytest

from ai_code_change_agent.application.jira.task_options import NO_OPTIONS
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.validation.task_options_rules import (
    TaskOptionViolation,
    changeset_violations,
    is_test_path,
    plan_violations,
)
from tests.support.changes import ADD_TESTS


@pytest.mark.parametrize(
    "path",
    [
        "test_x.py",
        "pkg/test_shop.py",
        "pkg/shop_test.py",
        "conftest.py",
        "src/pkg/conftest.py",
        "tests/helpers.py",
        "tests/data/fixture.json",
        "app/test/util.py",
        "Tests/thing.py",
    ],
)
def test_test_paths(path: str) -> None:
    assert is_test_path(path)


@pytest.mark.parametrize(
    "path",
    ["src/shop.py", "testing/shop.py", "src/contest.py", "latest/x.py", "docs/tests.md", "test.py"],
)
def test_non_test_paths(path: str) -> None:
    assert not is_test_path(path)


@pytest.mark.parametrize("op", [ChangeOp.CREATE, ChangeOp.MODIFY, ChangeOp.DELETE])
def test_without_add_tests_any_test_file_change_is_a_violation(op: ChangeOp) -> None:
    path = "tests/test_shop.py"
    content = None if op is ChangeOp.DELETE else b"x = 1\n"
    changes = [FileChange(path, op, content), FileChange("src/shop.py", ChangeOp.MODIFY, b"")]
    (violation,) = changeset_violations(NO_OPTIONS, changes)
    assert violation == TaskOptionViolation(path, op.value)
    assert violation.line() == f"{path} (test_file_changed: {op.value})"
    assert plan_violations(NO_OPTIONS, [(path, op.value)]) == (violation,)


def test_with_add_tests_test_files_may_change() -> None:
    changes = [FileChange("tests/test_new.py", ChangeOp.CREATE, b"")]
    assert changeset_violations(ADD_TESTS, changes) == ()
    assert plan_violations(ADD_TESTS, [("tests/test_new.py", "create")]) == ()
