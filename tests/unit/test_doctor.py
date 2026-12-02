"""scripts/doctor.py: prerequisite diagnostics, error classification, and the Makefile uv guard."""

from __future__ import annotations

import importlib.util
import os
import shutil
import stat
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("doctor", ROOT / "scripts" / "doctor.py")
assert spec and spec.loader
doctor: Any = importlib.util.module_from_spec(spec)
sys.modules["doctor"] = doctor
spec.loader.exec_module(doctor)

MAKE = shutil.which("make") or "make"
PEM = "-----BEGIN CERTIFICATE-----\nSECRETBODY\n-----END CERTIFICATE-----\n"


def fake_run(
    table: dict[tuple[str, ...], tuple[int, str]],
) -> Callable[[Sequence[str]], tuple[int, str]]:
    def run(argv: Sequence[str]) -> tuple[int, str]:
        return table.get(tuple(argv), (127, ""))

    return run


def which_of(*present: str) -> Callable[[str], str | None]:
    return lambda name: f"/x/{name}" if name in present else None


def test_uv_missing_gives_install_text(tmp_path: Path) -> None:
    status, msg = doctor.check_uv(which_of(), fake_run({}), home=tmp_path)
    assert status == "missing" and "brew install uv" in msg and "docs.astral.sh/uv" in msg


def test_uv_found_in_user_local_dir_not_on_path(tmp_path: Path) -> None:
    exe = tmp_path / ".local" / "bin" / "uv"
    exe.parent.mkdir(parents=True)
    exe.write_text("#!/bin/sh\n")
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    status, msg = doctor.check_uv(
        which_of(), fake_run({(str(exe), "--version"): (0, "uv 0.11.10 (abc)")}), tmp_path
    )
    assert status == "ok" and str(exe) in msg


def test_uv_old_and_ok_versions(tmp_path: Path) -> None:
    old = fake_run({("/x/uv", "--version"): (0, "uv 0.4.30")})
    assert doctor.check_uv(which_of("uv"), old, tmp_path)[0] == "old"
    new = fake_run({("/x/uv", "--version"): (0, "uv 0.9.0")})
    assert doctor.check_uv(which_of("uv"), new, tmp_path)[0] == "ok"


def test_python_found_via_uv_then_path_and_wrong_version_rejected() -> None:
    run = fake_run(
        {
            ("/x/uv", "python", "find", "3.12"): (0, "/p/py312"),
            ("/p/py312", "--version"): (0, "Python 3.12.7"),
        }
    )
    assert doctor.find_python(which_of("uv"), run, "/x/uv")[0]
    run = fake_run({("/x/python3", "--version"): (0, "Python 3.11.9")})
    found, msg = doctor.find_python(which_of("python3"), run, None)
    assert not found and "3.12" in msg
    run = fake_run({("/x/python3.12", "--version"): (0, "Python 3.12.1")})
    assert doctor.find_python(which_of("python3.12"), run, None)[0]


def test_docker_states() -> None:
    assert doctor.check_docker(which_of(), fake_run({}))[0] == "missing"
    assert doctor.check_docker(which_of("docker"), fake_run({}))[0] == "stopped"
    ok = fake_run({("/x/docker", "info", "--format", "{{.ServerVersion}}"): (0, "27.0")})
    assert doctor.check_docker(which_of("docker"), ok)[0] == "ok"


def test_ca_status_reports_names_and_never_contents(tmp_path: Path) -> None:
    good = tmp_path / "ca.pem"
    good.write_text(PEM)
    bad = tmp_path / "junk.pem"
    bad.write_text("hello")
    lines = doctor.ca_status(
        {"SSL_CERT_FILE": str(good), "ACCA_CORPORATE_CA_FILE": str(bad), "UV_NATIVE_TLS": "1"}
    )
    text = "\n".join(lines)
    assert "SSL_CERT_FILE: set, file readable, PEM-looking" in text
    assert "ACCA_CORPORATE_CA_FILE: set, file readable, NOT PEM-looking" in text
    assert "UV_NATIVE_TLS" in text and "SECRETBODY" not in text
    missing = doctor.ca_status({"SSL_CERT_FILE": str(tmp_path / "nope")})
    assert "missing or unreadable" in missing[0]
    assert "no corporate CA" in doctor.ca_status({})[0]


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("error: invalid peer certificate: UnknownIssuer", "tls-verification"),
        (
            "error sending request ... certificate verify failed (CERTIFICATE_VERIFY_FAILED)",
            "tls-verification",
        ),
        (
            "No interpreter found for Python 3.12 in managed installations or search path",
            "missing-python",
        ),
        (
            "dns error: failed to lookup address information: nodename nor servname provided",
            "network",
        ),
        ("Connection timed out", "network"),
        ("make: uv: No such file or directory", "missing-uv"),
        ("something else entirely", "unknown"),
    ],
)
def test_classify_error(text: str, kind: str) -> None:
    got, advice = doctor.classify_error(text)
    assert got == kind
    if kind == "tls-verification":
        assert "UV_NATIVE_TLS=1" in advice and "SSL_CERT_FILE" in advice


def test_tls_guidance_never_suggests_disabling_verification() -> None:
    assert "--allow-insecure-host" in doctor.TLS_TEXT  # only as a "never" warning
    assert "Never use" in doctor.TLS_TEXT


def test_run_doctor_exit_codes_and_arch(tmp_path: Path) -> None:
    lines: list[str] = []
    run = fake_run(
        {
            ("/x/uv", "--version"): (0, "uv 0.11.10"),
            ("/x/uv", "python", "find", "3.12"): (0, "/p/py"),
            ("/p/py", "--version"): (0, "Python 3.12.4"),
            ("/x/docker", "info", "--format", "{{.ServerVersion}}"): (0, "27"),
        }
    )
    rc = doctor.run_doctor(which_of("uv", "docker"), run, {}, "arm64", tmp_path, lines.append)
    assert rc == 0 and "arm64 (Apple Silicon)" in lines[0]
    lines.clear()
    assert doctor.run_doctor(which_of(), fake_run({}), {}, "x86_64", tmp_path, lines.append) == 1
    assert "x86_64" in lines[0] and any("brew install uv" in line for line in lines)


def test_main_explain_and_script_runs_with_plain_python() -> None:
    done = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-I",
            str(ROOT / "scripts" / "doctor.py"),
            "--explain",
            "invalid peer certificate: UnknownIssuer",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0 and done.stdout.startswith("tls-verification")


def test_make_guard_reports_missing_uv_instead_of_make_error() -> None:
    if shutil.which("make") is None:
        pytest.skip("make not available")
    env = {**os.environ, "UV": "definitely-not-installed-uv"}
    done = subprocess.run(  # noqa: S603
        [MAKE, "install"], cwd=ROOT, env=env, capture_output=True, text=True, check=False
    )
    assert done.returncode != 0
    assert "brew install uv" in done.stderr and "No such file" not in done.stderr


def test_make_doctor_target_exists_and_python_version_pinned() -> None:
    done = subprocess.run(  # noqa: S603
        [MAKE, "-n", "doctor"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    assert "scripts/doctor.py" in done.stdout
    assert (ROOT / ".python-version").read_text().strip() == "3.12"
    assert 'requires-python = ">=3.12"' in (ROOT / "pyproject.toml").read_text()
