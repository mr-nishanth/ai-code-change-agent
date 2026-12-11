"""S2138 slice 3: the owner's deny additions reach the proxy as separate argv items (never a shell)."""

from typing import Any

from ai_code_change_agent.execution.browser import session as session_module


def make(**kw: Any) -> session_module.BrowserSession:
    return session_module.BrowserSession(
        runner=None,  # type: ignore[arg-type]
        image="img:1",
        limits=session_module.BrowserLimits(),
        ignore_https_errors=False,
        spawner=None,  # type: ignore[arg-type]
        docker="docker",
        **kw,
    )


def test_deny_additions_become_flag_value_pairs() -> None:
    s = make(deny_hosts=["admin.corp"], deny_ports=[9200], deny_ips=["10.9.9.9"])
    assert s._deny_args == [
        "--deny-host", "admin.corp", "--deny-port", "9200", "--deny-ip", "10.9.9.9",
    ]  # fmt: skip


def test_a_hostile_value_stays_one_argument() -> None:
    assert make(deny_hosts=["x --privileged"])._deny_args == ["--deny-host", "x --privileged"]
    assert make()._deny_args == []
