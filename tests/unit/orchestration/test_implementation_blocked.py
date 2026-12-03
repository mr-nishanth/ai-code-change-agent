"""An agent that reports `blocked` and changed nothing ends the attempt FAILED with
`implementation_blocked` before any validation; blocked-with-changes and implemented-without-changes
are judged exactly as before."""

from pathlib import Path
from typing import Any

from ai_code_change_agent.agents.coding.schemas import ImplementationReport
from ai_code_change_agent.domain.changes.models import ApprovalDecision, ApprovalGate
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.orchestration.steps import IMPLEMENTATION_BLOCKED
from tests.support.workflow import FakeAgent, make_rig

S = AttemptStatus


class _Reports(FakeAgent):
    """Writes its `edits` (none by default) and reports the given outcome."""

    def __init__(self, outcome: str, edits: dict[str, bytes]) -> None:
        super().__init__()
        self.outcome = outcome
        self.edits = [edits]

    async def implement(self, *a: Any, **k: Any) -> ImplementationReport:
        report = await super().implement(*a, **k)
        return report.model_copy(update={"outcome": self.outcome})


async def _implement(tmp_path: Path, outcome: str, edits: dict[str, bytes]) -> Any:
    rig = await make_rig(tmp_path, max_repairs=0)
    rig.deps.agent = _Reports(outcome, edits)
    await rig.runner.start(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert att.plan_sha256 is not None
    await rig.deps.changes.decide(
        att.id, ApprovalGate.PLAN, att.plan_sha256, ApprovalDecision.APPROVED, "cli:op"
    )
    await rig.runner.resume(rig.attempt_id)
    return rig, await rig.deps.changes.get_attempt(rig.attempt_id)


async def test_blocked_without_changes_fails_before_validation(tmp_path: Path) -> None:
    rig, att = await _implement(tmp_path, "blocked", {})
    assert att.status is S.FAILED and att.failure_code == IMPLEMENTATION_BLOCKED
    assert IMPLEMENTATION_BLOCKED == "implementation_blocked"
    assert [s.writable for s in rig.sandboxes.started] == [False, True]  # no validation sandbox
    assert not [c for c in rig.commands if len(c) > 1 and c[1] == "run"]  # nothing validated
    assert rig.publisher.requests == []
    ((_, text),) = rig.reporter.reports
    assert "implementation_blocked" in text
    assert f"Agent summary: {(await _summary(rig))}" in text


async def _summary(rig: Any) -> str:
    from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope

    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    scope = ArtifactScope(att.request_id, att.id)
    (meta,) = [
        m for m in await rig.artifacts.list(scope) if m.kind is ArtifactKind.IMPLEMENTATION_REPORT
    ]
    report = ImplementationReport.model_validate_json(await rig.artifacts.get(scope, meta.id))
    return " ".join(report.summary.split())[:300]


async def test_blocked_with_changes_still_goes_to_validation(tmp_path: Path) -> None:
    good = {"app/greeting.py": b"def greet():\n    return 'Goodbye'\n"}
    rig, att = await _implement(tmp_path, "blocked", good)
    assert att.status is S.AWAITING_FINAL_APPROVAL and att.failure_code is None
    assert [c for c in rig.commands if len(c) > 1 and c[1] == "run"]  # validation ran


async def test_implemented_without_changes_is_not_called_blocked(tmp_path: Path) -> None:
    _, att = await _implement(tmp_path, "implemented", {})
    assert att.failure_code != IMPLEMENTATION_BLOCKED
