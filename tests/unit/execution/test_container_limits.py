"""Every container that runs repository-influenced or build tooling carries cpu, open-file and
file-size limits, and the resolver's egress proxy is bounded too."""

from collections.abc import Sequence
from pathlib import Path

from ai_code_change_agent.execution.docker.resolver_network import ResolverEgress
from tests.unit.execution.test_dependency_preparer import FakeDocker, preparer, req
from tests.unit.execution.test_resolver_egress import ALLOW, Docker


def value_after(argv: Sequence[str], flag: str, item: str) -> str | None:
    """The value of the `flag item=...` pair (for repeatable flags such as --ulimit)."""
    for i, a in enumerate(argv[:-1]):
        if a == flag and argv[i + 1].startswith(item):
            return argv[i + 1]
    return None


async def test_resolver_and_installer_carry_cpu_nofile_and_fsize_limits(tmp_path: Path) -> None:
    docker = FakeDocker()
    prep = preparer(tmp_path, docker, max_bytes=50 * 1024 * 1024, cpus=0.75)
    assert await prep.prepare(req("flask==3.1.0")) is not None
    resolver, installer = docker.calls
    for argv in (resolver, installer):
        assert argv[argv.index("--cpus") + 1] == "0.75"
        assert value_after(argv, "--ulimit", "nofile=") == "nofile=1024:1024"
        # no single file larger than the whole bundle cap
        assert (
            value_after(argv, "--ulimit", "fsize=")
            == f"fsize={50 * 1024 * 1024}:{50 * 1024 * 1024}"
        )
        assert argv[argv.index("--memory") + 1] == argv[argv.index("--memory-swap") + 1]
        assert "--pids-limit" in argv


def test_every_dependency_container_shares_the_limits_including_the_ca_reader(
    tmp_path: Path,
) -> None:
    prep = preparer(tmp_path, FakeDocker())
    argv = prep._container("aica-ca-x", network="none", mounts=[], argv=["python"])
    assert (
        "--cpus" in argv
        and value_after(argv, "--ulimit", "nofile=")
        and value_after(argv, "--ulimit", "fsize=")
    )


async def test_the_resolver_egress_proxy_is_bounded_in_cpu_swap_and_open_files() -> None:
    docker = Docker()
    egress = ResolverEgress(runner=docker, image="img", allow_hosts=ALLOW, network="n")
    async with egress.route():
        pass
    run = next(c for c in docker.calls if c[1] == "run")
    assert run[run.index("--cpus") + 1] == "0.5"
    assert run[run.index("--memory") + 1] == run[run.index("--memory-swap") + 1] == "128m"
    assert value_after(run, "--ulimit", "nofile=") == "nofile=1024:1024"
