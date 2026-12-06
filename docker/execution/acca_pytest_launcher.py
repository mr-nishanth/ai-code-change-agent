"""Platform pytest launcher of the execution image (root-owned, read-only: /opt/acca).

Validation runs a repository's pytest test command through this file instead of
"python -m pytest" (docs/architecture/LLD.md, "Platform test result capture"):

    /usr/local/bin/python3 -P -s /opt/acca/acca_pytest_launcher.py <the same pytest arguments>

1. Before anything else it reads ONE JSON request line from stdin (a per-execution random nonce,
   the change's test files, the mode and the path mode), then replaces stdin with /dev/null.
2. It keeps a private close-on-exec duplicate of stdout (a high descriptor) for its result frame.
3. It imports pytest and its own plugin while the workspace is NOT on sys.path ("-P": no script
   or working directory entry; "-s": no user site), so repository files named pytest.py, json.py,
   sitecustomize.py or acca_*.py cannot replace them. Only the platform's PYTHONPATH (the verified,
   read-only dependency bundle) stays, exactly as for "python -m pytest".
4. It then reproduces the command's path semantics ("python -m pytest": the working directory
   first on sys.path; the console script "pytest": nothing of the workspace), calls pytest.main
   with the unchanged arguments, and writes exactly one result frame:

       \nACCA-PYTEST-RESULT v4 <nonce> <length> <sha256>\n<json>\n

   The frame holds counts, per-file collected, passed and deselected counts with a digest and
   the 16-hex hashes of each file's selected ids (rootdir-independent; dropped when they do not
   fit the frame), fixed-size hashes of the change's node ids (deselected ones included), the
   config file and rootdir pytest chose,
   the workspace files registered as plugins and the collectors that failed. If the
   descriptor cannot be written (a test closed it), no frame is written: the worker fails closed.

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
PROTOCOL = "v4"
MAX_FRAME_BYTES = 2 * 1024 * 1024  # the worker's cap (application/workspaces/models.py)
# Every collected file's selected items, as 16-hex hashes of "<workspace path>::<node id after the
# file>" (the rootdir moves node ids, not these), one concatenated string per file, sent only when
# all of them fit in the frame under MAX_FRAME_BYTES with FRAME_MARGIN to spare (ids_complete).
ID_HASH_CHARS = 16
FRAME_MARGIN = 4096
MAX_REQUEST_BYTES = 256 * 1024
MAX_FOCUS_FILES = 200
# The change's own tests are listed as fixed-size hashes of their node ids (never the ids, so a
# long or unusual id cannot overflow anything), at most MAX_FOCUS_IDS of them; beyond that only
# the per-file counts below are sent (focus_complete false) and the frame stays valid.
MAX_FOCUS_IDS = 20_000
# Per-file counts of every collected file (collected, passed), bounded by count and by the JSON
# size of the paths; beyond either bound the list is dropped (files_complete false) and the frame
# stays valid. The change's focus files are bounded the same way (focus_complete false).
MAX_FILES = 10_000
MAX_FILE_PATH_BYTES = 384 * 1024
MAX_FOCUS_PATH_BYTES = 128 * 1024
MAX_PATH_CHARS = 1024
# Workspace files registered as pytest plugins (every conftest.py and every module a conftest
# loads through pytest_plugins), and the files or directories whose collection failed; beyond the
# bounds the list is dropped and its flag is false (the worker then fails closed where it matters).
MAX_PLUGIN_FILES = 2000
MAX_PLUGIN_PATH_BYTES = 256 * 1024
MAX_COLLECTION_ERRORS = 200
OUTSIDE = "<outside>"  # a config file, rootdir or failed collector outside the workspace
MAX_SAMPLES = 20  # node ids (cut to SAMPLE_CHARS) of the change's tests that did not pass
SAMPLE_CHARS = 200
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


def node_hash(nodeid: str) -> str:
    """The fixed-size identity of a node id in a frame (the worker compares hashes only)."""
    return hashlib.sha256(nodeid.encode("utf-8", "surrogateescape")).hexdigest()[:32]


def id_key(relative: str, nodeid: str) -> str:
    """A collected item's identity independent of the rootdir: its workspace-relative file and
    the node id after the file part."""
    _, sep, rest = nodeid.partition("::")
    return f"{relative}::{rest}" if sep else relative


def id_hash(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8", "surrogateescape")).hexdigest()[:ID_HASH_CHARS]


def ids_digest(hashes: object) -> str:
    """The digest of one file's selected id hashes (order and duplicates do not matter)."""
    return hashlib.sha256("".join(sorted(set(hashes))).encode()).hexdigest()[:32]  # type: ignore[call-overload]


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
        and all(isinstance(f, str) and 0 < len(f) <= MAX_PATH_CHARS for f in focus)
    ):
        _fail("capture request focus is invalid")
    if not isinstance(request.get("collect_only", False), bool):
        _fail("capture request mode is invalid")
    if not isinstance(request.get("module", False), bool):
        _fail("capture request path mode is invalid")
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
        self.item_files: dict[str, str] = {}  # node id -> workspace-relative file
        self.file_counts: dict[str, int] = {}  # workspace-relative file -> collected items
        self.file_ids: dict[str, set[str]] = {}  # workspace-relative file -> selected id hashes
        self.focus_ids: dict[str, str] = {}  # node id -> workspace-relative file
        self.deselected = 0
        self.deselected_files: dict[str, int] = {}  # workspace-relative file -> deselected items
        self.focus_deselected: dict[str, str] = {}  # deselected node id of a focus file -> file
        self.config_file: str | None = None
        self.rootdir = OUTSIDE
        self.rootpath = ""
        self.plugin_files: list[str] = []
        self.plugin_files_complete = False  # set when collection finished
        self.collection_errors: dict[str, None] = {}
        self.current: dict[str, dict[str, object]] = {}
        self.finals: list[tuple[str, str]] = []
        self.exitstatus: int | None = None
        self.session_complete = False
        self.interrupted = False
        self.stopped_early = False
        self.unsupported: list[str] = []
        self.mode = "run"

    def pytest_configure(self, config: object) -> None:
        inipath = getattr(config, "inipath", None)
        if inipath is not None:
            self.config_file = _relative(inipath, self.root) or OUTSIDE
        rootpath = getattr(config, "rootpath", None)
        self.rootpath = str(rootpath or "")
        self.rootdir = (_relative(rootpath, self.root) or OUTSIDE) if rootpath else OUTSIDE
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
        for item in items:
            relative = _relative(getattr(item, "path", None), self.root)
            if relative is None:
                continue
            self.deselected_files[relative] = self.deselected_files.get(relative, 0) + 1
            if relative in self.focus:
                self.focus_deselected[str(getattr(item, "nodeid", ""))] = relative

    def pytest_collectreport(self, report: object) -> None:
        """A collector that failed (a module that cannot be imported, a directory whose conftest
        fails): its path, from the node id relative to the rootdir."""
        if not getattr(report, "failed", False):
            return
        part = str(getattr(report, "nodeid", "")).split("::", 1)[0]
        base = self.rootpath or os.getcwd()
        path = os.path.join(base, part) if part else base
        self.collection_errors[_relative(path, self.root) or OUTSIDE] = None

    def pytest_collection_finish(self, session: object) -> None:
        config = getattr(session, "config", None)
        manager = getattr(config, "pluginmanager", None)
        found: dict[str, None] = {}
        for plugin in manager.get_plugins() if manager is not None else ():
            path = getattr(plugin, "__file__", None)
            relative = _relative(path, self.root) if isinstance(path, str) else None
            if relative is not None:
                found[relative] = None
        names = sorted(found)
        self.plugin_files_complete = (
            len(names) <= MAX_PLUGIN_FILES
            and all(len(n) <= MAX_PATH_CHARS for n in names)
            and len(json.dumps(names)) <= MAX_PLUGIN_PATH_BYTES
        )
        self.plugin_files = names if self.plugin_files_complete else []
        items = list(getattr(session, "items", []))
        self.collected = len(items)
        for item in items:
            nodeid = str(getattr(item, "nodeid", ""))
            self.collected_ids[nodeid] = self.collected_ids.get(nodeid, 0) + 1
            relative = _relative(getattr(item, "path", None), self.root)
            if relative is None:
                continue
            self.item_files[nodeid] = relative
            self.file_counts[relative] = self.file_counts.get(relative, 0) + 1
            self.file_ids.setdefault(relative, set()).add(id_hash(id_key(relative, nodeid)))
            if relative in self.focus:
                self.focus_ids[nodeid] = relative

    def pytest_runtest_logreport(self, report: object) -> None:
        nodeid = str(getattr(report, "nodeid", ""))
        when = str(getattr(report, "when", ""))
        outcome = str(getattr(report, "outcome", ""))
        xfail = hasattr(report, "wasxfail")
        if when == "setup":
            self.current[nodeid] = {"setup": (outcome, xfail)}
        elif when == "call":
            # one test can report its call phase more than once (subtests): any failed report
            # makes the call failed, whatever is reported after it
            phases = self.current.setdefault(nodeid, {})
            previous = phases.get("call")
            if not (isinstance(previous, tuple) and previous[0] == "failed"):
                phases["call"] = (outcome, xfail)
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
        files, files_complete = self._files(last)
        # the change's tests that were collected, and the ones that were deselected
        listed = {**self.focus_deselected, **self.focus_ids}
        focus_files = sorted(set(listed.values()))
        focus_complete = (
            len(listed) <= MAX_FOCUS_IDS and len(json.dumps(focus_files)) <= MAX_FOCUS_PATH_BYTES
        )
        if not focus_complete:
            focus_files = []
        index = {f: i for i, f in enumerate(focus_files)}
        focus = (
            sorted(
                [node_hash(n), index[f], last.get(n) if n in self.focus_ids else "deselected"]
                for n, f in listed.items()
            )
            if focus_complete
            else []
        )
        errors = sorted(self.collection_errors)
        errors_complete = len(errors) <= MAX_COLLECTION_ERRORS and all(
            len(e) <= MAX_PATH_CHARS for e in errors
        )
        samples = sorted(
            [node_hash(n), n[:SAMPLE_CHARS]]
            for n in self.focus_ids
            if self.mode == "run" and last.get(n) != "passed"
        )[:MAX_SAMPLES]
        body: dict[str, object] = {
            "protocol": 4,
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
            "files": files,
            "files_complete": files_complete,
            "focus_files": focus_files,
            "focus": focus,
            "focus_complete": focus_complete,
            "samples": samples,
            "config_file": self.config_file,
            "rootdir": self.rootdir,
            "plugin_files": self.plugin_files,
            "plugin_files_complete": self.plugin_files_complete,
            "collection_errors": errors if errors_complete else [],
            "collection_errors_complete": errors_complete,
            "ids": [],
            "ids_complete": False,
        }
        if files_complete:
            ids = ["".join(sorted(self.file_ids.get(str(f[0]), ()))) for f in files]
            size = len(json.dumps(body, sort_keys=True, separators=(",", ":")))
            extra = len(json.dumps(ids, separators=(",", ":"))) - 2 - 1  # "true" vs "false"
            if size + extra <= MAX_FRAME_BYTES - FRAME_MARGIN:
                body["ids"], body["ids_complete"] = ids, True
        return body

    def _files(self, last: dict[str, str]) -> tuple[list[list[object]], bool]:
        """[file, collected, passed, deselected, digest of its selected ids] for every file inside
        the workspace with a collected or a deselected item."""
        passed: dict[str, int] = {}
        for nodeid, outcome in last.items():
            relative = self.item_files.get(nodeid)
            if relative is not None and outcome == "passed":
                passed[relative] = passed.get(relative, 0) + 1
        names = sorted(set(self.file_counts) | set(self.deselected_files))
        if (
            len(names) > MAX_FILES
            or any(len(n) > MAX_PATH_CHARS for n in names)
            or len(json.dumps(names)) > MAX_FILE_PATH_BYTES
        ):
            return [], False
        return [
            [
                n,
                self.file_counts.get(n, 0),
                passed.get(n, 0),
                self.deselected_files.get(n, 0),
                ids_digest(self.file_ids.get(n, ())),
            ]
            for n in names
        ], True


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
    if request.get("module"):
        sys.path.insert(0, os.getcwd())  # "python -m pytest": the working directory comes first
    # the console script "pytest" puts only its own directory first: nothing of the workspace
    code = int(pytest.main(args, plugins=[plugin]))
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(OSError, ValueError, AttributeError):
            stream.flush()
    frame = encode_frame(nonce, plugin.payload(code))
    try:
        with contextlib.suppress(OSError):
            os.set_blocking(out, True)
        while frame:
            written = os.write(out, frame)
            frame = frame[written:]
    except OSError:
        pass  # a test closed or broke the descriptor: no frame, so the worker fails closed
    os._exit(code & 0xFF)


if __name__ == "__main__":
    main()
