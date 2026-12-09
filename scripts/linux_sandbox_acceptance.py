"""Run the sandbox acceptance tests and record the environment they ran on.

    uv run python scripts/linux_sandbox_acceptance.py [--require-linux] [--evidence PATH]

Only a genuine Linux Docker Engine (this process on Linux, a local unix socket, a rootful engine
that is not Docker Desktop or another VM) can accept the sandbox for a second execution image. On
any other host the tests still run and the report says so: the result is then "NOT Linux
acceptance". A run counts only when every selected test passed: a skipped test (image not built,
run as root, cgroup v1) is a failed acceptance, never a pass. The script reads no secrets and
starts only the test containers (each labelled and removed by its test). The evidence file
(default var/linux-sandbox-evidence.json, git-ignored) names the host and Docker context."""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = (
    "tests/integration/test_linux_sandbox_acceptance.py",
    "tests/integration/test_resolver_network.py",
    "tests/integration/test_workspace_limits_docker.py",
    "tests/integration/test_docker_workspace.py",
)


def _docker(*args: str) -> str:
    try:
        done = subprocess.run(  # noqa: S603 - fixed argv
            ["docker", *args],  # noqa: S607
            capture_output=True, text=True, timeout=60, check=False,
        )  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as err:
        return f"unavailable: {err}"
    return done.stdout.strip() if done.returncode == 0 else f"error: {done.stderr.strip()[:200]}"


def _options(info: dict[str, object]) -> list[str]:
    raw = info.get("SecurityOptions")
    return [str(o) for o in raw] if isinstance(raw, list) else []


def fingerprint() -> dict[str, object]:
    info: dict[str, object] = {}
    raw = _docker("info", "--format", "{{json .}}")
    if raw and not raw.startswith(("error", "unavailable")):
        info = json.loads(raw)
    host = os.environ.get("DOCKER_HOST", "")
    context = _docker("context", "show")
    endpoint = _docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}", context)
    options = _options(info)
    desktop = "docker desktop" in str(info.get("OperatingSystem", "")).lower()
    local_socket = (host or endpoint).startswith("unix://")
    rootless = any("rootless" in o for o in options)
    reasons = []
    if platform.system() != "Linux":
        reasons.append(f"this host is {platform.system()}")
    if desktop:
        reasons.append("the engine is Docker Desktop (a VM)")
    if not local_socket:
        reasons.append(f"the engine is not on a local unix socket ({host or endpoint})")
    if rootless:
        reasons.append("rootless Docker has another threat model and needs its own acceptance")
    if info.get("KernelVersion") != platform.release():
        reasons.append("the engine's kernel is not the host's kernel (a VM such as Colima or Lima)")
    if info.get("OSType") != "linux":
        reasons.append("the engine is not a Linux engine")
    return {
        "host_system": platform.system(), "host_kernel": platform.release(),
        "host_machine": platform.machine(),
        "docker_server_version": info.get("ServerVersion"),
        "docker_operating_system": info.get("OperatingSystem"),
        "docker_kernel_version": info.get("KernelVersion"),
        "docker_security_options": options,
        "docker_cgroup_version": info.get("CgroupVersion"),
        "docker_cgroup_driver": info.get("CgroupDriver"),
        "docker_context": context, "docker_endpoint": endpoint, "docker_host_env": host or None,
        "rootless": rootless,
        "apparmor_active": any("apparmor" in o for o in options),
        "selinux_active": any("selinux" in o for o in options),
        "seccomp_builtin": any("seccomp" in o for o in options),
        "execution_image_id": _docker(
            "image", "inspect", "--format", "{{.Id}}",
            os.environ.get("WORKSPACE_IMAGE", "ai-code-change-agent/execution-python:0.3.0"),
        ),
        "genuine_linux_docker_engine": not reasons, "not_genuine_because": reasons,
    }  # fmt: skip


def _counts(junit: Path) -> dict[str, int]:
    root = ET.parse(junit).getroot()  # noqa: S314 - written by our own pytest run
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    attrs = suite.attrib if suite is not None else {}
    return {k: int(attrs.get(k, 0)) for k in ("tests", "failures", "errors", "skipped")}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-linux", action="store_true")
    parser.add_argument("--evidence", default=str(ROOT / "var" / "linux-sandbox-evidence.json"))
    args = parser.parse_args(argv)
    env_report = fingerprint()
    print(json.dumps(env_report, indent=2, sort_keys=True))
    if args.require_linux and not env_report["genuine_linux_docker_engine"]:
        print("REFUSED: not a genuine Linux Docker Engine (see the fingerprint)", file=sys.stderr)
        return 2
    evidence = Path(args.evidence)
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        junit = Path(tmp) / "junit.xml"
        done = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [sys.executable, "-m", "pytest", *TESTS, "-m", "docker", "-rs", "-q", "--no-cov",
             f"--junitxml={junit}"],
            cwd=ROOT, env={**os.environ, "ACCA_ACCEPTANCE_EVIDENCE": str(evidence)}, check=False,
        )  # fmt: skip
        counts = _counts(junit) if junit.exists() else {}
    effective = json.loads(evidence.read_text()) if evidence.exists() else {}
    all_passed = bool(
        counts
        and "sandbox" in effective  # the sandbox test that records the effective controls ran
        and counts["tests"] > 0
        and counts["skipped"] == 0
        and counts["failures"] == 0
        and counts["errors"] == 0
        and done.returncode == 0
    )
    result = {
        "environment": env_report, "effective_sandbox_controls": effective,
        "pytest_exit_code": done.returncode, "pytest_counts": counts,
        "all_selected_tests_passed_none_skipped": all_passed,
        "counts_as_linux_acceptance": bool(
            env_report["genuine_linux_docker_engine"] and all_passed
        ),
    }  # fmt: skip
    evidence.write_text(json.dumps(result, indent=2, sort_keys=True))
    print(f"evidence: {evidence}")
    print(f"counts: {counts}")
    print(f"counts_as_linux_acceptance: {result['counts_as_linux_acceptance']}")
    return 0 if all_passed else (done.returncode or 1)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
