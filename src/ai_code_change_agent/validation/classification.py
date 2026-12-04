"""Command outcome classification: deterministic code, never a model.

Turns what a validation command did (execution status, exit code, runtime reason, decoded output)
into one of the validation outcomes and a stable reason code. Only FAILED is evidence against the
change and repair eligible; BLOCKED means the checks could not prove anything (environment, runtime,
policy, missing dependency or plugin, configuration the change did not touch, nothing collected).
Command output is untrusted text: every pattern here can only move a result toward BLOCKED or
FAILED, never to PASSED (exit 0 is the only way to PASSED).
"""

import itertools
import re
from collections.abc import Iterable, Sequence
from enum import StrEnum
from pathlib import PurePosixPath
from typing import NamedTuple

from ai_code_change_agent.application.workspaces.models import FileChange
from ai_code_change_agent.application.workspaces.paths import is_test_harness_control
from ai_code_change_agent.validation.schemas import CheckStatus


class ReasonCode(StrEnum):
    """Every reason code the validation engine itself assigns (runtime, policy and workspace codes
    are passed through unchanged). Stored in reports: never rename a value."""

    # exit 0
    NO_TESTS_EXECUTED = "no_tests_executed"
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
    REBUILT_TREE_DIFFERS = "rebuilt_tree_differs"
    NO_CHECKS_RECORDED = "no_checks_recorded"


class Classification(NamedTuple):
    outcome: CheckStatus
    reason_code: str | None


R = ReasonCode
_P, _F, _B = CheckStatus.PASSED, CheckStatus.FAILED, CheckStatus.BLOCKED
CODE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")

# pytest's final summary line: "3 passed, 1 skipped in 0.12s", "== 1 test collected in 0.01s ==".
_SUMMARY = re.compile(
    r"^=*\s*((?:\d+ [a-z]+(?: collected)?(?:, )?)+) in \d+(?:\.\d+)?s\b.*$", re.MULTILINE
)
_SUMMARY_ITEM = re.compile(r"(\d+) ([a-z]+)( collected)?")
_EXECUTED = frozenset({"passed", "failed", "xfailed", "xpassed", "error", "errors", "rerun"})
_NOT_EXECUTED = frozenset({"skipped", "deselected"})
_RUNNER_MISSING = re.compile(r"^.*: No module named pytest\s*$", re.MULTILINE)
_MISSING_MODULE = re.compile(r"No module named '([A-Za-z_][\w.]*)'")
_FAILED_LINE = re.compile(r"^FAILED \S+(?: - (.*))?$", re.MULTILINE)
_ERROR_LINE = re.compile(r"^ERROR \S+", re.MULTILINE)
_ASYNC_MESSAGE = "Failed: async def functions are not natively supported."
_ASYNC_MIN_PREFIX = len("Failed: async def")
_CONFLICT = "Plugin already registered under a different name"
_PLUGIN_MISSING = re.compile(
    r"Missing required plugins|unrecognized arguments:.*?(?:--cov|--asyncio)"
)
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


def _first_party(module: str, paths: frozenset[str]) -> bool:
    """The repository (baseline or change) holds `<top>.py` or a `<top>/` directory anywhere."""
    top = module.split(".")[0]
    for path in paths:
        parts = PurePosixPath(path).parts
        if top in parts[:-1] or parts[-1] == f"{top}.py":
            return True
    return False


def _all_third_party(output: str, paths: frozenset[str]) -> bool:
    """True when the output names at least one missing module and none of them is first-party."""
    modules = _MISSING_MODULE.findall(output)
    return bool(modules) and not any(_first_party(m, paths) for m in modules)


def _nothing_executed(output: str) -> bool:
    """pytest positively reported that no test ran (only skipped/deselected, or collect-only)."""
    lines = _SUMMARY.findall(output)
    if not lines:
        return False
    items = _SUMMARY_ITEM.findall(lines[-1])
    words = {w for _, w, _ in items}
    collected = any(c for _, _, c in items)
    return not (words & _EXECUTED) and (collected or bool(words & _NOT_EXECUTED))


def _only_async_failures(output: str) -> bool:
    """Every short-summary FAILED line is pytest's "async def ... not natively supported" (the
    message may be cut to the terminal width), and no ERROR line."""
    messages = _FAILED_LINE.findall(output)
    if not messages or _ERROR_LINE.search(output):
        return False
    for message in messages:
        text = message.strip().removesuffix("...")
        if len(text) < _ASYNC_MIN_PREFIX or not _ASYNC_MESSAGE.startswith(text):
            return False
    return True


def _pytest(
    exit_code: int,
    output: str,
    changes: Sequence[FileChange],
    paths: frozenset[str],
    baseline: frozenset[str],
) -> Classification:
    harness = any(is_test_harness_control(c.path) for c in changes)
    if exit_code == 1:
        if _RUNNER_MISSING.search(output) and not _SUMMARY.search(output):
            return Classification(_B, R.TEST_RUNNER_MISSING)
        if _only_async_failures(output):
            return Classification(_B, R.PYTEST_PLUGIN_UNAVAILABLE)
        if _CONFLICT in output:
            return Classification(_B, R.PYTEST_PLUGIN_CONFLICT)
        return Classification(_F, R.TESTS_FAILED)
    if exit_code == 2:
        if _all_third_party(output, paths):
            return Classification(_B, R.MISSING_PYTHON_MODULE)
        return Classification(_F, R.TESTS_COLLECTION_ERROR)
    if exit_code == 3:
        if _CONFLICT in output:
            return Classification(_B, R.PYTEST_PLUGIN_CONFLICT)
        if harness:
            return Classification(_F, R.TESTS_INTERNAL_ERROR)
        return Classification(_B, R.PYTEST_INTERNAL_ERROR)
    if exit_code == 4:
        conftest = _CONFTEST_IMPORT in output
        if conftest and _all_third_party(output, paths):
            return Classification(_B, R.MISSING_PYTHON_MODULE)
        if not harness and _PLUGIN_MISSING.search(output):
            return Classification(_B, R.PYTEST_PLUGIN_UNAVAILABLE)
        if not harness and _PATH_NOT_FOUND in output:
            return Classification(_B, R.INVALID_TEST_PATH)
        if conftest:
            return Classification(_F, R.TESTS_COLLECTION_ERROR)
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
) -> Classification:
    """The outcome and reason code of one command result. `status` is the execution status
    (CommandStatus value), `reason` the runtime's fixed code, `output` the decoded, unredacted
    output, `changes` the changeset and `baseline_paths` the baseline manifest's paths."""
    if status == "PASSED":
        if is_pytest(argv) and _nothing_executed(output):
            return Classification(_B, R.NO_TESTS_EXECUTED)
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
