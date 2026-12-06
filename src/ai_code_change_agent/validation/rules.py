"""Deterministic changeset rules (no model involvement)."""

import re
from collections import Counter
from collections.abc import Mapping, Sequence

from ai_code_change_agent.agents.coding.schemas import ImplementationPlan
from ai_code_change_agent.application.workspaces.errors import UnsafePathError
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.application.workspaces.paths import (
    is_protected,
    is_test_harness_control,
    plan_test_path,
    validate_relative_path,
)
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.validation.schemas import CheckKind, CheckRecord, CheckStatus

P, F, B = CheckStatus.PASSED, CheckStatus.FAILED, CheckStatus.BLOCKED
TAMPER_RISK = "test_evidence_tamper_risk"
# Substrings of lines a change ADDS to .py files that can end pytest early, rewrite its reports or
# reach the platform's result capture. A bar-raiser, not a boundary: trivially bypassed with
# getattr or string tricks, and a legitimate line can match (docs/SECURITY.md).
TAMPER_PATTERNS = (
    "os._exit",
    "pytest.exit(",
    # registering, removing or blocking plugins (queries such as .hasplugin are left alone)
    ".pluginmanager.register",
    ".pluginmanager.unregister",
    ".pluginmanager.set_blocked",
    # hooks that replace a test's call, rewrite or drop collected items, or rewrite the outcome
    "pytest_runtest_makereport",
    "pytest_runtest_logreport",
    "pytest_pyfunc_call",
    "pytest_collection_modifyitems",
    "pytest_sessionfinish",
    "collect_ignore",
    ".runtest =",
    # fix wave 2: replacing or wrapping a test's setup, call or whole protocol, forcing a hook's
    # result, and skipping collection from a hook (the setup hook is also the usual place for a
    # custom skip marker: an added one is a false positive the operator reviews)
    "pytest_runtest_call",
    "pytest_runtest_setup",
    "pytest_runtest_protocol",
    "force_result",
    "force_exception",
    "pytest_ignore_collect",
    # fix wave 3: replacing a test's body under its own node id at collection (the selection
    # check compares ids, so it cannot see a different function behind the same id)
    "pytest_pycollect_makeitem",
    "pytest_itemcollected",
    "callobj",
    # walking frames or the heap (to read the platform's nonce or rewrite its state)
    "_getframe",
    "f_locals",
    "gc.get_objects",
    "acca_pytest",
    "ACCA-PYTEST",
)


# setattr(item, "runtest", ...) with any spacing or quotes (item.runtest = ... is a substring above)
TAMPER_REGEXES = (re.compile(r"""setattr\(\s*[^,]+,\s*['"]runtest['"]"""),)


def _tampers(line: str) -> bool:
    return any(p in line for p in TAMPER_PATTERNS) or any(r.search(line) for r in TAMPER_REGEXES)


def _list(paths: Sequence[str]) -> str:
    return ", ".join(sorted(paths)[:10])


def changeset_present(changes: Sequence[FileChange]) -> CheckRecord:
    return CheckRecord(
        kind=CheckKind.CHANGESET_PRESENT,
        status=P if changes else F,
        detail=None if changes else "no_changes",
    )


def path_safety(changes: Sequence[FileChange]) -> CheckRecord:
    bad = []
    for c in changes:
        try:
            if validate_relative_path(c.path) != c.path:
                bad.append(c.path)
        except UnsafePathError:
            bad.append(c.path)
    return CheckRecord(
        kind=CheckKind.PATH_SAFETY,
        status=F if bad else P,
        detail=f"unsafe paths: {_list(bad)}" if bad else None,
    )


def protected_paths(changes: Sequence[FileChange]) -> CheckRecord:
    bad = [c.path for c in changes if is_protected(c.path)]
    return CheckRecord(
        kind=CheckKind.PROTECTED_PATHS,
        status=F if bad else P,
        detail=f"protected paths changed: {_list(bad)}" if bad else None,
    )


def test_harness_controls(changes: Sequence[FileChange], plan: ImplementationPlan) -> CheckRecord:
    """A harness control file is allowed only when the approved plan names that exact path."""
    listed = {change.path for change in plan.changes} | set(plan.tests)
    bad = [c.path for c in changes if is_test_harness_control(c.path) and c.path not in listed]
    return CheckRecord(
        kind=CheckKind.TEST_HARNESS,
        status=F if bad else P,
        detail=f"test_harness_control_unapproved: {_list(bad)}" if bad else None,
    )


def plan_scope(changes: Sequence[FileChange], plan: ImplementationPlan) -> CheckRecord:
    """Every change must be a file the approved plan named, with a compatible operation. Test
    files the plan listed under `tests` (as the exact entry or as the entry's leading path) may
    be created or modified."""
    allowed = {pc.path: pc.operation for pc in plan.changes}
    tests = set(plan.tests) | {p for e in plan.tests if (p := plan_test_path(e))}
    bad = []
    for c in changes:
        op = allowed.get(c.path)
        if op is None and c.path in tests and c.op is not ChangeOp.DELETE:
            continue
        if op is None or (op == "delete") != (c.op is ChangeOp.DELETE):
            bad.append(c.path)
    return CheckRecord(
        kind=CheckKind.PLAN_SCOPE,
        status=F if bad else P,
        detail=f"outside the approved plan: {_list(bad)}" if bad else None,
    )


def change_limits(changes: Sequence[FileChange], profile: RepositoryProfile) -> CheckRecord:
    size = sum(len(c.content or b"") for c in changes)
    lim = profile.limits
    if len(changes) > lim.max_files_changed:
        return CheckRecord(kind=CheckKind.CHANGE_LIMITS, status=F, detail="too_many_files")
    if size > lim.max_diff_bytes:
        return CheckRecord(kind=CheckKind.CHANGE_LIMITS, status=F, detail="diff_too_large")
    return CheckRecord(kind=CheckKind.CHANGE_LIMITS, status=P)


def added_lines(new: bytes | None, old: bytes | None) -> list[str]:
    """Lines of `new` that `old` does not have (as a multiset; order and moves ignored)."""
    before = Counter((old or b"").decode("utf-8", "replace").splitlines())
    added: list[str] = []
    for line in (new or b"").decode("utf-8", "replace").splitlines():
        if before[line] > 0:
            before[line] -= 1
        else:
            added.append(line)
    return added


def test_evidence_tamper(
    changes: Sequence[FileChange], baseline_text: Mapping[str, bytes]
) -> CheckRecord:
    """BLOCKED (never repaired) when a line the change adds to a .py file matches a pattern that
    can manipulate test results. `baseline_text` holds the baseline content of modified files; a
    modified file whose baseline could not be read counts every line as added."""
    hits: list[str] = []
    for c in changes:
        if c.op is ChangeOp.DELETE or not c.path.endswith(".py"):
            continue
        old = baseline_text.get(c.path) if c.op is ChangeOp.MODIFY else None
        if any(_tampers(line) for line in added_lines(c.content, old)):
            hits.append(c.path)
    return CheckRecord(
        kind=CheckKind.TEST_EVIDENCE_INTEGRITY,
        status=B if hits else P,
        detail=f"{TAMPER_RISK}: {_list(hits)}" if hits else None,
        reason_code=TAMPER_RISK if hits else None,
    )
