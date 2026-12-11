"""Test files stay untouched unless the Story asked for tests: one deterministic, static rule (no
model, no command).

Without the "Add tests" task option no test file may be created, modified or deleted (a rename is
a delete plus a create): `test_*.py`, `*_test.py`, `conftest.py`, `*.test.*`/`*.spec.*` (js,
jsx, ts, tsx, mjs, cjs, mts, cts) or any file under a `tests/`, `test/` or `__tests__/`
directory.

`changeset_violations` judges the real changeset; `plan_violations` judges a plan's paths. Pure
functions: the caller turns violations into a FAILED (repairable) check or a refused plan.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from ai_code_change_agent.application.jira.task_options import TaskOptions
from ai_code_change_agent.application.workspaces.models import FileChange

TEST_FILE_CHANGED = "test_file_changed"
_TEST_DIRS = frozenset({"tests", "test", "__tests__"})
_JS_TEST_NAME = re.compile(r".\.(test|spec)\.(js|jsx|ts|tsx|mjs|cjs|mts|cts)\Z")


@dataclass(frozen=True)
class TaskOptionViolation:
    path: str
    operation: str  # create | modify | delete

    def line(self) -> str:
        return f"{self.path} ({TEST_FILE_CHANGED}: {self.operation})"


def is_test_path(path: str) -> bool:
    """A test file by name (`test_*.py`, `*_test.py`, `conftest.py`, `*.test.*`/`*.spec.*` for
    js, jsx, ts, tsx, mjs, cjs, mts, cts) or by place (under a `tests/`, `test/` or `__tests__/`
    directory); compared case-insensitively."""
    parts = [p.casefold() for p in PurePosixPath(path).parts]
    if not parts:
        return False
    name = parts[-1]
    if name == "conftest.py" or (
        name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))
    ):
        return True
    if _JS_TEST_NAME.search(name):
        return True
    return any(part in _TEST_DIRS for part in parts[:-1])


def plan_violations(
    options: TaskOptions, planned: Iterable[tuple[str, str]]
) -> tuple[TaskOptionViolation, ...]:
    """The test files a plan's (path, operation) pairs would touch without "Add tests"."""
    if options.add_tests:
        return ()
    return tuple(
        TaskOptionViolation(path, operation) for path, operation in planned if is_test_path(path)
    )


def changeset_violations(
    options: TaskOptions, changes: Sequence[FileChange]
) -> tuple[TaskOptionViolation, ...]:
    """The test files the real changeset touches without "Add tests"."""
    return plan_violations(options, ((c.path, c.op.value) for c in changes))
