"""Lines of model-written text for a Jira comment: one line, bounded, never a possible secret.

Stored plans are scanned as JSON, where escaping can hide a secret from the detector (an escaped
quote ends an assigned value early); a comment holds the decoded text, so it is scanned again."""

import re

from ai_code_change_agent.agents.coding.schemas import ImplementationPlan
from ai_code_change_agent.application.artifacts.redaction import find_secrets
from ai_code_change_agent.application.jira.task_options import TASK_OPTION_UNRECOGNISED
from ai_code_change_agent.application.workspaces.errors import WORKSPACE_LIMIT_HINTS
from ai_code_change_agent.validation.schemas import CheckStatus, CommandRecord, ValidationReport

WITHHELD = "[withheld: possible secret]"
DETAIL_LINES = 8  # result lines in one comment; the rest is counted, never silently dropped
BLOCKED_HEADLINE = (
    "Validation could not be completed (BLOCKED). This is not a verdict on the generated code."
)
# A BLOCKED attempt that preparation ended, not validation: preparation found no execution image
# for the profile's toolchain (orchestration.steps.dependency_preparation), or a dependency policy
# failure (`dependency_*`) ended it at any working phase.
NO_EXECUTION_IMAGE = "no_execution_image_for_toolchain"
# A BLOCKED attempt that planning ended before any agent run because of the Story's task options
# (orchestration.steps.CodeChangeSteps.plan): not validation's either.
VALIDATION_OPT_OUT_NOT_ENABLED = "validation_opt_out_not_enabled"
VALIDATION_OPT_OUT_NOT_SUPPORTED_FOR_REVISION = "validation_opt_out_not_supported_for_revision"
PLANNING_BLOCKS = frozenset(
    {
        TASK_OPTION_UNRECOGNISED,
        VALIDATION_OPT_OUT_NOT_ENABLED,
        VALIDATION_OPT_OUT_NOT_SUPPORTED_FOR_REVISION,
    }
)
_DEPENDENCY = "dependency_"
_INFRA_HINT = (
    "Docker or the validation runtime was unavailable (daemon, container start, execution image "
    "or the repository read); an operator must check the worker host"
)
# One short fixed hint per blocking code (validation/classification.py ReasonCode, the
# workflow's own codes, workspace limits). Never derived from command output.
BLOCKED_HINTS: dict[str, str] = {
    TASK_OPTION_UNRECOGNISED: (
        "the issue's task-options field holds a value that is not one of the known options "
        "(Skip validation, No new tests, No new test files, No test file changes); fix the field "
        "and file a new issue"
    ),
    VALIDATION_OPT_OUT_NOT_ENABLED: (
        "the issue asked to skip validation, but unvalidated delivery is not allowed here "
        "(ALLOW_UNVALIDATED_DELIVERY is off); remove the option, or an operator must enable it"
    ),
    VALIDATION_OPT_OUT_NOT_SUPPORTED_FOR_REVISION: (
        "a review revision cannot skip validation: the existing pull request's body could not be "
        "corrected to say NOT VALIDATED; remove the option before requesting a revision"
    ),
    "validation_opt_out_not_requested": (
        "the validation report skipped validation but this attempt's recorded task options never "
        "asked for it; a person must investigate"
    ),
    "validation_opted_out": (
        "validation was skipped on the issue's request (task option Skip validation): no command "
        "ran, which is never a pass"
    ),
    "task_option_violated": (
        "the change creates, changes or adds tests although the issue's task options forbid it"
    ),
    "validation_infrastructure_unavailable": _INFRA_HINT,
    "validation_command_not_found": (
        "a validation command is not installed in the execution image; an operator must fix "
        "the repository profile or the image"
    ),
    "no_tests_executed": (
        "the test command ran but executed no test that passed (every test was skipped, "
        "deselected, xfailed or only collected)"
    ),
    "test_result_missing": (
        "the test command exited 0 but the platform's pytest result record is missing (the "
        "process ended before pytest finished, or the repository disabled the platform's "
        "result plugin); a printed summary is never accepted as evidence"
    ),
    "test_result_invalid": (
        "the platform's pytest result record was malformed, duplicated, oversized or not bound "
        "to this run"
    ),
    "test_result_inconsistent": (
        "the platform's pytest result record contradicts the exit status (failures or errors "
        "with exit 0, or collected tests without a final outcome)"
    ),
    "tests_interrupted": (
        "the pytest session was interrupted or stopped early (pytest.exit, KeyboardInterrupt "
        "or a stop request), so not every collected test ran"
    ),
    "changeset_tests_not_executed": (
        "none of the tests the change added passed in any required test command: they were "
        "skipped, xfailed, deselected or not collected"
    ),
    "test_selection_changed": (
        "the change can alter what pytest selects (pytest configuration, a conftest.py, setup.py, "
        "a pytest_plugins module or an added hook) and existing tests were hidden compared with "
        "the baseline (fewer or other tests collected, more deselected, a file that failed to "
        "collect no longer "
        "collected, or that could not be checked); a person must review the change"
    ),
    "baseline_collection_failed": (
        "the platform's collect-only run on the baseline tree did not complete (a timeout, the "
        "container or a workspace limit), so the change's tests could not be attributed; an "
        "operator should check the worker host and the profile's test timeout"
    ),
    "test_result_unsupported_runner": (
        "the test command is not pytest, or uses a pytest plugin whose results the platform "
        "cannot verify (pytest-xdist, pytest-rerunfailures, flaky)"
    ),
    "test_evidence_tamper_risk": (
        "the change adds code that can end pytest early, rewrite or drop its results or read the "
        "platform's capture (os._exit, pytest.exit, plugin registration, report, call, collection "
        "or session hooks, collect_ignore, frame or heap walks); a person must review the change"
    ),
    "no_required_test_command": "the repository profile defines no required test command",
    "source_change_unvalidated": (
        "no passing test imports the changed file (statically, directly or through other "
        "modules), or a deleted module is still imported; a test that imports it must pass"
    ),
    "unsupported_source_technology": (
        "the change touches a technology this Python-only platform cannot validate (JavaScript, "
        "TypeScript, Java, a Node build manifest or another non-Python source); a person must "
        "deliver it"
    ),
    "execution_image_outdated": (
        "the execution image predates platform test result capture; an operator must rebuild "
        "it (make image-build) and point WORKSPACE_IMAGE at the new tag"
    ),
    "validation_report_inconsistent": (
        "the validation report contradicts itself; an operator must check the worker version"
    ),
    "validation_evidence_missing": (
        "the validation report has no verified platform test evidence for every required test "
        "command"
    ),
    "validation_evidence_mismatch": (
        "the validation report's test evidence is not bound to this attempt and changeset"
    ),
    "command_timeout": "a validation command ran out of its time budget",
    "command_error": "a validation command could not run to a verdict",
    "command_blocked": "the platform's command policy refused a command of the repository profile",
    "command_rejected_by_policy": (
        "the platform's command policy refused a command of the repository profile"
    ),
    "command_killed": "a validation command was killed (a signal, or out of memory)",
    "command_failed": "a validation command failed",
    "test_runner_missing": (
        "pytest is not installed in the validation environment; declare it as a test dependency "
        "of the repository"
    ),
    "pytest_plugin_unavailable": (
        "a pytest plugin or marker the tests need (for example pytest-asyncio, pytest-cov or "
        "pytest-mock) is not active in the validation environment (not installed, or not loaded "
        "by the platform); declare it as a test dependency of the repository or see the "
        "troubleshooting runbook"
    ),
    "pytest_plugin_conflict": (
        "a pytest plugin was registered twice (by the platform and by the repository's own "
        "configuration); see the troubleshooting runbook"
    ),
    "missing_python_module": (
        "a third-party module the tests import is not installed; declare it as a dependency of "
        "the repository"
    ),
    "tests_collection_error": "pytest could not collect the tests",
    "tests_internal_error": "pytest stopped with an internal error",
    "pytest_internal_error": (
        "pytest stopped with an internal error that could not be attributed to the change"
    ),
    "invalid_test_path": "the test command names a test path that does not exist",
    "test_configuration_invalid": "the repository's pytest configuration is invalid",
    "changeset_tests_not_collected": "pytest collected none of the tests the change touched",
    "tests_present_not_collected": (
        "the repository has test files but pytest collected none (check testpaths and test "
        "file naming)"
    ),
    "no_tests_found": "the repository has no tests pytest can collect",
    "profile_defines_no_test_command": "the repository profile defines no test command",
    "static_checks_failed": "the commands did not run because a static check failed",
    "rebuilt_tree_differs": "the rebuilt workspace does not match the validated change",
    "unsupported_toolchain": (
        "the repository profile does not name exactly one toolchain the platform can validate "
        "(only Python); nothing was executed"
    ),
    "coverage_record_invalid": (
        "the toolchain's validation returned an invalid source-coverage result; an operator "
        "must check the validation adapter"
    ),
    "no_checks_recorded": "validation recorded no checks",
    **WORKSPACE_LIMIT_HINTS,
}
_DEFAULT_HINT = (
    "validation could not run to a verdict; an operator must check the validation environment "
    "and the repository's test setup"
)


_ELLIPSIS = "..."
_SENTENCE_END = re.compile(r"[.!?]\)?(?= )")


def shorten(line: str, limit: int) -> str:
    """`line` in at most `limit` characters. A cut one ends with an ellipsis, after the last whole
    sentence, else the last whole word, that keeps at least half of the room."""
    if len(line) <= limit:
        return line
    room = limit - len(_ELLIPSIS) - 1  # the space before the ellipsis after a sentence
    ends = [m.end() for m in _SENTENCE_END.finditer(line[: room + 1])]
    if ends and ends[-1] >= room // 2:
        return f"{line[: ends[-1]]} {_ELLIPSIS}"
    space = line.rfind(" ", 0, room + 2)
    if space >= room // 2:
        return line[:space].rstrip(" ,;:") + _ELLIPSIS
    return line[: limit - len(_ELLIPSIS)] + _ELLIPSIS


def safe_line(text: str, limit: int) -> str:
    """`text` on one line, cut to `limit` characters; WITHHELD when the platform's secret detector
    flags it. The whole text is scanned before the cut, so a cut never hides a secret."""
    line = " ".join(text.split())
    return WITHHELD if find_secrets(text) or find_secrets(line) else line[:limit]


def safe_prose(text: str, limit: int) -> str:
    """`safe_line` for sentences a person reads: shortened at a sentence or word boundary."""
    return shorten(safe_line(text, len(text)), limit)


def clarification_detail(plan: ImplementationPlan) -> str:
    """The planner's summary and its questions for a Story that needs clarification (bounded)."""
    questions = "".join(f"- {safe_prose(q, 300)}\n" for q in plan.clarification_questions[:10])
    return (
        f"Summary: {safe_prose(plan.summary, 300)}\n"
        f"Questions to answer in the issue before a new attempt:\n{questions}"
    )


def branch_exists_line(branch: str) -> str:
    """Why `branch_conflict` stopped delivery, and what a person can do about it."""
    return (
        f"Branch {safe_line(branch, 200)} already exists in the repository with commits that are "
        "not this delivery's, so it was not changed. Rename or delete that branch, or add {id} to "
        "GIT_BRANCH_FORMAT so that every attempt gets its own name.\n"
    )


def blocked_by_validation(status: str, failure_code: str | None) -> bool:
    """A BLOCKED attempt that validation ended (so its comment carries the BLOCKED notice and the
    validation detail); preparation and dependency blocks are not validation's."""
    code = failure_code or ""
    return (
        status == "BLOCKED"
        and not code.startswith(_DEPENDENCY)
        and code != NO_EXECUTION_IMAGE
        and code not in PLANNING_BLOCKS
    )


def blocked_notice(code: str | None) -> str:
    """The fixed BLOCKED wording, then the reason code with its short fixed hint."""
    code = code or "validation_blocked"
    hint = BLOCKED_HINTS.get(code, _DEFAULT_HINT)
    return f"{BLOCKED_HEADLINE}\nHint ({safe_line(code, 64)}): {hint}.\n"


def evidence_summary(command: CommandRecord) -> str:
    """The platform-captured test evidence of a command in one fixed line (counts only; never
    node ids or output). Empty for a command without evidence."""
    ev = command.evidence
    if ev is None:
        return ""
    parts = []
    if ev.runner is not None:
        r = ev.runner
        label = "verified in-process" if ev.verified else f"reported in-process, {ev.verification}"
        parts.append(
            f"{label}: {r.passed} passed, {r.failed} failed, {r.errors} errors, "
            f"{r.skipped} skipped, {r.xfailed} xfailed, {r.xpassed} xpassed, "
            f"{r.deselected} deselected of {r.collected} collected"
        )
    elif ev.verification in ("missing", "invalid"):
        parts.append(f"platform test evidence {ev.verification}")
    tests = ev.changeset_tests
    if tests is not None and tests.attribution != "not_required":
        parts.append(f"change tests: {tests.introduced_passed} of {tests.introduced} passed")
    return "; ".join(parts)


def validation_detail(report: ValidationReport) -> str:
    """Why independent validation did not pass: FAILED checks (kind and fixed detail), then
    BLOCKED and SKIPPED checks, then commands whose outcome is FAILED, BLOCKED or SKIPPED, each
    under its own label (never command output, never PASS wording for a skip). At most
    DETAIL_LINES lines and a count of the rest. Empty when nothing failed, blocked or skipped."""
    lines = [
        f"{c.kind.value}: {c.detail or c.status.value}"
        for c in report.checks
        if c.status is CheckStatus.FAILED
    ]
    lines += [
        f"blocked check {c.kind.value} ({c.reason_code or 'blocked'})"
        + (f": {c.detail}" if c.detail and c.detail != c.reason_code else "")
        for c in report.checks
        if c.status is CheckStatus.BLOCKED
    ]
    lines += [
        f"skipped check {c.kind.value} (not run, not a pass): {c.reason_code or c.detail}"
        for c in report.checks
        if c.status is CheckStatus.SKIPPED
    ]
    outcomes = [(c, c.outcome) for c in report.commands]
    lines += [
        f"command {c.command_id}: {c.status}" + (f" ({c.reason})" if c.reason else "")
        for c, outcome in outcomes
        if outcome is CheckStatus.FAILED
    ]
    lines += [
        f"blocked command {c.command_id}"
        + (f" (exit {c.exit_code})" if c.exit_code is not None else "")
        + f": {c.reason_code or c.reason or 'blocked'}"
        + (f" ({summary})" if (summary := evidence_summary(c)) else "")
        for c, outcome in outcomes
        if outcome is CheckStatus.BLOCKED
    ]
    lines += [
        f"skipped command {c.command_id} (not run, not a pass)"
        for c, outcome in outcomes
        if outcome is CheckStatus.SKIPPED
    ]
    if not lines:
        return ""
    shown = "".join(f"- {safe_line(ln, 320)}\n" for ln in lines[:DETAIL_LINES])
    rest = len(lines) - DETAIL_LINES
    more = f"- [... {rest} more results omitted]\n" if rest > 0 else ""
    return "Validation detail:\n" + shown + more
