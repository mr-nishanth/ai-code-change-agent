"""What a Python file loads or runs by a literal name, beyond its import statements, for the
source-coverage check. Static and bounded (ast, never executed): a computed name, a project's own
loader or a framework's string setting is not followed.

Any file: `importlib.import_module("a.b")` and `__import__("a.b")`, which are imports.
Test-side files only (they act as evidence only when a test runs them):
`runpy.run_module`/`run_path`, `spec_from_file_location` of a file the same file executes, and
a subprocess of this interpreter (`-m module` or a script path) whose failure fails the test
(`check=True`, `check_call`, `check_output`, `check_returncode()` or `assert ... == 0` on its
return code). Not `pytest.importorskip`: its skip hides a module that does not load.
"""

import ast
from collections.abc import Iterator
from dataclasses import dataclass, field

_ALWAYS_CHECKED = frozenset({"subprocess.check_call", "subprocess.check_output"})
_SUBPROCESS = _ALWAYS_CHECKED | {"subprocess.run", "subprocess.call"}
_INTERPRETERS = frozenset({"python", "python3"})
_NOT_PASSING = frozenset({"skip", "skipif", "xfail", "skipIf", "skipUnless", "expectedFailure"})


@dataclass
class References:
    modules: set[str] = field(default_factory=set)  # dotted names, resolved like imports
    files: set[str] = field(default_factory=set)  # relative .py paths
    computed: bool = False  # an import_module/__import__ whose name is not a literal


def _type_checking(test: ast.expr) -> bool:
    """`if TYPE_CHECKING:` / `if typing.TYPE_CHECKING:`: never true at run time."""
    if isinstance(test, ast.Name):
        return test.id == "TYPE_CHECKING"
    return isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"


def walk(tree: ast.AST) -> Iterator[tuple[ast.AST, ast.AST | None]]:
    """Every (node, parent), except the body of an `if TYPE_CHECKING:`."""
    stack: list[tuple[ast.AST, ast.AST | None]] = [(tree, None)]
    while stack:
        node, parent = stack.pop()
        yield node, parent
        if isinstance(node, ast.If) and _type_checking(node.test):
            stack.extend((child, node) for child in node.orelse)
            continue
        stack.extend((child, node) for child in ast.iter_child_nodes(node))


def _may_not_pass(node: ast.AST) -> bool:
    """A definition marked skip, skipif or xfail: a passing file does not show it ran."""
    if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
        return False
    for mark in node.decorator_list:
        target = mark.func if isinstance(mark, ast.Call) else mark
        name = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", "")
        if name in _NOT_PASSING:
            return True
    return False


_EXPECTS_FAILURE = frozenset({"raises", "assertRaises", "assertRaisesRegex", "suppress"})


def _hides_failure(node: ast.AST, aliases: dict[str, str]) -> list[ast.stmt]:
    """The statements under `node` whose failure would not fail the test: the body of a
    `pytest.raises`/`suppress` block or of a `try` that has an `except`."""
    if isinstance(node, ast.Try | ast.TryStar):
        return node.body if node.handlers else []
    if isinstance(node, ast.With | ast.AsyncWith):
        for item in node.items:
            if isinstance(item.context_expr, ast.Call):
                func = item.context_expr.func
                # an import alias by what it names; self.assertRaises by its attribute
                full = _dotted(func, aliases) or getattr(func, "attr", getattr(func, "id", ""))
                if full.rsplit(".", 1)[-1] in _EXPECTS_FAILURE:
                    return node.body
    return []


def _ignored(nodes: list[tuple[ast.AST, ast.AST | None]], aliases: dict[str, str]) -> set[int]:
    """Nodes that are no evidence: skipped definitions and code whose failure is hidden."""
    found: set[int] = set()
    for node, _ in nodes:
        stack: list[ast.AST] = [node] if _may_not_pass(node) else [*_hides_failure(node, aliases)]
        while stack:
            inner = stack.pop()
            if id(inner) not in found:
                found.add(id(inner))
                stack.extend(ast.iter_child_nodes(inner))
    return found


def _aliases(nodes: list[tuple[ast.AST, ast.AST | None]]) -> dict[str, str]:
    """Local name -> the dotted name an import statement binds it to."""
    found: dict[str, str] = {}
    for node, _ in nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                head = alias.name.split(".")[0]
                found[alias.asname or head] = alias.name if alias.asname else head
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
            for alias in node.names:
                found[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return found


def _dotted(node: ast.expr, aliases: dict[str, str]) -> str:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return ""
    # an unimported name stays itself only for the builtin __import__
    root = aliases.get(node.id, node.id if node.id == "__import__" else "")
    return ".".join([root, *reversed(parts)]) if root else ""


def _literal(node: ast.expr | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _module_name(node: ast.expr | None) -> str | None:
    name = _literal(node)
    if name is None or not all(
        part.isidentifier() or part[:1].isdigit() for part in name.split(".")
    ):
        return None  # relative, empty or not a module name
    return name


def _script_path(node: ast.expr | None) -> str | None:
    path = _literal(node)
    if path is None or not path.endswith(".py") or path.startswith("/"):
        return None
    parts = [p for p in path.split("/") if p not in ("", ".")]
    return None if ".." in parts else "/".join(parts)


def _argument(call: ast.Call, position: int, keyword: str) -> ast.expr | None:
    if len(call.args) > position:
        return call.args[position]
    return next((k.value for k in call.keywords if k.arg == keyword), None)


def _result_used(parent: ast.AST | None, read: set[str]) -> bool:
    if isinstance(parent, ast.Expr):
        return False
    if isinstance(parent, ast.Assign | ast.AnnAssign):
        targets = parent.targets if isinstance(parent, ast.Assign) else [parent.target]
        names = [t.id for t in targets if isinstance(t, ast.Name)]
        return len(names) != len(targets) or any(n in read for n in names)
    return True


Subjects = tuple[set[int], set[str]]  # asserted nodes (by id) and asserted names


def _success_subjects(scope: ast.AST, name: str, ignored: set[int]) -> Subjects:
    """What `scope` asserts a zero return code of, for subprocess.run or subprocess.call."""
    subjects: list[ast.expr] = []
    for node in ast.walk(scope):
        if id(node) in ignored:
            continue
        if isinstance(node, ast.Assert):
            test = node.test
            if not (isinstance(test, ast.Compare) and len(test.ops) == 1):
                continue
            zero = test.comparators[0]
            if not (isinstance(test.ops[0], ast.Eq) and isinstance(zero, ast.Constant)):
                continue
            if zero.value != 0:
                continue
            if name == "subprocess.call":
                subjects.append(test.left)
            elif isinstance(test.left, ast.Attribute) and test.left.attr == "returncode":
                subjects.append(test.left.value)
        elif (
            name == "subprocess.run"
            and isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "check_returncode"
        ):
            subjects.append(node.func.value)
    return {id(s) for s in subjects}, {s.id for s in subjects if isinstance(s, ast.Name)}


def _checked(
    call: ast.Call,
    name: str,
    parents: dict[int, ast.AST],
    seen: dict[tuple[int, str], Subjects],
    ignored: set[int],
) -> bool:
    """A failure of this call fails the test: `check_call`, `check_output`, `check=True`, or
    the same function (or the module) asserts its return code is zero."""
    if name in _ALWAYS_CHECKED or any(
        k.arg == "check" and isinstance(k.value, ast.Constant) and k.value.value is True
        for k in call.keywords
    ):
        return True
    scope: ast.AST = call
    while id(scope) in parents and not isinstance(scope, ast.FunctionDef | ast.AsyncFunctionDef):
        scope = parents[id(scope)]
    key = (id(scope), name)
    if key not in seen:  # one walk per scope, whatever the number of calls in it
        seen[key] = _success_subjects(scope, name, ignored)
    nodes, names = seen[key]
    holder = parents.get(id(call))
    targets = holder.targets if isinstance(holder, ast.Assign) else []
    return id(call) in nodes or any(isinstance(t, ast.Name) and t.id in names for t in targets)


def _subprocess(call: ast.Call, aliases: dict[str, str], found: References) -> None:
    command = _argument(call, 0, "args")
    if not isinstance(command, ast.List | ast.Tuple):
        return
    words = command.elts
    if len(words) < 2:
        return
    if _dotted(words[0], aliases) != "sys.executable" and _literal(words[0]) not in _INTERPRETERS:
        return
    if _literal(words[1]) == "-m":
        module = _module_name(words[2]) if len(words) > 2 else None
        if module:
            found.modules |= {module, f"{module}.__main__"}
        return
    script = _script_path(words[1])
    if script and not any(k.arg == "cwd" for k in call.keywords):
        found.files.add(script)


def references(tree: ast.AST, *, runs: bool, used_only: bool = False) -> References:
    """runs: a test-side file. used_only: what a load returns must be used (a test file the
    change writes)."""
    nodes = list(walk(tree))
    aliases = _aliases(nodes)
    read = {n.id for n, _ in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    executes_spec = any(isinstance(n, ast.Attribute) and n.attr == "exec_module" for n, _ in nodes)
    ignored = _ignored(nodes, aliases)
    seen: dict[tuple[int, str], Subjects] = {}
    parents = {id(n): p for n, p in nodes if p is not None}
    found = References()
    for node, parent in nodes:
        if not isinstance(node, ast.Call) or id(node) in ignored:
            continue
        name = _dotted(node.func, aliases)
        used = _result_used(parent, read)
        if name in ("importlib.import_module", "__import__"):
            module = _module_name(_argument(node, 0, "name"))
            if module is None:
                found.computed = True
            elif used or not used_only:
                found.modules.add(module)
        elif not runs or (used_only and not used):
            continue
        elif name == "runpy.run_module":
            module = _module_name(_argument(node, 0, "mod_name"))
            if module:
                found.modules |= {module, f"{module}.__main__"}
        elif name == "runpy.run_path":
            script = _script_path(_argument(node, 0, "path_name"))
            if script:
                found.files.add(script)
        elif name == "importlib.util.spec_from_file_location" and executes_spec:
            script = _script_path(_argument(node, 1, "location"))
            if script:
                found.files.add(script)
        elif name in _SUBPROCESS and _checked(node, name, parents, seen, ignored):
            _subprocess(node, aliases, found)
    return found
