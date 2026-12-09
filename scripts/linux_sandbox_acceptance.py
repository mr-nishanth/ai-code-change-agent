"""Run the sandbox acceptance tests and record the environment they ran on.

    uv run python scripts/linux_sandbox_acceptance.py [--require-linux] [--evidence PATH]

Only a genuine Linux Docker Engine (this process on Linux, a local unix socket, an engine that
is not Docker Desktop or another VM) can accept the sandbox for a second execution image. On
any other host the tests still run and the report says so: the result is then "NOT Linux
acceptance". The script reads no secrets and starts only the test containers (each labelled and
removed by its test)."""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = "tests/integration/test_linux_sandbox_acceptance.py"


def _docker(*args: str) -> str:
    try:
        done = subprocess.run(  # noqa: S603 - fixed argv
            ["docker", *args],  # noqa: S607
            capture_output=True, text=True, timeout=60, check=False,
        )  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as err:
        return f"unavailable: {err}"
    return done.stdout.strip() if done.returncode == 0 else f"error: {done.stderr.strip()[:200]}"


def fingerprint() -> dict[str, object]:
    info = {}
    raw = _docker("info", "--format", "{{json .}}")
    if raw and not raw.startswith(("error", "unavailable")):
        info = json.loads(raw)
    host = os.environ.get("DOCKER_HOST", "")
    desktop = "docker desktop" in str(info.get("OperatingSystem", "")).lower()
    local_socket = host == "" or host.startswith("unix://")
    genuine = (
        platform.system() == "Linux"
        and local_socket
        and not desktop
        and info.get("OSType") == "linux"
    )
    return {
        "host_system": platform.system(), "host_kernel": platform.release(),
        "host_machine": platform.machine(),
        "docker_server_version": info.get("ServerVersion"),
        "docker_operating_system": info.get("OperatingSystem"),
        "docker_kernel_version": info.get("KernelVersion"),
        "docker_security_options": info.get("SecurityOptions"),
        "docker_cgroup_version": info.get("CgroupVersion"),
        "docker_cgroup_driver": info.get("CgroupDriver"),
        "docker_rootless": any("rootless" in str(o) for o in info.get("SecurityOptions") or []),
        "docker_host_env": host or None,
        "docker_context": _docker("context", "show"),
        "apparmor_active": any("apparmor" in str(o) for o in info.get("SecurityOptions") or []),
        "selinux_active": any("selinux" in str(o) for o in info.get("SecurityOptions") or []),
        "seccomp_builtin": any("seccomp" in str(o) for o in info.get("SecurityOptions") or []),
        "genuine_linux_docker_engine": genuine,
    }  # fmt: skip


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-linux", action="store_true")
    parser.add_argument("--evidence", default=str(ROOT / ".work" / "linux-sandbox-evidence.json"))
    args = parser.parse_args(argv)
    env_report = fingerprint()
    print(json.dumps(env_report, indent=2, sort_keys=True))
    if args.require_linux and not env_report["genuine_linux_docker_engine"]:
        print("REFUSED: not a genuine Linux Docker Engine (see the fingerprint)", file=sys.stderr)
        return 2
    evidence = Path(args.evidence)
    evidence.unlink(missing_ok=True)
    done = subprocess.run(  # noqa: S603 - fixed argv, no shell
        [sys.executable, "-m", "pytest", TESTS, "-m", "docker", "-rs", "-q", "--no-cov"],
        cwd=ROOT, env={**os.environ, "ACCA_ACCEPTANCE_EVIDENCE": str(evidence)}, check=False,
    )  # fmt: skip
    effective = json.loads(evidence.read_text()) if evidence.exists() else {}
    result = {
        "environment": env_report,
        "effective_sandbox_controls": effective,
        "pytest_exit_code": done.returncode,
        "counts_as_linux_acceptance": bool(
            env_report["genuine_linux_docker_engine"] and done.returncode == 0
        ),
    }
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text(json.dumps(result, indent=2, sort_keys=True))
    print(f"evidence: {evidence}")
    print(f"counts_as_linux_acceptance: {result['counts_as_linux_acceptance']}")
    return done.returncode


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
