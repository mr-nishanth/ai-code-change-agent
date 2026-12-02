"""The workspace root diagnostic names WORKSPACE_ROOT."""

from pathlib import Path

import pytest

from ai_code_change_agent.application.workspaces import errors as e
from ai_code_change_agent.execution.docker.runtime import DockerWorkspaceRuntime


def test_a_refused_workspace_root_names_the_setting_in_the_diagnostic(tmp_path: Path) -> None:
    missing_parent = tmp_path / "no-such-parent" / "workspaces"
    with pytest.raises(e.WorkspaceRuntimeError) as raised:
        DockerWorkspaceRuntime(
            root=missing_parent,
            images={"python": "acca/python:1"},
            policy=None,  # type: ignore[arg-type]
            uid=1000,
            gid=1000,
        )
    cause = raised.value.__cause__
    assert cause is not None
    notes = " ".join(getattr(cause, "__notes__", []))
    assert "WORKSPACE_ROOT" in notes and str(missing_parent) in notes
