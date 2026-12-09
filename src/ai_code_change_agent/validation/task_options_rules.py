"""The Story's test-file task options as one deterministic, static rule (no model, no command).

- "No test file changes": no create, modify or delete (a rename is a delete plus a create) of a
  test file: `test_*.py`, `*_test.py`, `conftest.py`, `*.test.*`/`*.spec.*` (js, jsx,
  ts, tsx, mjs, cjs, mts, cts) or any file under a `tests/`, `test/` or `__tests__/` directory.
- "No new test files": no test file that did not exist at baseline.
- "No new tests": no test function, class or method name that did not exist in that file at
  baseline (ast; a new test file's tests count; an unparsable test file is a violation). Updating
  an existing test's body stays allowed.

`changeset_violations` judges the real changeset; `plan_violations` judges a plan's paths (the
file-level options only: a plan has no content). Pure functions: the caller turns violations into
a FAILED (repairable) check or a refused plan.
"""

import ast
import hashlib
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from ai_code_change_agent.application.jira.task_options import LABELS, TaskOptions
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.domain.changes.models import TaskOption

TEST_FILE_CHANGED = "test_file_changed"
TEST_FILE_ADDED = "test_file_added"
TEST_ADDED = "test_added"
TEST_FILE_UNPARSABLE = "test_file_unparsable"
_TEST_DIRS = frozenset({"tests", "test", "__tests__"})
_JS_TEST_NAME = re.compile(r".\.(test|spec)\.(js|jsx|ts|tsx|mjs|cjs|mts|cts)\Z")
_MAX_NAMES = 10


@dataclass(frozen=True)
class TaskOptionViolation:
    option: TaskOption
    path: str
    reason: str  # TEST_FILE_CHANGED | TEST_FILE_ADDED | TEST_ADDED | TEST_FILE_UNPARSABLE
    detail: str = ""  # the operation, or the new test names (sorted, at most 10)

    def line(self) -> str:
        suffix = f": {self.detail}" if self.detail else ""
        return f"{LABELS[self.option]}: {self.path} ({self.reason}{suffix})"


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
    """The file-level options against a plan's (path, operation) pairs; operation is
    `create`, `modify` or `delete`. "No new tests" needs content and is judged on the
    changeset only."""
    found: list[TaskOptionViolation] = []
    for path, operation in planned:
        if not is_test_path(path):
            continue
        if options.no_test_file_changes:
            found.append(
                TaskOptionViolation(
                    TaskOption.NO_TEST_FILE_CHANGES, path, TEST_FILE_CHANGED, operation
                )
            )
        if options.no_new_test_files and operation == ChangeOp.CREATE.value:
            found.append(
                TaskOptionViolation(TaskOption.NO_NEW_TEST_FILES, path, TEST_FILE_ADDED, operation)
            )
    return tuple(found)


def changeset_violations(
    options: TaskOptions, changes: Sequence[FileChange], baseline: Mapping[str, bytes]
) -> tuple[TaskOptionViolation, ...]:
    """The test-file options against the real changeset. `baseline` maps each path that
    existed at the baseline commit to its content there (a changed path missing from it is a new
    file)."""
    found: list[TaskOptionViolation] = []
    for change in changes:
        if not is_test_path(change.path):
            continue
        new_file = change.op is not ChangeOp.DELETE and change.path not in baseline
        if options.no_test_file_changes:
            found.append(
                TaskOptionViolation(
                    TaskOption.NO_TEST_FILE_CHANGES, change.path, TEST_FILE_CHANGED, change.op.value
                )
            )
        if options.no_new_test_files and new_file:
            found.append(
                TaskOptionViolation(
                    TaskOption.NO_NEW_TEST_FILES, change.path, TEST_FILE_ADDED, change.op.value
                )
            )
        if options.no_new_tests and change.op is not ChangeOp.DELETE:
            violation = _new_tests(change, baseline.get(change.path))
            if violation is not None:
                found.append(violation)
    return tuple(found)


def _new_tests(change: FileChange, before: bytes | None) -> TaskOptionViolation | None:
    if not change.path.endswith(".py"):
        return None  # data, fixtures and configuration under tests/ hold no test definitions
    tree = _parse(change.content or b"")
    names = None if tree is None else _test_names(tree)
    if tree is None or names is None:
        return TaskOptionViolation(TaskOption.NO_NEW_TESTS, change.path, TEST_FILE_UNPARSABLE)
    old = _parse(before) if before is not None else None
    existing = (_test_names(old) or set()) if old is not None else set()
    added = sorted(names - existing)
    if old is not None:
        added += _added_cases(old, tree)
    if not added:
        return None
    return TaskOptionViolation(
        TaskOption.NO_NEW_TESTS, change.path, TEST_ADDED, ", ".join(added[:_MAX_NAMES])
    )


def _parse(source: bytes) -> ast.Module | None:
    try:
        return ast.parse(source.decode("utf-8"))
    except (SyntaxError, UnicodeDecodeError, ValueError, RecursionError, MemoryError):
        return None


def _test_names(tree: ast.Module) -> set[str] | None:
    """Qualified names of the test definitions pytest or unittest could collect: `test*`
    functions, `Test*` classes and `test*` methods of any class, also under module-level
    `if`/`try`/`with` blocks, and module- or class-level assignments of a lambda, an alias (name
    or attribute) or a `type(...)` call to a `test*` or `Test*` name. Function bodies are not
    searched. None when too deeply nested to walk."""
    try:
        return _collect(tree)
    except (RecursionError, MemoryError):
        return None


def _bindings(target: ast.expr, value: ast.expr | None) -> Iterable[tuple[str, ast.expr | None]]:
    """(name, assigned value) pairs; an unpacking is followed only literal to literal."""
    if isinstance(target, ast.Name):
        yield target.id, value
    elif isinstance(target, ast.Tuple | ast.List) and isinstance(value, ast.Tuple | ast.List):
        for item, part in zip(target.elts, value.elts, strict=False):
            yield from _bindings(item, part)


def _may_be_test(value: ast.expr | None) -> bool:
    """A value pytest could collect: a lambda, an alias or a class built by `type(...)`."""
    if isinstance(value, ast.Call):
        return isinstance(value.func, ast.Name) and value.func.id == "type"
    return isinstance(value, ast.Lambda | ast.Name | ast.Attribute)


def _collect(tree: ast.Module) -> set[str]:
    names: set[str] = set()

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
                if child.name.startswith("test"):
                    names.add(prefix + child.name)
            elif isinstance(child, ast.ClassDef):
                if child.name.startswith("Test"):
                    names.add(prefix + child.name)
                visit(child, f"{prefix}{child.name}.")
            elif isinstance(child, ast.Assign | ast.AnnAssign):
                targets = child.targets if isinstance(child, ast.Assign) else [child.target]
                names.update(
                    prefix + name
                    for target in targets
                    for name, value in _bindings(target, child.value)
                    if name.startswith(("test", "Test")) and _may_be_test(value)
                )
            elif isinstance(child, ast.stmt):
                visit(child, prefix)

    visit(tree, "")
    return names


# ----- parametrized cases ------------------------------------------------------------------

Cases = tuple[int | None, tuple[str, ...]]  # (how many, when countable; the expressions)


def _argvalues(node: ast.expr) -> ast.expr | None:
    """The values of a `...parametrize(names, values)` or `...fixture(params=values)` call."""
    if not isinstance(node, ast.Call):
        return None
    func = node.func
    name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
    keyword = {"parametrize": "argvalues", "fixture": "params"}.get(name)
    if keyword is None:
        return None
    if name == "parametrize" and len(node.args) > 1:
        return node.args[1]
    return next((k.value for k in node.keywords if k.arg == keyword), None)


def _count(values: ast.expr) -> int | None:
    if isinstance(values, ast.Dict):
        return None if None in values.keys else len(values.keys)
    if isinstance(values, ast.List | ast.Tuple | ast.Set):
        starred = any(isinstance(e, ast.Starred) for e in values.elts)
        return None if starred else len(values.elts)
    return None


def _bindings_by_name(tree: ast.Module) -> dict[str, list[ast.stmt]]:
    """Name -> every module- or class-level statement that assigns or extends it."""
    found: dict[str, list[ast.stmt]] = {}
    stack: list[ast.AST] = [tree]
    while stack:
        node = stack.pop()
        if isinstance(node, ast.Assign | ast.AnnAssign | ast.AugAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    found.setdefault(target.id, []).append(node)
        elif not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            stack.extend(c for c in ast.iter_child_nodes(node) if isinstance(c, ast.stmt))
    return found


def _single_value(node: ast.expr, names: Mapping[str, list[ast.stmt]]) -> ast.expr:
    """A name assigned exactly once, plainly, stands for its value."""
    if isinstance(node, ast.Name):
        statements = names.get(node.id, [])
        if len(statements) == 1:
            statement = statements[0]
            if isinstance(statement, ast.Assign | ast.AnnAssign) and statement.value:
                return statement.value
    return node


MAX_FOLLOWED = 100  # names one value is traced through; more cannot be compared


def _shown(
    value: ast.expr,
    names: Mapping[str, list[ast.stmt]],
    cache: dict[int, tuple[str, frozenset[str]]],
) -> str:
    """The expression and, transitively, every statement binding a name it reads. Each node
    is dumped once (`cache`), so hostile chains stay cheap."""
    parts: list[str] = []
    followed: set[str] = set()
    done: set[int] = set()
    queue: list[ast.AST] = [value]
    while queue:
        node = queue.pop()
        if id(node) in done:
            continue
        done.add(id(node))
        if id(node) not in cache:
            digest = hashlib.sha256(ast.dump(node).encode()).hexdigest()
            used = frozenset(n.id for n in ast.walk(node) if isinstance(n, ast.Name))
            cache[id(node)] = (digest, used)
        digest, used = cache[id(node)]
        parts.append(digest)
        # a chained assignment's own targets are names it holds, not names its value reads
        targets = getattr(node, "targets", ())
        for name in sorted(used - followed - {t.id for t in targets if isinstance(t, ast.Name)}):
            followed.add(name)
            if len(followed) > MAX_FOLLOWED:
                raise ValueError("too many names to compare")
            queue.extend(names.get(name, []))
    return "".join(parts)


def _case_sets(tree: ast.Module) -> dict[str, Cases]:
    """Qualified name -> the parametrized cases declared for it by a decorator or a
    `pytestmark`; names assigned in the same file (values or mark aliases) are read through."""
    names = _bindings_by_name(tree)
    found: dict[str, Cases] = {}
    cache: dict[int, tuple[str, frozenset[str]]] = {}

    def add(key: str, marks: Iterable[ast.expr]) -> None:
        resolved_marks = (_single_value(m, names) for m in marks)
        values = [v for v in map(_argvalues, resolved_marks) if v is not None]
        if not values:
            return
        total: int | None = 1
        shown = []
        for value in values:
            size = _count(_single_value(value, names))
            total = None if total is None or size is None else total * size
            shown.append(_shown(value, names, cache))
        found[key] = (total, tuple(shown))

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
                add(prefix + child.name, child.decorator_list)
            elif isinstance(child, ast.ClassDef):
                add(prefix + child.name, child.decorator_list)
                visit(child, f"{prefix}{child.name}.")
            elif isinstance(child, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "pytestmark" for t in child.targets
            ):
                value = child.value
                marks = value.elts if isinstance(value, ast.List | ast.Tuple) else [value]
                add(f"{prefix}pytestmark", marks)
            elif isinstance(child, ast.stmt):
                visit(child, prefix)

    visit(tree, "")
    return found


def _added_cases(before: ast.Module, after: ast.Module) -> list[str]:
    """Definitions that already existed and now declare more cases, or cases that cannot be
    counted and are written differently. Changed values or ids and removed cases are allowed;
    a new definition is reported by its name."""
    try:
        old, new = _case_sets(before), _case_sets(after)
        existing = _collect(before)
        new_names = _collect(after) - existing
    except (RecursionError, MemoryError, ValueError):  # ValueError: unprintable int, too many names
        return ["cases"]
    added = []
    for name, (count, shown) in new.items():
        if name in new_names:
            continue
        old_count, old_shown = old.get(name, (1, ()))
        if shown == old_shown:
            continue
        if count is None or old_count is None or count > old_count:
            added.append(f"{name}[cases]")
    return sorted(added)
