"""Source coverage: one mandatory check that a validated change's source files are really
exercised by the tests that passed (docs/architecture/LLD.md, "Source coverage").

Pure: the engine hands it the change, the work tree's Python files (read after the change was
applied and before any command ran) and the test files that had a PASSED test in the verified
evidence of a required test command. Static linkage only (ast, never executed): import statements
and the literal loads and test-side launches of execution_references. It is not proof that the
changed lines ran. A module reached only through a computed name, a framework's string setting (a
Django URLconf or INSTALLED_APPS), a plugin entry point or a shell wrapper is not seen, which can
BLOCK a change that is in fact tested (fail closed); so is a migration, script, manage.py,
docs/conf.py or setup.py that no test imports or runs.

- A test file (test_*.py, *_test.py under a test/tests directory, or one the run collected) or
  conftest.py is left to the existing test rules. In such a file that the change creates or
  modifies, an import counts only when the name it binds is used elsewhere in the file.
- Docs and data (EXEMPT_SUFFIXES, EXEMPT_NAMES) need nothing more.
- A Python source file (.py, .pyw) created or modified must be imported, transitively, by a test
  file that passed (a conftest.py in one of its ancestor directories counts as imported by it);
  one deleted must leave no workspace .py file importing it. Else source_change_unvalidated.
- Anything else (JavaScript, TypeScript, Java, Kotlin, Go, shell, SQL, HTML, a Node build
  manifest, an unknown extension) cannot be validated by this Python-only platform:
  unsupported_source_technology, whatever the tests did.
"""

import ast
from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Literal

from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.validation.classification import ReasonCode, is_test_file
from ai_code_change_agent.validation.execution_references import references, walk
from ai_code_change_agent.validation.schemas import CheckKind, CheckRecord, CheckStatus

PathKind = Literal["test", "python", "exempt", "unsupported"]
PYTHON_SUFFIXES = frozenset({".py", ".pyw"})
EXEMPT_SUFFIXES = frozenset(
    {
        ".md", ".markdown", ".rst", ".txt", ".adoc",
        ".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp", ".pdf",
        ".csv", ".tsv", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".lock", ".po",
        ".pyi",
    }
)  # fmt: skip
EXEMPT_NAMES = frozenset(
    {
        "LICENSE", "NOTICE", "AUTHORS", "CHANGELOG", "README", "CODEOWNERS", "COPYING",
        "CONTRIBUTING", ".gitignore", ".gitattributes", ".editorconfig", ".flake8",
        ".python-version", "py.typed", "MANIFEST.in", ".coveragerc",
    }
)  # fmt: skip
# Node build manifests: they change what a JavaScript build does, whatever their extension.
NODE_MANIFESTS = frozenset(
    {
        "package.json", "package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock",
        "bun.lock", "angular.json",
    }
)  # fmt: skip
# Other build, CI and container definitions: never docs or data, whatever their extension.
OTHER_MANIFESTS = frozenset(
    {
        ".gitlab-ci.yml", "compose.yml", "compose.yaml", "Cargo.toml", "composer.json",
        "deno.json", "deno.jsonc", ".yarnrc.yml", "pnpm-workspace.yaml",
        "azure-pipelines.yml", "azure-pipelines.yaml",
    }
)  # fmt: skip
CI_DIRECTORIES = (".github/", ".circleci/", ".gitlab/")  # at the repository root
TEST_DIRECTORIES = frozenset({"test", "tests"})  # compared case-insensitively
LISTED_PATHS = 5  # paths named in a check's detail
MAX_TREE_FILES = 5000  # work-tree .py files read (more: the tree is incomplete)
MAX_FILE_BYTES = 256 * 1024
MAX_TREE_BYTES = 64 * 1024 * 1024  # total read (more: the tree is incomplete)
MAX_VISITED = 10_000  # files the import walk follows
MAX_MODULE_PARTS = 64  # a longer dotted name is not followed
IMPORT_ROOTS = ("", "src", "lib")  # under the repository root and under each ancestor directory


def is_python(path: str) -> bool:
    """A Python source file as the interpreter imports it (case-sensitive suffix); the tree
    reader and the classification use the same test."""
    return PurePosixPath(path).suffix in PYTHON_SUFFIXES


def _unsupported_manifest(path: str, name: str) -> bool:
    return (
        path.startswith(CI_DIRECTORIES)
        or name.startswith(".babelrc")
        or name in NODE_MANIFESTS
        or name in OTHER_MANIFESTS
        or (name.startswith(("tsconfig", "jsconfig")) and name.endswith(".json"))
        or (name.startswith("docker-compose") and name.endswith((".yml", ".yaml")))
    )


def classify(path: str, collected: frozenset[str] = frozenset()) -> PathKind:
    """collected: the files the run's test commands collected (a test-named file outside a
    test directory is a test only when the run collected it)."""
    p = PurePosixPath(path)
    name, suffix = p.name, p.suffix
    if _unsupported_manifest(path, name):
        return "unsupported"
    if name == "conftest.py":
        return "test"
    if is_test_file(path) and (_in_test_directory(path) or path in collected):
        return "test"
    if is_python(path):
        return "python"
    exempt = suffix.lower() in EXEMPT_SUFFIXES
    if exempt or name in EXEMPT_NAMES or (name.startswith("requirements") and suffix == ".in"):
        return "exempt"
    return "unsupported"


@dataclass(frozen=True)
class Tree:
    """The work tree's Python files (path -> content); complete: every one could be read."""

    files: Mapping[str, bytes]
    complete: bool


@dataclass(frozen=True)
class Evidence:
    tree: Tree
    passed_test_files: frozenset[str]  # test files with a PASSED test in verified evidence
    collected_test_files: frozenset[str] = frozenset()  # files the test commands collected


def _paths(
    changes: Sequence[FileChange], kind: PathKind, collected: frozenset[str] = frozenset()
) -> list[str]:
    return sorted({c.path for c in changes if classify(c.path, collected) == kind})


def needs_tree(changes: Sequence[FileChange]) -> bool:
    """Whether the check reads the work tree: a Python source change and nothing unsupported."""
    return bool(_paths(changes, "python")) and not _paths(changes, "unsupported")


def _listed(paths: Sequence[str]) -> str:
    more = len(paths) - LISTED_PATHS
    return ", ".join(paths[:LISTED_PATHS]) + (f" (+{more} more)" if more > 0 else "")


def _record(status: CheckStatus, detail: str | None, code: str | None = None) -> CheckRecord:
    return CheckRecord(
        kind=CheckKind.SOURCE_COVERAGE, status=status, detail=detail, reason_code=code
    )


def evaluate(changes: Sequence[FileChange], evidence: Evidence | None) -> CheckRecord:
    """The check. evidence None: the required tests did not pass (or did not run), so the Python
    linkage is not evaluated (SKIPPED); unsupported technology is BLOCKED either way."""
    unsupported = _paths(changes, "unsupported")
    if unsupported:
        code = ReasonCode.UNSUPPORTED_SOURCE_TECHNOLOGY.value
        return _record(
            CheckStatus.BLOCKED, f"cannot be validated here: {_listed(unsupported)}", code
        )
    collected = evidence.collected_test_files if evidence else frozenset()
    sources = [c for c in changes if classify(c.path, collected) == "python"]
    if not sources:
        return _record(CheckStatus.PASSED, None)
    if evidence is None:
        return _record(CheckStatus.SKIPPED, "not evaluated: the required tests did not pass")
    deleted = {c.path for c in sources if c.op is ChangeOp.DELETE}
    present = {c.path for c in sources if c.op is not ChangeOp.DELETE}
    # a test file or conftest the change writes links only through imports it really uses
    strict = frozenset(
        c.path
        for c in changes
        if c.op is not ChangeOp.DELETE
        and (
            classify(c.path, collected) == "test"
            or c.path in _package_inits(evidence.passed_test_files)
        )
    )
    reached = reachable(evidence.tree, evidence.passed_test_files, strict)
    unvalidated = sorted(present - reached)
    unvalidated += sorted(_still_imported(evidence.tree, deleted))
    if unvalidated:
        code = ReasonCode.SOURCE_CHANGE_UNVALIDATED.value
        detail = f"no passing test imports: {_listed(unvalidated)}"
        return _record(
            CheckStatus.BLOCKED, detail + _why(unvalidated, evidence.tree, reached), code
        )
    return _record(CheckStatus.PASSED, None)


def _computed_import(tree: Tree, paths: Iterable[str]) -> bool:
    for path in sorted(paths):
        parsed = _parse(path, tree.files[path])
        if parsed is not None and references(parsed, runs=False).computed:
            return True
    return False


def _why(unvalidated: Sequence[str], tree: Tree, reached: set[str]) -> str:
    """A short hint for the BLOCKED detail; it changes no decision."""
    hints = []
    if any("migrations" in PurePosixPath(p).parts[:-1] for p in unvalidated):
        hints.append('a test can load a migration with importlib.import_module("...")')
    if any(PurePosixPath(p).name == "setup.py" for p in unvalidated):
        hints.append("no command here builds the package, so setup.py is not validated")
    if _computed_import(tree, reached):
        hints.append("computed dynamic import names are not followed")
    return f" ({'; '.join(hints)})" if hints else ""


# ----- static imports ----------------------------------------------------------------------


def _join(*parts: str) -> str:
    return "/".join(p for p in parts if p)


def _ancestors(directory: str) -> list[str]:
    """directory and every ancestor up to the repository root ("")."""
    parts = PurePosixPath(directory).parts if directory not in ("", ".") else ()
    return ["/".join(parts[:i]) for i in range(len(parts), -1, -1)]


def _module(base: str, dotted: str) -> set[str]:
    """Files importing `dotted` under `base` can execute: each package's __init__.py and the
    module itself (as a file or a package)."""
    names = [n for n in dotted.split(".") if n]
    found: set[str] = set()
    if len(names) > MAX_MODULE_PARTS:  # hostile input: one path per prefix is quadratic
        return found
    for i in range(1, len(names) + 1):
        found.add(_join(base, *names[:i], "__init__.py"))
    if names:
        found.add(_join(base, *names[:-1], names[-1] + ".py"))
    return found


def _imports(tree: ast.AST) -> list[ast.Import | ast.ImportFrom]:
    """Every import statement, anywhere, except in the body of an `if TYPE_CHECKING:`."""
    return [n for n, _ in walk(tree) if isinstance(n, ast.Import | ast.ImportFrom)]


def _parse(path: str, content: bytes) -> ast.Module | None:
    try:
        return ast.parse(content, filename=path)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None


def import_targets(
    path: str, content: bytes, *, used_only: bool = False, runs: bool = False
) -> set[str] | None:
    """The repository paths an import (or a literal load, see execution_references) in `path` can
    resolve to, whether or not they exist; None when the file cannot be parsed (it is not
    followed). used_only: an import counts only when the name it binds is read elsewhere in the
    file (a star import never counts). runs: a test-side file, whose runpy and subprocess calls
    count too."""
    tree = _parse(path, content)
    if tree is None:
        return None
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} if used_only else set()

    def counts(bound: str) -> bool:
        return not used_only or (bound != "*" and bound in used)

    directory = str(PurePosixPath(path).parent)
    directory = "" if directory == "." else directory
    ancestors = _ancestors(directory)
    roots = {_join(a, r) for a in ancestors for r in IMPORT_ROOTS}
    targets: set[str] = set()
    for node in _imports(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if counts(alias.asname or alias.name.split(".")[0]):
                    for root in roots:
                        targets |= _module(root, alias.name)
            continue
        aliases = [a for a in node.names if counts(a.asname or a.name)]
        if not aliases:
            continue
        if node.level:
            if node.level - 1 >= len(ancestors):
                continue  # beyond the repository root
            bases = [ancestors[node.level - 1]]
            targets.add(_join(bases[0], "__init__.py"))
        else:
            bases = sorted(roots)
        module = node.module or ""
        for base in bases:
            targets |= _module(base, module)
            for alias in aliases:
                if alias.name != "*":
                    targets |= _module(base, f"{module}.{alias.name}" if module else alias.name)
    found = references(tree, runs=runs, used_only=used_only)
    for module in found.modules:
        for root in roots:
            targets |= _module(root, module)
    for script in found.files:
        targets |= {_join(a, script) for a in ancestors}
    return targets


def _test_side(path: str, test_files: frozenset[str] = frozenset()) -> bool:
    """A file whose process launches are test evidence: a test, a conftest or a test helper."""
    return (
        path in test_files or PurePosixPath(path).name == "conftest.py" or _in_test_directory(path)
    )


def _beside(test_files: Iterable[str], name: str) -> set[str]:
    """`name` in the directory of each test file and in every ancestor of it."""
    found: set[str] = set()
    for test in test_files:
        parent = str(PurePosixPath(test).parent)
        found |= {_join(d, name) for d in _ancestors("" if parent == "." else parent)}
    return found


def _in_test_directory(path: str) -> bool:
    return bool(TEST_DIRECTORIES & {part.casefold() for part in PurePosixPath(path).parts[:-1]})


def _package_inits(test_files: Iterable[str]) -> set[str]:
    """The test packages' __init__.py files pytest imports implicitly with a test file. A
    production package's __init__.py is covered only through a real import."""
    return {p for p in _beside(test_files, "__init__.py") if _in_test_directory(p)}


def reachable(
    tree: Tree, test_files: Iterable[str], strict: frozenset[str] = frozenset()
) -> set[str]:
    """Every work-tree file the passed test files import, transitively (bounded walk). In a
    `strict` file (a test file or conftest the change writes) only used imports count."""
    tests = sorted(test_files)
    passed = frozenset(tests)
    implicit = _beside(tests, "conftest.py") | _package_inits(tests)
    queue: deque[str] = deque([*tests, *sorted(implicit)])
    seen: set[str] = set()
    while queue and len(seen) < MAX_VISITED:
        path = queue.popleft()
        if path in seen or path not in tree.files:
            continue
        seen.add(path)
        targets = import_targets(
            path, tree.files[path], used_only=path in strict, runs=_test_side(path, passed)
        )
        if targets:
            queue.extend(sorted(t for t in targets if t in tree.files and t not in seen))
    return seen


def _still_imported(tree: Tree, deleted: set[str]) -> set[str]:
    """Deleted modules some remaining .py file may still import (all of them when the tree could
    not be read completely: nothing proves the absence of an importer)."""
    if not deleted:
        return set()
    if not tree.complete:
        return set(deleted)
    dangling: set[str] = set()
    for path, content in tree.files.items():
        targets = import_targets(path, content, runs=_test_side(path)) or set()
        dangling |= deleted & targets
    return dangling
