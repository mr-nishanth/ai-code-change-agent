"""Platform pytest launcher of the execution image (root-owned, read-only: /opt/acca).

Validation runs a repository's pytest test command through this file instead of
"python -m pytest" (docs/architecture/LLD.md, "Platform test result capture"):

    /usr/local/bin/python3 -P -s /opt/acca/acca_pytest_launcher.py <the same pytest arguments>

1. Before anything else it reads ONE JSON request line from stdin (a per-execution random nonce,
   the change's test files and the mode), then replaces stdin with /dev/null.
2. It keeps a private close-on-exec duplicate of stdout (a high descriptor) for its result frame.
3. It imports pytest and its own plugin while the workspace is NOT on sys.path ("-P": no script
   or working directory entry; "-s": no user site), so repository files named pytest.py, json.py,
   sitecustomize.py or acca_*.py cannot replace them. Only the platform's PYTHONPATH (the verified,
   read-only dependency bundle) stays, exactly as for "python -m pytest".
4. It then reproduces "python -m pytest" path semantics (the working directory first on sys.path),
   calls pytest.main with the unchanged arguments, and writes exactly one result frame:

       \nACCA-PYTEST-RESULT v1 <nonce> <length> <sha256>\n<json>\n

5. It exits with pytest's return code through os._exit, so no atexit handler registered by the
   tests runs after the frame.

It is not a second test runner and decides nothing: the worker verifies the frame. The frame is
evidence of an honest run, not proof against code that runs inside this pytest process (that code
can read this module's memory and forge a frame); see docs/SECURITY.md.
"""

import contextlib
import fcntl
import hashlib
import json
import os
import sys

MAGIC = "ACCA-PYTEST-RESULT"
PROTOCOL = "v1"
MAX_REQUEST_BYTES = 256 * 1024
MAX_FOCUS_FILES = 200
MAX_FOCUS_NODES = 1000
MAX_NODEID_CHARS = 500
WORKSPACE = "/workspace"
_FRAME_FD_FLOOR = 64
_INTERNAL_ERROR = 3  # pytest's own "internal error" code: the worker never reads it as a pass
# Plugins that run tests in other processes or run a test more than once: their results cannot be
# attributed to one final outcome per collected test here, so the worker treats them as BLOCKED.
_UNSUPPORTED = ("xdist", "dsession", "pytest_rerunfailures", "rerunfailures", "flaky")


def encode_frame(nonce: str, payload: dict[str, object]) -> bytes:
    body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    digest = hashlib.sha256(body).hexdigest()
    return f"\n{MAGIC} {PROTOCOL} {nonce} {len(body)} {digest}\n".encode() + body + b"\n"


def _fail(message: str) -> None:
    os.write(2, f"acca-pytest-launcher: {message}\n".encode())
    os._exit(_INTERNAL_ERROR)


def _read_request() -> dict[str, object]:
    data = b""
    while b"\n" not in data and len(data) <= MAX_REQUEST_BYTES:
        chunk = os.read(0, 65536)
        if not chunk:
            break
        data += chunk
    line = data.split(b"\n", 1)[0]
    if not line or len(line) > MAX_REQUEST_BYTES:
        _fail("no capture request on stdin")
    try:
        request = json.loads(line)
    except ValueError:
        _fail("capture request is not JSON")
    if not isinstance(request, dict):
        _fail("capture request is not an object")
    nonce = request.get("nonce")
    focus = request.get("focus", [])
    if not (
        isinstance(nonce, str) and len(nonce) == 32 and all(c in "0123456789abcdef" for c in nonce)
    ):
        _fail("capture request nonce is invalid")
    if not (
        isinstance(focus, list)
        and len(focus) <= MAX_FOCUS_FILES
        and all(isinstance(f, str) for f in focus)
    ):
        _fail("capture request focus is invalid")
    if not isinstance(request.get("collect_only", False), bool):
        _fail("capture request mode is invalid")
    workspace = request.get("workspace", WORKSPACE)
    if not (isinstance(workspace, str) and workspace.startswith("/")):
        _fail("capture request workspace is invalid")
    return request


def _inside(path: str, root: str) -> bool:
    try:
        real = os.path.realpath(path or os.getcwd())
    except (OSError, ValueError):
        return True
    return real == root or real.startswith(root.rstrip("/") + "/")


def _relative(path: object, root: str) -> str | None:
    text = str(path or "")
    if not text or not _inside(text, root):
        return None
    return os.path.relpath(os.path.realpath(text), root)


class ResultPlugin:
    """Observes pytest through its public hooks; holds counts and the change's node ids only."""

    def __init__(self, focus: frozenset[str], root: str) -> None:
        self.focus = focus
        self.root = root
        self.collected = 0
        self.collected_ids: dict[str, int] = {}
        self.focus_ids: dict[str, str] = {}  # node id -> workspace-relative file
        self.deselected = 0
        self.current: dict[str, dict[str, object]] = {}
        self.finals: list[tuple[str, str]] = []
        self.exitstatus: int | None = None
        self.session_complete = False
        self.interrupted = False
        self.stopped_early = False
        self.unsupported: list[str] = []
        self.mode = "run"

    def pytest_configure(self, config: object) -> None:
        option = getattr(config, "option", None)
        if getattr(option, "collectonly", False):
            self.mode = "collect"
        elif getattr(option, "setuponly", False) or getattr(option, "setupplan", False):
            self.mode = "setup"
        manager = getattr(config, "pluginmanager", None)
        names: set[str] = set()
        for name, plugin in manager.list_name_plugin() if manager is not None else ():
            names.add(str(name))
            names.add(str(getattr(plugin, "__name__", "")))
        found = {u for u in _UNSUPPORTED for n in names if n == u or n.startswith(u + ".")}
        if getattr(config, "workerinput", None) is not None:
            found.add("xdist")
        self.unsupported = sorted(found)

    def pytest_deselected(self, items: list[object]) -> None:
        self.deselected += len(items)

    def pytest_collection_finish(self, session: object) -> None:
        items = list(getattr(session, "items", []))
        self.collected = len(items)
        for item in items:
            nodeid = str(getattr(item, "nodeid", ""))
            self.collected_ids[nodeid] = self.collected_ids.get(nodeid, 0) + 1
            relative = _relative(getattr(item, "path", None), self.root)
            if relative is not None and relative in self.focus:
                self.focus_ids[nodeid] = relative

    def pytest_runtest_logreport(self, report: object) -> None:
        nodeid = str(getattr(report, "nodeid", ""))
        when = str(getattr(report, "when", ""))
        outcome = str(getattr(report, "outcome", ""))
        xfail = hasattr(report, "wasxfail")
        if when == "setup":
            self.current[nodeid] = {"setup": (outcome, xfail)}
        elif when == "call":
            self.current.setdefault(nodeid, {})["call"] = (outcome, xfail)
        elif when == "teardown":
            phases = self.current.pop(nodeid, {})
            self.finals.append((nodeid, _final(phases, outcome)))

    def pytest_keyboard_interrupt(self, excinfo: object) -> None:
        self.interrupted = True

    def pytest_sessionfinish(self, session: object, exitstatus: object) -> None:
        self.exitstatus = int(exitstatus)  # type: ignore[call-overload]
        self.session_complete = True
        self.stopped_early = bool(getattr(session, "shouldstop", False)) or bool(
            getattr(session, "shouldfail", False)
        )

    def payload(self, exit_code: int) -> dict[str, object]:
        outcomes = dict.fromkeys(
            ("passed", "failed", "error", "skipped", "xfailed", "xpassed", "not_run"), 0
        )
        final_ids: dict[str, int] = {}
        last: dict[str, str] = {}
        for nodeid, outcome in self.finals:
            outcomes[outcome] = outcomes.get(outcome, 0) + 1
            final_ids[nodeid] = final_ids.get(nodeid, 0) + 1
            last[nodeid] = outcome
        overflow = len(self.focus_ids) > MAX_FOCUS_NODES or any(
            len(n) > MAX_NODEID_CHARS for n in self.focus_ids
        )
        focus = (
            []
            if overflow
            else [
                {"nodeid": n, "file": f, "outcome": last.get(n)}
                for n, f in sorted(self.focus_ids.items())
            ]
        )
        return {
            "protocol": 1,
            "exit_code": exit_code,
            "exitstatus": self.exitstatus,
            "session_complete": self.session_complete,
            "interrupted": self.interrupted,
            "stopped_early": self.stopped_early,
            "mode": self.mode,
            "collected": self.collected,
            "finished": len(self.finals),
            "deselected": self.deselected,
            "outcomes": outcomes,
            "ids_consistent": final_ids == self.collected_ids,
            "unsupported": self.unsupported,
            "focus": focus,
            "focus_overflow": overflow,
        }


def _final(phases: dict[str, object], teardown: str) -> str:
    setup = phases.get("setup")
    call = phases.get("call")
    if isinstance(setup, tuple) and setup[0] == "failed":
        result = "error"
    elif isinstance(setup, tuple) and setup[0] == "skipped":
        result = "xfailed" if setup[1] else "skipped"
    elif not isinstance(call, tuple):
        result = "not_run"  # --setup-only / --setup-plan, or a call phase that never reported
    elif call[0] == "passed":
        result = "xpassed" if call[1] else "passed"
    elif call[0] == "skipped":
        result = "xfailed" if call[1] else "skipped"
    else:
        result = "failed"
    if teardown == "failed" and result != "failed":
        result = "error"
    return result


def main() -> None:
    request = _read_request()
    nonce = str(request["nonce"])
    out = fcntl.fcntl(1, fcntl.F_DUPFD_CLOEXEC, _FRAME_FD_FLOOR)
    null = os.open(os.devnull, os.O_RDONLY)
    os.dup2(null, 0)
    os.close(null)
    # nothing from the workspace may be importable before pytest and this plugin are loaded
    root = os.path.realpath(str(request.get("workspace", WORKSPACE)))
    sys.path[:] = [p for p in sys.path if p and not _inside(p, root)]
    import pytest

    focus = frozenset(str(f) for f in request.get("focus", []))  # type: ignore[union-attr]
    plugin = ResultPlugin(focus, root)
    args = sys.argv[1:]
    if request.get("collect_only"):
        args = [*args, "--collect-only"]
    sys.path.insert(0, os.getcwd())  # "python -m pytest": the working directory comes first
    code = int(pytest.main(args, plugins=[plugin]))
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(OSError, ValueError, AttributeError):
            stream.flush()
    frame = encode_frame(nonce, plugin.payload(code))
    while frame:
        written = os.write(out, frame)
        frame = frame[written:]
    os._exit(code & 0xFF)


if __name__ == "__main__":
    main()
