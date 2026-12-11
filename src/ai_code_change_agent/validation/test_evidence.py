"""Platform test result capture, worker side (docs/architecture/LLD.md, "Platform test result
capture"; ADR-023).

The image's launcher (docker/execution/acca_pytest_launcher.py) runs pytest with a platform plugin
and writes ONE result frame to a private duplicate of stdout:

    \nACCA-PYTEST-RESULT v4 <nonce> <length> <sha256>\n<json>\n

This module finds that frame in a command's stdout (the head the runner kept, or its bounded tail
ring when the output was cut), checks that it is exactly one well-formed frame of THIS execution
(nonce, length, digest, protocol, strict schema), verifies a run that exited 0, and attributes the
change's own tests. PASS evidence never comes from stdout/stderr text, and a frame never upgrades
a result the exit status already marked FAILED or BLOCKED: it is read only on exit 0.

What the frame can prove is limited by where it comes from: it is written from inside the pytest
process, so it is evidence of an HONEST run (attestation "in_process"), not proof against code
that runs inside that process and forges it (docs/SECURITY.md).
"""

import ast
import hashlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from ai_code_change_agent.application.workspaces.models import (
    CAPTURE_TAIL_BYTES,
    LAUNCHER_PATH,
    MAX_FRAME_BYTES,
    ChangeOp,
    FileChange,
)
from ai_code_change_agent.application.workspaces.paths import PYTEST_CONFIG_NAMES
from ai_code_change_agent.validation.classification import ReasonCode, is_test_file
from ai_code_change_agent.validation.schemas import (
    SAMPLE_MAX,
    ChangesetTests,
    CheckStatus,
    RunnerCounts,
)

FRAME_MAGIC = b"ACCA-PYTEST-RESULT"
FRAME_PROTOCOL = b"v4"
FRAME_TAIL_BYTES = CAPTURE_TAIL_BYTES
OUTPUT_TAIL_KEPT = 64 * 1024  # of the tail, after the cut marker, for classification and repair
TRUNCATED_MARKER = b"\n[output truncated]\n"
_HEADER = re.compile(rb"(?:^|\n)" + FRAME_MAGIC + rb" ")
_HEX32 = re.compile(rb"[0-9a-f]{32}")
_HEX64 = re.compile(rb"[0-9a-f]{64}")
_LENGTH = re.compile(rb"[0-9]{1,9}")
_DEFINES_TEST = re.compile(
    rb"^[ \t]*(?:async[ \t]+)?def[ \t]+test|^[ \t]*class[ \t]+Test", re.MULTILINE
)
# pytest configuration a change can use to hide existing tests (F5, review 6 N1): every file name
# pytest 9.2 discovers as configuration, anywhere (the rootdir can be a subdirectory), every
# conftest.py, and setup.py (without a config file pytest roots the run at the nearest setup.py)
TEST_CONFIG_FILES = frozenset(PYTEST_CONFIG_NAMES) | {"conftest.py", "setup.py"}
# a line a change adds that defines a pytest hook or a plugin list, in any module (a conftest can
# import hooks from a helper, and a plugin module can have any name)
_ADDS_HOOK = re.compile(r"^\s*(?:async\s+)?def\s+pytest_\w+|^\s*pytest_plugins\b")
OUTSIDE = "<outside>"  # the launcher's name for a config file, rootdir or collector outside
MAX_FOCUS_IDS = 20_000
MAX_FILES = 10_000
MAX_PLUGIN_FILES = 2000
MAX_COLLECTION_ERRORS = 200
__all__ = ["FRAME_TAIL_BYTES", "LAUNCHER_PATH", "MAX_FRAME_BYTES"]
_R = ReasonCode
_P, _B = CheckStatus.PASSED, CheckStatus.BLOCKED

Outcome = Literal[
    "passed", "failed", "error", "skipped", "xfailed", "xpassed", "not_run", "deselected"
]
_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)


class FrameOutcomes(BaseModel):
    model_config = _STRICT

    passed: int = Field(ge=0, le=10_000_000)
    failed: int = Field(ge=0, le=10_000_000)
    error: int = Field(ge=0, le=10_000_000)
    skipped: int = Field(ge=0, le=10_000_000)
    xfailed: int = Field(ge=0, le=10_000_000)
    xpassed: int = Field(ge=0, le=10_000_000)
    not_run: int = Field(ge=0, le=10_000_000)

    @property
    def total(self) -> int:
        return (
            self.passed
            + self.failed
            + self.error
            + self.skipped
            + self.xfailed
            + self.xpassed
            + self.not_run
        )


_Path = Annotated[str, Field(min_length=1, max_length=1024)]
_Count = Annotated[int, Field(ge=0, le=10_000_000)]
_Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
_Index = Annotated[int, Field(ge=0, lt=200)]
_Sample = Annotated[str, Field(min_length=1, max_length=200)]
ID_HASH_CHARS = 16
# one file's selected items: concatenated 16-hex hashes of "<workspace path>::<node id after it>"
_Ids = Annotated[str, Field(max_length=MAX_FRAME_BYTES, pattern=r"^(?:[0-9a-f]{16})*$")]


class RunnerFrame(BaseModel):
    """The launcher's frame payload, parsed strictly: an unknown or missing field, a wrong type
    or an unknown protocol makes the whole frame invalid. Node ids of the change's test files
    are fixed-size hashes (a deselected one has the outcome "deselected"); files lists every
    file with a collected or deselected item, its collected, passed and deselected counts and a
    digest of its selected ids; ids (one per file, in the same order, when ids_complete) holds
    those ids' 16-hex hashes, rootdir-independent (fix wave 3).
    config_file and rootdir are what pytest chose (workspace-relative, OUTSIDE when outside;
    config_file None: no config file); plugin_files are the workspace files registered as
    plugins; collection_errors the collectors (files or directories) that failed. A list can be
    incomplete (its flag false) without invalidating the frame."""

    model_config = _STRICT

    protocol: Literal[4]
    exit_code: int
    exitstatus: int | None
    session_complete: bool
    interrupted: bool
    stopped_early: bool
    mode: Literal["run", "collect", "setup"]
    collected: int = Field(ge=0, le=10_000_000)
    finished: int = Field(ge=0, le=10_000_000)
    deselected: int = Field(ge=0, le=10_000_000)
    outcomes: FrameOutcomes
    ids_consistent: bool
    unsupported: list[str] = Field(max_length=10)
    files: list[tuple[_Path, _Count, _Count, _Count, _Hash]] = Field(max_length=MAX_FILES)
    files_complete: bool
    focus_files: list[_Path] = Field(max_length=200)
    focus: list[tuple[_Hash, _Index, Outcome | None]] = Field(max_length=MAX_FOCUS_IDS)
    focus_complete: bool
    samples: list[tuple[_Hash, _Sample]] = Field(max_length=20)
    config_file: _Path | None
    rootdir: _Path
    plugin_files: list[_Path] = Field(max_length=MAX_PLUGIN_FILES)
    plugin_files_complete: bool
    collection_errors: list[_Path] = Field(max_length=MAX_COLLECTION_ERRORS)
    collection_errors_complete: bool
    ids: list[_Ids] = Field(max_length=MAX_FILES)
    ids_complete: bool

    @model_validator(mode="after")
    def _indexes(self) -> Self:
        if any(index >= len(self.focus_files) for _, index, _ in self.focus):
            raise ValueError("focus index out of range")
        if self.ids_complete != (len(self.ids) == len(self.files) and self.files_complete):
            raise ValueError("ids do not match files")
        if not self.ids_complete and self.ids:
            raise ValueError("ids listed while incomplete")
        return self

    def focus_nodes(self) -> dict[str, list[tuple[str, Outcome | None]]]:
        """(node hash, outcome) per focus file (only when focus_complete)."""
        nodes: dict[str, list[tuple[str, Outcome | None]]] = {f: [] for f in self.focus_files}
        for digest, index, outcome in self.focus:
            nodes[self.focus_files[index]].append((digest, outcome))
        return nodes

    def file_counts(self) -> dict[str, tuple[int, int]]:
        return {f: (collected, passed) for f, collected, passed, _, _ in self.files}

    def file_deselected(self) -> dict[str, int]:
        return {f: deselected for f, _, _, deselected, _ in self.files}

    def file_digests(self) -> dict[str, str]:
        return {f: digest for f, _, _, _, digest in self.files}

    def file_ids(self) -> dict[str, frozenset[str]] | None:
        """The selected id hashes per file (None when they did not fit the frame)."""
        if not self.ids_complete:
            return None
        n = ID_HASH_CHARS
        return {
            row[0]: frozenset(s[i : i + n] for i in range(0, len(s), n))
            for row, s in zip(self.files, self.ids, strict=True)
        }


@dataclass(frozen=True)
class Extraction:
    state: Literal["found", "missing", "invalid"]
    detail: str | None  # why a frame is invalid (a fixed code)
    frame: RunnerFrame | None
    frame_sha256: str | None
    output: bytes  # stdout without the frame (head + cut marker + tail when truncated)


def _strip_partial_header(head: bytes) -> bytes:
    """The head the runner kept, cut before any frame header (whole or partial)."""
    found = head.find(FRAME_MAGIC)
    if found >= 0:
        head = head[:found]
    marker = b"\n" + FRAME_MAGIC
    for size in range(len(marker) - 1, 0, -1):
        if head.endswith(marker[:size]):
            return head[:-size]
    return head


def _remove_frames(data: bytes) -> bytes:
    """`data` without any frame: each header line and, when its length field parses, the body
    it declares (an invalid frame leaves nothing of its payload in the stored output)."""
    kept: list[bytes] = []
    position = 0
    for match in _HEADER.finditer(data):
        start = match.end() - len(FRAME_MAGIC) - 1
        if start < position:
            continue
        kept.append(data[position:start])
        end_of_line = data.find(b"\n", start)
        if end_of_line < 0:
            position = len(data)
            break
        parts = data[start:end_of_line].split(b" ")
        end = end_of_line + 1
        if len(parts) >= 4 and _LENGTH.fullmatch(parts[3]):
            end = min(len(data), end + int(parts[3]))
            if data[end : end + 1] == b"\n":
                end += 1
        position = end
    kept.append(data[position:])
    return b"".join(kept)


def _parse(
    data: bytes, start: int, nonce: bytes
) -> tuple[str | None, RunnerFrame | None, str, int]:
    """(invalid detail or None, frame, digest, end of the frame) for the header at `start`."""
    end_of_line = data.find(b"\n", start)
    if end_of_line < 0:
        return "header_malformed", None, "", len(data)
    parts = data[start:end_of_line].split(b" ")
    if (
        len(parts) != 5
        or not _LENGTH.fullmatch(parts[3])
        or not _HEX64.fullmatch(parts[4])
        or not _HEX32.fullmatch(parts[2])
    ):
        return "header_malformed", None, "", end_of_line
    _, version, frame_nonce, length_text, digest = parts
    if version != FRAME_PROTOCOL:
        return "protocol_version", None, "", end_of_line
    if frame_nonce != nonce:
        return "nonce_mismatch", None, "", end_of_line
    length = int(length_text)
    if length > MAX_FRAME_BYTES:
        return "oversized", None, "", end_of_line
    body = data[end_of_line + 1 : end_of_line + 1 + length]
    end = end_of_line + 1 + length
    if len(body) != length:
        return "frame_truncated", None, "", len(data)
    actual = hashlib.sha256(body).hexdigest()
    if actual.encode() != digest:
        return "digest_mismatch", None, "", end
    try:
        frame = RunnerFrame.model_validate_json(body)
    except ValidationError:
        return "schema_invalid", None, "", end
    if data[end : end + 1] == b"\n":
        end += 1
    return None, frame, actual, end


def extract_frame(
    stdout: bytes, tail: bytes, *, truncated: bool, nonce: str, total: int | None = None
) -> Extraction:
    """The single result frame of the execution that was given `nonce`. `stdout` is what the
    runner kept from the start of the stream, `tail` its bounded ring of the end, `truncated`
    whether STDOUT itself was cut (stderr is separate) and `total` how many bytes stdout had.
    When head and tail overlap or meet, the stream is rebuilt exactly (nothing repeated); only a
    real gap between them is marked; when stdout was not cut, `stdout` is all of it."""
    if truncated and total is not None and total <= len(stdout) + len(tail):
        stdout = stdout + tail[len(stdout) - (total - len(tail)) :]
        truncated = False
    data = tail if truncated else stdout
    starts = [m.end() - len(FRAME_MAGIC) - 1 for m in _HEADER.finditer(data)]

    def output(cleaned_data: bytes) -> bytes:
        if not truncated:
            return cleaned_data
        return _strip_partial_header(stdout) + TRUNCATED_MARKER + cleaned_data[-OUTPUT_TAIL_KEPT:]

    if not starts:
        return Extraction("missing", None, None, None, output(_remove_frames(data)))
    if len(starts) > 1:
        return Extraction("invalid", "duplicate_frame", None, None, output(_remove_frames(data)))
    start = starts[0]
    detail, frame, digest, end = _parse(data, start, nonce.encode())
    if detail is not None or frame is None:
        return Extraction("invalid", detail, None, None, output(_remove_frames(data)))
    cut = start - 1 if start > 0 and data[start - 1 : start] == b"\n" else start
    return Extraction("found", None, frame, digest, output(data[:cut] + data[end:]))


# ----- the change's own tests (R4) -----------------------------------------------------------


def defines_tests(content: bytes | None) -> bool:
    """A test function or Test class at the start of some line (a helper or settings module named
    test_*.py defines none, so it is not a created test file; F12)."""
    return bool(content and _DEFINES_TEST.search(content))


@dataclass(frozen=True)
class ChangeFocus:
    """Test files (test_*.py / *_test.py) the change created (only those that define a test),
    modified and deleted."""

    created: frozenset[str]
    modified: frozenset[str]
    deleted: frozenset[str]

    @classmethod
    def of(cls, changes: Sequence[FileChange]) -> "ChangeFocus":
        def paths(op: ChangeOp) -> frozenset[str]:
            return frozenset(
                c.path
                for c in changes
                if c.op is op
                and is_test_file(c.path)
                and (op is not ChangeOp.CREATE or defines_tests(c.content))
            )

        return cls(paths(ChangeOp.CREATE), paths(ChangeOp.MODIFY), paths(ChangeOp.DELETE))

    @property
    def files(self) -> tuple[str, ...]:
        """The files whose collected tests the work run reports (created and modified)."""
        return tuple(sorted(self.created | self.modified))

    @property
    def existing(self) -> tuple[str, ...]:
        """The baseline files whose tests a baseline collect-only run lists."""
        return tuple(sorted(self.modified | self.deleted))


def pytest_plugin_modules(conftest: bytes) -> tuple[frozenset[str], bool]:
    """(module names, dynamic) of a conftest's module-level `pytest_plugins`, read from the syntax
    tree (never imported). dynamic: a value that is not a string literal, or a file that does not
    parse, so the modules it loads are unknown."""
    try:
        tree = ast.parse(conftest)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return frozenset(), True
    names: set[str] = set()
    dynamic = False
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets: list[ast.expr] = node.targets
        elif isinstance(node, ast.AnnAssign | ast.AugAssign):
            targets = [node.target]
        else:
            continue
        if not any(isinstance(t, ast.Name) and t.id == "pytest_plugins" for t in targets):
            continue
        value = node.value
        items = value.elts if isinstance(value, ast.List | ast.Tuple) else [value]
        for item in items:
            if isinstance(item, ast.Constant) and isinstance(item.value, str):
                names.add(item.value)
            else:
                dynamic = True
    return frozenset(names), dynamic


def _module_path(path: str, modules: frozenset[str]) -> bool:
    """`path` can be the file of one of these dotted module names (at any source root)."""
    for module in modules:
        stem = module.replace(".", "/")
        for candidate in (f"{stem}.py", f"{stem}/__init__.py"):
            if path == candidate or path.endswith("/" + candidate):
                return True
    return False


def touches_test_config(
    changes: Sequence[FileChange],
    baseline_text: Mapping[str, bytes] | None = None,
    plugin_modules: frozenset[str] = frozenset(),
    *,
    plugins_dynamic: bool = False,
) -> bool:
    """The change can alter what pytest selects (F5, review 6 N1): it creates, modifies or
    deletes a configuration file pytest reads (TEST_CONFIG_FILES), a module a baseline conftest
    loads through pytest_plugins (`plugin_modules`; any .py file when a plugin list is dynamic),
    or adds a line that defines a pytest hook or a plugin list to any .py file. `baseline_text`:
    baseline content of modified files (a modified file without one counts every line as added).
    """
    from ai_code_change_agent.validation.rules import added_lines

    for c in changes:
        if PurePosixPath(c.path).name in TEST_CONFIG_FILES:
            return True
        if not c.path.endswith(".py"):
            continue
        if plugins_dynamic or _module_path(c.path, plugin_modules):
            return True
        if c.op is ChangeOp.DELETE:
            continue
        old = (baseline_text or {}).get(c.path) if c.op is ChangeOp.MODIFY else None
        if any(_ADDS_HOOK.match(line) for line in added_lines(c.content, old)):
            return True
    return False


def changed_paths(changes: Sequence[FileChange]) -> frozenset[str]:
    """Paths the change modifies or deletes (their collected counts may legitimately drop)."""
    return frozenset(c.path for c in changes if c.op in (ChangeOp.MODIFY, ChangeOp.DELETE))


@dataclass(frozen=True)
class BaselineTests:
    """One test command's collect-only run on the BASELINE tree (the change is not present, so it
    cannot influence it). available=False: the collection did not produce a usable frame.
    files: collected items per file (None when the frame could not list them); ids: node hashes
    per existing test file of the change (None when the frame could not list them); selected:
    the selected id hashes of every file (None when they did not fit the frame); digests: the
    digest of every file's selected ids (with files)."""

    available: bool
    files: Mapping[str, int] | None = None
    ids: Mapping[str, frozenset[str]] | None = None  # collected or deselected
    deselected_ids: Mapping[str, frozenset[str]] | None = None  # of ids: the deselected ones
    deselected: Mapping[str, int] | None = None  # per file (with files)
    config: tuple[str | None, str] | None = None  # (config file, rootdir) pytest chose
    errored: frozenset[str] = frozenset()  # files or directories whose collection failed (N3)
    selected: Mapping[str, frozenset[str]] | None = None  # every file's selected id hashes (H1)
    digests: Mapping[str, str] | None = None  # every file's digest of them (with files)


UNAVAILABLE = BaselineTests(available=False)


def baseline_tests(extraction: Extraction, *, exit_code: int | None) -> BaselineTests:
    """A completed baseline collection (exit 0 or 5), or one that pytest interrupted only because
    of collection errors (exit 2 with every failed collector listed inside the workspace): then
    the files that did collect are compared and the failed ones are kept as `errored` (N3)."""
    frame = extraction.frame
    if (
        extraction.state != "found"
        or frame is None
        or exit_code not in (0, 2, 5)
        or frame.mode != "collect"
        or frame.exit_code != exit_code
        or frame.exitstatus != exit_code
        or not frame.session_complete
        or frame.stopped_early
        or frame.unsupported
        or not frame.collection_errors_complete
        or OUTSIDE in frame.collection_errors
        or frame.interrupted != (exit_code == 2)
        or (exit_code == 2 and not frame.collection_errors)
    ):
        return UNAVAILABLE
    files = {f: c for f, (c, _) in frame.file_counts().items()} if frame.files_complete else None
    nodes = frame.focus_nodes() if frame.focus_complete else None
    ids = None if nodes is None else {f: frozenset(h for h, _ in n) for f, n in nodes.items()}
    deselected_ids = (
        None
        if nodes is None
        else {f: frozenset(h for h, o in n if o == "deselected") for f, n in nodes.items()}
    )
    return BaselineTests(
        available=True,
        files=files,
        ids=ids,
        deselected_ids=deselected_ids,
        deselected=frame.file_deselected() if frame.files_complete else None,
        config=(frame.config_file, frame.rootdir),
        errored=frozenset(frame.collection_errors),
        selected=frame.file_ids() if frame.files_complete else None,
        digests=frame.file_digests() if frame.files_complete else None,
    )


def attribute(
    frame: RunnerFrame, focus: ChangeFocus, baseline: BaselineTests | None
) -> tuple[ChangesetTests, bool]:
    """This command's share of the change's own tests and whether the change's requirement
    applies through it (it created a test file, introduced test ids, or modified test files whose
    baseline could not be collected). The requirement itself (at least one introduced id PASSED
    in some required test command) is judged once over every command (changeset_requirement)."""
    collected_baseline = baseline is not None and baseline.available
    base_ids = baseline.ids if baseline is not None and collected_baseline else None
    introduced: list[tuple[str, Outcome | None]] = []
    counted = counted_passed = removed = 0
    fallback = False
    if frame.focus_complete:
        nodes = frame.focus_nodes()
        for f in sorted(focus.created):
            introduced += nodes.get(f, [])
        for f in sorted(focus.modified):
            work = nodes.get(f, [])
            if base_ids is None:
                fallback = True
                introduced += work
                continue
            before = base_ids.get(f, frozenset())  # this command's baseline collected none of f
            introduced += [n for n in work if n[0] not in before]
            removed += len(before - {h for h, _ in work})
        for f in sorted(focus.deleted):
            removed += len(base_ids.get(f, frozenset())) if base_ids is not None else 0
    else:  # too many ids for the frame: judge by the per-file counts (every id is new)
        fallback = bool(focus.modified)
        counts = frame.file_counts()
        for f in sorted(focus.created | focus.modified):
            collected, passed = counts.get(f, (0, 0))
            counted += collected
            counted_passed += passed
    mode: Literal["baseline", "created_files", "unavailable", "not_required"]
    if focus.modified or focus.deleted:
        mode = "unavailable" if fallback or not collected_baseline else "baseline"
    elif focus.created:
        mode = "created_files"
    else:
        mode = "not_required"
    passed = sum(1 for _, o in introduced if o == "passed") + counted_passed
    total = len(introduced) + counted
    not_passed = {h for h, o in introduced if o != "passed"}
    samples = sorted(text for h, text in frame.samples if h in not_passed)
    tests = ChangesetTests(
        attribution=mode,
        test_files_created=len(focus.created),
        test_files_modified=len(focus.modified),
        test_files_deleted=len(focus.deleted),
        introduced=total,
        introduced_passed=passed,
        removed=removed,
        not_passed_samples=samples[:SAMPLE_MAX],
    )
    required = bool(focus.created) or total > 0 or (mode == "unavailable" and bool(focus.modified))
    return tests, required


def created_files_status(
    frame: RunnerFrame, focus: ChangeFocus
) -> tuple[frozenset[str], frozenset[str]]:
    """(created test files with a test that passed, created test files with a deselected test) in
    this command's run (from the hashed ids, or the per-file counts when they were too many)."""
    if frame.focus_complete:
        nodes = frame.focus_nodes()
        outcomes = {f: {o for _, o in nodes.get(f, [])} for f in focus.created}
        return (
            frozenset(f for f, o in outcomes.items() if "passed" in o),
            frozenset(f for f, o in outcomes.items() if "deselected" in o),
        )
    counts, deselected = frame.file_counts(), frame.file_deselected()
    return (
        frozenset(f for f in focus.created if counts.get(f, (0, 0))[1]),
        frozenset(f for f in focus.created if deselected.get(f, 0)),
    )


def changeset_requirement(verdicts: Sequence["Verdict"]) -> bool:
    """F3: judged once over every required test command that passed: when any of them says the
    requirement applies, at least one of them must have run one of the change's tests that
    PASSED. N2: and a created test file that some command deselected must have a test that
    passed in some command (a new file whose every test is deselected never counts as run)."""
    if not any(v.required for v in verdicts):
        return True
    passed_files = frozenset().union(*(v.created_passed for v in verdicts))
    deselected_files = frozenset().union(*(v.created_deselected for v in verdicts))
    if deselected_files - passed_files:
        return False
    return any(
        v.changeset_tests is not None and v.changeset_tests.introduced_passed for v in verdicts
    )


def _under(path: str, root: str) -> bool:
    return root == "." or path == root or path.startswith(root.rstrip("/") + "/")


def _ids_dropped(
    frame: RunnerFrame, baseline: BaselineTests, files: Mapping[str, int], changed: frozenset[str]
) -> str | None:
    """H1 (review 7): every id the baseline selected in a file the change neither modifies nor
    deletes is still selected (a superset is fine: new parametrized cases are not hiding). When
    either side's ids did not fit its frame, the file's digest of selected ids must be equal
    (a fail-closed fallback: growth there is selection_unverifiable)."""
    work_ids = frame.file_ids()
    work_digests = frame.file_digests()
    for f in sorted(files):
        if f in changed:
            continue
        before = None if baseline.selected is None else baseline.selected.get(f)
        if before is not None and work_ids is not None:
            if not before <= work_ids.get(f, frozenset()):
                return "test_ids_dropped"
        elif baseline.digests is None or baseline.digests.get(f) != work_digests.get(f):
            return "selection_unverifiable"
    return None


def selection_change(
    frame: RunnerFrame,
    baseline: BaselineTests | None,
    changed: frozenset[str] = frozenset(),
    changes: Sequence[FileChange] = (),
) -> str | None:
    """F5 (review 6 N2, N3): a change that can alter pytest's selection must not hide existing
    tests. None when, compared with this command's baseline collection:
    - every file the baseline collected that the change does not modify or delete still has at
      least as many collected items (else test_files_dropped) and still selects every id the
      baseline selected there (review 7 H1: which tests, not how many; else test_ids_dropped;
      when either side's ids did not fit the frame, the file's digest of its selected ids must
      be unchanged, else selection_unverifiable), and a test file the change
      modifies that still defines tests still collects or deselects some (test_files_dropped);
    - every file or directory whose collection FAILED at baseline (the change may be repairing
      it) and that the change does not modify or delete now collects at least one item, with
      no deselected item in files the baseline could not count (else collection_error_dropped);
    - no file the change does not create or change has more deselected items (a file whose
      collection partly failed at baseline is compared too, review 7 M1; only a file the baseline
      did not count at all is left to the rule above), and no node id the
      baseline selected in a file the change modifies is now deselected (deselection_increased;
      ids by hash where the frame lists them, else per-file counts). The change's own new tests
      never count here; a created file whose every test is deselected fails the change's-tests
      rule instead (changeset_requirement).
    Else a fixed detail code."""
    if (
        baseline is None
        or not baseline.available
        or baseline.files is None
        or baseline.deselected is None
        or not frame.files_complete
    ):
        return "selection_unverifiable"
    changed = changed | changed_paths(changes)
    created = frozenset(c.path for c in changes if c.op is ChangeOp.CREATE)
    work = {f: c for f, (c, _) in frame.file_counts().items()}
    work_deselected = frame.file_deselected()
    if any(work.get(f, 0) < n for f, n in baseline.files.items() if f not in changed):
        return "test_files_dropped"
    for c in changes:
        if (
            c.op is ChangeOp.MODIFY
            and is_test_file(c.path)
            and defines_tests(c.content)
            and baseline.files.get(c.path, 0) > 0
            and not work.get(c.path, 0)
            and not work_deselected.get(c.path, 0)
        ):
            return "test_files_dropped"
    if detail := _ids_dropped(frame, baseline, baseline.files, changed):
        return detail
    for root in sorted(baseline.errored - changed):
        inside = [f for f in work if _under(f, root) and f not in created]
        uncounted = [f for f in inside if f not in baseline.files]
        if not any(work[f] for f in inside) or any(work_deselected.get(f, 0) for f in uncounted):
            return "collection_error_dropped"
    for f, count in work_deselected.items():
        if f in changed or f in created:
            continue
        if f not in baseline.files and any(_under(f, r) for r in baseline.errored):
            continue  # not counted at baseline (judged by the collection_error_dropped rule)
        if count > baseline.deselected.get(f, 0):
            return "deselection_increased"
    nodes = frame.focus_nodes() if frame.focus_complete else None
    for c in changes:
        if c.op is not ChangeOp.MODIFY:
            continue
        f = c.path
        before = None if baseline.ids is None else baseline.ids.get(f)
        if nodes is None or before is None or f not in frame.focus_files:
            if work_deselected.get(f, 0) > baseline.deselected.get(f, 0):
                return "deselection_increased"
            continue
        selected = before - (baseline.deselected_ids or {}).get(f, frozenset())
        if any(h in selected and o == "deselected" for h, o in nodes.get(f, [])):
            return "deselection_increased"
    return None


def selection_forced(
    frame: RunnerFrame, baseline: BaselineTests | None, changes: Sequence[FileChange]
) -> bool:
    """N1: the run itself says configuration may have changed, whatever the file names: pytest
    used a config file whose name is not one pytest 9.2 is known to discover (or one outside
    the workspace), the list of workspace plugin files is incomplete or contains a file the
    change touched, or the config file or rootdir differs from the baseline collection's."""
    config = frame.config_file
    if config is not None and PurePosixPath(config).name not in PYTEST_CONFIG_NAMES:
        return True
    if not frame.plugin_files_complete:
        return True
    if {c.path for c in changes} & set(frame.plugin_files):
        return True
    return (
        baseline is not None
        and baseline.available
        and baseline.config is not None
        and baseline.config != (frame.config_file, frame.rootdir)
    )


# ----- verification of a run that exited 0 (R3) ----------------------------------------------


@dataclass(frozen=True)
class Verdict:
    outcome: CheckStatus | None  # None: not evaluated (the process did not exit 0)
    reason_code: str | None
    verification: Literal["verified", "rejected", "missing", "invalid", "not_evaluated"]
    changeset_tests: ChangesetTests | None = None
    detail: str | None = None  # a fixed code (why the selection check blocked)
    required: bool = False  # the change's requirement applies through this command (F3)
    created_passed: frozenset[str] = frozenset()  # created test files with a passed test
    created_deselected: frozenset[str] = frozenset()  # created test files with a deselected test
    passed_files: frozenset[str] = frozenset()  # files with a passed test (per-file counts)
    collected_files: frozenset[str] = frozenset()  # files with a collected or deselected item


def runner_counts(frame: RunnerFrame) -> RunnerCounts:
    o = frame.outcomes
    return RunnerCounts(
        exitstatus=frame.exitstatus,
        collected=frame.collected,
        passed=o.passed,
        failed=o.failed,
        errors=o.error,
        skipped=o.skipped,
        xfailed=o.xfailed,
        xpassed=o.xpassed,
        not_run=o.not_run,
        deselected=frame.deselected,
        session_complete=frame.session_complete,
        interrupted=frame.interrupted,
        stopped_early=frame.stopped_early,
    )


def _rejected(code: ReasonCode, detail: str | None = None) -> Verdict:
    return Verdict(_B, code.value, "rejected", detail=detail)


def verify_run(
    extraction: Extraction,
    *,
    exit_code: int | None,
    focus: ChangeFocus,
    baseline: BaselineTests | None,
    config_touched: bool = False,
    changed: frozenset[str] = frozenset(),
    changes: Sequence[FileChange] = (),
) -> Verdict:
    """PASSED only for exit 0 with exactly one well-formed frame of this execution whose run is
    complete, consistent, failure-free, executed at least one test that passed and, when the
    change touched pytest configuration or the run says configuration may have changed, hid no
    existing test (F5, selection_forced). Anything else on exit 0 is
    BLOCKED with a stable code, never repair eligible. The change's own tests are attributed
    here and judged over every command by the caller (changeset_requirement, F3)."""
    if exit_code != 0:
        return Verdict(None, None, "not_evaluated")
    if extraction.state == "missing":
        return Verdict(_B, _R.TEST_RESULT_MISSING.value, "missing")
    frame = extraction.frame
    if extraction.state != "found" or frame is None:
        return Verdict(_B, _R.TEST_RESULT_INVALID.value, "invalid")
    if frame.unsupported:
        return _rejected(_R.TEST_RESULT_UNSUPPORTED_RUNNER)
    if frame.exit_code != exit_code or frame.exitstatus != 0:
        return _rejected(_R.TEST_RESULT_INCONSISTENT)
    if frame.interrupted or not frame.session_complete or frame.stopped_early:
        return _rejected(_R.TESTS_INTERRUPTED)
    if frame.mode != "run":
        return _rejected(_R.NO_TESTS_EXECUTED)
    o = frame.outcomes
    if frame.collected != frame.finished or o.total != frame.finished or not frame.ids_consistent:
        return _rejected(_R.TEST_RESULT_INCONSISTENT)
    if o.failed or o.error:
        return _rejected(_R.TEST_RESULT_INCONSISTENT)
    if o.not_run or not o.passed:
        return _rejected(_R.NO_TESTS_EXECUTED)
    if (config_touched or selection_forced(frame, baseline, changes)) and (
        detail := selection_change(frame, baseline, changed, changes)
    ):
        return _rejected(_R.TEST_SELECTION_CHANGED, detail)
    tests, required = attribute(frame, focus, baseline)
    passed_files, deselected_files = created_files_status(frame, focus)
    return Verdict(
        _P,
        None,
        "verified",
        tests,
        required=required,
        created_passed=passed_files,
        created_deselected=deselected_files,
        passed_files=frozenset(f for f, (_, passed) in frame.file_counts().items() if passed),
        collected_files=frozenset(frame.file_counts()),
    )
