"""Dependency TLS/network failure advice in the Jira failure comment (operator remedy)."""

from pathlib import Path

import pytest

from ai_code_change_agent.domain.changes.states import AttemptStatus
from tests.support import workflow
from tests.support.workflow import make_rig
from tests.unit.orchestration.test_automatic_workflow import FakePreparer, plan_with, run


@pytest.mark.parametrize(
    ("code", "remedy"),
    [
        (
            "dependency_tls_certificate_error",
            "set ACCA_CORPORATE_CA_FILE to the corporate root PEM",
        ),
        ("dependency_network_error", "check the proxy and network"),
    ],
)
async def test_the_comment_names_the_remedy_for_a_dependency_tls_or_network_failure(
    tmp_path: Path, code: str, remedy: str
) -> None:
    rig = await make_rig(
        tmp_path, approval_mode="automatic", dependencies=FakePreparer(tmp_path / "d", error=code)
    )
    workflow.FakeAgent.plan_result = plan_with(dependencies=["flask"])
    try:
        assert await run(rig) is AttemptStatus.BLOCKED  # dependency preparation, not the change
    finally:
        workflow.FakeAgent.plan_result = None
    ((_, text),) = rig.reporter.reports
    assert code in text and remedy in text
    assert "Retryable: no, fix the cause first" in text
    assert "temporary cause" not in text and "No pull request was created" in text
