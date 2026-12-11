"""Plan scope for descriptive `tests` entries that start with a test file path (KAN-57)."""

import pytest

from ai_code_change_agent.agents.coding.schemas import ImplementationPlan
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.application.workspaces.paths import plan_test_path
from ai_code_change_agent.orchestration.steps import complete_plan_scope
from ai_code_change_agent.validation import rules
from ai_code_change_agent.validation.schemas import CheckStatus

KAN57 = [
    "tests/test_converters.py: known values (0C->32F, 100C->212F)",
    "Negative values (-40C == -40F)",
]


def _plan(tests: list[str]) -> ImplementationPlan:
    changes = [{"path": "app/main.py", "operation": "modify", "purpose": "p"}]
    return ImplementationPlan(summary="s", changes=changes, tests=tests)


def _scope(path: str, tests: list[str], op: ChangeOp = ChangeOp.CREATE) -> CheckStatus:
    content = None if op is ChangeOp.DELETE else b"x\n"
    return rules.plan_scope((FileChange(path, op, content),), _plan(tests)).status


@pytest.mark.parametrize(
    ("entry", "expected"),
    [
        (KAN57[0], "tests/test_converters.py"),
        ("test/unit/foo_test.py - edge cases", "test/unit/foo_test.py"),
        ("src/pkg/tests/test_x.py covers parsing", "src/pkg/tests/test_x.py"),
        ("tests/test_a.py", "tests/test_a.py"),
        (KAN57[1], None),
        ("../tests/test_a.py: x", None),
        ("/etc/test_a.py: x", None),
        (".github/tests/test_a.py: x", None),
        ("tests/test_a.py: do not modify", None),
        ("tests", None),
        ("", None),
    ],
)
def test_plan_test_path(entry: str, expected: str | None) -> None:
    assert plan_test_path(entry) == expected


def test_kan57_shape_passes_plan_scope_and_completion() -> None:
    assert _scope("tests/test_converters.py", KAN57) is CheckStatus.PASSED
    assert _scope("tests/test_converters.py", KAN57, ChangeOp.MODIFY) is CheckStatus.PASSED
    done = complete_plan_scope(_plan(KAN57), frozenset())
    assert [(c.path, c.operation) for c in done.changes][1:] == [
        ("tests/test_converters.py", "create")
    ]
    assert complete_plan_scope(done, frozenset()) == done


@pytest.mark.parametrize("path", ["test/unit/foo_test.py", "src/pkg/tests/test_x.py"])
def test_other_layouts(path: str) -> None:
    tests = [f"{path}: covers it", "Edge cases"]
    assert _scope(path, tests) is CheckStatus.PASSED
    assert [c.path for c in complete_plan_scope(_plan(tests), frozenset()).changes][1:] == [path]


@pytest.mark.parametrize(
    "tests",
    [
        ["Negative values (-40C == -40F)"],
        ["../tests/test_a.py: x"],
        ["/tests/test_a.py: x"],
        [".git/test_a.py: x"],
        ["tests/test_a.py: do not modify this"],
    ],
)
def test_unusable_entries_allow_nothing(tests: list[str]) -> None:
    assert _scope("tests/test_a.py", tests) is CheckStatus.FAILED
    done = complete_plan_scope(_plan(tests), frozenset({"tests/test_a.py"}))
    assert [c.path for c in done.changes] == ["app/main.py"]


def test_unnamed_file_and_delete_still_rejected() -> None:
    assert _scope("tests/test_other.py", KAN57) is CheckStatus.FAILED
    assert _scope("tests/test_converters.py", KAN57, ChangeOp.DELETE) is CheckStatus.FAILED
