"""Platform test result capture, worker side (docs/architecture/LLD.md, "Platform test result
capture"; ADR-023).

The image's launcher (docker/execution/acca_pytest_launcher.py) runs pytest with a platform plugin
and writes ONE result frame to a private duplicate of stdout:

    \nACCA-PYTEST-RESULT v1 <nonce> <length> <sha256>\n<json>\n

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
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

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
FRAME_PROTOCOL = b"v1"
FRAME_TAIL_BYTES = CAPTURE_TAIL_BYTES
OUTPUT_TAIL_KEPT = 64 * 1024  # of the tail, after the cut marker, for classification and repair
TRUNCATED_MARKER = b"\n[output truncated]\n"
_HEADER = re.compile(rb"(?:^|\n)" + FRAME_MAGIC + rb" ")
_HEX32 = re.compile(rb"[0-9a-f]{32}")
_HEX64 = re.compile(rb"[0-9a-f]{64}")
_LENGTH = re.compile(rb"[0-9]{1,9}")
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


class FocusNode(BaseModel):
    """One collected test of a file the change created, modified or deleted."""

    model_config = _STRICT

    nodeid: str = Field(min_length=1, max_length=1000)
    file: str = Field(min_length=1, max_length=1024)
    outcome: Outcome | None


class RunnerFrame(BaseModel):
    """The launcher's frame payload, parsed strictly: an unknown or missing field, a wrong type
    or an unknown protocol makes the whole frame invalid."""

    model_config = _STRICT

    protocol: Literal[1]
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
    focus: list[FocusNode] = Field(max_length=1000)
    focus_overflow: bool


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


def _remove_header_lines(data: bytes) -> bytes:
    lines = data.split(b"\n")
    return b"\n".join(x for x in lines if not x.startswith(FRAME_MAGIC + b" "))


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


def extract_frame(stdout: bytes, tail: bytes, *, truncated: bool, nonce: str) -> Extraction:
    """The single result frame of the execution that was given `nonce`. `stdout` is what the
    runner kept from the start of the stream, `tail` its bounded ring of the end; when the output
    was not cut, `stdout` is all of it."""
    data = tail if truncated else stdout
    starts = [m.end() - len(FRAME_MAGIC) - 1 for m in _HEADER.finditer(data)]

    def output(cleaned_data: bytes) -> bytes:
        if not truncated:
            return cleaned_data
        return _strip_partial_header(stdout) + TRUNCATED_MARKER + cleaned_data[-OUTPUT_TAIL_KEPT:]

    if not starts:
        return Extraction("missing", None, None, None, output(_remove_header_lines(data)))
    if len(starts) > 1:
        return Extraction(
            "invalid", "duplicate_frame", None, None, output(_remove_header_lines(data))
        )
    start = starts[0]
    detail, frame, digest, end = _parse(data, start, nonce.encode())
    if detail is not None or frame is None:
        return Extraction("invalid", detail, None, None, output(_remove_header_lines(data)))
    cut = start - 1 if start > 0 and data[start - 1 : start] == b"\n" else start
    return Extraction("found", None, frame, digest, output(data[:cut] + data[end:]))


# ----- the change's own tests (R4) -----------------------------------------------------------


@dataclass(frozen=True)
class ChangeFocus:
    """Test files (test_*.py / *_test.py) the change created, modified and deleted."""

    created: frozenset[str]
    modified: frozenset[str]
    deleted: frozenset[str]

    @classmethod
    def of(cls, changes: Sequence[FileChange]) -> "ChangeFocus":
        def paths(op: ChangeOp) -> frozenset[str]:
            return frozenset(c.path for c in changes if c.op is op and is_test_file(c.path))

        return cls(paths(ChangeOp.CREATE), paths(ChangeOp.MODIFY), paths(ChangeOp.DELETE))

    @property
    def files(self) -> tuple[str, ...]:
        """The files whose collected tests the work run reports (created and modified)."""
        return tuple(sorted(self.created | self.modified))

    @property
    def existing(self) -> tuple[str, ...]:
        """The baseline files whose tests a baseline collect-only run lists."""
        return tuple(sorted(self.modified | self.deleted))


@dataclass(frozen=True)
class BaselineTests:
    """Node ids under the change's existing test files, collected on the BASELINE tree (the change
    is not present, so it cannot influence them). available=False: collection failed."""

    available: bool
    ids: frozenset[str]


UNAVAILABLE = BaselineTests(available=False, ids=frozenset())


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
        or frame.focus_overflow
        or frame.unsupported
    ):
        return UNAVAILABLE
    return BaselineTests(available=True, ids=frozenset(n.nodeid for n in frame.focus))


def attribute(
    frame: RunnerFrame, focus: ChangeFocus, baseline: BaselineTests | None
) -> tuple[ChangesetTests, bool]:
    """The change's own tests and whether the change's requirement is met: when it created a
    test file or introduced test ids, at least one introduced id must have PASSED."""
    created = [n for n in frame.focus if n.file in focus.created]
    in_modified = [n for n in frame.focus if n.file in focus.modified]
    removed = 0
    mode: Literal["baseline", "created_files", "unavailable", "not_required"]
    if focus.modified or focus.deleted:
        if baseline is None or not baseline.available:
            mode = "unavailable"
            introduced = created + in_modified
            required = bool(focus.created or focus.modified)
        else:
            mode = "baseline"
            introduced = created + [n for n in in_modified if n.nodeid not in baseline.ids]
            removed = len(baseline.ids - {n.nodeid for n in frame.focus})
            required = bool(focus.created or introduced)
    elif focus.created:
        mode, introduced, required = "created_files", created, True
    else:
        mode, introduced, required = "not_required", [], False
    passed = [n for n in introduced if n.outcome == "passed"]
    not_passed = sorted(n.nodeid for n in introduced if n.outcome != "passed")
    tests = ChangesetTests(
        attribution=mode,
        test_files_created=len(focus.created),
        test_files_modified=len(focus.modified),
        test_files_deleted=len(focus.deleted),
        introduced=len(introduced),
        introduced_passed=len(passed),
        removed=removed,
        not_passed_samples=not_passed[:SAMPLE_MAX],
    )
    return tests, (not required or bool(passed))


# ----- verification of a run that exited 0 (R3) ----------------------------------------------


@dataclass(frozen=True)
class Verdict:
    outcome: CheckStatus | None  # None: not evaluated (the process did not exit 0)
    reason_code: str | None
    verification: Literal["verified", "rejected", "missing", "invalid", "not_evaluated"]
    changeset_tests: ChangesetTests | None = None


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


def _rejected(code: ReasonCode, tests: ChangesetTests | None = None) -> Verdict:
    return Verdict(_B, code.value, "rejected", tests)


def verify_run(
    extraction: Extraction,
    *,
    exit_code: int | None,
    focus: ChangeFocus,
    baseline: BaselineTests | None,
) -> Verdict:
    """PASSED only for exit 0 with exactly one well-formed frame of this execution whose run is
    complete, consistent, failure-free, executed at least one test that passed, and (when the
    change created test files or introduced test ids) passed at least one of the change's own
    tests. Anything else on exit 0 is BLOCKED with a stable code, never repair eligible."""
    if exit_code != 0:
        return Verdict(None, None, "not_evaluated")
    if extraction.state == "missing":
        return Verdict(_B, _R.TEST_RESULT_MISSING.value, "missing")
    frame = extraction.frame
    if extraction.state != "found" or frame is None or frame.focus_overflow:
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
    tests, satisfied = attribute(frame, focus, baseline)
    if not satisfied:
        return _rejected(_R.CHANGESET_TESTS_NOT_EXECUTED, tests)
    return Verdict(_P, None, "verified", tests)
