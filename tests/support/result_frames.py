"""Platform test result capture helpers for tests: the image's launcher, honest frames and a
scripted docker client response that behaves like the launcher (tests/unit/execution/fakes.py)."""

import functools
import importlib.util
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

from ai_code_change_agent.execution.docker.process import ProcessResult

ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = ROOT / "docker" / "execution" / "acca_pytest_launcher.py"
NONCE = "0123456789abcdef0123456789abcdef"
OTHER_NONCE = "fedcba9876543210fedcba9876543210"


@functools.cache
def _launcher() -> ModuleType:
    return launcher_module()


def launcher_module() -> ModuleType:
    """The launcher as a module (its main() only runs as a script)."""
    spec = importlib.util.spec_from_file_location("acca_pytest_launcher_under_test", LAUNCHER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def node_hash(nodeid: str) -> str:
    digest: str = launcher_module().node_hash(nodeid)
    return digest


def focus(*nodes: tuple[str, str, str | None]) -> dict[str, Any]:
    """Frame fields listing the change's tests: (node id, file, outcome) each, as the launcher
    sends them (hashed ids, a file index, samples of the ones that did not pass)."""
    files = sorted({f for _, f, _ in nodes})
    return {
        "focus_files": files,
        "focus": sorted([node_hash(n), files.index(f), o] for n, f, o in nodes),
        "focus_complete": True,
        "samples": sorted(
            [node_hash(n), n[:200]] for n, _, o in nodes if o not in ("passed", None)
        ),
    }


def id_hashes(path: str, *names: str) -> list[str]:
    """The launcher's per-file id hashes of "<path>::<name>" for each name (sorted, unique)."""
    module = _launcher()
    return sorted({module.id_hash(module.id_key(path, f"{path}::{n}")) for n in names})


def payload(**overrides: Any) -> dict[str, Any]:
    """An honest frame payload: one collected test that passed, nothing else. Files given as
    [file, collected, passed(, deselected)] get the launcher's digest and id hashes: those of
    `file_ids[file]` (names after "::") when given, else "t0".."t<collected-1>"."""
    file_ids: dict[str, list[str]] = overrides.pop("file_ids", {})
    outcomes = {
        "passed": 1,
        "failed": 0,
        "error": 0,
        "skipped": 0,
        "xfailed": 0,
        "xpassed": 0,
        "not_run": 0,
    }
    outcomes.update(overrides.pop("outcomes", {}))
    body: dict[str, Any] = {
        "protocol": 4,
        "exit_code": 0,
        "exitstatus": 0,
        "session_complete": True,
        "interrupted": False,
        "stopped_early": False,
        "mode": "run",
        "collected": sum(outcomes.values()),
        "finished": sum(outcomes.values()),
        "deselected": 0,
        "outcomes": outcomes,
        "ids_consistent": True,
        "unsupported": [],
        "files": [],
        "files_complete": True,
        "focus_files": [],
        "focus": [],
        "focus_complete": True,
        "samples": [],
        "config_file": "pytest.ini",
        "rootdir": ".",
        "plugin_files": [],
        "plugin_files_complete": True,
        "collection_errors": [],
        "collection_errors_complete": True,
        "ids_complete": True,
    }
    body.update(overrides)
    # files as [file, collected, passed] are honest frames with nothing deselected
    body["files"] = [[*f, 0] if len(f) == 3 else f for f in body["files"]]
    rows: list[list[Any]] = []
    ids: list[str] = []
    for f in body["files"]:
        if len(f) == 5:  # given whole (digest included)
            rows.append(f)
            continue
        names = file_ids.get(f[0], [f"t{i}" for i in range(int(f[1]))])
        hashes = id_hashes(f[0], *names)
        rows.append([*f, _launcher().ids_digest(hashes)])
        ids.append("".join(hashes))
    body["files"] = rows
    if "ids_complete" not in overrides:
        body["ids_complete"] = bool(body["files_complete"])
    if "ids" not in overrides:
        body["ids"] = ids if body["ids_complete"] and body["files_complete"] else []
    return body


def frame(nonce: str = NONCE, **overrides: Any) -> bytes:
    encoded: bytes = _launcher().encode_frame(nonce, payload(**overrides))
    return encoded


OTHER_TEST_FILE = "tests/test_existing.py"


def honest_response(stdin: bytes | None, **overrides: Any) -> bytes:
    """What an honest launcher prints for the request on stdin: one passing test per focus file
    (node id "<file>::test_change"), plus one other passing test in OTHER_TEST_FILE; collect-only
    lists them."""
    request = json.loads((stdin or b"{}").split(b"\n", 1)[0] or b"{}")
    files = list(request.get("focus", []))
    counted = sorted({*files, OTHER_TEST_FILE})
    if request.get("collect_only"):
        body = payload(
            mode="collect",
            outcomes={"passed": 0},
            collected=len(files) + 1,
            finished=0,
            ids_consistent=False,
            files=[[f, 1, 0] for f in counted],
            **focus(*((f"{f}::test_change", f, None) for f in files)),
        )
    else:
        body = payload(
            outcomes={"passed": len(files) + 1},
            files=[[f, 1, 1] for f in counted],
            **focus(*((f"{f}::test_change", f, "passed") for f in files)),
        )
    body.update(overrides)
    encoded: bytes = launcher_module().encode_frame(request["nonce"], body)
    return b"." * (len(files) + 1) + b"\n" + encoded


@dataclass(frozen=True)
class LauncherRun:
    exit_code: int
    stdout: bytes
    stderr: bytes
    nonce: str
    workspace: Path


def run_launcher(
    tmp_path: Path,
    files: dict[str, str],
    *args: str,
    focus: tuple[str, ...] = (),
    collect_only: bool = False,
    nonce: str = NONCE,
    request: bytes | None = None,
    module: bool = True,
) -> LauncherRun:
    """Run the image's launcher with this environment's interpreter and pytest, exactly as the
    container runs it ("-P -s", plugin autoload off, nonce request on stdin), over a throwaway
    project in tmp_path. module=False: the console-script "pytest" form (no working directory
    on sys.path)."""
    root = tmp_path / "proj"
    root.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(content)
    if not any(n in files for n in ("pytest.ini", "pytest.toml", "pyproject.toml", "tox.ini")):
        (root / "pytest.ini").write_text("[pytest]\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "COV_", "COVERAGE"))}
    env.pop("PYTHONPATH", None)
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    env["PYTEST_ADDOPTS"] = "-p no:cacheprovider --color=no --tb=short"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    line = json.dumps(
        {
            "nonce": nonce,
            "focus": list(focus),
            "collect_only": collect_only,
            "workspace": str(root.resolve()),
            "module": module,
        }
    ).encode()
    proc = subprocess.run(  # noqa: S603 - this interpreter, fixed arguments
        [sys.executable, "-P", "-s", str(LAUNCHER), "-q", *args],
        cwd=root,
        input=request if request is not None else line + b"\n",
        capture_output=True,
        timeout=120,
        env=env,
        check=False,
    )
    return LauncherRun(proc.returncode, proc.stdout, proc.stderr, nonce, root)


def honest(stdin: bytes | None) -> ProcessResult:
    """A scripted docker answer (FakeRunner.on_run may return it): an honest launcher for a
    captured test command, "ok" for anything else."""
    if stdin:
        return ProcessResult(0, honest_response(stdin), b"", False, False)
    return ProcessResult(0, b"ok", b"", False, False)


def captured(exit_code: int, text: bytes, **overrides: Any) -> Any:
    """A scripted docker answer printing `text` and then the frame an honest launcher would write
    for this request with `overrides` applied (exit code included), e.g. every test skipped."""

    def answer(stdin: bytes | None) -> ProcessResult:
        request = json.loads((stdin or b"{}").split(b"\n", 1)[0] or b"{}")
        body = payload(exit_code=exit_code, exitstatus=exit_code, **overrides)
        out = text + launcher_module().encode_frame(request["nonce"], body)
        return ProcessResult(exit_code, out, b"", False, False)

    return answer
