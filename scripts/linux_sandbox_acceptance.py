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
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]


class Profile(NamedTuple):
    """What one acceptance run covers: the same genuine-Linux decision for another runtime image."""

    name: str
    tests: tuple[str, ...]
    image_env: str  # the variable naming the image under test
    pin_env: str  # the variable holding its pinned id
    default_image: str
    record: str  # the evidence key the tests write their effective controls under
    record_has_image: bool = False  # the record names the image it observed: it must be the pin


PROFILES = {
    "python": Profile(
        "python",
        (
            "tests/integration/test_linux_sandbox_acceptance.py",
            "tests/integration/test_resolver_network.py",
            "tests/integration/test_workspace_limits_docker.py",
            "tests/integration/test_docker_workspace.py",
            "tests/integration/test_dependency_bundle_docker.py",
            "tests/integration/test_pytest_plugins_docker.py",
            "tests/integration/test_resolver_tls_docker.py",
            "tests/integration/test_result_capture_docker.py",
        ),
        "WORKSPACE_IMAGE",
        "WORKSPACE_IMAGE_ID",
        "ai-code-change-agent/execution-python:0.3.0",
        "sandbox",
    ),
    "browser": Profile(
        "browser",
        (
            "tests/integration/test_browser_runtime_docker.py",
            "tests/integration/test_browser_login_redirect_docker.py",
        ),
        "BROWSER_IMAGE",
        "BROWSER_IMAGE_ID",
        "ai-code-change-agent/browser:0.2.0",
        "browser",
        True,
    ),
}
PROFILE = PROFILES["python"]
TESTS = PROFILE.tests


def use_profile(name: str) -> None:
    """Select the profile for this process (main does it once, from --profile)."""
    global PROFILE, TESTS
    PROFILE = PROFILES[name]
    TESTS = PROFILE.tests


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


def resolve_image_id() -> str:
    """The id the execution image tag resolves to right now (the tests run it by this tag)."""
    return _docker(
        "image", "inspect", "--format", "{{.Id}}",
        os.environ.get(PROFILE.image_env, PROFILE.default_image),
    )  # fmt: skip


PROVENANCE_KEYS = (
    "GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_REF", "GITHUB_WORKFLOW", "GITHUB_RUN_ID",
    "GITHUB_RUN_ATTEMPT", "RUNNER_OS", "RUNNER_ARCH", "ImageOS", "ImageVersion",
    "IMAGE_PIN_SOURCE",
)  # fmt: skip


def provenance(env: Mapping[str, str]) -> dict[str, str]:
    """The run identity worth recording; an allowlist, so no other variable can leak."""
    return {k: env[k] for k in PROVENANCE_KEYS if k in env}


def engine_facts(info: Mapping[str, object]) -> dict[str, object]:
    """Recorded, not required: the runtime and user-namespace facts of the engine."""
    runtimes = info.get("Runtimes")
    return {
        "docker_default_runtime": info.get("DefaultRuntime"),
        "docker_runtimes": sorted(runtimes) if isinstance(runtimes, dict) else [],
        "docker_storage_driver": info.get("Driver"),
        "userns_remap_active": any("userns" in o for o in _options(dict(info))),
    }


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
    resolved = resolve_image_id()
    pinned = os.environ.get(PROFILE.pin_env, "")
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
        **engine_facts(info),
        "provenance": provenance(os.environ),
        "genuine_linux_docker_engine": not reasons, "not_genuine_because": reasons,
    }  # fmt: skip


def read_junit(junit: Path) -> tuple[dict[str, int], tuple[str, ...]]:
    """Counts and the test files that produced a result; an unreadable file is an empty result."""
    try:
        root = ET.parse(junit).getroot()  # noqa: S314 - written by our own pytest run
    except (ET.ParseError, OSError):
        return {}, ()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    counts = {
        k: sum(int(s.attrib.get(k, 0)) for s in suites)
        for k in ("tests", "failures", "errors", "skipped")
    }
    names = {c.get("classname", "") for c in root.iter("testcase")}
    files = tuple(
        f for f in TESTS
        if any(n == d or n.startswith(d + ".") for n in names for d in [f[:-3].replace("/", ".")])
    )  # fmt: skip
    return counts, files


def _pytest_env(evidence: Path) -> dict[str, str]:
    """The environment of the test run: no option or plugin may come in through the environment
    (PYTEST_ADDOPTS could deselect tests); everything else, including the pin, is kept."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS")}
    return {**env, "ACCEPTANCE_EVIDENCE": str(evidence)}


def run_tests(evidence: Path) -> tuple[int, dict[str, int], tuple[str, ...]]:
    """Run the selected tests; returns pytest's exit code, the junit counts and files seen."""
    with tempfile.TemporaryDirectory() as tmp:
        junit = Path(tmp) / "junit.xml"
        done = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [sys.executable, "-m", "pytest", *TESTS, "-m", "docker", "-rs", "-q", "--no-cov",
             f"--junitxml={junit}"],
            cwd=ROOT, env=_pytest_env(evidence), check=False,
        )  # fmt: skip
        return done.returncode, *read_junit(junit)


def _record_matches_pin(effective: Mapping[str, object], env_report: Mapping[str, object]) -> bool:
    """A record that names the image it inspected counts only when that is the pinned image."""
    if not PROFILE.record_has_image:
        return True
    record = effective.get(PROFILE.record)
    seen = record.get("image_id") if isinstance(record, dict) else None
    pinned = env_report.get("pinned_image_id")
    return bool(seen) and seen == pinned


def verdict(
    env_report: Mapping[str, object],
    counts: Mapping[str, int],
    effective: Mapping[str, object],
    code: int,
    *,
    files_run: Collection[str],
    image_identity_after: str,
) -> dict[str, object]:
    seen = set(files_run)
    missing = [f for f in TESTS if f not in seen]
    all_passed = bool(
        counts
        and not missing  # every selected file produced a result (none deselected away)
        and PROFILE.record in effective  # the test that records the effective controls ran
        and _record_matches_pin(effective, env_report)
        and counts["tests"] > 0
        and counts["skipped"] == 0
        and counts["failures"] == 0
        and counts["errors"] == 0
        and code == 0
    )
    return {
        "profile": PROFILE.name,
        "environment": env_report, "effective_sandbox_controls": effective,
        "pytest_exit_code": code, "pytest_counts": counts,
        "selected_files_without_results": missing,
        "image_identity_after_tests": image_identity_after,
        "all_selected_tests_passed_none_skipped": all_passed,
        "counts_as_linux_acceptance": bool(
            env_report["genuine_linux_docker_engine"]
            and env_report["image_identity"] == "verified"
            and image_identity_after == "verified"
            and all_passed
        ),
    }  # fmt: skip


def _write(evidence: Path, body: Mapping[str, object]) -> None:
    evidence.write_text(json.dumps(body, indent=2, sort_keys=True))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-linux", action="store_true")
    parser.add_argument("--profile", choices=sorted(PROFILES), default="python")
    parser.add_argument("--evidence", default=str(ROOT / "var" / "linux-sandbox-evidence.json"))
    args = parser.parse_args(argv)
    use_profile(args.profile)
    evidence = Path(args.evidence).resolve()  # the tests change directory
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.unlink(missing_ok=True)  # first: a stale file must never pass for this run
    try:
        env_report = fingerprint()
    except Exception as err:
        _write(evidence, {"counts_as_linux_acceptance": False, "error": f"fingerprint: {err}"})
        print(f"REFUSED: cannot fingerprint the engine: {err}", file=sys.stderr)
        return 2
    print(json.dumps(env_report, indent=2, sort_keys=True))
    refused = list(env_report["not_genuine_because"])  # type: ignore[call-overload]
    if env_report["image_identity"] != "verified":
        refused.append(f"image identity is not verified ({env_report['image_identity']})")
    if args.require_linux and refused:
        _write(
            evidence,
            {"environment": env_report, "refused": refused, "counts_as_linux_acceptance": False},
        )
        print("REFUSED: " + "; ".join(refused), file=sys.stderr)
        return 2
    code, counts, files = run_tests(evidence)
    try:
        effective = json.loads(evidence.read_text()) if evidence.exists() else {}
    except ValueError:
        effective = {}
    after = image_identity(resolve_image_id(), str(env_report.get("pinned_image_id") or ""))
    result = verdict(
        env_report, counts, effective, code, files_run=files, image_identity_after=after
    )
    _write(evidence, result)
    print(f"evidence: {evidence}")
    print(f"counts: {counts}")
    print(f"counts_as_linux_acceptance: {result['counts_as_linux_acceptance']}")
    accepted = result["counts_as_linux_acceptance"]
    if args.require_linux and not accepted:
        return code or 1  # tests passed but the run does not count: still a failure
    return 0 if result["all_selected_tests_passed_none_skipped"] else (code or 1)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
