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
import re
import subprocess
import sys
import tempfile
import urllib.parse
import xml.etree.ElementTree as ET
from collections.abc import Mapping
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


def redact(value: str) -> str:
    """Drop any user:password@ from an endpoint before it reaches the evidence file."""
    parts = urllib.parse.urlsplit(value)
    if "@" not in parts.netloc:
        return value
    return urllib.parse.urlunsplit(parts._replace(netloc=parts.netloc.rsplit("@", 1)[1]))


def genuineness_reasons(
    *, info: dict[str, object], system: str, release: str, host_env: str, endpoint: str
) -> list[str]:
    """Why this is NOT a genuine Linux Docker Engine; an empty list means it is."""
    options = _options(info)
    reasons = []
    if system != "Linux":
        reasons.append(f"this host is {system}")
    if "docker desktop" in str(info.get("OperatingSystem", "")).lower():
        reasons.append("the engine is Docker Desktop (a VM)")
    if not (host_env or endpoint).startswith("unix://"):
        reasons.append("the engine is not on a local unix socket")
    if any("rootless" in o for o in options):
        reasons.append("rootless Docker has another threat model and needs its own acceptance")
    if info.get("KernelVersion") != release:
        reasons.append("the engine's kernel is not the host's kernel (a VM such as Colima or Lima)")
    if info.get("OSType") != "linux":
        reasons.append("the engine is not a Linux engine")
    return reasons


PIN = re.compile(r"sha256:[0-9a-f]{64}")


def image_identity(resolved: str, pinned: str | None) -> str:
    """Is the image the tag resolves to exactly the pinned id? Only 'verified' counts."""
    if not PIN.fullmatch(resolved):
        return "unresolved"
    if not pinned:
        return "no_pin"
    if not PIN.fullmatch(pinned):
        return "invalid_pin"
    return "verified" if resolved == pinned else "mismatch"


def fingerprint() -> dict[str, object]:
    info: dict[str, object] = {}
    raw = _docker("info", "--format", "{{json .}}")
    if raw and not raw.startswith(("error", "unavailable")):
        info = json.loads(raw)
    host = os.environ.get("DOCKER_HOST", "")
    context = _docker("context", "show")
    endpoint = _docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}", context)
    options = _options(info)
    reasons = genuineness_reasons(
        info=info, system=platform.system(), release=platform.release(),
        host_env=host, endpoint=endpoint,
    )  # fmt: skip
    resolved = _docker(
        "image", "inspect", "--format", "{{.Id}}",
        os.environ.get("WORKSPACE_IMAGE", "ai-code-change-agent/execution-python:0.3.0"),
    )  # fmt: skip
    pinned = os.environ.get("WORKSPACE_IMAGE_ID", "")
    return {
        "host_system": platform.system(), "host_kernel": platform.release(),
        "host_machine": platform.machine(),
        "docker_server_version": info.get("ServerVersion"),
        "docker_operating_system": info.get("OperatingSystem"),
        "docker_kernel_version": info.get("KernelVersion"),
        "docker_security_options": options,
        "docker_cgroup_version": info.get("CgroupVersion"),
        "docker_cgroup_driver": info.get("CgroupDriver"),
        "docker_context": context, "docker_endpoint": redact(endpoint),
        "docker_host_env": redact(host) or None,
        "rootless": any("rootless" in o for o in options),
        "apparmor_active": any("apparmor" in o for o in options),
        "selinux_active": any("selinux" in o for o in options),
        "seccomp_builtin": any("seccomp" in o for o in options),
        "execution_image_id": resolved, "pinned_image_id": pinned or None,
        "image_identity": image_identity(resolved, pinned),
        "genuine_linux_docker_engine": not reasons, "not_genuine_because": reasons,
    }  # fmt: skip


def _counts(junit: Path) -> dict[str, int]:
    root = ET.parse(junit).getroot()  # noqa: S314 - written by our own pytest run
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    attrs = suite.attrib if suite is not None else {}
    return {k: int(attrs.get(k, 0)) for k in ("tests", "failures", "errors", "skipped")}


def run_tests(evidence: Path) -> tuple[int, dict[str, int]]:
    """Run the selected tests; returns pytest's exit code and the junit counts."""
    with tempfile.TemporaryDirectory() as tmp:
        junit = Path(tmp) / "junit.xml"
        done = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [sys.executable, "-m", "pytest", *TESTS, "-m", "docker", "-rs", "-q", "--no-cov",
             f"--junitxml={junit}"],
            cwd=ROOT, env={**os.environ, "ACCA_ACCEPTANCE_EVIDENCE": str(evidence)}, check=False,
        )  # fmt: skip
        return done.returncode, (_counts(junit) if junit.exists() else {})


def verdict(
    env_report: Mapping[str, object],
    counts: Mapping[str, int],
    effective: Mapping[str, object],
    code: int,
) -> dict[str, object]:
    all_passed = bool(
        counts
        and "sandbox" in effective  # the sandbox test that records the effective controls ran
        and counts["tests"] > 0
        and counts["skipped"] == 0
        and counts["failures"] == 0
        and counts["errors"] == 0
        and code == 0
    )
    return {
        "environment": env_report, "effective_sandbox_controls": effective,
        "pytest_exit_code": code, "pytest_counts": counts,
        "all_selected_tests_passed_none_skipped": all_passed,
        "counts_as_linux_acceptance": bool(
            env_report["genuine_linux_docker_engine"]
            and env_report["image_identity"] == "verified"
            and all_passed
        ),
    }  # fmt: skip


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-linux", action="store_true")
    parser.add_argument("--evidence", default=str(ROOT / "var" / "linux-sandbox-evidence.json"))
    args = parser.parse_args(argv)
    env_report = fingerprint()
    print(json.dumps(env_report, indent=2, sort_keys=True))
    evidence = Path(args.evidence)
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.unlink(missing_ok=True)  # a stale file must never pass for this run
    refused = list(env_report["not_genuine_because"])  # type: ignore[call-overload]
    if env_report["image_identity"] != "verified":
        refused.append(f"image identity is not verified ({env_report['image_identity']})")
    if args.require_linux and refused:
        evidence.write_text(
            json.dumps(
                {
                    "environment": env_report,
                    "refused": refused,
                    "counts_as_linux_acceptance": False,
                },
                indent=2,
                sort_keys=True,
            )
        )
        print("REFUSED: " + "; ".join(refused), file=sys.stderr)
        return 2
    code, counts = run_tests(evidence)
    effective = json.loads(evidence.read_text()) if evidence.exists() else {}
    result = verdict(env_report, counts, effective, code)
    evidence.write_text(json.dumps(result, indent=2, sort_keys=True))
    print(f"evidence: {evidence}")
    print(f"counts: {counts}")
    print(f"counts_as_linux_acceptance: {result['counts_as_linux_acceptance']}")
    return 0 if result["all_selected_tests_passed_none_skipped"] else (code or 1)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
