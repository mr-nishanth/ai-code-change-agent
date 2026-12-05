"""Platform test result capture, worker side (docs/architecture/LLD.md, "Platform test result
capture"; ADR-023).

The image's launcher (docker/execution/acca_pytest_launcher.py) runs pytest with a platform plugin
and writes ONE result frame to a private duplicate of stdout:

    \nACCA-PYTEST-RESULT v2 <nonce> <length> <sha256>\n<json>\n

This module finds that frame in a command's stdout (the head the runner kept, or its bounded tail
ring when the output was cut), checks that it is exactly one well-formed frame of THIS execution
(nonce, length, digest, protocol, strict schema), verifies a run that exited 0, and attributes the
change's own tests. PASS evidence never comes from stdout/stderr text, and a frame never upgrades
a result the exit status already marked FAILED or BLOCKED: it is read only on exit 0.

What the frame can prove is limited by where it comes from: it is written from inside the pytest
process, so it is evidence of an HONEST run (attestation "in_process"), not proof against code
that runs inside that process and forges it (docs/SECURITY.md).
"""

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
from ai_code_change_agent.validation.classification import ReasonCode, is_test_file
from ai_code_change_agent.validation.schemas import (
    SAMPLE_MAX,
    ChangesetTests,
    CheckStatus,
    RunnerCounts,
)

FRAME_MAGIC = b"ACCA-PYTEST-RESULT"
FRAME_PROTOCOL = b"v2"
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
# pytest configuration a change can use to hide existing tests (F5): ini-style files and
# pyproject.toml anywhere (the rootdir can be a subdirectory), and every conftest.py
TEST_CONFIG_FILES = frozenset(
    {"pytest.ini", ".pytest.ini", "tox.ini", "setup.cfg", "pyproject.toml", "conftest.py"}
)
MAX_FOCUS_IDS = 20_000
MAX_FILES = 10_000
__all__ = ["FRAME_TAIL_BYTES", "LAUNCHER_PATH", "MAX_FRAME_BYTES"]
_R = ReasonCode
_P, _B = CheckStatus.PASSED, CheckStatus.BLOCKED

Outcome = Literal["passed", "failed", "error", "skipped", "xfailed", "xpassed", "not_run"]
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


class RunnerFrame(BaseModel):
    """The launcher's frame payload, parsed strictly: an unknown or missing field, a wrong type
    or an unknown protocol makes the whole frame invalid. Node ids of the change's test files
    are fixed-size hashes; files lists every collected file with its collected and passed
    counts. Either list can be incomplete (its flag false) without invalidating the frame."""

    model_config = _STRICT

    protocol: Literal[2]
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
    files: list[tuple[_Path, _Count, _Count]] = Field(max_length=MAX_FILES)
    files_complete: bool
    focus_files: list[_Path] = Field(max_length=200)
    focus: list[tuple[_Hash, _Index, Outcome | None]] = Field(max_length=MAX_FOCUS_IDS)
    focus_complete: bool
    samples: list[tuple[_Hash, _Sample]] = Field(max_length=20)

    @model_validator(mode="after")
    def _indexes(self) -> Self:
        if any(index >= len(self.focus_files) for _, index, _ in self.focus):
            raise ValueError("focus index out of range")
        return self

    def focus_nodes(self) -> dict[str, list[tuple[str, Outcome | None]]]:
        """(node hash, outcome) per focus file (only when focus_complete)."""
        nodes: dict[str, list[tuple[str, Outcome | None]]] = {f: [] for f in self.focus_files}
        for digest, index, outcome in self.focus:
            nodes[self.focus_files[index]].append((digest, outcome))
        return nodes

    def file_counts(self) -> dict[str, tuple[int, int]]:
        return {f: (collected, passed) for f, collected, passed in self.files}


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


def touches_test_config(changes: Sequence[FileChange]) -> bool:
    """The change creates, modifies or deletes pytest configuration (F5)."""
    return any(PurePosixPath(c.path).name in TEST_CONFIG_FILES for c in changes)


def changed_paths(changes: Sequence[FileChange]) -> frozenset[str]:
    """Paths the change modifies or deletes (their collected counts may legitimately drop)."""
    return frozenset(c.path for c in changes if c.op in (ChangeOp.MODIFY, ChangeOp.DELETE))


@dataclass(frozen=True)
class BaselineTests:
    """One test command's collect-only run on the BASELINE tree (the change is not present, so it
    cannot influence it). available=False: the collection did not produce a usable frame.
    files: collected items per file (None when the frame could not list them); ids: node hashes
    per existing test file of the change (None when the frame could not list them)."""

    available: bool
    files: Mapping[str, int] | None = None
    ids: Mapping[str, frozenset[str]] | None = None
    deselected: int = 0


UNAVAILABLE = BaselineTests(available=False)


def baseline_tests(extraction: Extraction, *, exit_code: int | None) -> BaselineTests:
    frame = extraction.frame
    if (
        extraction.state != "found"
        or frame is None
        or exit_code not in (0, 5)
        or frame.mode != "collect"
        or frame.exit_code != exit_code
        or frame.exitstatus != exit_code
        or not frame.session_complete
        or frame.interrupted
        or frame.stopped_early
        or frame.unsupported
    ):
        return UNAVAILABLE
    files = {f: c for f, (c, _) in frame.file_counts().items()} if frame.files_complete else None
    ids = (
        {f: frozenset(h for h, _ in nodes) for f, nodes in frame.focus_nodes().items()}
        if frame.focus_complete
        else None
    )
    return BaselineTests(available=True, files=files, ids=ids, deselected=frame.deselected)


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


def changeset_requirement(verdicts: Sequence["Verdict"]) -> bool:
    """F3: judged once over every required test command that passed: when any of them says the
    requirement applies, at least one of them must have run one of the change's tests that
    PASSED."""
    if not any(v.required for v in verdicts):
        return True
    return any(
        v.changeset_tests is not None and v.changeset_tests.introduced_passed for v in verdicts
    )


def selection_change(
    frame: RunnerFrame, baseline: BaselineTests | None, changed: frozenset[str]
) -> str | None:
    """F5: a change to pytest configuration must not hide existing tests. None when every file the
    baseline collected (other than files the change modifies or deletes) still has at least as
    many collected items and no more items are deselected; else a fixed detail code."""
    if (
        baseline is None
        or not baseline.available
        or baseline.files is None
        or not frame.files_complete
    ):
        return "selection_unverifiable"
    work = {f: c for f, (c, _) in frame.file_counts().items()}
    if any(work.get(f, 0) < n for f, n in baseline.files.items() if f not in changed):
        return "test_files_dropped"
    if frame.deselected > baseline.deselected:
        return "deselection_increased"
    return None


# ----- verification of a run that exited 0 (R3) ----------------------------------------------


@dataclass(frozen=True)
class Verdict:
    outcome: CheckStatus | None  # None: not evaluated (the process did not exit 0)
    reason_code: str | None
    verification: Literal["verified", "rejected", "missing", "invalid", "not_evaluated"]
    changeset_tests: ChangesetTests | None = None
    detail: str | None = None  # a fixed code (why the selection check blocked)
    required: bool = False  # the change's requirement applies through this command (F3)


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
) -> Verdict:
    """PASSED only for exit 0 with exactly one well-formed frame of this execution whose run is
    complete, consistent, failure-free, executed at least one test that passed and, when the
    change touched pytest configuration, hid no existing test (F5). Anything else on exit 0 is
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
    if config_touched and (detail := selection_change(frame, baseline, changed)):
        return _rejected(_R.TEST_SELECTION_CHANGED, detail)
    tests, required = attribute(frame, focus, baseline)
    return Verdict(_P, None, "verified", tests, required=required)
