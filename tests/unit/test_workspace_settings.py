"""The workspace limit and reaper settings: safe defaults, units, and contradictions refused."""

import pytest
from pydantic import ValidationError

from ai_code_change_agent.composition import (
    build_sandbox_manager,
    build_workspace_runtime,
    workspace_reap_policy,
)
from tests.unit.test_composition import floci_settings


def test_defaults_are_safe_and_backwards_compatible() -> None:
    s = floci_settings()
    assert s.workspace_monitor_interval_seconds == 1.0
    assert s.workspace_max_entries == 100_000 and s.workspace_min_free_mb == 1024
    assert s.workspace_file_size_bytes == 256 * 1024 * 1024
    old = floci_settings(workspace_disk_limit_mb=64)  # an existing small limit, no new setting
    assert old.workspace_file_size_bytes == 64 * 1024 * 1024
    policy = workspace_reap_policy(s)
    assert policy.ambiguous_after_seconds == s.workspace_timeout_seconds + 900


@pytest.mark.parametrize(
    "kw",
    [
        {"workspace_max_entries": 0},  # a count cap of 0 is refused, never "unlimited"
        {"workspace_max_entries": 4999},  # below the 5,000-file baseline cap
        {"workspace_min_free_mb": 0},  # no silent "off"
        {"workspace_monitor_interval_seconds": 0},
        {"workspace_monitor_stall_seconds": 1, "workspace_monitor_interval_seconds": 1},
        {"workspace_monitor_stall_seconds": 0},
        {"workspace_monitor_interval_seconds": 10, "deep_agent_execute_timeout_seconds": 10},
        {"workspace_max_file_mb": 2048, "workspace_disk_limit_mb": 1024},
        {"workspace_quarantine_retention_seconds": 3600, "workspace_reaper_grace_seconds": 7200},
    ],
)
def test_invalid_or_contradictory_values_are_refused(kw: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        floci_settings(**kw)


def test_the_settings_reach_the_runtime_and_the_sandbox(tmp_path: object) -> None:
    s = floci_settings(
        workspace_root=str(tmp_path) + "/ws", workspace_image="img:1",
        workspace_max_entries=5000, workspace_min_free_mb=10, workspace_max_file_mb=8,
        workspace_monitor_interval_seconds=0.5,
    )  # fmt: skip
    limits = build_workspace_runtime(s)._limits
    assert (limits.max_entries, limits.min_free_bytes, limits.monitor_interval_seconds) == (
        5000, 10 * 1024**2, 0.5,
    )  # fmt: skip
    assert limits.file_size_bytes == 8 * 1024**2
    assert limits.quota.stall_seconds == s.workspace_monitor_stall_seconds == 30
    manager = build_sandbox_manager(s)
    assert manager._limits.fsize == 8 * 1024**2 and manager._root_label
