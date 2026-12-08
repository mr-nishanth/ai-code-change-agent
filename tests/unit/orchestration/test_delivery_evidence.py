"""Workflow behaviour of platform-captured test evidence (F): a verified pass proceeds; a FAILED
run repairs within the budget; BLOCKED evidence (missing, invalid, interrupted, the change's own
tests not executed, tamper risk) ends the attempt BLOCKED without a repair cycle; a report whose
evidence is missing, unverified or bound to something else never reaches the publisher, whoever
approved it; and the Jira comment and pull request body state the verified counts."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.agents.coding.schemas import ImplementationPlan
from ai_code_change_agent.application.artifacts.hashing import load_verified, store_model
from ai_code_change_agent.application.artifacts.models import ArtifactKind
from ai_code_change_agent.application.delivery.manifest import DeliveryManifest
from ai_code_change_agent.application.jira.comment_lines import BLOCKED_HEADLINE, BLOCKED_HINTS
from ai_code_change_agent.domain.changes.models import ApprovalDecision, ApprovalGate
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.orchestration.steps import CodeChangeSteps
from ai_code_change_agent.validation.schemas import CheckKind, ValidationReport
from tests.support.result_frames import OTHER_NONCE, captured, focus, frame, honest
from tests.support.workflow import FILES, GOOD, Rig, StubReader, make_rig
from tests.unit.execution.fakes import runs_tests

S = AttemptStatus
FAILING = ProcessResult(
    1,
    b"F\nFAILED tests/test_greeting.py::test_bye - assert 1\n1 failed in 0.01s\n",
    b"",
    False,
    False,
)


def on_test(*results: Any) -> Any:
    queue = list(results)

    def run(cli: list[str]) -> Any:
        if not runs_tests(cli):
            return ProcessResult(0, b"ok", b"", False, False)
        return queue.pop(0) if len(queue) > 1 else queue[0]

    return run


async def automatic(tmp_path: Path, *results: Any, max_repairs: int = 1) -> Rig:
    rig = await make_rig(tmp_path, approval_mode="automatic", max_repairs=max_repairs)
    rig.deps.runtime._runner.on_run = on_test(*results)  # type: ignore[attr-defined]
    return rig


async def run(rig: Rig) -> Any:
    await rig.runner.start(rig.attempt_id)
    return await rig.deps.changes.get_attempt(rig.attempt_id)


async def kinds(rig: Rig) -> list[ArtifactKind]:
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    return [m.kind for m in await rig.artifacts.list(CodeChangeSteps._scope(att))]


# ----- PASSED proceeds; FAILED repairs; BLOCKED spends nothing -------------------------------


async def test_verified_evidence_proceeds_to_a_draft_pull_request(tmp_path: Path) -> None:
    rig = await automatic(tmp_path, honest)
    att = await run(rig)
    assert att.status is S.COMPLETED and att.repair_count == 0
    assert len(rig.publisher.requests) == 1


async def test_a_failed_run_repairs_within_the_budget_and_then_passes(tmp_path: Path) -> None:
    rig = await automatic(tmp_path, FAILING, honest, max_repairs=1)
    att = await run(rig)
    assert att.status is S.COMPLETED and att.repair_count == 1
    assert "tests/test_greeting.py::test_bye" in str(rig.agent.feedback[1])


async def test_the_repair_budget_still_bounds_failures(tmp_path: Path) -> None:
    rig = await automatic(tmp_path, FAILING, max_repairs=1)
    rig.agent.edits = [{"app/greeting.py": GOOD}, {"app/greeting.py": GOOD + b"# retry\n"}]
    att = await run(rig)
    assert att.status is S.FAILED and att.failure_code == "validation_failed"
    assert att.repair_count == 1 and rig.publisher.requests == []


@pytest.mark.parametrize(
    ("result", "code"),
    [
        (ProcessResult(0, b"ok\n3 passed in 0.01s\n", b"", False, False), "test_result_missing"),
        (ProcessResult(0, frame(OTHER_NONCE), b"", False, False), "test_result_invalid"),
        (captured(0, b"", interrupted=True), "tests_interrupted"),
        (captured(0, b"", outcomes={"passed": 1, "failed": 1}), "test_result_inconsistent"),
        (captured(0, b"", unsupported=["xdist"]), "test_result_unsupported_runner"),
        (captured(0, b"", outcomes={"passed": 0, "skipped": 1}), "no_tests_executed"),
    ],
    ids=["missing", "invalid", "interrupted", "inconsistent", "unsupported", "nothing_executed"],
)
async def test_blocked_evidence_ends_blocked_without_a_cycle(
    tmp_path: Path, result: Any, code: str
) -> None:
    rig = await automatic(tmp_path, result, max_repairs=2)
    att = await run(rig)
    assert att.status is S.BLOCKED and att.failure_code == code
    # durable attempt state: no cycle spent, no repair evidence, no manifest, nothing published
    assert att.repair_count == 0 and att.repair_fingerprint is None and att.repair_note is None
    assert rig.agent.feedback == [None] and att.manifest_sha256 is None
    assert rig.publisher.requests == []
    assert ArtifactKind.DELIVERY_MANIFEST not in await kinds(rig)
    ((_, text),) = rig.reporter.reports
    assert BLOCKED_HEADLINE in text and f"Hint ({code}): {BLOCKED_HINTS[code]}" in text
    assert "Retryable: yes" not in text and "temporar" not in BLOCKED_HINTS[code]


async def test_the_changes_own_tests_skipped_blocks_without_a_cycle(tmp_path: Path) -> None:
    node = ("tests/test_greeting.py::test_bye", "tests/test_greeting.py", "skipped")
    rig = await automatic(
        tmp_path,
        captured(0, b"", outcomes={"passed": 1, "skipped": 1}, **focus(node)),
        max_repairs=2,
    )
    rig.agent.edits = [
        {"app/greeting.py": GOOD, "tests/test_greeting.py": b"def test_bye():\n    pass\n"}
    ]
    att = await run(rig)
    assert att.status is S.BLOCKED and att.failure_code == "changeset_tests_not_executed"
    assert att.repair_count == 0 and rig.publisher.requests == []
    ((_, text),) = rig.reporter.reports
    assert "change tests: 0 of 1 passed" in text


async def test_a_tamper_risk_blocks_without_a_cycle(tmp_path: Path) -> None:
    rig = await automatic(tmp_path, honest, max_repairs=2)
    rig.agent.edits = [{"app/greeting.py": GOOD + b"import os\nos._exit(0)\n"}]
    att = await run(rig)
    assert att.status is S.BLOCKED and att.failure_code == "test_evidence_tamper_risk"
    assert att.repair_count == 0 and rig.publisher.requests == []


async def test_a_tamper_risk_wins_over_a_failing_test_and_spends_no_cycle(tmp_path: Path) -> None:
    """F7: a person must review a tamper risk; a failing test in the same run never sends the
    change back to the agent first."""
    rig = await automatic(tmp_path, FAILING, max_repairs=2)
    rig.agent.edits = [{"app/greeting.py": GOOD + b"import os\nos._exit(0)\n"}]
    att = await run(rig)
    assert att.status is S.BLOCKED and att.failure_code == "test_evidence_tamper_risk"
    assert att.repair_count == 0 and rig.agent.feedback == [None]
    assert rig.publisher.requests == []


STALE = ProcessResult(
    2,
    b"",
    b"python3: can't open file '/opt/acca/acca_pytest_launcher.py': [Errno 2]",
    False,
    False,
)


@pytest.mark.parametrize(
    "edits",
    [
        None,  # the work run hits the stale image
        [{"app/greeting.py": GOOD, "tests/test_greeting.py": b"def test_bye():\n    pass\n"}],
    ],
    ids=["work_run", "baseline_collection"],
)
async def test_a_stale_execution_image_ends_outdated_with_fix_first_advice(
    tmp_path: Path, edits: Any
) -> None:
    """F8: a stale image is permanent until an operator rebuilds it: its own code, its hint and
    fix-first advice, never "temporary"."""
    rig = await automatic(tmp_path, STALE, max_repairs=2)
    if edits is not None:
        rig.agent.edits = edits
    att = await run(rig)
    assert att.status is S.BLOCKED and att.failure_code == "execution_image_outdated"
    assert att.repair_count == 0
    ((_, text),) = rig.reporter.reports
    assert "make image-build" in text and "temporar" not in text
    assert "Retryable: no, fix the cause first" in text


# ----- missing or invalid evidence never reaches the publisher -------------------------------


async def awaiting_final(rig: Rig) -> Any:
    await rig.runner.start(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    await rig.deps.changes.decide(
        att.id, ApprovalGate.PLAN, str(att.plan_sha256), ApprovalDecision.APPROVED, "cli:op"
    )
    await rig.runner.resume(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert att.status is S.AWAITING_FINAL_APPROVAL
    return att


async def forge(rig: Rig, att: Any, mutate: Callable[[ValidationReport], ValidationReport]) -> str:
    """Point the attempt's manifest at a mutated copy of its own validation report."""
    scope = CodeChangeSteps._scope(att)
    manifest = await load_verified(
        rig.artifacts, scope, str(att.manifest_ref), str(att.manifest_sha256), DeliveryManifest
    )
    real = await load_verified(
        rig.artifacts, scope, manifest.validation_report_ref, manifest.validation_report_sha256,
        ValidationReport,
    )  # fmt: skip
    stored = await store_model(rig.artifacts, scope, ArtifactKind.VALIDATION_REPORT, mutate(real))
    forged = await store_model(
        rig.artifacts, scope, ArtifactKind.DELIVERY_MANIFEST,
        manifest.model_copy(
            update={"validation_report_ref": stored.ref, "validation_report_sha256": stored.sha256}
        ),
    )  # fmt: skip
    rig.changes.force(att.id, manifest_ref=forged.ref, manifest_sha256=forged.sha256)
    return forged.sha256


def _legacy(report: ValidationReport) -> ValidationReport:
    commands = [c.model_copy(update={"evidence": None}) for c in report.commands]
    return report.model_copy(update={"commands": commands, "evidence_version": 0})


def _other_attempt(report: ValidationReport) -> ValidationReport:
    commands = []
    for c in report.commands:
        if c.evidence is not None:
            binding = c.evidence.binding.model_copy(update={"attempt_id": "someone-else"})
            c = c.model_copy(
                update={"evidence": c.evidence.model_copy(update={"binding": binding})}
            )
        commands.append(c)
    return report.model_copy(update={"commands": commands})


def _unverified(report: ValidationReport) -> ValidationReport:
    commands = [
        c.model_copy(
            update={
                "evidence": c.evidence.model_copy(
                    update={"verification": "missing", "reason_code": "test_result_missing"}
                )
            }
        )
        if c.evidence is not None
        else c
        for c in report.commands
    ]
    return report.model_copy(update={"commands": commands})


def _other_changeset(report: ValidationReport) -> ValidationReport:
    return report.model_copy(update={"changeset_sha256": "0" * 64})


def _without_source_coverage(report: ValidationReport) -> ValidationReport:
    """A report written before the source-coverage check existed (fail closed)."""
    checks = [c for c in report.checks if c.kind is not CheckKind.SOURCE_COVERAGE]
    assert len(checks) == len(report.checks) - 1
    return report.model_copy(update={"checks": checks})


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (_legacy, "validation_evidence_missing"),
        (_unverified, "validation_evidence_missing"),
        (_other_attempt, "validation_evidence_mismatch"),
        (_other_changeset, "validation_evidence_mismatch"),
        (_without_source_coverage, "validation_report_inconsistent"),
    ],
    ids=["legacy_report", "unverified", "other_attempt", "other_changeset", "no_source_coverage"],
)
async def test_a_person_approving_ineligible_evidence_still_publishes_nothing(
    tmp_path: Path, mutate: Callable[[ValidationReport], ValidationReport], code: str
) -> None:
    rig = await make_rig(tmp_path, max_repairs=1)
    att = await awaiting_final(rig)
    sha = await forge(rig, att, mutate)
    reasons = await CodeChangeSteps(rig.deps)._final_policy(
        await rig.deps.changes.get_attempt(att.id)
    )
    assert code in reasons  # the automatic FINAL policy rejects it
    await rig.deps.changes.decide(
        att.id, ApprovalGate.FINAL, sha, ApprovalDecision.APPROVED, "cli:op"
    )
    await rig.runner.resume(rig.attempt_id)
    after = await rig.deps.changes.get_attempt(att.id)
    assert after.status is S.FAILED and after.failure_code == code
    assert rig.publisher.requests == []
    # F9: the refusal names the operator's remedy and the branch an earlier run may have left
    manifest = await load_verified(
        rig.artifacts, CodeChangeSteps._scope(after), str(after.manifest_ref),
        str(after.manifest_sha256), DeliveryManifest,
    )  # fmt: skip
    ((_, text),) = rig.reporter.reports
    assert f"Hint ({code}): {BLOCKED_HINTS[code]}" in text
    assert "Retryable: no, an operator must" in text and "temporar" not in text
    assert f"branch {manifest.branch}" in text and "draft pull request" in text


async def test_an_ineligible_report_from_the_engine_gets_no_manifest(tmp_path: Path) -> None:
    rig = await automatic(tmp_path, honest)
    real_validate = rig.deps.engine.validate

    async def legacy(data: Any) -> ValidationReport:
        return _legacy(await real_validate(data))

    rig.deps.engine.validate = legacy  # type: ignore[method-assign]
    att = await run(rig)
    assert att.status is S.BLOCKED and att.failure_code == "validation_evidence_missing"
    assert att.manifest_sha256 is None and rig.publisher.requests == []


async def test_a_source_change_no_passing_test_imports_is_blocked_without_repair(
    tmp_path: Path,
) -> None:
    # the only passing test file does not import the module the agent changes
    unlinked = {**FILES, "tests/test_existing.py": b"def test_other():\n    assert True\n"}
    rig = await make_rig(
        tmp_path, approval_mode="automatic", max_repairs=2, reader=StubReader(unlinked)
    )
    rig.deps.runtime._runner.on_run = on_test(honest)  # type: ignore[attr-defined]
    att = await run(rig)
    assert att.status is S.BLOCKED and att.failure_code == "source_change_unvalidated"
    assert att.repair_count == 0 and att.manifest_sha256 is None
    assert rig.publisher.requests == [] and len(rig.agent.feedback) == 1
    ((_, text),) = rig.reporter.reports
    assert f"Hint (source_change_unvalidated): {BLOCKED_HINTS['source_change_unvalidated']}" in text


async def test_a_lint_failure_with_an_unsupported_file_is_blocked_without_repair(
    tmp_path: Path,
) -> None:
    rig = await automatic(tmp_path, honest, max_repairs=2)
    plan = ImplementationPlan.model_validate(
        {
            "summary": "Return Goodbye",
            "acceptance_criteria": ["greet returns Goodbye"],
            "changes": [
                {"path": "app/greeting.py", "operation": "modify", "purpose": "new greeting"},
                {"path": "web/greeting.ts", "operation": "create", "purpose": "client"},
            ],
            "tests": ["tests/test_greeting.py"],
        }
    )
    rig.agent.plan_result = plan
    rig.agent.edits = [{"app/greeting.py": GOOD, "web/greeting.ts": b"export const g = 1;\n"}]

    def run_cli(cli: list[str]) -> Any:
        if "ruff" in cli:
            return ProcessResult(1, b"app/greeting.py:1:1: E999 lint\n", b"", False, False)
        return honest if runs_tests(cli) else ProcessResult(0, b"ok", b"", False, False)

    rig.deps.runtime._runner.on_run = run_cli  # type: ignore[attr-defined]
    att = await run(rig)
    assert att.status is S.BLOCKED and att.failure_code == "unsupported_source_technology"
    assert att.repair_count == 0 and len(rig.agent.feedback) == 1  # no repair cycle
    assert rig.publisher.requests == []


# ----- Jira report and pull request accuracy --------------------------------------------------


async def test_the_jira_report_and_pull_request_state_the_verified_counts(tmp_path: Path) -> None:
    rig = await automatic(tmp_path, honest)
    rig.agent.edits = [
        {"app/greeting.py": GOOD, "tests/test_greeting.py": b"def test_bye():\n    pass\n"}
    ]
    att = await run(rig)
    assert att.status is S.COMPLETED
    ((_, text),) = rig.reporter.reports
    assert "test PASSED (verified in-process: 2 passed, 0 failed, 0 errors, 0 skipped" in text
    assert "change tests: 1 of 1 passed" in text
    (request,) = rig.publisher.requests
    body = str(request)
    assert "verified in-process: 2 passed, 0 failed, 0 errors, 0 skipped" in body
    assert "attestation in_process" in body
