"""Decision branches for technical acceptance. Owner state is not an input."""

from __future__ import annotations

from ai_code_change_agent.acceptance.catalog import CATALOG
from ai_code_change_agent.acceptance.decide import decide
from ai_code_change_agent.acceptance.model import GateResult, GateSpec, GateStatus


def _gate(
    gate_id: str,
    status: GateStatus,
    *,
    mandatory: bool = True,
) -> GateResult:
    return GateResult(
        gate_id,
        gate_id,
        mandatory,
        "true",
        "PASSED",
        status.value,
        status,
        "",
        0.0,
        None if status is GateStatus.PASSED else status.value,
    )


def _filled(status: GateStatus = GateStatus.PASSED) -> list[GateResult]:
    return [_gate(spec.gate_id, status, mandatory=spec.mandatory) for spec in CATALOG]


def _replace(gate_id: str, status: GateStatus) -> list[GateResult]:
    return [
        _gate(
            spec.gate_id, status if spec.gate_id == gate_id else GateStatus.PASSED, mandatory=True
        )
        for spec in CATALOG
    ]


def test_a_complete_local_pass_is_approved() -> None:
    assert decide(_filled(), catalog=CATALOG, local_only=True) == "APPROVED"


def test_a_failed_mandatory_gate_is_blocked() -> None:
    assert decide(_replace("G21", GateStatus.FAILED), catalog=CATALOG, local_only=True) == "BLOCKED"


def test_a_blocked_mandatory_gate_is_blocked() -> None:
    assert (
        decide(_replace("G02", GateStatus.BLOCKED), catalog=CATALOG, local_only=True) == "BLOCKED"
    )


def test_not_applicable_on_a_mandatory_gate_is_blocked() -> None:
    assert (
        decide(_replace("G22", GateStatus.NOT_APPLICABLE), catalog=CATALOG, local_only=True)
        == "BLOCKED"
    )


def test_a_pending_gate_is_incomplete() -> None:
    assert (
        decide(_replace("G19", GateStatus.PENDING), catalog=CATALOG, local_only=True)
        == "INCOMPLETE"
    )


def test_a_running_gate_is_incomplete_even_when_the_run_is_not_local() -> None:
    assert (
        decide(_replace("G19", GateStatus.RUNNING), catalog=CATALOG, local_only=False)
        == "INCOMPLETE"
    )


def test_a_finished_run_that_is_not_local_is_blocked() -> None:
    assert decide(_filled(), catalog=CATALOG, local_only=False) == "BLOCKED"


def test_an_empty_catalog_is_incomplete() -> None:
    assert decide((), catalog=(), local_only=True) == "INCOMPLETE"


def test_a_missing_gate_is_incomplete() -> None:
    results = _filled()[:-1]
    assert decide(results, catalog=CATALOG, local_only=True) == "INCOMPLETE"


def test_a_duplicate_gate_is_incomplete() -> None:
    results = [*_filled(), _gate("G01", GateStatus.PASSED)]
    assert decide(results, catalog=CATALOG, local_only=True) == "INCOMPLETE"


def test_an_unknown_gate_is_incomplete() -> None:
    results = [*_filled(), _gate("G99", GateStatus.FAILED)]
    assert decide(results, catalog=CATALOG, local_only=True) == "INCOMPLETE"


def test_an_optional_not_applicable_gate_does_not_block() -> None:
    catalog = (
        GateSpec("A", "a", True, "safety", "pass"),
        GateSpec("B", "b", False, "commands", "pass"),
    )
    results = [
        _gate("A", GateStatus.PASSED),
        _gate("B", GateStatus.NOT_APPLICABLE, mandatory=False),
    ]
    assert decide(results, catalog=catalog, local_only=True) == "APPROVED"


def test_an_optional_failure_is_blocked() -> None:
    catalog = (
        GateSpec("A", "a", True, "safety", "pass"),
        GateSpec("B", "b", False, "commands", "pass"),
    )
    results = [_gate("A", GateStatus.PASSED), _gate("B", GateStatus.FAILED, mandatory=False)]
    assert decide(results, catalog=catalog, local_only=True) == "BLOCKED"


def test_an_optional_blocked_gate_is_blocked() -> None:
    catalog = (
        GateSpec("A", "a", True, "safety", "pass"),
        GateSpec("B", "b", False, "commands", "pass"),
    )
    results = [_gate("A", GateStatus.PASSED), _gate("B", GateStatus.BLOCKED, mandatory=False)]
    assert decide(results, catalog=catalog, local_only=True) == "BLOCKED"
