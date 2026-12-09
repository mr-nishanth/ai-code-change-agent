"""The deterministic test-file rule of the Story's task options, on a real changeset."""

import time

import pytest

from ai_code_change_agent.application.jira.task_options import NO_OPTIONS, TaskOptions
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.domain.changes.models import TaskOption
from ai_code_change_agent.validation.task_options_rules import (
    TaskOptionViolation,
    changeset_violations,
    is_test_path,
    plan_violations,
)

NO_CHANGES = TaskOptions(frozenset({TaskOption.NO_TEST_FILE_CHANGES}))
NO_FILES = TaskOptions(frozenset({TaskOption.NO_NEW_TEST_FILES}))
NO_TESTS = TaskOptions(frozenset({TaskOption.NO_NEW_TESTS}))
SKIP = TaskOptions(frozenset({TaskOption.SKIP_VALIDATION}))

BASE_TEST = (
    b"def test_one():\n    assert 1\n\n\nclass TestShop:\n    def test_a(self):\n        pass\n"
)


def change(path: str, op: ChangeOp, content: bytes | None = None) -> FileChange:
    return FileChange(path, op, content if op is not ChangeOp.DELETE else None)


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


def test_no_options_and_skip_validation_alone_never_restrict_test_files() -> None:
    changes = [change("tests/test_new.py", ChangeOp.CREATE, b"def test_x():\n    pass\n")]
    assert changeset_violations(NO_OPTIONS, changes, {}) == ()
    assert changeset_violations(SKIP, changes, {}) == ()
    assert plan_violations(NO_OPTIONS, [("tests/test_new.py", "create")]) == ()


@pytest.mark.parametrize("op", [ChangeOp.CREATE, ChangeOp.MODIFY, ChangeOp.DELETE])
def test_no_test_file_changes_refuses_any_test_file_change(op: ChangeOp) -> None:
    path = "tests/test_shop.py"
    baseline = {} if op is ChangeOp.CREATE else {path: BASE_TEST}
    (violation,) = changeset_violations(
        NO_CHANGES, [change(path, op, BASE_TEST + b"#\n")], baseline
    )
    assert violation == TaskOptionViolation(
        TaskOption.NO_TEST_FILE_CHANGES, path, "test_file_changed", op.value
    )
    assert plan_violations(NO_CHANGES, [(path, op.value)]) == (violation,)


def test_a_rename_into_or_out_of_a_test_path_is_a_test_file_change() -> None:
    # a rename is a delete plus a create in the changeset
    out = [change("tests/test_a.py", ChangeOp.DELETE), change("src/a.py", ChangeOp.CREATE, b"")]
    into = [change("src/a.py", ChangeOp.DELETE), change("tests/test_a.py", ChangeOp.CREATE, b"")]
    assert [v.path for v in changeset_violations(NO_CHANGES, out, {"tests/test_a.py": b""})] == [
        "tests/test_a.py"
    ]
    assert [v.path for v in changeset_violations(NO_CHANGES, into, {"src/a.py": b""})] == [
        "tests/test_a.py"
    ]


def test_no_test_file_changes_respected_keeps_source_changes() -> None:
    changes = [change("src/shop.py", ChangeOp.MODIFY, b"x = 2\n")]
    assert changeset_violations(NO_CHANGES, changes, {"src/shop.py": b"x = 1\n"}) == ()
    assert plan_violations(NO_CHANGES, [("src/shop.py", "modify")]) == ()


def test_no_new_test_files_refuses_only_a_new_test_file() -> None:
    new = change("tests/test_new.py", ChangeOp.CREATE, b"def test_x():\n    pass\n")
    edited = change("tests/test_shop.py", ChangeOp.MODIFY, BASE_TEST + b"\n\ndef test_two(): ...\n")
    gone = change("tests/test_old.py", ChangeOp.DELETE)
    baseline = {"tests/test_shop.py": BASE_TEST, "tests/test_old.py": BASE_TEST}
    (violation,) = changeset_violations(NO_FILES, [new, edited, gone], baseline)
    assert violation == TaskOptionViolation(
        TaskOption.NO_NEW_TEST_FILES, "tests/test_new.py", "test_file_added", "create"
    )
    assert plan_violations(
        NO_FILES, [("tests/test_new.py", "create"), ("tests/test_shop.py", "modify")]
    ) == (violation,)
    # a create of a path that existed at baseline is not a new file
    assert changeset_violations(NO_FILES, [change("conftest.py", ChangeOp.CREATE, b"")],
                                {"conftest.py": b""}) == ()  # fmt: skip


def test_no_new_tests_refuses_a_new_test_name_in_an_existing_file() -> None:
    path = "tests/test_shop.py"
    added = BASE_TEST + b"\n\ndef test_two():\n    pass\n\n\nasync def test_three():\n    pass\n"
    (violation,) = changeset_violations(NO_TESTS, [change(path, ChangeOp.MODIFY, added)],
                                        {path: BASE_TEST})  # fmt: skip
    assert (violation.option, violation.path, violation.reason) == (
        TaskOption.NO_NEW_TESTS,
        path,
        "test_added",
    )
    assert violation.detail == "test_three, test_two"


def test_no_new_tests_sees_new_methods_and_classes_and_new_files() -> None:
    path = "tests/test_shop.py"
    method = BASE_TEST + b"    def test_b(self):\n        pass\n"
    klass = BASE_TEST + b"\n\nclass TestOther:\n    pass\n"
    nested = BASE_TEST + b"\n\nclass Case(object):\n    def test_c(self):\n        pass\n"
    guarded = BASE_TEST + b"\nif True:\n    def test_hidden():\n        pass\n"
    for content, name in ((method, "TestShop.test_b"), (klass, "TestOther"),
                          (nested, "Case.test_c"), (guarded, "test_hidden")):  # fmt: skip
        (v,) = changeset_violations(NO_TESTS, [change(path, ChangeOp.MODIFY, content)],
                                    {path: BASE_TEST})  # fmt: skip
        assert v.detail == name
    (v,) = changeset_violations(
        NO_TESTS, [change("tests/test_new.py", ChangeOp.CREATE, BASE_TEST)], {}
    )
    assert v.detail == "TestShop, TestShop.test_a, test_one"


def test_no_new_tests_allows_an_updated_body_a_removed_test_and_helpers() -> None:
    path = "tests/test_shop.py"
    body = BASE_TEST.replace(b"assert 1", b"assert 2 == 2")
    removed = b"def test_one():\n    assert 1\n"
    helper = BASE_TEST + b"\n\ndef helper():\n    def test_inner():\n        pass\n"
    new_file = change("tests/helpers.py", ChangeOp.CREATE, b"def make():\n    return 1\n")
    for content in (body, removed, helper):
        assert changeset_violations(NO_TESTS, [change(path, ChangeOp.MODIFY, content)],
                                    {path: BASE_TEST}) == ()  # fmt: skip
    assert changeset_violations(NO_TESTS, [new_file, change(path, ChangeOp.DELETE)],
                                {path: BASE_TEST}) == ()  # fmt: skip
    # a new test name in a non-test file is not a test (not collected)
    assert changeset_violations(NO_TESTS, [change("src/db.py", ChangeOp.CREATE,
                                b"def test_connection():\n    pass\n")], {}) == ()  # fmt: skip
    # the plan check has no content: no new tests is judged on the changeset only
    assert plan_violations(NO_TESTS, [("tests/test_new.py", "create")]) == ()


def test_an_unparsable_test_file_is_a_violation_under_no_new_tests() -> None:
    path = "tests/test_shop.py"
    for content in (b"def test_x(:\n", b"\xff\xfe def"):
        (v,) = changeset_violations(NO_TESTS, [change(path, ChangeOp.MODIFY, content)],
                                    {path: BASE_TEST})  # fmt: skip
        assert (v.reason, v.option) == ("test_file_unparsable", TaskOption.NO_NEW_TESTS)


def test_options_combine_and_each_violation_is_reported_once_per_option() -> None:
    both = TaskOptions(frozenset({TaskOption.NO_NEW_TEST_FILES, TaskOption.NO_NEW_TESTS}))
    new = change("tests/test_new.py", ChangeOp.CREATE, b"def test_x():\n    pass\n")
    found = changeset_violations(both, [new], {})
    assert [(v.option, v.reason) for v in found] == [
        (TaskOption.NO_NEW_TEST_FILES, "test_file_added"),
        (TaskOption.NO_NEW_TESTS, "test_added"),
    ]
    assert found[0].line() == "No new test files: tests/test_new.py (test_file_added: create)"


@pytest.mark.parametrize(
    "path",
    [
        "web/__tests__/shop.js",
        "web/__TESTS__/data.json",
        "src/shop.test.js",
        "src/shop.spec.jsx",
        "src/Shop.Test.ts",
        "src/shop.spec.tsx",
        "src/shop.test.mjs",
        "src/shop.spec.cjs",
        "src/shop.test.mts",
        "src/shop.spec.cts",
    ],
)
def test_javascript_test_paths(path: str) -> None:
    assert is_test_path(path)


@pytest.mark.parametrize("path", ["src/test.js", "src/spec.ts", "openapi.spec.yaml", "a.test.py"])
def test_javascript_look_alikes_are_not_test_paths(path: str) -> None:
    assert not is_test_path(path)


@pytest.mark.parametrize(
    ("added", "name"),
    [
        (b"test_b = helper\n", "test_b"),
        (b"test_c = lambda: None\n", "test_c"),
        (b"test_d: object = helper\n", "test_d"),
        (b"a, test_e = 1, helper\n", "test_e"),
        (b"TestC = type('TestC', (), {})\n", "TestC"),
        (b"\n\nclass TestMore:\n    test_f = helper\n", "TestMore, TestMore.test_f"),
    ],
)
def test_no_new_tests_sees_assigned_tests(added: bytes, name: str) -> None:
    path = "tests/test_shop.py"
    (v,) = changeset_violations(
        NO_TESTS, [change(path, ChangeOp.MODIFY, BASE_TEST + added)], {path: BASE_TEST}
    )
    assert v.detail == name


def test_assignments_inside_functions_and_to_attributes_are_not_tests() -> None:
    path = "tests/test_shop.py"
    added = b"\n\ndef helper():\n    test_x = 1\n\nobj.test_y = 2\nvalue = test_one\n"
    assert changeset_violations(
        NO_TESTS, [change(path, ChangeOp.MODIFY, BASE_TEST + added)], {path: BASE_TEST}
    ) == ()  # fmt: skip


def test_a_test_file_too_deep_to_parse_is_a_violation() -> None:
    path = "tests/test_shop.py"
    deep = b"x = " + b"1+" * 110_000 + b"1\n"
    (v,) = changeset_violations(NO_TESTS, [change(path, ChangeOp.MODIFY, deep)], {path: BASE_TEST})
    assert v.reason == "test_file_unparsable"


@pytest.mark.parametrize("error", [RecursionError, MemoryError])
def test_a_parser_resource_error_is_a_violation(
    monkeypatch: pytest.MonkeyPatch, error: type[BaseException]
) -> None:
    def boom(*a: object, **k: object) -> object:
        raise error

    monkeypatch.setattr("ast.parse", boom)
    path = "tests/test_shop.py"
    (v,) = changeset_violations(
        NO_TESTS, [change(path, ChangeOp.MODIFY, BASE_TEST)], {path: BASE_TEST}
    )
    assert v.reason == "test_file_unparsable"


@pytest.mark.parametrize(
    "added",
    [
        b"test_client = TestClient(app)\n",
        b"test_data = [1]\n",
        b"test_url: str = 'http://x'\n",
        b"test_later: int\n",
        b"test_a_name, other = make(), helper\n",
        b"\n\nclass Config:\n    testing = True\n",
    ],
)
def test_assigned_values_that_are_not_tests_are_allowed(added: bytes) -> None:
    path = "tests/test_shop.py"
    assert changeset_violations(
        NO_TESTS, [change(path, ChangeOp.MODIFY, BASE_TEST + added)], {path: BASE_TEST}
    ) == ()  # fmt: skip


def test_an_attribute_alias_is_a_new_test() -> None:
    path = "tests/test_shop.py"
    added = b"test_alias = helpers.check\n"
    (v,) = changeset_violations(
        NO_TESTS, [change(path, ChangeOp.MODIFY, BASE_TEST + added)], {path: BASE_TEST}
    )
    assert v.detail == "test_alias"


_CASES = (
    b'import pytest\n\nDATA = [1, 2]\n\n@pytest.mark.parametrize("x", [1, 2])\n'
    b"def test_a(x):\n    assert x\n\n"
    b'@pytest.mark.parametrize("y", DATA)\ndef test_b(y):\n    assert y\n'
)


def _cases(before: bytes, after: bytes) -> list[str]:
    options = TaskOptions(frozenset({TaskOption.NO_NEW_TESTS}))
    changed = [change("tests/test_a.py", ChangeOp.MODIFY, after)]
    return [v.detail for v in changeset_violations(options, changed, {"tests/test_a.py": before})]


@pytest.mark.parametrize(
    ("old", "new", "name"),
    [
        (b"[1, 2])\ndef test_a", b"[1, 2, 3])\ndef test_a", "test_a[cases]"),
        (b"DATA = [1, 2]", b"DATA = [1, 2, 3]", "test_b[cases]"),
        (b'"y", DATA)', b'"y", build())', "test_b[cases]"),
        (
            b"def test_b(y):",
            b'@pytest.mark.parametrize("z", [1, 2])\ndef test_b(y, z):',
            "test_b[cases]",
        ),
        (
            b"DATA = [1, 2]\n",
            b"DATA = [1, 2]\npytestmark = pytest.mark.parametrize('m', [1, 2])\n",
            "pytestmark[cases]",
        ),
        (
            b"DATA = [1, 2]\n",
            b"DATA = [1, 2]\n@pytest.fixture(params=[1, 2])\ndef db(request):\n    return 1\n",
            "db[cases]",
        ),
    ],
)
def test_no_new_tests_sees_added_parametrized_cases(old: bytes, new: bytes, name: str) -> None:
    assert _cases(_CASES, _CASES.replace(old, new)) == [name]


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (b"[1, 2])\ndef test_a", b"[3, 4])\ndef test_a"),  # changed values and ids
        (b"[1, 2])\ndef test_a", b'[pytest.param(1, id="one"), 2])\ndef test_a'),
        (b"[1, 2])\ndef test_a", b"[1])\ndef test_a"),  # a removed case
        (b"DATA = [1, 2]", b"DATA = [1]"),
        (b"    assert x\n", b"    assert x > 0\n"),
    ],
)
def test_no_new_tests_allows_changed_or_removed_cases(old: bytes, new: bytes) -> None:
    assert _cases(_CASES, _CASES.replace(old, new)) == []


def test_unchanged_uncountable_cases_are_not_new() -> None:
    before = _CASES.replace(b'"y", DATA)', b'"y", build())')
    assert _cases(before, before.replace(b"assert y", b"assert y > 0")) == []


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ('m = pytest.mark.parametrize("x", [1])\n@m\ndef test_a(x): pass\n', "[1]|[1, 2]"),
        (
            'C: list[int] = [1]\n@pytest.mark.parametrize("x", C)\ndef test_a(x): pass\n',
            "[1]|[1, 2]",
        ),
        (
            'B = [1]\nC = B + []\n@pytest.mark.parametrize("x", C)\ndef test_a(x): pass\n',
            "B + []|B + [2]",
        ),
        (
            'B = [1]\n@pytest.mark.parametrize("x", B)\ndef test_a(x): pass\n',
            "B = [1]\n|B = [1]\nB += [2]\n",
        ),
        (
            'class TestA:\n    C = [1]\n    @pytest.mark.parametrize("x", C)\n'
            "    def test_a(self, x): pass\n",
            "[1]|[1, 2]",
        ),
    ],
)
def test_no_new_tests_sees_cases_added_through_a_name(before: str, after: str) -> None:
    old, new = after.split("|")
    detail = _cases(before.encode(), before.replace(old, new).encode())
    assert len(detail) == 1 and detail[0].endswith("test_a[cases]")


def test_an_unprintable_case_value_is_a_violation_not_a_crash() -> None:
    huge = "@pytest.mark.parametrize('x', [0x" + "f" * 5000 + "])\ndef test_a(x): pass\n"
    assert _cases(b"def test_a(x): pass\n", huge.encode()) == ["cases"]


def test_a_long_chain_of_names_stays_fast() -> None:
    chain = "".join(f"a{i} = " for i in range(3000)) + "[a0]\n"
    marks = "".join(
        f"@pytest.mark.parametrize('x', a0)\ndef test_{i}(x): pass\n" for i in range(200)
    )
    source = (chain + marks).encode()
    started = time.monotonic()
    assert _cases(source, source + b"\n") == []
    assert time.monotonic() - started < 5
