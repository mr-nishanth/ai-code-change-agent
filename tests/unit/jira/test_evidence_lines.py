"""Jira and pull request wording for platform-captured test evidence: fixed counts only, a hint
for every new blocking code, never advice that a BLOCKED evidence code is temporary."""

from datetime import UTC, datetime

from ai_code_change_agent.application.jira.comment_lines import BLOCKED_HINTS, evidence_summary
from ai_code_change_agent.validation.classification import ReasonCode
from ai_code_change_agent.validation.eligibility import REFUSAL_CODES
from ai_code_change_agent.validation.schemas import (
    ChangesetTests,
    CheckStatus,
    CommandRecord,
    EvidenceBinding,
    ResultEvidence,
    RunnerCounts,
)

NEW_CODES = {
    ReasonCode.TEST_RESULT_MISSING,
    ReasonCode.TEST_RESULT_INVALID,
    ReasonCode.TEST_RESULT_INCONSISTENT,
    ReasonCode.TESTS_INTERRUPTED,
    ReasonCode.CHANGESET_TESTS_NOT_EXECUTED,
    ReasonCode.TEST_RESULT_UNSUPPORTED_RUNNER,
    ReasonCode.TEST_EVIDENCE_TAMPER_RISK,
    ReasonCode.NO_REQUIRED_TEST_COMMAND,
    ReasonCode.SOURCE_CHANGE_UNVALIDATED,
    ReasonCode.UNSUPPORTED_SOURCE_TECHNOLOGY,
}
NOW = datetime(2026, 12, 1, tzinfo=UTC)
BINDING = EvidenceBinding(
    attempt_id="a", command_id="test", argv_sha256="0" * 64, changeset_sha256="1" * 64,
    started_at=NOW, ended_at=NOW,
)  # fmt: skip


def test_every_new_code_has_a_fixed_hint_that_never_says_temporary() -> None:
    for code in {
        *NEW_CODES,
        *REFUSAL_CODES - {"validation_not_passed"},
        "execution_image_outdated",
    }:
        hint = BLOCKED_HINTS[str(code)]
        assert hint and "temporar" not in hint and "retry" not in hint.lower(), code


def _record(evidence: ResultEvidence | None) -> CommandRecord:
    return CommandRecord(
        command_id="test", kind="test", status="PASSED", exit_code=0, duration_ms=1,
        outcome=CheckStatus.PASSED, repair_eligible=False, evidence=evidence,
    )  # fmt: skip


def test_the_summary_states_counts_only() -> None:
    runner = RunnerCounts(
        exitstatus=0, collected=5, passed=3, failed=0, errors=0, skipped=1, xfailed=1,
        xpassed=0, not_run=0, deselected=2, session_complete=True, interrupted=False,
    )  # fmt: skip
    tests = ChangesetTests(
        attribution="baseline", test_files_created=1, test_files_modified=1,
        test_files_deleted=0, introduced=2, introduced_passed=1, removed=0,
        not_passed_samples=["tests/test_x.py::test_secret_name"],
    )  # fmt: skip
    verified = ResultEvidence(
        exit_code=0, process_status="PASSED", timed_out=False, output_truncated=False,
        runner=runner, verification="verified", attestation="in_process",
        frame_sha256="2" * 64, binding=BINDING, changeset_tests=tests,
    )  # fmt: skip
    assert evidence_summary(_record(verified)) == (
        "verified in-process: 3 passed, 0 failed, 0 errors, 1 skipped, 1 xfailed, 0 xpassed, "
        "2 deselected of 5 collected; change tests: 1 of 2 passed"
    )
    missing = ResultEvidence(
        exit_code=0, process_status="PASSED", timed_out=False, output_truncated=False,
        verification="missing", reason_code="test_result_missing", binding=BINDING,
    )  # fmt: skip
    assert evidence_summary(_record(missing)) == "platform test evidence missing"
    assert evidence_summary(_record(None)) == ""
    assert "test_secret_name" not in evidence_summary(_record(verified))
