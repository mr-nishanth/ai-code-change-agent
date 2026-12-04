"""Bounded, read-only inventory of a repository's manifests, lockfiles, project roots, python
version declarations and test configuration.

The inventory is informational: it never selects or provisions anything, and being listed is not
execution support. Repository content is untrusted. Nothing is executed or imported, no symlink is
followed, the walk and the parsed bytes are limited, and only repository-relative paths, fixed
codes and narrowly shaped values (versions, test paths and patterns, plugin names) are kept, so
the stored result holds nothing that looks like a secret. Problems become warnings; scanning never
raises.
"""

import ast
import configparser
import json
import re
import shlex
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, replace
from typing import Any, ClassVar, Literal, Protocol

from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.utils import canonicalize_name

from ai_code_change_agent.domain.dependencies.paths import (
    MAX_MANIFEST_BYTES,
    MAX_RELPATH_LENGTH,
    REQUIREMENTS_DEV_FILES,
    REQUIREMENTS_DIR_RUNTIME_FILES,
    REQUIREMENTS_RUNTIME_FILES,
    toml_keys_too_deep,
    validate_manifest_relpath,
)
from ai_code_change_agent.domain.dependencies.policy import (
    MAX_MANIFEST_REQUEST_LENGTH,
    DependencyFailureCode,
    DependencyPolicyError,
    TargetEnvironment,
)

MAX_INVENTORY_DEPTH = 6
MAX_INVENTORY_ENTRIES = 5000
MAX_INVENTORY_MANIFESTS = 200  # also the limit of test configurations and python declarations
MAX_INVENTORY_BYTES = 5_242_880  # parsed bytes; separate from the selector's budget
MAX_INVENTORY_EXCLUSIONS = 50
MAX_INVENTORY_NOTICES = 200  # warnings and conflicts
MAX_INVENTORY_VALUES = 20  # testpaths, python_files, plugins and references of one record

EXCLUDED_DIRECTORIES = frozenset(
    {
        ".git",
        ".hg",
        ".venv",
        "venv",
        "env",
        "node_modules",
        "build",
        "dist",
        "__pycache__",
        ".tox",
        ".nox",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        "site-packages",
        ".eggs",
    }
)

EntryKind = Literal["file", "directory", "symlink", "other"]
ManifestType = Literal[
    "pyproject",
    "requirements",
    "setup_py",
    "setup_cfg",
    "pipfile",
    "pipfile_lock",
    "uv_lock",
    "poetry_lock",
    "pdm_lock",
    "environment_yml",
    "python_version",
    "package_json",
]
PackageManager = Literal[
    "uv", "poetry", "pipenv", "pdm", "pip", "setuptools", "conda", "npm", "unknown"
]
Confidence = Literal["high", "low"]
ExecutionSupport = Literal[
    "supported", "unsupported", "not_a_dependency_source", "not_provisioned_nested"
]
PythonStatus = Literal["compatible", "unsupported", "malformed", "unknown"]
Scope = Literal["root", "nested"]
TestConfigKind = Literal[
    "pytest.ini",
    ".pytest.ini",
    "pytest.toml",
    ".pytest.toml",
    "pyproject",
    "tox.ini",
    "setup.cfg",
    "conftest",
]

_MANIFEST_NAMES: Mapping[str, ManifestType] = {
    "pyproject.toml": "pyproject",
    "setup.py": "setup_py",
    "setup.cfg": "setup_cfg",
    "Pipfile": "pipfile",
    "Pipfile.lock": "pipfile_lock",
    "uv.lock": "uv_lock",
    "poetry.lock": "poetry_lock",
    "pdm.lock": "pdm_lock",
    "environment.yml": "environment_yml",
    "environment.yaml": "environment_yml",
    ".python-version": "python_version",
    "package.json": "package_json",
}
_FIXED_MANAGERS: Mapping[ManifestType, PackageManager] = {
    "requirements": "pip",
    "setup_py": "setuptools",
    "setup_cfg": "setuptools",
    "pipfile": "pipenv",
    "pipfile_lock": "pipenv",
    "uv_lock": "uv",
    "poetry_lock": "poetry",
    "pdm_lock": "pdm",
    "environment_yml": "conda",
    "python_version": "unknown",
    "package_json": "npm",
}
_LOCK_TYPES: frozenset[ManifestType] = frozenset(
    {"uv_lock", "poetry_lock", "pdm_lock", "pipfile_lock"}
)
_NOT_A_PROJECT: frozenset[ManifestType] = frozenset({"python_version", "package_json"})
_TEST_INI_NAMES: Mapping[str, TestConfigKind] = {
    "pytest.ini": "pytest.ini",
    ".pytest.ini": ".pytest.ini",
    "pytest.toml": "pytest.toml",
    ".pytest.toml": ".pytest.toml",
}
_CONFIG_NAMES = frozenset({*_TEST_INI_NAMES, "tox.ini", "conftest.py"})
# where the platform itself looks for plugins a repository loads (execution/docker/pytest_env.py)
_SCANNED_CONFTESTS = frozenset({"conftest.py", "tests/conftest.py"})
_ROOT_REQUIREMENTS = frozenset(
    (*REQUIREMENTS_RUNTIME_FILES, *REQUIREMENTS_DIR_RUNTIME_FILES, *REQUIREMENTS_DEV_FILES)
)
# looked up by name when the root listing is cut short
_ROOT_PROBES = tuple(
    sorted({*_MANIFEST_NAMES, *_ROOT_REQUIREMENTS, *_TEST_INI_NAMES, "tox.ini", "conftest.py"})
)
_TRUNCATIONS = frozenset(
    {"scan_truncated_entries", "scan_truncated_depth", "manifest_limit_reached"}
)
_DEV_WORDS = frozenset(
    {
        "dev",
        "develop",
        "development",
        "test",
        "tests",
        "testing",
        "lint",
        "typing",
        "typecheck",
        "check",
        "qa",
        "ci",
        "docs",
        "doc",
    }
)

_REQUIREMENTS_NAME_RE = re.compile(r"(?:requirements.*|(?:test|dev)-requirements)\.txt")
_TEST_FILE_RE = re.compile(r"(?:test_.*|.*_test)\.py")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
# Anything a secret scanner could match: assignments, URLs and well-known token shapes. A string
# like this is omitted rather than stored.
_UNSTORABLE_RE = re.compile(
    r"[=:\"\\\x00-\x1f\x7f]|-----|(?:AKIA|ASIA|AIDA|AROA)[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9_.-]{30}"
    r"|github_pat_|sk-ant-|sk-[A-Za-z0-9]{24}|xox[abprs]-|eyJ[A-Za-z0-9_-]{10}"
)
_TEST_VALUE_RE = re.compile(r"[\w.\-/*?\[\]!]{1,100}")
_PLUGIN_RE = re.compile(r"[A-Za-z_][\w.\-]{0,99}")
_VERSION_CLAUSE = (
    r"(?:(?:~=|===|==|!=|<=|>=|<|>|\^|~)\s*)?v?\d{1,4}(?:\.(?:\d{1,10}|\*|x))*"
    r"(?:(?:a|b|rc|\.post|\.dev|-dev|t)\d{0,6})?"
)
_VERSION_TEXT_RE = re.compile(
    rf"\*|{_VERSION_CLAUSE}(?:\s*(?:,|\|\|?)\s*{_VERSION_CLAUSE})*\s*,?"
    r"|(?:pypy|cpython-)\d{1,2}(?:\.\d{1,4})*(?:-\d{1,3}(?:\.\d{1,3})*)?"
)
_PIN_RE = re.compile(
    r"(\d{1,4})(?:\.(\d{1,4}))?(?:\.(\d{1,4}))?((?:a|b|rc)\d{1,4}|t|-dev|\.x|\.\*)?"
)
_LONG_BLANKS_RE = re.compile(r"(?<=\S)[^\S\r\n]{64,}")
_MAX_VERSION_TEXT = 100
_MAX_OPTION_LINE = 1024
_MAX_ADDOPTS = 10_000


@dataclass(frozen=True)
class DirEntry:
    name: str
    kind: EntryKind
    size: int = 0


class InventoryReader(Protocol):
    def exists_regular(self, relpath: str) -> bool: ...
    def list_dir(self, relpath: str, limit: int) -> tuple[list[DirEntry], bool]: ...
    def read_bytes(self, relpath: str) -> bytes: ...


@dataclass(frozen=True)
class ManifestRecord:
    path: str
    type: ManifestType
    project_root: str
    package_manager: PackageManager
    language: str
    declares_dependencies: bool = False
    declares_optional_or_dev: bool = False
    declares_build_system: bool = False
    declares_tool_config: bool = False
    parseable: bool = True
    confidence: Confidence = "high"
    execution_support: ExecutionSupport = "not_a_dependency_source"
    warnings: tuple[str, ...] = ()
    references: tuple[str, ...] = ()  # in-repository `-r`/`-c` targets of a requirements file


@dataclass(frozen=True)
class LockfileRecord:
    path: str
    project_root: str
    format: ManifestType
    package_manager: PackageManager
    installer_supported: bool
    has_hashes: bool
    manifest_relation_verified: bool


@dataclass(frozen=True)
class PythonDeclaration:
    root: str
    source: str
    text: str | None  # as declared; None when absent or not shaped like a version
    status: PythonStatus  # against the execution image's python
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class TestConfigRecord:
    __test__: ClassVar[bool] = False  # not a test class

    path: str
    scope: Scope
    root: str
    framework: str
    kind: TestConfigKind
    parseable: bool = True
    testpaths: tuple[str, ...] = ()
    python_files: tuple[str, ...] = ()
    plugins: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, order=True)
class InventoryNotice:
    code: str
    root: str = "."


@dataclass(frozen=True)
class ExcludedPath:
    path: str
    reason: str


@dataclass(frozen=True)
class RepositoryInventory:
    manifests: tuple[ManifestRecord, ...] = ()
    lockfiles: tuple[LockfileRecord, ...] = ()
    python_declarations: tuple[PythonDeclaration, ...] = ()
    test_configs: tuple[TestConfigRecord, ...] = ()
    excluded: tuple[ExcludedPath, ...] = ()
    warnings: tuple[InventoryNotice, ...] = ()
    conflicts: tuple[InventoryNotice, ...] = ()
    entries_visited: int = 0


def failed_inventory() -> RepositoryInventory:
    return RepositoryInventory(warnings=(InventoryNotice("inventory_failed"),))


_STORED_RECORD_CAPS = (100, 50, 25, 10, 5, 0)


def compact_inventory(inventory: RepositoryInventory, max_chars: int) -> RepositoryInventory:
    """`inventory` small enough to store: while its JSON is longer than `max_chars`, every list
    is cut to fewer records (the shallowest paths are kept) and the cut is recorded."""

    def head[T](records: tuple[T, ...], cap: int) -> tuple[T, ...]:
        def depth(record: T) -> tuple[int, str]:
            path = getattr(record, "path", None) or getattr(record, "source", None)
            text = str(path or getattr(record, "root", ""))
            return text.count("/"), text

        kept = set(sorted(records, key=depth)[:cap])
        return tuple(r for r in records if r in kept)

    compacted = inventory
    for cap in _STORED_RECORD_CAPS:
        if len(json.dumps(asdict(compacted), separators=(",", ":"))) <= max_chars:
            break
        notice = InventoryNotice("inventory_truncated_for_storage")
        compacted = RepositoryInventory(
            manifests=head(inventory.manifests, cap),
            lockfiles=head(inventory.lockfiles, cap),
            python_declarations=head(inventory.python_declarations, cap),
            test_configs=head(inventory.test_configs, cap),
            excluded=head(inventory.excluded, cap),
            warnings=tuple(sorted({notice, *head(inventory.warnings, cap)})),
            conflicts=head(inventory.conflicts, cap),
            entries_visited=inventory.entries_visited,
        )
    return compacted


def scan_repository(reader: InventoryReader, env: TargetEnvironment) -> RepositoryInventory:
    """The inventory of everything ``reader`` can list. Never raises."""
    try:
        return _scan(reader, env)
    except Exception:  # informational only: it must never decide an attempt's outcome
        return failed_inventory()


def _scan(reader: InventoryReader, env: TargetEnvironment) -> RepositoryInventory:
    return _Scanner(reader, env).run()


def storable_path(text: str) -> bool:
    """False for a path that could hold anything resembling a secret: it is omitted."""
    return len(text) <= MAX_RELPATH_LENGTH and _UNSTORABLE_RE.search(text) is None


def _safe_name(name: str) -> bool:
    if name in {"", ".", ".."} or name != name.strip() or "\\" in name or _CONTROL_RE.search(name):
        return False
    try:
        name.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _parent(path: str) -> str:
    return path.rpartition("/")[0] or "."


def _join(root: str, name: str) -> str:
    return name if root == "." else f"{root}/{name}"


def _manifest_type(path: str) -> ManifestType | None:
    parts = path.split("/")
    name = parts[-1]
    if name in _MANIFEST_NAMES:
        return _MANIFEST_NAMES[name]
    in_directory = len(parts) > 1 and parts[-2] == "requirements" and name.endswith(".txt")
    if in_directory or _REQUIREMENTS_NAME_RE.fullmatch(name):
        return "requirements"
    return None


def _manifest_root(path: str, kind: ManifestType) -> str:
    root = _parent(path)
    if kind == "requirements" and root.rpartition("/")[2] == "requirements":
        return _parent(root)
    return root


def _table(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _load_toml(text: str) -> dict[str, Any] | None:
    if toml_keys_too_deep(text):
        return None
    try:
        return tomllib.loads(text)
    except (ValueError, RecursionError):
        return None


def _load_json(text: str) -> dict[str, Any] | None:
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        return None
    return data if isinstance(data, dict) else None


def load_ini(text: str) -> configparser.ConfigParser | None:
    # configparser backtracks quadratically over a long run of blanks inside a line
    text = _LONG_BLANKS_RE.sub(" ", text)
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read_string(text)
    except (configparser.Error, ValueError, RecursionError):
        return None
    return parser


def setup_cfg_declares_dependencies(parser: configparser.ConfigParser) -> bool:
    """Whether a setup.cfg describes a distribution; otherwise it is only tool configuration."""
    return (
        parser.has_option("options", "install_requires")
        or parser.has_option("options", "extras_require")
        or parser.has_section("options.extras_require")
        or parser.has_section("metadata")
    )


def _requirement_names(values: object) -> set[str]:
    """Canonical names of the parseable requirement strings in ``values`` (kept in memory only)."""
    names: set[str] = set()
    if isinstance(values, list):
        for value in values:
            if isinstance(value, str) and len(value) <= MAX_MANIFEST_REQUEST_LENGTH:
                try:
                    names.add(str(canonicalize_name(Requirement(value.strip()).name)))
                except InvalidRequirement:
                    continue
    return names


@dataclass(frozen=True)
class _Facts:
    declares_dependencies: bool = False
    declares_optional_or_dev: bool = False
    declares_build_system: bool = False
    declares_tool_config: bool = False
    source: bool = False  # declares or pins dependencies in this format
    supported: bool = False  # a format the platform can provision from at the repository root
    parseable: bool = True
    confidence: Confidence = "high"
    manager: PackageManager | None = None
    warnings: tuple[str, ...] = ()
    references: tuple[str, ...] = ()


class _Scanner:
    def __init__(self, reader: InventoryReader, env: TargetEnvironment) -> None:
        self._reader = reader
        self._env = env
        self._files: dict[str, int] = {}  # path -> size, in walk (breadth first) order
        self._visited = 0
        self._bytes = 0
        self._cache: dict[str, tuple[str | None, str | None]] = {}
        # each file is parsed once, also when it is both a manifest and test configuration
        self._tomls: dict[str, dict[str, Any] | None] = {}
        self._inis: dict[str, configparser.ConfigParser | None] = {}
        self._manifests: list[ManifestRecord] = []
        self._locks: dict[str, tuple[bool, frozenset[str]]] = {}  # path -> (hashes, packages)
        self._declarations: list[PythonDeclaration] = []
        self._configs: list[TestConfigRecord] = []
        self._excluded: list[ExcludedPath] = []
        self._warnings: set[InventoryNotice] = set()
        self._conflicts: set[InventoryNotice] = set()
        self._declared: dict[str, set[str]] = {}  # project root -> declared distribution names
        # project root -> what its pyproject.toml / Pipfile show, for lockfile relations
        self._project_names: dict[str, str] = {}
        self._manager_evidence: set[tuple[str, PackageManager]] = set()
        self._roots: set[str] = set()

    def run(self) -> RepositoryInventory:
        self._walk()
        for path in self._files:
            kind = _manifest_type(path)
            if kind is not None and kind not in _NOT_A_PROJECT:
                self._roots.add(_manifest_root(path, kind))
            if path.rpartition("/")[2] in _TEST_INI_NAMES:
                self._roots.add(_parent(path))
        for path in self._files:
            kind = _manifest_type(path)
            if kind is not None:
                self._manifest(path, kind)
            self._test_config(path)
        lockfiles = self._lockfile_records()
        self._python_conflicts()
        self._finish_test_configs()
        self._project_conflicts()
        if len(self._conflicts) > MAX_INVENTORY_NOTICES:
            self._warn("notice_list_truncated")
        return RepositoryInventory(
            manifests=tuple(sorted(self._manifests, key=lambda r: r.path)),
            lockfiles=tuple(sorted(lockfiles, key=lambda r: r.path)),
            python_declarations=tuple(sorted(self._declarations, key=lambda r: (r.root, r.source))),
            test_configs=tuple(sorted(self._configs, key=lambda r: r.path)),
            excluded=tuple(sorted(self._excluded, key=lambda r: r.path)),
            warnings=self._warning_list(),
            conflicts=tuple(sorted(self._conflicts)[:MAX_INVENTORY_NOTICES]),
            entries_visited=self._visited,
        )

    def _warning_list(self) -> tuple[InventoryNotice, ...]:
        ordered = sorted(self._warnings)
        if len(ordered) > MAX_INVENTORY_NOTICES:
            truncated = InventoryNotice("notice_list_truncated")
            ordered = sorted({truncated, *ordered[:MAX_INVENTORY_NOTICES]})
        return tuple(ordered)

    def _warn(self, code: str, root: str = ".") -> None:
        self._warnings.add(InventoryNotice(code, root))

    def _exclude(self, path: str, reason: str) -> None:
        if not storable_path(path):
            self._warn("unstorable_path_omitted")
        elif len(self._excluded) >= MAX_INVENTORY_EXCLUSIONS:
            self._warn("exclusion_list_truncated")
        else:
            self._excluded.append(ExcludedPath(path, reason))

    # --- walk -------------------------------------------------------------------------------

    def _walk(self) -> None:
        queue: list[str] = [""]
        for directory in queue:  # grows while iterating: breadth first, root files first
            remaining = MAX_INVENTORY_ENTRIES - self._visited
            try:
                entries, more = self._reader.list_dir(directory, remaining)
            except (OSError, DependencyPolicyError):
                if not directory:
                    raise
                self._exclude(directory, "unreadable_directory")
                continue
            self._visited += len(entries)
            for entry in entries:
                path = f"{directory}/{entry.name}" if directory else entry.name
                if not _safe_name(entry.name) or len(path) > MAX_RELPATH_LENGTH:
                    self._warn("unsafe_name_skipped")
                elif entry.name.startswith(".env"):
                    self._exclude(path, "environment_file")  # never read
                elif entry.name == ".git" or (
                    entry.kind == "directory"
                    and (entry.name in EXCLUDED_DIRECTORIES or entry.name.endswith(".egg-info"))
                ):
                    self._exclude(path, "excluded_directory")
                elif entry.kind == "symlink":
                    self._exclude(path, "symlink")  # never followed
                    if path == "requirements" or path in _ROOT_REQUIREMENTS:
                        self._warn("requirements_file_not_regular")
                elif entry.kind == "other":
                    self._exclude(path, "special_file")
                elif entry.kind == "directory":
                    if path.count("/") >= MAX_INVENTORY_DEPTH:
                        self._exclude(path, "max_depth")
                        self._warn("scan_truncated_depth")
                    else:
                        queue.append(path)
                elif storable_path(path):
                    self._files[path] = entry.size
                elif _manifest_type(path) is not None or entry.name in _CONFIG_NAMES:
                    self._warn("unstorable_path_omitted")
            if more:
                self._warn("scan_truncated_entries")
                if not directory:
                    self._probe_root()
                return

    def _probe_root(self) -> None:
        """The root listing was cut short: the root files selection reads are looked up by name."""
        for name in _ROOT_PROBES:
            try:
                found = name not in self._files and self._reader.exists_regular(name)
            except (OSError, DependencyPolicyError):
                continue
            if found:
                self._files[name] = 0  # size unknown: the read itself is size limited

    def _read(self, path: str) -> tuple[str | None, str | None]:
        """(text, None), or (None, why it was not read)."""
        if path not in self._cache:
            self._cache[path] = self._read_once(path)
        return self._cache[path]

    def _read_once(self, path: str) -> tuple[str | None, str | None]:
        size = self._files[path]
        if size > MAX_MANIFEST_BYTES:
            return None, "oversized"
        if self._bytes + size > MAX_INVENTORY_BYTES:
            self._warn("byte_budget_exhausted")
            return None, "not_read_byte_budget"
        try:
            data = self._reader.read_bytes(path)
        except DependencyPolicyError as exc:
            too_large = exc.code == DependencyFailureCode.LIMIT_EXCEEDED
            return None, "oversized" if too_large else "unreadable"
        except OSError:
            return None, "unreadable"
        self._bytes += len(data)
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return None, "invalid_utf8"
        return (None, "binary_content") if "\x00" in text else (text, None)

    # --- manifests ----------------------------------------------------------------------------

    def _manifest(self, path: str, kind: ManifestType) -> None:
        if len(self._manifests) >= MAX_INVENTORY_MANIFESTS:
            self._warn("manifest_limit_reached")
            return
        root = _manifest_root(path, kind)
        facts = _Facts()  # package.json only marks a JavaScript project: it is never read
        if kind != "package_json":
            text, problem = self._read(path)
            facts = (
                self._facts(path, kind, root, text)
                if text is not None
                else _Facts(
                    source=kind not in _NOT_A_PROJECT,
                    parseable=False,
                    confidence="low",
                    warnings=(problem or "unreadable",),
                )
            )
        manager = facts.manager or _FIXED_MANAGERS.get(kind, "unknown")
        support: ExecutionSupport
        if not facts.source:
            support = "not_a_dependency_source"
        elif root != ".":
            support = "not_provisioned_nested"
        else:
            support = "supported" if facts.supported else "unsupported"
        self._manifests.append(
            ManifestRecord(
                path=path,
                type=kind,
                project_root=root,
                package_manager=manager,
                language="javascript" if kind == "package_json" else "python",
                declares_dependencies=facts.declares_dependencies,
                declares_optional_or_dev=facts.declares_optional_or_dev,
                declares_build_system=facts.declares_build_system,
                declares_tool_config=facts.declares_tool_config,
                parseable=facts.parseable,
                confidence=facts.confidence,
                execution_support=support,
                warnings=tuple(sorted(set(facts.warnings))),
                references=facts.references,
            )
        )

    def _facts(self, path: str, kind: ManifestType, root: str, text: str) -> _Facts:
        malformed = _Facts(source=True, parseable=False, confidence="low", warnings=("malformed",))
        declared = self._declared.setdefault(root, set())
        if kind == "requirements":
            return self._requirements(path, root, text)
        if kind in {"pyproject", "pipfile", "uv_lock", "poetry_lock", "pdm_lock"}:
            data = self._toml(path, text)
            if data is None:
                return malformed
            if kind == "pyproject":
                return self._pyproject(path, root, data)
            if kind == "pipfile":
                return self._pipfile(path, root, data)
            return self._toml_lock(path, root, data)
        if kind == "pipfile_lock":
            data = _load_json(text)
            if data is None:
                return malformed
            runtime, develop = _table(data.get("default")), _table(data.get("develop"))
            entries = [*runtime.values(), *develop.values()]
            names = frozenset(str(canonicalize_name(n)) for n in (*runtime, *develop))
            declared.update(names)
            self._locks[path] = (any(_table(e).get("hashes") for e in entries), names)
            return _Facts(bool(runtime), bool(develop), source=True)
        if kind == "setup_cfg":
            parser = self._ini(path, text)
            return malformed if parser is None else self._setup_cfg(path, root, parser)
        if kind == "setup_py":
            return _Facts(  # a program: only its text is looked at, it is never imported or run
                declares_dependencies="install_requires" in text,
                declares_optional_or_dev="extras_require" in text,
                declares_build_system=True,
                source=True,
                confidence="low",
                warnings=("not_statically_evaluated",),
            )
        if kind == "environment_yml":
            return _Facts(
                declares_dependencies=re.search(r"(?m)^dependencies\s*:", text) is not None,
                source=True,
                confidence="low",
                warnings=("not_parsed",),
            )
        if kind == "python_version":
            self._python_version_file(path, root, text)
        return _Facts()

    def _toml(self, path: str, text: str) -> dict[str, Any] | None:
        if path not in self._tomls:
            self._tomls[path] = _load_toml(text)
        return self._tomls[path]

    def _ini(self, path: str, text: str) -> configparser.ConfigParser | None:
        if path not in self._inis:
            self._inis[path] = load_ini(text)
        return self._inis[path]

    def _pyproject(self, path: str, root: str, data: dict[str, Any]) -> _Facts:
        project = _table(data.get("project"))
        tool = _table(data.get("tool"))
        poetry = _table(tool.get("poetry"))
        build = _table(data.get("build-system"))
        main = [n for n in _table(poetry.get("dependencies")) if n != "python"]
        groups = [
            _table(_table(g).get("dependencies")) for g in _table(poetry.get("group")).values()
        ]
        extra_poetry = [
            *groups,
            _table(poetry.get("dev-dependencies")),
            _table(poetry.get("extras")),
        ]
        optional = _table(project.get("optional-dependencies"))
        dependency_groups = _table(data.get("dependency-groups"))
        # the pre-PEP 735 dev tables of uv and PDM: recorded, never provisioned
        tool_dev = [
            _table(tool.get("uv")).get("dev-dependencies"),
            *_table(_table(tool.get("pdm")).get("dev-dependencies")).values(),
        ]
        declares = "dependencies" in project or bool(main)
        declares_optional = (
            bool(optional) or bool(dependency_groups) or any(extra_poetry) or any(tool_dev)
        )

        declared = self._declared.setdefault(root, set())
        declared.update(_requirement_names(project.get("dependencies")))
        for values in (*optional.values(), *dependency_groups.values(), *tool_dev):
            declared.update(_requirement_names(values))
        for table in (_table(poetry.get("dependencies")), *extra_poetry):
            declared.update(str(canonicalize_name(n)) for n in table)

        name = project.get("name")
        if isinstance(name, str):
            self._project_names[root] = str(canonicalize_name(name))
        backend = build.get("build-backend")
        backend_manager: PackageManager | None = None
        if isinstance(backend, str):
            backend_manager = (
                "poetry"
                if backend.startswith("poetry.")
                else "pdm"
                if backend.startswith("pdm.")
                else "uv"
                if backend == "uv_build"
                else "setuptools"
                if backend.startswith("setuptools.")
                else None
            )
        tools: tuple[PackageManager, ...] = ("poetry", "pdm", "uv")
        configured: PackageManager | None = next((t for t in tools if t in tool), None)
        for evidence in (configured, backend_manager):
            if evidence is not None:
                self._manager_evidence.add((root, evidence))
        locks: tuple[tuple[str, PackageManager], ...] = (
            ("uv.lock", "uv"),
            ("poetry.lock", "poetry"),
            ("pdm.lock", "pdm"),
        )
        locked = next((m for f, m in locks if _join(root, f) in self._files), None)
        manager: PackageManager | None = configured or locked
        if manager is None and backend_manager not in (None, "setuptools"):
            manager = backend_manager
        if manager is None:
            manager = "pip" if declares or declares_optional else backend_manager

        found: list[str] = []
        dynamic = project.get("dynamic")
        # dependencies computed by the build backend: a source, though nothing here lists them
        dynamic_dependencies = isinstance(dynamic, list) and "dependencies" in dynamic
        if dynamic_dependencies:
            found.append("dynamic_dependencies")
        if any(tool_dev):
            found.append("tool_dev_dependencies_unread")
        if "requires-python" in project:
            self._requires_python(path, root, project["requires-python"])
        if "python" in _table(poetry.get("dependencies")):
            self._poetry_python(path, root, poetry["dependencies"]["python"])
        return _Facts(
            declares_dependencies=declares,
            declares_optional_or_dev=declares_optional,
            declares_build_system="build-system" in data,
            declares_tool_config=bool(tool),
            source=declares or declares_optional or dynamic_dependencies,
            confidence="low" if dynamic_dependencies else "high",
            # Poetry-native tables without PEP 621 metadata are not read by the platform
            supported="project" in data or bool(dependency_groups),
            manager=manager or "unknown",
            warnings=tuple(found),
        )

    def _pipfile(self, path: str, root: str, data: dict[str, Any]) -> _Facts:
        runtime, develop = _table(data.get("packages")), _table(data.get("dev-packages"))
        self._declared.setdefault(root, set()).update(
            str(canonicalize_name(n)) for n in (*runtime, *develop)
        )
        self._manager_evidence.add((root, "pipenv"))
        requires = _table(data.get("requires"))
        if "python_full_version" in requires:
            self._pin(path, root, requires["python_full_version"], exact=True)
        elif "python_version" in requires:
            self._pin(path, root, requires["python_version"])
        return _Facts(bool(runtime), bool(develop), source=True)

    def _toml_lock(self, path: str, root: str, data: dict[str, Any]) -> _Facts:
        raw = data.get("package")
        packages = [p for p in raw if isinstance(p, dict)] if isinstance(raw, list) else []
        names = frozenset(
            str(canonicalize_name(p["name"])) for p in packages if isinstance(p.get("name"), str)
        )
        artifacts: list[object] = []
        for package in packages:
            for key in ("wheels", "files"):
                if isinstance(package.get(key), list):
                    artifacts.extend(package[key])
            artifacts.append(package.get("sdist"))
        for files in _table(_table(data.get("metadata")).get("files")).values():
            if isinstance(files, list):
                artifacts.extend(files)
        self._locks[path] = (any(_table(a).get("hash") for a in artifacts), names)
        self._declared.setdefault(root, set()).update(names)
        supported = path == "uv.lock"
        return _Facts(declares_dependencies=bool(names), source=True, supported=supported)

    def _setup_cfg(self, path: str, root: str, parser: configparser.ConfigParser) -> _Facts:
        options = "options"
        install = parser.get(options, "install_requires", fallback="")
        extras = (
            dict(parser.items("options.extras_require"))
            if parser.has_section("options.extras_require")
            else {}
        )
        tests = parser.get(options, "tests_require", fallback="")
        declared = self._declared.setdefault(root, set())
        for value in (install, tests, *extras.values()):
            declared.update(_requirement_names(value.splitlines()))
        if parser.has_option(options, "python_requires"):
            self._requires_python(path, root, parser.get(options, "python_requires"))
        return _Facts(
            declares_dependencies=bool(install.strip()),
            declares_optional_or_dev=bool(extras) or bool(tests.strip()),
            declares_tool_config=any(
                s != "metadata" and s != options and not s.startswith("options.")
                for s in parser.sections()
            ),
            source=setup_cfg_declares_dependencies(parser),
        )

    def _requirements(self, path: str, root: str, text: str) -> _Facts:
        found: list[str] = []
        references: set[str] = set()
        declares = False
        includes = 0
        declared = self._declared.setdefault(root, set())
        base = "" if _parent(path) == "." else _parent(path)
        for line in text.replace("\\\r\n", " ").replace("\\\n", " ").splitlines():
            line = re.split(r"(?:^|\s)#", line, maxsplit=1)[0].strip()
            if not line:
                continue
            if line.startswith("-"):
                if len(line) > _MAX_OPTION_LINE:
                    found.append("invalid_requirement_line")
                    continue
                include = re.fullmatch(
                    r"(?:-r|-c|--requirement(?=[\s=])|--constraint(?=[\s=]))[\s=]*(\S+)", line
                )
                if include is None:
                    found.append("pip_option_line")
                    continue
                includes += 1
                if includes > MAX_INVENTORY_VALUES:
                    found.append("references_truncated")
                    continue
                self._reference(include.group(1), base, references, found)
                continue
            requirement = re.split(r"\s--?[A-Za-z]", line, maxsplit=1)[0].strip()
            if "://" in requirement or requirement.startswith((".", "/")):
                found.append("url_or_path_requirement")
                continue
            names = _requirement_names([requirement])
            if not names:
                found.append("invalid_requirement_line")
                continue
            declared.update(names)
            declares = True
        stem = path.rpartition("/")[2].removesuffix(".txt")
        dev = bool(_DEV_WORDS.intersection(re.split(r"[-_.]", stem.lower())))
        supported = path in _ROOT_REQUIREMENTS
        if root == "." and not supported:
            found.append("requirements_file_not_selected")
        return _Facts(
            declares_dependencies=declares and not dev,
            declares_optional_or_dev=declares and dev,
            source=True,
            supported=supported,
            warnings=tuple(found),
            references=tuple(sorted(references)),
        )

    def _reference(self, raw: str, base: str, references: set[str], found: list[str]) -> None:
        try:
            target = validate_manifest_relpath(raw, base_dir=base)
            exists = self._reader.exists_regular(target)
        except (DependencyPolicyError, OSError):
            found.append("include_target_unsafe")
            return
        if not exists:
            found.append("include_target_missing")
        elif not storable_path(target):
            found.append("include_target_omitted")
        else:
            references.add(target)

    def _lockfile_records(self) -> list[LockfileRecord]:
        records: list[LockfileRecord] = []
        parsed = {m.path: m for m in self._manifests if m.parseable}
        for manifest in self._manifests:
            if manifest.type not in _LOCK_TYPES:
                continue
            root = manifest.project_root
            hashes, packages = self._locks.get(manifest.path, (False, frozenset()))
            verified = False
            if manifest.parseable:
                if manifest.type == "uv_lock":
                    verified = (
                        _join(root, "pyproject.toml") in parsed
                        and self._project_names.get(root) in packages
                    )
                elif manifest.type == "pipfile_lock":
                    verified = _join(root, "Pipfile") in parsed
                else:
                    verified = (root, manifest.package_manager) in self._manager_evidence
            records.append(
                LockfileRecord(
                    path=manifest.path,
                    project_root=root,
                    format=manifest.type,
                    package_manager=manifest.package_manager,
                    installer_supported=manifest.path == "uv.lock",
                    has_hashes=hashes,
                    manifest_relation_verified=verified,
                )
            )
        return records

    # --- python versions ----------------------------------------------------------------------

    def _declare(
        self, source: str, root: str, text: str, status: PythonStatus, notes: tuple[str, ...] = ()
    ) -> None:
        if len(self._declarations) >= MAX_INVENTORY_MANIFESTS:
            self._warn("python_declaration_limit_reached")
            return
        shaped = len(text) <= _MAX_VERSION_TEXT and _VERSION_TEXT_RE.fullmatch(text) is not None
        withheld = ("python_text_withheld",) if text and not shaped else ()
        self._declarations.append(
            PythonDeclaration(
                root=root,
                source=source,
                text=text if shaped else None,
                status=status,
                warnings=(*withheld, *notes),
            )
        )

    def _requires_python(self, source: str, root: str, value: object) -> None:
        if not isinstance(value, str):
            self._declare(source, root, "", "malformed")
            return
        text = value.strip()
        if not text:
            return
        if len(text) > MAX_MANIFEST_REQUEST_LENGTH:
            self._declare(source, root, text, "malformed")
            return
        try:
            allowed = SpecifierSet(text).contains(self._env.python_full_version, prereleases=True)
        except InvalidSpecifier:
            self._declare(source, root, text, "malformed")
            return
        self._declare(source, root, text, "compatible" if allowed else "unsupported")

    def _poetry_python(self, source: str, root: str, value: object) -> None:
        """Poetry's `python` constraint; its `^`/`~` forms and bare versions are not PEP 440."""
        text = value.strip() if isinstance(value, str) else ""
        pep440 = 0 < len(text) <= MAX_MANIFEST_REQUEST_LENGTH
        if pep440:
            try:
                SpecifierSet(text)
            except InvalidSpecifier:
                pep440 = False
        if pep440:
            self._requires_python(source, root, text)
        else:
            self._declare(source, root, text, "unknown")

    def _pin(self, source: str, root: str, value: object, *, exact: bool = False) -> None:
        text = value.strip() if isinstance(value, str) else ""
        self._declare(source, root, text, self._pin_status(text, exact=exact))

    def _pin_status(self, text: str, *, exact: bool = False) -> PythonStatus:
        """A version name (`.python-version`, Pipfile) against the image: equal up to the parts it
        names (all of them when exact); a build suffix such as `t` or `rc1` is another build."""
        match = _PIN_RE.fullmatch(text)
        if match is not None:
            full = self._env.python_full_version
            *numbers, suffix = match.groups()
            wanted = [n for n in numbers if n is not None]
            same_build = suffix in (None, ".x", ".*")
            matches = (
                text == full if exact else same_build and wanted == full.split(".")[: len(wanted)]
            )
            return "compatible" if matches else "unsupported"
        if (
            len(text) <= _MAX_VERSION_TEXT
            and text.startswith(("pypy", "cpython-"))
            and _VERSION_TEXT_RE.fullmatch(text)
        ):
            return "unsupported"
        if not text or text[0].isdigit():
            return "malformed"
        return "unknown"

    def _python_version_file(self, path: str, root: str, text: str) -> None:
        """pyenv reads one version per line (comments start with `#`) and accepts any of them:
        one declaration, the first compatible version or else the first."""
        versions = [
            words[0]
            for words in (line.partition("#")[0].split() for line in text.splitlines())
            if words
        ][:MAX_INVENTORY_VALUES]
        if not versions:
            self._declare(path, root, "", "malformed")
            return
        statuses = [(version, self._pin_status(version)) for version in versions]
        chosen = next((s for s in statuses if s[1] == "compatible"), statuses[0])
        notes = ("additional_python_versions",) if len(versions) > 1 else ()
        self._declare(path, root, *chosen, notes)

    def _python_conflicts(self) -> None:
        """Declarations of one root that cannot all describe the same interpreter."""
        specifiers: dict[str, set[SpecifierSet]] = {}
        pins: dict[str, set[tuple[str, ...]]] = {}
        for item in self._declarations:
            if item.text is None or item.status == "malformed":
                continue
            match = _PIN_RE.fullmatch(item.text)
            if match is not None:
                pins.setdefault(item.root, set()).add(
                    tuple(g for g in match.groups()[:3] if g is not None)
                )
                continue
            try:
                specifiers.setdefault(item.root, set()).add(SpecifierSet(item.text))
            except InvalidSpecifier:
                continue
        patch = self._env.python_full_version.rpartition(".")[2]
        for root in {*specifiers, *pins}:
            declared = specifiers.get(root, set())
            versions = sorted(pins.get(root, set()), key=len)
            clash = len(declared) > 1 or any(
                longer[: len(shorter)] != shorter
                for i, shorter in enumerate(versions)
                for longer in versions[i + 1 :]
            )
            # a pin names one patch release, or any (probed at both ends and the image's)
            clash = clash or any(
                not any(
                    spec.contains(version, prereleases=True)
                    for version in (
                        [".".join(v)]
                        if len(v) == 3
                        else [f"{'.'.join(v)}.{p}" for p in ("0", patch, "999")]
                    )
                )
                for v in versions
                if len(v) > 1
                for spec in declared
            )
            if clash:
                self._conflicts.add(InventoryNotice("conflicting_python_declarations", root))

    # --- test configuration -------------------------------------------------------------------

    def _test_root(self, path: str) -> str:
        """The nearest enclosing project root."""
        root = _parent(path)
        while root != "." and root not in self._roots:
            root = _parent(root)
        return root

    def _test_config(self, path: str) -> None:
        name = path.rpartition("/")[2]
        kind: TestConfigKind
        if name in _TEST_INI_NAMES:
            kind = _TEST_INI_NAMES[name]
        elif name == "pyproject.toml":
            kind = "pyproject"
        elif name == "tox.ini":
            kind = "tox.ini"
        elif name == "setup.cfg":
            kind = "setup.cfg"
        elif name == "conftest.py":
            kind = "conftest"
        else:
            return
        if len(self._configs) >= MAX_INVENTORY_MANIFESTS:
            self._warn("test_config_limit_reached")
            return
        text, problem = self._read(path)
        root = self._test_root(path) if kind == "conftest" else _parent(path)
        record = TestConfigRecord(
            path=path,
            scope="nested" if "/" in path else "root",
            root=root,
            framework="pytest",
            kind=kind,
        )
        if text is None:
            if kind != "pyproject":  # an unread pyproject.toml shows no pytest configuration
                self._configs.append(
                    replace(record, parseable=False, warnings=(problem or "unreadable",))
                )
            return
        if kind == "conftest":
            self._conftest(record, text)
        elif kind in {"pytest.toml", ".pytest.toml", "pyproject"}:
            self._toml_config(record, text)
        else:
            self._ini_config(record, text)

    def _toml_config(self, record: TestConfigRecord, text: str) -> None:
        data = self._toml(record.path, text)
        if data is None:
            if record.kind != "pyproject":
                self._configs.append(replace(record, parseable=False, warnings=("malformed",)))
            return
        if record.kind == "pyproject":
            pytest_table = _table(data.get("tool")).get("pytest")
            if not isinstance(pytest_table, dict):
                return
            section = {k: v for k, v in pytest_table.items() if k != "ini_options"}
            section.update(_table(pytest_table.get("ini_options")))
        else:
            section = _table(data.get("pytest"))
        self._options(record, section)

    def _ini_config(self, record: TestConfigRecord, text: str) -> None:
        section = "tool:pytest" if record.kind == "setup.cfg" else "pytest"
        parser = self._ini(record.path, text)
        if parser is None:
            self._configs.append(replace(record, parseable=False, warnings=("malformed",)))
        elif parser.has_section(section):
            self._options(record, dict(parser.items(section)))
        elif record.kind in _TEST_INI_NAMES:
            self._options(record, {})  # a pytest.ini configures pytest even when empty

    def _options(self, record: TestConfigRecord, section: Mapping[str, Any]) -> None:
        def words(value: object) -> list[str]:
            if isinstance(value, str):
                return value.split()
            if isinstance(value, list):
                return [v for v in value if isinstance(v, str)]
            return []

        found: list[str] = []
        addopts: object = section.get("addopts")
        if isinstance(addopts, str) and len(addopts) > _MAX_ADDOPTS:
            found.append("unparsed_addopts")
            addopts = []
        elif isinstance(addopts, str):
            try:
                addopts = shlex.split(addopts, comments=True)
            except ValueError:
                found.append("unparsed_addopts")
                addopts = []
        options = words(addopts)
        plugins: list[str] = []
        for index, option in enumerate(options):
            if option == "-p":
                plugins.extend(options[index + 1 : index + 2])
            elif option.startswith("-p") and len(option) > 2:
                plugins.append(option[2:])
        plugins = [p for p in plugins if not p.startswith("no:")]
        for required in words(section.get("required_plugins")):
            named = re.match(r"[^<>=!~;\[\s]+", required)
            plugins.append(named.group(0) if named else required)
        testpaths = self._values(words(section.get("testpaths")), _TEST_VALUE_RE, found)
        patterns = self._values(words(section.get("python_files")), _TEST_VALUE_RE, found)
        self._configs.append(
            replace(
                record,
                testpaths=testpaths,
                python_files=patterns,
                plugins=tuple(sorted(self._values(plugins, _PLUGIN_RE, found))),
                warnings=tuple(found),
            )
        )

    def _values(
        self, values: Iterable[str], shape: re.Pattern[str], found: list[str]
    ) -> tuple[str, ...]:
        """Distinct values of the expected shape, in declaration order, bounded."""
        kept: dict[str, None] = {}
        for value in values:
            if (
                shape.fullmatch(value)
                and storable_path(value)
                and not value.startswith("/")
                and ".." not in value.split("/")
            ):
                kept[value] = None
            else:
                found.append("test_config_value_omitted")
        if len(kept) > MAX_INVENTORY_VALUES:
            found.append("test_config_values_truncated")
        return tuple(kept)[:MAX_INVENTORY_VALUES]

    def _conftest(self, record: TestConfigRecord, text: str) -> None:
        """`pytest_plugins` literals, read from the syntax tree: the file is never imported."""
        try:
            # no warnings filter is changed here: the filters are process wide, not per thread
            tree = ast.parse(text)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            self._configs.append(replace(record, parseable=False, warnings=("malformed",)))
            return
        plugins: list[str] = []
        found: list[str] = []
        declares = False
        for node in tree.body:
            if isinstance(node, ast.Assign):
                targets: list[ast.expr] = node.targets
            elif isinstance(node, ast.AnnAssign | ast.AugAssign):
                targets = [node.target]
            else:
                continue
            if not any(isinstance(t, ast.Name) and t.id == "pytest_plugins" for t in targets):
                continue
            declares = True
            value = node.value
            items = value.elts if isinstance(value, ast.List | ast.Tuple) else [value]
            for item in items:
                if isinstance(item, ast.Constant) and isinstance(item.value, str):
                    plugins.append(item.value)
                else:
                    found.append("dynamic_pytest_plugins")
        names = self._values(plugins, _PLUGIN_RE, found)
        if declares and record.path not in _SCANNED_CONFTESTS:
            found.append("nested_conftest_plugins_not_scanned")
        self._configs.append(replace(record, plugins=tuple(sorted(names)), warnings=tuple(found)))

    def _finish_test_configs(self) -> None:
        per_root: dict[str, int] = {}
        for config in self._configs:
            if config.kind != "conftest":
                per_root[config.root] = per_root.get(config.root, 0) + 1
        finished: list[TestConfigRecord] = []
        for config in self._configs:
            found = set(config.warnings)
            if config.kind != "conftest" and per_root[config.root] > 1:
                found.add("multiple_test_configs")
            declared = self._declared.get(config.root, set()) | self._declared.get(".", set())
            if "pytest" not in declared:
                found.add("config_without_pytest_dependency")
            finished.append(replace(config, warnings=tuple(sorted(found))))
        self._configs = finished
        configured = {config.root for config in finished}
        for path in self._files:
            if _TEST_FILE_RE.fullmatch(path.rpartition("/")[2]):
                root = self._test_root(path)
                if root not in configured:
                    self._warn("test_files_without_configuration", root)

    # --- project level ------------------------------------------------------------------------

    def _project_conflicts(self) -> None:
        managers: dict[str, set[PackageManager]] = {}
        sources = [m for m in self._manifests if m.execution_support != "not_a_dependency_source"]
        for manifest in sources:
            manager = manifest.package_manager
            if manager not in ("unknown", "npm"):
                # setup.py / setup.cfg are installed by pip: not a second manager
                managers.setdefault(manifest.project_root, set()).add(
                    "pip" if manager == "setuptools" else manager
                )
        for root, found in managers.items():
            if len(found) > 1:
                self._conflicts.add(InventoryNotice("multiple_package_managers", root))
        paths = {m.path for m in self._manifests}
        for manifest in self._manifests:
            root = manifest.project_root
            if manifest.type == "uv_lock" and _join(root, "poetry.lock") in paths:
                self._conflicts.add(InventoryNotice("uv_lock_and_poetry_lock", root))
        truncated = any(notice.code in _TRUNCATIONS for notice in self._warnings)
        if not sources and not truncated:  # a cut-short scan cannot show that nothing exists
            self._conflicts.add(InventoryNotice("no_dependency_manifest"))
        if any(m.project_root != "." for m in sources):
            self._conflicts.add(InventoryNotice("nested_manifests_present"))
