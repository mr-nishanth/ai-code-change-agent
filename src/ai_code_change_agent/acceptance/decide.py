"""Pure technical-acceptance decision. It cannot see owner authorization."""

from __future__ import annotations

from collections.abc import Sequence

from ai_code_change_agent.acceptance.model import (
    GateResult,
    GateSpec,
    GateStatus,
    TechnicalAcceptance,
)

_OPEN = frozenset({GateStatus.PENDING, GateStatus.RUNNING})


def decide(
    results: Sequence[GateResult],
    *,
    catalog: Sequence[GateSpec],
    local_only: bool,
) -> TechnicalAcceptance:
    """Approve only a finished local run whose mandatory gates all passed.

    ``NOT_APPLICABLE`` is not a pass. An unfinished gate is ``INCOMPLETE``.
    A finished run that is not local-only, or that has any mandatory gate other
    than ``PASSED``, is ``BLOCKED``.
    """
    if not catalog:
        return "INCOMPLETE"
    ids = [item.gate_id for item in results]
    if len(ids) != len(set(ids)):
        return "INCOMPLETE"
    if set(ids) != {spec.gate_id for spec in catalog}:
        return "INCOMPLETE"
    by_id = {item.gate_id: item for item in results}
    if any(by_id[spec.gate_id].status in _OPEN for spec in catalog):
        return "INCOMPLETE"
    if not local_only:
        return "BLOCKED"
    for spec in catalog:
        status = by_id[spec.gate_id].status
        if spec.mandatory and status is not GateStatus.PASSED:
            return "BLOCKED"
        if not spec.mandatory and status in {GateStatus.FAILED, GateStatus.BLOCKED}:
            return "BLOCKED"
    return "APPROVED"
