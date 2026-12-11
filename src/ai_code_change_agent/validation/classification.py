"""Command outcome classification: deterministic code, never a model.

Turns what a validation command did (execution status, exit code, runtime reason, decoded output)
into one of the validation outcomes and a stable reason code. Only FAILED is evidence against the
change and repair eligible; BLOCKED means the checks could not prove anything (environment, runtime,
policy, missing dependency or plugin, configuration the change did not touch, nothing collected).
Command output is untrusted text: every pattern here can only move a result toward BLOCKED or
FAILED, never to PASSED. Exit 0 is necessary but not enough: a pytest command PASSES only with
verified platform-captured evidence (validation/test_evidence.py), never from its printed summary.
"""

import itertools
import re
from collections.abc import Iterable, Sequence
from enum import StrEnum
from pathlib import PurePosixPath
from typing import NamedTuple

from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.application.workspaces.paths import is_test_harness_control
from ai_code_change_agent.validation.schemas import CheckStatus


class ReasonCode(StrEnum):
    """Every reason code the validation engine itself assigns (runtime, policy and workspace codes
    are passed through unchanged). Stored in reports: never rename a value."""

    # exit 0: platform-captured test evidence (validation/test_evidence.py)
    NO_TESTS_EXECUTED = "no_tests_executed"
    TEST_RESULT_MISSING = "test_result_missing"
    TEST_RESULT_INVALID = "test_result_invalid"
    TEST_RESULT_INCONSISTENT = "test_result_inconsistent"
    TESTS_INTERRUPTED = "tests_interrupted"
    CHANGESET_TESTS_NOT_EXECUTED = "changeset_tests_not_executed"
    TEST_RESULT_UNSUPPORTED_RUNNER = "test_result_unsupported_runner"
    TEST_EVIDENCE_TAMPER_RISK = "test_evidence_tamper_risk"
    NO_REQUIRED_TEST_COMMAND = "no_required_test_command"
    # a change to pytest configuration hid existing tests, or that could not be checked (F5)
    TEST_SELECTION_CHANGED = "test_selection_changed"
    # the baseline collect-only run could not complete (timeout, infrastructure, limit; F10)
    BASELINE_COLLECTION_FAILED = "baseline_collection_failed"
    # source coverage (validation/source_coverage.py)
    SOURCE_CHANGE_UNVALIDATED = "source_change_unvalidated"  # no passing test imports it
    UNSUPPORTED_SOURCE_TECHNOLOGY = "unsupported_source_technology"  # not Python, docs or data
    # the command did not run to a verdict
    COMMAND_TIMEOUT = "command_timeout"  # FAILED: the change most often causes it (repairable)
    COMMAND_ERROR = "command_error"
    COMMAND_BLOCKED = "command_blocked"
    COMMAND_KILLED = "command_killed"
    # a command that is not pytest returned non-zero
    COMMAND_FAILED = "command_failed"
    # pytest
    TEST_RUNNER_MISSING = "test_runner_missing"
    PYTEST_PLUGIN_UNAVAILABLE = "pytest_plugin_unavailable"
    PYTEST_PLUGIN_CONFLICT = "pytest_plugin_conflict"
    TESTS_FAILED = "tests_failed"
    MISSING_PYTHON_MODULE = "missing_python_module"
    TESTS_COLLECTION_ERROR = "tests_collection_error"
    TESTS_INTERNAL_ERROR = "tests_internal_error"
    PYTEST_INTERNAL_ERROR = "pytest_internal_error"
    INVALID_TEST_PATH = "invalid_test_path"
    TEST_CONFIGURATION_INVALID = "test_configuration_invalid"
    CHANGESET_TESTS_NOT_COLLECTED = "changeset_tests_not_collected"
    TESTS_PRESENT_NOT_COLLECTED = "tests_present_not_collected"
    NO_TESTS_FOUND = "no_tests_found"
    # checks
    PROFILE_DEFINES_NO_TEST_COMMAND = "profile_defines_no_test_command"
    STATIC_CHECKS_FAILED = "static_checks_failed"
    # a Story without the "Add tests" task option: its tests are SKIPPED (never a pass), a
    # changed test file is FAILED, and so is a changed file that does not compile (repairable)
    TESTS_NOT_REQUESTED = "tests_not_requested"
    TEST_DEPENDENCIES_UNOBTAINABLE = "test_dependencies_unobtainable"
    TASK_OPTION_VIOLATED = "task_option_violated"
    SYNTAX_ERROR = "syntax_error"
    SYNTAX_CHECK_INCOMPLETE = "syntax_check_incomplete"
    REBUILT_TREE_DIFFERS = "rebuilt_tree_differs"
    # validation required, but the profile does not name exactly one toolchain with an adapter
    UNSUPPORTED_TOOLCHAIN = "unsupported_toolchain"
    # an adapter returned a source-coverage record of another kind, or not mandatory
    COVERAGE_RECORD_INVALID = "coverage_record_invalid"
    NO_CHECKS_RECORDED = "no_checks_recorded"


class Classification(NamedTuple):
    outcome: CheckStatus
    reason_code: str | None


R = ReasonCode
_P, _F, _B = CheckStatus.PASSED, CheckStatus.FAILED, CheckStatus.BLOCKED
CODE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")

# Every pattern below is linear in its input (no nested or overlapping quantifiers, no pattern that
# can rescan a line from each of its positions). The summary and usage errors are read from a
# bounded tail; the failure sections are walked line by line.
_TAIL = 64 * 1024
_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")  # colour and cursor sequences (--color=yes)
# pytest's final summary, "=" padding stripped: "3 passed, 1 skipped in 0.12s",
# "1 test collected in 0.01s", "no tests ran in 0.01s".
_COUNT = r"\d{1,12} [a-z]+(?: [a-z]+)?"
_SUMMARY = re.compile(rf"((?:{_COUNT}, )*{_COUNT}|no tests ran) in \d")
_SUMMARY_ITEM = re.compile(r"(\d{1,12}) ([a-z]+(?: [a-z]+)?)")
_RUNNER_MISSING = ": No module named pytest"
_ASYNC_MESSAGE = "async def functions are not natively supported."
_MISSING_MODULE = re.compile(r"ModuleNotFoundError: No module named '([A-Za-z_][\w.]*)'")
_MISSING_FIXTURE = re.compile(r"fixture '(\w+)' not found")
_UNKNOWN_MARK = re.compile(r"'(\w+)' not found in `markers` configuration option")
# Fixtures and markers that only a well-known plugin provides: a run that fails on nothing else
# lacks the plugin (autoload is off; only the platform allow-list is loaded), not a code fix.
_PLUGIN_FIXTURES = frozenset({"mocker", "httpx_mock", "requests_mock", "benchmark", "freezer"})
_PLUGIN_MARKS = frozenset({"django_db", "asyncio", "anyio", "trio", "timeout", "flaky"})
_INSTALLED = ("/site-packages/", "/dist-packages/", "/lib/python")
_CONFLICT = "Plugin already registered under a different name"
_PATH_NOT_FOUND = "file or directory not found"
_CONFTEST_IMPORT = "ImportError while loading conftest"


def is_pytest(argv: Sequence[str]) -> bool:
    """`pytest ...`, `/path/py.test ...` or `python -m pytest ...`."""
    names = [PurePosixPath(a).name for a in argv]
    if any(n in {"pytest", "py.test"} for n in names[:1]):
        return True
    return any(a == "-m" and b == "pytest" for a, b in itertools.pairwise(argv))


def is_test_file(path: str) -> bool:
    name = PurePosixPath(path).name
    return name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))


def _first_party_names(paths: frozenset[str], changes: Sequence[FileChange]) -> frozenset[str]:
    """Top-level import names the repository provides: `<name>.py` or `<name>/` at the root, in
    `src/` or `lib/`, or in a directory that holds a changed file or a test file (pytest puts
    test directories on sys.path). Never a directory at arbitrary depth (`deploy/yaml/`)."""
    roots = {"", "src", "lib"}
    roots |= {str(PurePosixPath(c.path).parent) for c in changes}
    roots |= {str(PurePosixPath(p).parent) for p in paths if is_test_file(p)}
    roots = {"" if r == "." else r for r in roots}
    names: set[str] = set()
    for path in paths:
        parts = PurePosixPath(path).parts
        for depth, entry in enumerate(parts):
            if "/".join(parts[:depth]) not in roots:
                continue
            if depth < len(parts) - 1:
                names.add(entry)
            elif entry.endswith(".py"):
                names.add(entry.removesuffix(".py"))
    return frozenset(names)


def _summary(tail: str) -> dict[str, int] | None:
    """The counts of pytest's last summary line ({} for "no tests ran"); None when none."""
    for line in reversed(tail.splitlines()):
        match = _SUMMARY.match(line.strip("= \t"))
        if match:
            counts: dict[str, int] = {}
            for number, word in _SUMMARY_ITEM.findall(match.group(1)):
                counts[word] = counts.get(word, 0) + int(number)
            return counts
    return None


def _sections(output: str) -> list[list[str]]:
    """The body of each failure and error report (the "_____ test_a _____" blocks under FAILURES
    and ERRORS), without its captured output: printed text is never evidence."""
    sections: list[list[str]] = []
    inside = False
    current: list[str] | None = None
    for line in output.splitlines():
        if line.startswith("=") and line.endswith("="):
            inside = line.strip("= ") in {"FAILURES", "ERRORS"}
            current = None
            continue
        title = line.strip("_ ")
        if inside and line.startswith("_") and line.endswith("_") and f" {title} " in line:
            current = []
            sections.append(current)
        elif current is not None:
            if line.startswith("-") and " Captured " in line:
                current = None
            else:
                current.append(line)
    return sections


def _explain(lines: Sequence[str], first_party: frozenset[str], defined: str) -> str | None:
    """The BLOCKED code that alone explains one failure or error report, else None: pytest's
    async-not-supported or unknown-plugin-marker message, or every `E` line a missing plugin
    fixture or a missing third-party module."""
    errors = [x[1:].strip() for x in lines if x.startswith("E ") and x[1:].strip()]
    if not errors:
        for line in map(str.strip, lines):
            mark = _UNKNOWN_MARK.fullmatch(line)
            if line == _ASYNC_MESSAGE or (mark and mark.group(1) in _PLUGIN_MARKS):
                return R.PYTEST_PLUGIN_UNAVAILABLE
        return None
    codes = set()
    for error in errors:
        fixture = _MISSING_FIXTURE.fullmatch(error)
        module = _MISSING_MODULE.fullmatch(error)
        name = fixture.group(1) if fixture else ""
        if name in _PLUGIN_FIXTURES and f"def {name}(" not in defined:
            codes.add(R.PYTEST_PLUGIN_UNAVAILABLE)
        elif module and module.group(1).split(".")[0] not in first_party:
            codes.add(R.MISSING_PYTHON_MODULE)
        else:
            return None
    return codes.pop() if len(codes) == 1 else None


def _explained(
    output: str, counts: dict[str, int] | None, first_party: frozenset[str], defined: str
) -> str | None:
    """The one BLOCKED code that explains EVERY failure and error the summary counts (one report
    section each), else None: any other failure is the change's to fix."""
    if counts is None:
        return None
    expected = counts.get("failed", 0) + counts.get("error", 0) + counts.get("errors", 0)
    sections = _sections(output)
    if not expected or len(sections) != expected:
        return None
    codes = {_explain(s, first_party, defined) for s in sections}
    return codes.pop() if len(codes) == 1 else None


def _names_changed_file(output: str, changes: Sequence[FileChange]) -> bool:
    """A traceback frame names a file the change created or modified (`File ".../app.py"` or
    pytest's `app.py:3: in <module>`)."""
    # pytest's and the interpreter's own frames never count: names such as main.py occur in both
    own = (x for x in output.splitlines() if not any(d in x for d in _INSTALLED))
    text = "\n" + "\n".join(own)
    for change in changes:
        if change.op is ChangeOp.DELETE or not change.path.endswith(".py"):
            continue
        path = change.path
        if f'/{path}", line ' in text or f'"{path}", line ' in text or f"\n{path}:" in text:
            return True
    return False


def _pytest(
    exit_code: int,
    output: str,
    changes: Sequence[FileChange],
    paths: frozenset[str],
    baseline: frozenset[str],
) -> Classification:
    tail = output[-_TAIL:]
    counts = _summary(tail)
    first_party = _first_party_names(paths, changes)
    defined = "\n".join(c.content.decode("utf-8", "replace") for c in changes if c.content)
    harness = any(is_test_harness_control(c.path) for c in changes)
    crash = _names_changed_file(output, changes)  # a traceback frame in the change's own code
    if exit_code == 1:
        if counts is None and any(x.rstrip().endswith(_RUNNER_MISSING) for x in tail.splitlines()):
            return Classification(_B, R.TEST_RUNNER_MISSING)
        if counts is None and _CONFLICT in output:  # never over a completed run's failures
            return Classification(_B, R.PYTEST_PLUGIN_CONFLICT)
        explained = _explained(output, counts, first_party, defined)
        return Classification(_B, explained) if explained else Classification(_F, R.TESTS_FAILED)
    if exit_code == 2:
        explained = _explained(output, counts, first_party, defined)
        if explained:
            return Classification(_B, explained)
        return Classification(_F, R.TESTS_COLLECTION_ERROR)
    if exit_code == 3:
        if _CONFLICT in output:
            return Classification(_B, R.PYTEST_PLUGIN_CONFLICT)
        if crash:
            return Classification(_F, R.TESTS_INTERNAL_ERROR)
        return Classification(_B, R.PYTEST_INTERNAL_ERROR)
    if exit_code == 4:
        if _CONFTEST_IMPORT in output:
            if _explain(output.splitlines(), first_party, defined) == R.MISSING_PYTHON_MODULE:
                return Classification(_B, R.MISSING_PYTHON_MODULE)
            return Classification(_F, R.TESTS_COLLECTION_ERROR)
        if _plugin_missing(tail):  # a missing plugin never triggers a repair
            return Classification(_B, R.PYTEST_PLUGIN_UNAVAILABLE)
        if crash:
            return Classification(_F, R.TESTS_INTERNAL_ERROR)
        if not harness and _PATH_NOT_FOUND in tail:
            return Classification(_B, R.INVALID_TEST_PATH)
        if harness:
            return Classification(_F, R.TEST_CONFIGURATION_INVALID)
        return Classification(_B, R.TEST_CONFIGURATION_INVALID)
    if exit_code == 5:
        # never PASSED and never SKIPPED: no approved policy lets a run without tests through
        if harness or any(is_test_file(c.path) for c in changes):
            return Classification(_F, R.CHANGESET_TESTS_NOT_COLLECTED)
        if any(is_test_file(p) for p in baseline):
            return Classification(_B, R.TESTS_PRESENT_NOT_COLLECTED)
        return Classification(_B, R.NO_TESTS_FOUND)
    return Classification(_F, R.COMMAND_FAILED)


def _plugin_missing(tail: str) -> bool:
    """`Missing required plugins`, or a usage error naming an unknown --cov/--asyncio option."""
    if "Missing required plugins" in tail:
        return True
    marker = "unrecognized arguments:"
    for line in tail.splitlines():
        _, found, rest = line.partition(marker)
        if found and ("--cov" in rest or "--asyncio" in rest):
            return True
    return False


def error_code(exc: BaseException) -> str:
    """The fixed code of a workspace error: its message when that is a code (`docker_unavailable`,
    `duplicate_path`, `command_rejected_by_policy`), else its class code (`workspace_error`)."""
    message = str(exc)
    return message if CODE.fullmatch(message) else str(getattr(exc, "code", "workspace_error"))


def _code(reason: str | None, default: ReasonCode) -> str:
    return reason if reason is not None and CODE.fullmatch(reason) else default.value


def classify(
    status: str,
    exit_code: int | None,
    reason: str | None,
    output: str,
    argv: Sequence[str],
    changes: Sequence[FileChange] = (),
    baseline_paths: Iterable[str] = (),
    *,
    evidence: Classification | None = None,
) -> Classification:
    """The outcome and reason code of one command result. `status` is the execution status
    (CommandStatus value), `reason` the runtime's fixed code, `output` the decoded, unredacted
    output, `changes` the changeset and `baseline_paths` the baseline manifest's paths.
    `evidence` is the verdict of the platform-captured result of a pytest run that exited 0
    (validation/test_evidence.verify_run); without it such a run is BLOCKED test_result_missing:
    pytest's printed summary is never evidence of a pass."""
    output = _ANSI.sub("", output)
    if status == "PASSED":
        if is_pytest(argv):
            return evidence or Classification(_B, R.TEST_RESULT_MISSING)
        return Classification(_P, None)
    if status == "TIMED_OUT":  # deliberate: the profile's budget, most often exceeded by the change
        return Classification(_F, R.COMMAND_TIMEOUT)
    if status == "BLOCKED":
        return Classification(_B, _code(reason, R.COMMAND_BLOCKED))
    if status != "FAILED":  # ERROR, or a status this code does not know
        return Classification(_B, _code(reason, R.COMMAND_ERROR))
    if exit_code is None or exit_code < 0 or exit_code >= 128:  # a signal, or no exit status
        return Classification(_B, R.COMMAND_KILLED)
    if not is_pytest(argv):
        return Classification(_F, R.COMMAND_FAILED)
    baseline = frozenset(baseline_paths)
    paths = baseline | {c.path for c in changes}
    return _pytest(exit_code, output, changes, paths, baseline)
