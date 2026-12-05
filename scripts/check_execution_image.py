#!/usr/bin/env python3
"""Build, inspect and check the local Docker images (stdlib only; works before `uv sync`).

  python3 scripts/check_execution_image.py status [--target execution|browser]
  python3 scripts/check_execution_image.py check  [--target ...]   exit 1 + "Run: make image-build"
  python3 scripts/check_execution_image.py build  [--target ...] [--force]

The canonical execution image is WORKSPACE_IMAGE (default
ai-code-change-agent/execution-python:0.3.0, built from docker/execution/Dockerfile); the browser
image is BROWSER_IMAGE (default ai-code-change-agent/browser:0.2.0, docker/browser/Dockerfile).
The image name comes from the environment, else from that single key in .env (no other key
is read, nothing is printed), else the default.

Nothing is ever pulled: the sandbox starts containers with --pull never. `build` is the only step
that uses the network, and only at build time. Behind a TLS-inspecting proxy, set
ACCA_CORPORATE_CA_FILE to a PEM file you hold (optional, never committed, never copied into the
image): it is handed to BuildKit as the secret "corporate_ca", visible to the dependency-install
RUN step only. Verification is never disabled.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

ROOT = Path(__file__).resolve().parent.parent
CA_ENV = "ACCA_CORPORATE_CA_FILE"
CA_SECRET_ID = "corporate_ca"  # noqa: S105 - a BuildKit secret id, not a secret
_IMAGE = re.compile(r"[a-z0-9][a-z0-9._/-]*(:[A-Za-z0-9._-]{1,128})?(@sha256:[0-9a-f]{64})?")

Run = Callable[..., Any]


@dataclass(frozen=True)
class Target:
    name: str
    env_key: str
    default_image: str
    context: str


TARGETS = {
    "execution": Target(
        "execution",
        "WORKSPACE_IMAGE",
        "ai-code-change-agent/execution-python:0.3.0",
        "docker/execution",
    ),
    "browser": Target(
        "browser", "BROWSER_IMAGE", "ai-code-change-agent/browser:0.2.0", "docker/browser"
    ),
}


def _dotenv_value(path: Path, key: str) -> str | None:
    """The value of ONE key; every other line is skipped unread."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        name, sep, value = line.partition("=")
        if sep and name.strip() == key:
            return value.strip().strip("\"'") or None
    return None


def resolve_image(target: Target, env: Mapping[str, str], root: Path = ROOT) -> str:
    image = env.get(target.env_key) or _dotenv_value(root / ".env", target.env_key)
    image = image or target.default_image
    if not _IMAGE.fullmatch(image):
        raise ValueError(f"{target.env_key} is not a plain image reference")
    return image


def inspect_image(image: str, run: Run = subprocess.run) -> tuple[str, str | None]:
    """('present', short id) | ('missing', None) | ('docker_unavailable', None). No pull."""
    try:
        done = run(
            ["docker", "image", "inspect", "--format", "{{.Id}}", image],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "docker_unavailable", None
    if done.returncode == 0:
        return "present", done.stdout.strip().removeprefix("sha256:")[:12]
    err = (done.stderr or "").lower()
    if "no such image" in err or "no such object" in err:
        return "missing", None
    return "docker_unavailable", None


_PROTOCOL_LABEL = "ai-code-change-agent.test-result-protocol"
_PROTOCOL_LINE = re.compile(_PROTOCOL_LABEL.replace(".", r"\.") + r'="([^"]+)"')


def expected_protocol(target: Target, root: Path = ROOT) -> str | None:
    """The result-protocol label the target's Dockerfile declares (None: it declares none)."""
    try:
        text = (root / target.context / "Dockerfile").read_text(encoding="utf-8")
    except OSError:
        return None
    match = _PROTOCOL_LINE.search(text)
    return match.group(1) if match else None


def image_protocol(image: str, run: Run = subprocess.run) -> str | None:
    """The result-protocol label of a local image (None: none, or unreadable). No pull."""
    try:
        done = run(
            ["docker", "image", "inspect", "--format", "{{json .Config.Labels}}", image],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        labels = json.loads(done.stdout or "null") if done.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    value = labels.get(_PROTOCOL_LABEL) if isinstance(labels, dict) else None
    return value if isinstance(value, str) else None


def ca_file(env: Mapping[str, str]) -> Path | None:
    """The CA bundle named by ACCA_CORPORATE_CA_FILE if readable (never opened here)."""
    raw = env.get(CA_ENV)
    if not raw:
        return None
    path = Path(raw).expanduser()
    return path if path.is_file() and os.access(path, os.R_OK) else None


def build_argv(target: Target, image: str, env: Mapping[str, str], root: Path = ROOT) -> list[str]:
    argv = ["docker", "build", "-t", image]
    ca = ca_file(env)
    if ca is not None:
        argv += ["--secret", f"id={CA_SECRET_ID},src={ca}"]
    return [*argv, str(root / target.context)]


def main(
    argv: Sequence[str] | None = None,
    *,
    run: Run = subprocess.run,
    env: Mapping[str, str] | None = None,
    root: Path = ROOT,
    out: TextIO | None = None,
    err: TextIO | None = None,
) -> int:
    env = os.environ if env is None else env
    out, err = out or sys.stdout, err or sys.stderr
    parser = argparse.ArgumentParser(prog="check_execution_image", description=__doc__)
    parser.add_argument("command", choices=("status", "check", "build"))
    parser.add_argument("--target", choices=sorted(TARGETS), default="execution")
    parser.add_argument("--force", action="store_true", help="rebuild even if the tag exists")
    args = parser.parse_args(argv)
    target = TARGETS[args.target]
    try:
        image = resolve_image(target, env, root)
    except ValueError as exc:
        print(f"error: {exc}", file=err)
        return 2
    state, short = inspect_image(image, run)
    hint = "make image-build" if target.name == "execution" else "make image-build-browser"
    protocol = expected_protocol(target, root)
    if state == "present" and protocol is not None and image_protocol(image, run) != protocol:
        state = "outdated"  # the same tag built from an older launcher: the worker refuses it

    if args.command in ("status", "check"):
        if state == "present":
            print(f"image {image}: present (id {short})", file=out)
            return 0
        if state == "outdated":
            print(
                f"image {image}: outdated (id {short}; built before test result protocol "
                f"{protocol})",
                file=out,
            )
            if args.command == "check":
                print(f"Rebuild it from this checkout. Run: {hint}", file=err)
            return 1
        if state == "missing":
            print(f"image {image}: missing", file=out)
            if args.command == "check":
                print(
                    f"The {target.name} image is not built locally (nothing is pulled). "
                    f"Run: {hint}",
                    file=err,
                )
        else:
            print(f"image {image}: unknown (Docker is not reachable)", file=out)
            if args.command == "check":
                print("Start Docker Desktop (or the Docker daemon), then retry.", file=err)
        return 1

    if state == "docker_unavailable":
        print("Docker is not reachable: start Docker Desktop, then retry.", file=err)
        return 1
    if state == "present" and not args.force:
        print(f"image {image}: already present (id {short}); skipped (FORCE=1 rebuilds)", file=out)
        return 0
    if env.get(CA_ENV) and ca_file(env) is None:
        print(f"warning: {CA_ENV} is not a readable file; building without it", file=err)
    cmd = build_argv(target, image, env, root)
    note = " with a corporate CA build secret" if "--secret" in cmd else ""
    print(f"building {image}{note}", file=out)
    code = int(run(cmd, env={**env, "DOCKER_BUILDKIT": "1"}, check=False).returncode)
    if code != 0:
        print(
            "build failed. On a TLS-inspecting network set "
            f"{CA_ENV}=/path/to/your-ca.pem and retry; verification stays on.",
            file=err,
        )
        return code
    state, short = inspect_image(image, run)
    print(f"image {image}: {state} (id {short})", file=out)
    return 0 if state == "present" else 1


if __name__ == "__main__":
    sys.exit(main())
