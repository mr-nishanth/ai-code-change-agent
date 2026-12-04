"""The pure parts of bounded self-correction: failing-test extraction, the failure fingerprint,
the why-note and the capped, redacted repair feedback."""

import pytest

from ai_code_change_agent.domain.changes.errors import ChangeValidationError
from ai_code_change_agent.domain.changes.models import RepairEvidence
from ai_code_change_agent.orchestration.repair import (
    FEEDBACK_MAX_CHARS,
    RepairCycle,
    failing_tests,
    failure_fingerprint,
    is_actionable,
    no_progress,
    repair_evidence,
    repair_feedback,
    repair_note,
)
from ai_code_change_agent.validation.decision import commands_check, required_tests
from ai_code_change_agent.validation.schemas import (
    ChangedFile,
    CheckKind,
    CheckRecord,
    CheckStatus,
    CommandRecord,
    Decision,
    ValidationReport,
)

PYTEST_OUT = """\
tests/test_a.py::test_one PASSED
tests/test_a.py::test_two FAILED
=========================== short test summary info ============================
FAILED tests/test_a.py::test_two - AssertionError: assert 'Hello' == 'Goodbye'
ERROR tests/test_b.py::test_three[param-1] - ValueError
ERROR tests/test_c.py
1 failed, 1 passed, 2 errors in 0.53s
"""


def report(
    output: str = PYTEST_OUT, *, checks: list[CheckRecord] | None = None
) -> ValidationReport:
    return ValidationReport(
        decision=Decision.FAILED,
        base_commit_sha="c" * 40,
        validation_policy="strict",
        changeset_sha256="d" * 64,
        changed_files=[ChangedFile(path="app/greeting.py", operation="modify", size=3, sha256=None)],
        checks=checks if checks is not None else [
            CheckRecord(kind=CheckKind.COMMANDS, status=CheckStatus.FAILED, detail="test failed")
        ],
        commands=[
            CommandRecord(command_id="lint", kind="lint", status="PASSED", exit_code=0,
                          duration_ms=5, output_tail="All checks passed"),
            CommandRecord(command_id="test", kind="test", status="FAILED", exit_code=1,
                          duration_ms=530, output_tail=output),
        ],
    )  # fmt: skip


CYCLE = RepairCycle(failed_cycle=1, max_cycles=3)


def test_failing_test_ids_come_from_pytest_summary_and_verbose_lines() -> None:
    assert failing_tests(PYTEST_OUT) == [
        "tests/test_a.py::test_two",
        "tests/test_b.py::test_three[param-1]",
        "tests/test_c.py",
    ]
    assert failing_tests("error: no tests") == []


def test_the_fingerprint_ignores_durations_but_not_the_failing_tests() -> None:
    same = report(PYTEST_OUT.replace("0.53s", "9.81s"))
    assert failure_fingerprint(report()) == failure_fingerprint(same)
    other = report(PYTEST_OUT.replace("test_two", "test_four"))
    assert failure_fingerprint(report()) != failure_fingerprint(other)


def test_the_fingerprint_of_a_command_without_tests_uses_its_error_head() -> None:
    a = report("app/x.py:1:1: E999 SyntaxError at 0x7f00aa\nFound 1 error")
    b = report("app/x.py:2:9: E999 SyntaxError at 0x7f00bb\nFound 1 error")
    c = report("app/x.py:1:1: F401 unused import\nFound 1 error")
    assert failure_fingerprint(a) == failure_fingerprint(b)
    assert failure_fingerprint(a) != failure_fingerprint(c)


def test_no_progress_needs_the_same_failure_and_the_same_change() -> None:
    assert no_progress("f", "c", "f", "c")
    assert not no_progress("f", "c", "f", "other change")
    assert not no_progress("f", "c", "g", "c")
    assert not no_progress(None, None, "f", "c")


def test_a_report_without_a_failed_check_or_command_is_not_actionable() -> None:
    assert is_actionable(report())
    empty = report(checks=[]).model_copy(update={"commands": []})
    assert not is_actionable(empty)


def test_the_note_is_one_bounded_line_naming_checks_commands_and_tests() -> None:
    note = repair_note(report(), CYCLE)
    assert note == (
        "cycle 2/3; failed checks: commands; failed commands: test; failing tests: "
        "tests/test_a.py::test_two, tests/test_b.py::test_three[param-1], tests/test_c.py"
    )
    hostile = report("FAILED tests/t.py::test_\u202ex\x1b[31m\n" * 3)
    assert "\u202e" not in repair_note(hostile, CYCLE) and "\x1b" not in repair_note(hostile, CYCLE)
    evidence = repair_evidence(report(), "e" * 64, CYCLE)
    assert isinstance(evidence, RepairEvidence) and evidence.note == note


def test_the_feedback_carries_budget_evidence_and_trimmed_redacted_output() -> None:
    secret = "AKIA" + "ABCDEFGHIJKLMNOP"
    text = repair_feedback(
        report(PYTEST_OUT + f"aws_key = {secret}\n" + "x" * 5000),
        CYCLE,
        previous_summary="Changed the greeting\nand nothing else",
    )
    assert text.startswith("Repair cycle 2 of 3 (1 more after this one")
    assert "- commands: did not pass: test" in text  # the FAILED command ids, never a label
    assert "- test (FAILED, exit 1)" in text and "lint" not in text.split("Relevant output")[0]
    assert "failing tests: tests/test_a.py::test_two" in text
    assert "Files the failed cycle changed: app/greeting.py (modify)" in text
    assert "Your summary of the failed cycle: Changed the greeting and nothing else" in text
    assert secret not in text
    assert len(text) <= FEEDBACK_MAX_CHARS
    assert "x" * 1600 not in text  # each command's output is trimmed


def test_the_feedback_is_capped() -> None:
    many = [
        CheckRecord(kind=CheckKind.PLAN_SCOPE, status=CheckStatus.FAILED, detail="d" * 500)
        for _ in range(40)
    ]
    assert len(repair_feedback(report(checks=many), CYCLE)) == FEEDBACK_MAX_CHARS


def test_the_feedback_says_when_the_previous_correction_failed_the_same_way() -> None:
    fp = failure_fingerprint(report())
    assert "failed in exactly the same way" in repair_feedback(
        report(), CYCLE, previous_fingerprint=fp
    )
    assert "failed in exactly the same way" not in repair_feedback(
        report(), CYCLE, previous_fingerprint="0" * 64
    )


def test_repair_evidence_is_validated() -> None:
    with pytest.raises(ChangeValidationError, match="repair_evidence_invalid"):
        RepairEvidence("not-a-hash", "e" * 64, "note")
    with pytest.raises(ChangeValidationError, match="repair_note_invalid"):
        RepairEvidence("f" * 64, "e" * 64, "two\nlines")


# ----- only FAILED evidence reaches the agent (BLOCKED and SKIPPED never do) --------------------


def _mixed() -> ValidationReport:
    """lint FAILED (actionable); test BLOCKED (nothing collected); a mandatory SKIPPED check."""
    return report(
        checks=[
            CheckRecord(kind=CheckKind.COMMANDS, status=CheckStatus.FAILED, detail="lint failed"),
            CheckRecord(
                kind=CheckKind.REQUIRED_TESTS,
                status=CheckStatus.BLOCKED,
                detail="tests could not run: test (no_tests_found)",
                reason_code="no_tests_found",
            ),
            CheckRecord(
                kind=CheckKind.ACCEPTANCE_EVIDENCE,
                status=CheckStatus.SKIPPED,
                reason_code="static_checks_failed",
            ),
        ]
    ).model_copy(
        update={
            "commands": [
                CommandRecord(command_id="lint", kind="lint", status="FAILED", exit_code=1,
                              duration_ms=5, output_tail="app/x.py:1:1: F401 unused import",
                              outcome=CheckStatus.FAILED, reason_code="command_failed",
                              repair_eligible=True),
                CommandRecord(command_id="test", kind="test", status="FAILED", exit_code=5,
                              duration_ms=9, output_tail="BLOCKED-ONLY OUTPUT no tests ran",
                              outcome=CheckStatus.BLOCKED, reason_code="no_tests_found",
                              repair_eligible=False),
            ]
        }
    )  # fmt: skip


def test_blocked_and_skipped_results_never_enter_the_feedback_note_or_fingerprint() -> None:
    mixed = _mixed()
    text = repair_feedback(mixed, CYCLE)
    assert "- commands: did not pass: lint" in text and "- lint (FAILED, exit 1)" in text
    assert "F401" in text
    assert "BLOCKED-ONLY OUTPUT" not in text and "required_tests" not in text
    assert "- test (" not in text and "acceptance_evidence" not in text
    note = repair_note(mixed, CYCLE)
    assert note == "cycle 2/3; failed checks: commands; failed commands: lint"
    only_failed = mixed.model_copy(update={"commands": [mixed.commands[0]]})
    assert failure_fingerprint(mixed) == failure_fingerprint(only_failed)


def test_a_report_with_only_blocked_results_is_not_actionable() -> None:
    mixed = _mixed()
    blocked = mixed.model_copy(
        update={"checks": [mixed.checks[1], mixed.checks[2]], "commands": [mixed.commands[1]]}
    )
    assert not is_actionable(blocked)
    assert is_actionable(mixed)


def test_a_command_without_an_outcome_is_judged_as_before() -> None:
    """A record stored before outcomes existed (or a fake): anything but PASSED is FAILED."""
    legacy = report(checks=[]).model_copy(
        update={
            "commands": [
                CommandRecord(command_id="test", kind="test", status="ERROR", exit_code=None,
                              duration_ms=1, output_tail="boom"),
            ]
        }
    )  # fmt: skip
    assert is_actionable(legacy)
    assert "- test (ERROR)" in repair_feedback(legacy, CYCLE)


def _aggregated(blocked_code: str) -> ValidationReport:
    """lint FAILED and test BLOCKED, aggregated by the real decision functions: the FAILED
    commands check's own detail names the blocked test command too."""
    commands = [
        CommandRecord(command_id="lint", kind="lint", status="FAILED", exit_code=1,
                      duration_ms=5, output_tail="app/x.py:1:1: F401 unused import",
                      outcome=CheckStatus.FAILED, reason_code="command_failed",
                      repair_eligible=True),
        CommandRecord(command_id="test", kind="test", status="FAILED", exit_code=2,
                      duration_ms=9, output_tail="BLOCKED-ONLY OUTPUT",
                      outcome=CheckStatus.BLOCKED, reason_code=blocked_code,
                      repair_eligible=False),
    ]  # fmt: skip
    checks = [required_tests(commands), commands_check(commands, "standard")]
    assert checks[1].status is CheckStatus.FAILED and blocked_code in str(checks[1].detail)
    return report(checks=checks).model_copy(update={"commands": commands})


def test_blocked_command_labels_never_reach_the_feedback_or_the_fingerprint() -> None:
    mixed = _aggregated("missing_python_module")
    text = repair_feedback(mixed, CYCLE)
    assert "- commands: " in text and "lint" in text and "F401" in text
    assert "missing_python_module" not in text and "test=" not in text
    assert "BLOCKED" not in text and "required_tests" not in text
    assert failure_fingerprint(mixed) == failure_fingerprint(_aggregated("no_tests_found"))
