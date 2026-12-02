#!/usr/bin/env python3
"""Read-only prerequisite check for a fresh clone: `make doctor`.

Standard library only, so it runs with a plain python3 before uv or any dependency exists.
It never installs anything, never changes settings, never prints file contents, and only reports
the NAMES of TLS-related environment variables (never their values' file contents).

    python3 scripts/doctor.py                  check the machine
    python3 scripts/doctor.py --explain "..."  classify pasted error text (Python, TLS, network)
    python3 scripts/doctor.py --uv-missing     print the uv install guidance (Makefile guard)
"""

from __future__ import annotations

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

MIN_UV = (0, 9, 0)  # lowest uv that reads the "version = 1, revision = 3" uv.lock
PYTHON_WANTED = (3, 12)
UV_DOCS = "https://docs.astral.sh/uv/getting-started/installation/"
CA_ENV_NAMES = ("SSL_CERT_FILE", "ACCA_CORPORATE_CA_FILE")
USER_LOCAL_DIRS = (Path("~/.local/bin"), Path("~/.cargo/bin"))

Which = Callable[[str], str | None]
Run = Callable[[Sequence[str]], tuple[int, str]]

UV_INSTALL_TEXT = (
    "install uv (not run by this tool):\n"
    "  macOS with Homebrew: brew install uv\n"
    f"  official installer and checksums: {UV_DOCS}\n"
    f"  then re-run: make doctor   (minimum uv {'.'.join(map(str, MIN_UV))})"
)
TLS_TEXT = (
    "TLS inspection (corporate proxy) fix, verification stays ON:\n"
    "  UnknownIssuer: export UV_NATIVE_TLS=1   (uv uses the system trust store)\n"
    "             or: export SSL_CERT_FILE=<PEM bundle supplied by your IT team>\n"
    "  Never use --allow-insecure-host, --trusted-host or PYTHONHTTPSVERIFY=0.\n"
    "  Do not commit the CA file to this repository."
)


def default_run(argv: Sequence[str]) -> tuple[int, str]:
    try:
        done = subprocess.run(  # noqa: S603
            list(argv), capture_output=True, text=True, timeout=20, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return 127, ""
    return done.returncode, (done.stdout + done.stderr).strip()


def parse_version(text: str) -> tuple[int, ...] | None:
    match = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    if not match:
        return None
    return tuple(int(part) for part in match.groups(default="0"))


def find_tool(name: str, which: Which, home: Path | None = None) -> str | None:
    """PATH first, then user-local install dirs. No fixed Homebrew prefix is assumed."""
    found = which(name)
    if found:
        return found
    base = home or Path.home()
    for directory in USER_LOCAL_DIRS:
        candidate = base / directory.relative_to("~") / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def check_uv(which: Which, run: Run, home: Path | None = None) -> tuple[str, str]:
    """Returns (status, message); status is ok, old or missing."""
    path = find_tool("uv", which, home)
    if path is None:
        return "missing", "uv not found on PATH, ~/.local/bin or ~/.cargo/bin\n" + UV_INSTALL_TEXT
    code, out = run([path, "--version"])
    version = parse_version(out) if code == 0 else None
    wanted = ".".join(map(str, MIN_UV))
    if version is None:
        return "old", f"uv at {path} did not report a version; need >= {wanted}\n" + UV_INSTALL_TEXT
    if version < MIN_UV:
        return "old", (
            f"uv {'.'.join(map(str, version))} at {path} is older than {wanted}\n"
            "  upgrade: brew upgrade uv   or   uv self update   (standalone installs)"
        )
    return "ok", f"uv {'.'.join(map(str, version))} at {path}"


def find_python(which: Which, run: Run, uv_path: str | None) -> tuple[bool, str]:
    """Locate Python 3.12 without hardcoded paths. Reports, never downloads."""
    candidates: list[str] = []
    if uv_path:
        code, out = run([uv_path, "python", "find", "3.12"])
        if code == 0 and out:
            candidates.append(out.splitlines()[-1])
    for name in ("python3.12", "python3"):
        found = which(name)
        if found:
            candidates.append(found)
    for exe in candidates:
        code, out = run([exe, "--version"])
        version = parse_version(out) if code == 0 else None
        if version is not None and version[:2] == PYTHON_WANTED:
            return True, f"Python {version[0]}.{version[1]}.{version[2]} at {exe}"
    hint = (
        "no Python 3.12 found. Install one: brew install python@3.12, or "
        "uv python install 3.12 (needs network trust, see TLS notes), or python.org installer"
    )
    return False, hint


def check_docker(which: Which, run: Run) -> tuple[str, str]:
    docker = which("docker")
    if docker is None:
        return "missing", "docker CLI not found: install Docker Desktop (or another Docker engine)"
    code, out = run([docker, "info", "--format", "{{.ServerVersion}}"])
    if code != 0:
        return "stopped", "docker CLI found but the daemon is not reachable: start Docker Desktop"
    return "ok", f"docker daemon {out.splitlines()[-1] if out else ''}".strip()


def arch_label(machine: str) -> str:
    return {
        "arm64": "arm64 (Apple Silicon)",
        "aarch64": "arm64",
        "x86_64": "x86_64 (Intel/AMD)",
    }.get(machine.lower(), machine)


def ca_status(env: Mapping[str, str]) -> list[str]:
    """Names and file health only. File contents are never printed."""
    lines: list[str] = []
    if env.get("UV_NATIVE_TLS", "").lower() in {"1", "true", "yes"}:
        lines.append("UV_NATIVE_TLS: set (uv uses the system trust store)")
    for name in CA_ENV_NAMES:
        value = env.get(name)
        if not value:
            continue
        path = Path(value).expanduser()
        if not path.is_file() or not os.access(path, os.R_OK):
            lines.append(f"{name}: set, but the file is missing or unreadable")
            continue
        try:
            with path.open("rb") as handle:
                looks_pem = b"-----BEGIN CERTIFICATE-----" in handle.read(65536)
        except OSError:
            looks_pem = False
        lines.append(
            f"{name}: set, file readable, {'PEM-looking' if looks_pem else 'NOT PEM-looking'}"
        )
    if not lines:
        lines.append("no corporate CA configured (fine unless your network inspects TLS)")
    return lines


_TLS = re.compile(
    r"unknownissuer|invalid peer certificate|certificate_verify_failed|self[- ]signed certificate"
    r"|unable to get local issuer|ssl.*(error|certificate)|tls handshake",
    re.I,
)
_PYTHON = re.compile(
    r"no interpreter found|python 3\.12.*not found|no python|requires-python|"
    r"python.*(not found|is not installed)|failed to (find|discover).*python",
    re.I,
)
_NETWORK = re.compile(
    r"dns error|name or service not known|nodename nor servname"
    r"|connection (refused|reset|timed out)"
    r"|timed out|network is unreachable|failed to fetch|could not resolve|temporary failure|"
    r"error sending request|tcp connect",
    re.I,
)
_UV = re.compile(
    r"uv: (command )?not found|uv: no such file or directory|no such file or directory: ?'?uv", re.I
)


def classify_error(text: str) -> tuple[str, str]:
    """TLS is checked before network: a TLS failure often also says 'error sending request'."""
    if _UV.search(text):
        return "missing-uv", UV_INSTALL_TEXT
    if _TLS.search(text):
        return "tls-verification", TLS_TEXT
    if _PYTHON.search(text):
        return "missing-python", (
            "Python 3.12 is required (.python-version, requires-python >=3.12).\n"
            "  brew install python@3.12   or   uv python install 3.12\n"
            "  if the uv download fails with a TLS error, run --explain with that error text."
        )
    if _NETWORK.search(text):
        return "network", (
            "network failure, not certificate trust: check VPN/proxy and connectivity to pypi.org, "
            "files.pythonhosted.org and github.com; set HTTPS_PROXY if a proxy is required."
        )
    return "unknown", "not recognised; run 'make doctor' and share its output"


def run_doctor(
    which: Which = shutil.which,
    run: Run = default_run,
    env: Mapping[str, str] | None = None,
    machine: str | None = None,
    home: Path | None = None,
    out: Callable[[str], None] = print,
) -> int:
    env = os.environ if env is None else env
    problems = 0
    out(f"platform: {platform.system()} {arch_label(machine or platform.machine())}")
    brew = which("brew")
    if brew:
        code, prefix = run([brew, "--prefix"])
        if code == 0 and prefix:
            out(f"homebrew prefix: {prefix}")
    status, message = check_uv(which, run, home)
    out(f"[{'ok' if status == 'ok' else 'FAIL'}] {message}")
    problems += status != "ok"
    uv_path = find_tool("uv", which, home) if status == "ok" else None
    found, message = find_python(which, run, uv_path)
    out(f"[{'ok' if found else 'FAIL'}] {message}")
    problems += not found
    dstatus, message = check_docker(which, run)
    out(f"[{'ok' if dstatus == 'ok' else 'FAIL'}] {message}")
    problems += dstatus != "ok"
    out("corporate CA:")
    for line in ca_status(env):
        out(f"  {line}")
    out(TLS_TEXT)
    out(
        "ok: prerequisites present"
        if not problems
        else f"{problems} problem(s) found; fix the FAIL lines"
    )
    return 1 if problems else 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--explain", metavar="TEXT", help="classify pasted error text")
    parser.add_argument("--uv-missing", action="store_true", help="print the uv install guidance")
    args = parser.parse_args(argv)
    if args.uv_missing:
        print("uv is required but was not found.\n" + UV_INSTALL_TEXT, file=sys.stderr)
        return 1
    if args.explain is not None:
        kind, advice = classify_error(args.explain)
        print(f"{kind}: {advice}")
        return 0
    return run_doctor()


if __name__ == "__main__":
    raise SystemExit(main())
