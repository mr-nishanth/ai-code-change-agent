"""Platform test result capture, worker side: extracting the one result frame of a run from its
stdout, verifying it, and attributing the change's own tests (validation/test_evidence.py).
Frames come from the image's launcher (encode_frame), so the format the worker parses is the one
the image writes."""

import dataclasses
import hashlib
import json
from collections.abc import Sequence
from dataclasses import replace

import pytest

from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.validation.schemas import CheckStatus
from ai_code_change_agent.validation.test_evidence import (
    FRAME_TAIL_BYTES,
    MAX_FRAME_BYTES,
    BaselineTests,
    ChangeFocus,
    baseline_tests,
    changeset_requirement,
    extract_frame,
    verify_run,
)
from tests.support.result_frames import (
    NONCE,
    OTHER_NONCE,
    focus,
    frame,
    launcher_module,
    node_hash,
    payload,
)

B, F, P = CheckStatus.BLOCKED, CheckStatus.FAILED, CheckStatus.PASSED
NO_FOCUS = ChangeFocus(frozenset(), frozenset(), frozenset())


def _raw(nonce: str, body: bytes, *, version: str = "v4", digest: str | None = None) -> bytes:
    digest = digest or hashlib.sha256(body).hexdigest()
    return f"\nACCA-PYTEST-RESULT {version} {nonce} {len(body)} {digest}\n".encode() + body + b"\n"


def _verify(out: bytes, *, exit_code: int = 0, focus: ChangeFocus = NO_FOCUS, baseline=None):  # type: ignore[no-untyped-def]
    """The verdict of one run as the engine judges a single-command profile: the change's-tests
    requirement (changeset_requirement, judged over every required test command) applied."""
    extraction = extract_frame(out, out[-FRAME_TAIL_BYTES:], truncated=False, nonce=NONCE)
    v = verify_run(extraction, exit_code=exit_code, focus=focus, baseline=baseline)
    if v.outcome is P and not changeset_requirement([v]):
        return replace(
            v, outcome=B, reason_code="changeset_tests_not_executed", verification="rejected"
        )
    return v


def _base(*nodeids: str) -> BaselineTests:
    """An available baseline listing these node ids (per file, hashed like the launcher)."""
    ids: dict[str, set[str]] = {}
    for n in nodeids:
        ids.setdefault(n.split("::")[0], set()).add(node_hash(n))
    return BaselineTests(available=True, files={}, ids={f: frozenset(h) for f, h in ids.items()})


# ----- C. frame integrity ---------------------------------------------------------------------


def test_one_frame_with_this_runs_nonce_is_found_and_stripped_from_the_output() -> None:
    out = b"..\n2 passed in 0.01s\n" + frame()
    extraction = extract_frame(out, out, truncated=False, nonce=NONCE)
    assert extraction.state == "found" and extraction.frame is not None
    assert extraction.frame.outcomes.passed == 1
    assert b"ACCA-PYTEST-RESULT" not in extraction.output
    assert extraction.output.startswith(b"..\n2 passed")
    assert (
        extraction.frame_sha256
        == hashlib.sha256(
            json.dumps(payload(), sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
    )


def test_no_frame_is_missing() -> None:
    for out in (b"", b"ok", b"3 passed in 0.2s\n", b"ACCA-PYTEST-RESULT"):
        assert extract_frame(out, out, truncated=False, nonce=NONCE).state == "missing", out


@pytest.mark.parametrize(
    ("out", "detail"),
    [
        # a frame of another job, another attempt or an earlier (stale) run carries its own nonce
        (frame(OTHER_NONCE), "nonce_mismatch"),
        (frame() + frame(), "duplicate_frame"),
        (frame(OTHER_NONCE) + frame(), "duplicate_frame"),
        (_raw(NONCE, b'{"protocol": 1}', digest="0" * 64), "digest_mismatch"),
        (_raw(NONCE, json.dumps(payload()).encode(), version="v1"), "protocol_version"),
        (_raw(NONCE, json.dumps({"protocol": 1}).encode()), "schema_invalid"),
        (_raw(NONCE, json.dumps({**payload(), "extra": 1}).encode()), "schema_invalid"),
        (_raw(NONCE, json.dumps({**payload(), "protocol": 1}).encode()), "schema_invalid"),
        (_raw(NONCE, b"not json"), "schema_invalid"),
        (b"\nACCA-PYTEST-RESULT v4 " + NONCE.encode() + b" 12\n{}", "header_malformed"),
        (
            b"\nACCA-PYTEST-RESULT v4 " + NONCE.encode() + b" 999 " + b"a" * 64 + b"\n{}",
            "frame_truncated",
        ),
        (
            b"\nACCA-PYTEST-RESULT v4 "
            + NONCE.encode()
            + f" {MAX_FRAME_BYTES + 1} ".encode()
            + b"a" * 64
            + b"\n{}",
            "oversized",
        ),
    ],
)
def test_frames_that_are_not_exactly_one_well_formed_frame_of_this_run_are_invalid(
    out: bytes, detail: str
) -> None:
    extraction = extract_frame(out, out, truncated=False, nonce=NONCE)
    assert (extraction.state, extraction.detail) == ("invalid", detail)
    assert extraction.frame is None


def test_a_modified_frame_body_fails_its_digest() -> None:
    honest = frame()
    tampered = honest.replace(b'"failed":0', b'"failed":9')
    assert tampered != honest
    assert extract_frame(tampered, tampered, truncated=False, nonce=NONCE).detail == (
        "digest_mismatch"
    )


def test_wrong_field_types_and_unknown_outcomes_are_invalid() -> None:
    for bad in (
        {**payload(), "collected": "1"},
        {**payload(), "collected": -1},
        {**payload(), "mode": "other"},
        {**payload(), "focus_files": ["t.py"], "focus": [["0" * 32, 0, "won"]]},
        {**payload(), "focus_files": ["t.py"], "focus": [["t.py::a", 0, "passed"]]},
        {**payload(), "files": [["t.py", -1, 0]]},
        {**payload(), "outcomes": {"passed": 1}},
    ):
        out = _raw(NONCE, json.dumps(bad).encode())
        assert extract_frame(out, out, truncated=False, nonce=NONCE).detail == "schema_invalid"


def test_a_frame_survives_truncated_output_through_the_tail_ring() -> None:
    head = b"x" * 1000
    big = b"w" * (3 * FRAME_TAIL_BYTES)
    whole = head + big + frame()
    extraction = extract_frame(head, whole[-FRAME_TAIL_BYTES:], truncated=True, nonce=NONCE)
    assert extraction.state == "found"
    assert extraction.output.startswith(head)
    assert b"[output truncated]" in extraction.output
    assert b"ACCA-PYTEST-RESULT" not in extraction.output
    # the stored output keeps the end of the run (pytest's summary) after the cut
    assert extraction.output.endswith(b"w" * 100)


def test_truncated_output_without_a_frame_in_the_tail_is_missing() -> None:
    head = b"x" * 1000
    assert extract_frame(head, b"w" * 5000, truncated=True, nonce=NONCE).state == "missing"


def test_a_partial_header_left_in_the_head_is_never_stored() -> None:
    honest = frame()
    head = b"x" * 10 + honest[:30]
    extraction = extract_frame(head, honest, truncated=True, nonce=NONCE)
    assert extraction.state == "found"
    assert b"ACCA-PYTEST" not in extraction.output


def test_a_frame_label_inside_a_line_is_not_a_frame() -> None:
    out = b"E   assert 'ACCA-PYTEST-RESULT v1' == ''\n" + frame()
    assert extract_frame(out, out, truncated=False, nonce=NONCE).state == "found"


# ----- R3 verification on exit 0 -------------------------------------------------------------


def test_a_complete_consistent_run_with_a_passed_test_is_verified() -> None:
    v = _verify(frame(outcomes={"passed": 3, "skipped": 1, "xfailed": 1}))
    assert (v.outcome, v.reason_code, v.verification) == (P, None, "verified")


@pytest.mark.parametrize(
    ("out", "code", "verification"),
    [
        (b"", "test_result_missing", "missing"),
        (b"3 passed in 0.01s\n", "test_result_missing", "missing"),
        (frame(OTHER_NONCE), "test_result_invalid", "invalid"),
        (frame() + frame(), "test_result_invalid", "invalid"),
        (frame(unsupported=["xdist"]), "test_result_unsupported_runner", "rejected"),
        (frame(exit_code=1), "test_result_inconsistent", "rejected"),
        (frame(exitstatus=1), "test_result_inconsistent", "rejected"),
        (frame(exitstatus=None), "test_result_inconsistent", "rejected"),
        (frame(interrupted=True), "tests_interrupted", "rejected"),
        (frame(session_complete=False), "tests_interrupted", "rejected"),
        (frame(stopped_early=True), "tests_interrupted", "rejected"),
        (frame(mode="collect"), "no_tests_executed", "rejected"),
        (frame(mode="setup"), "no_tests_executed", "rejected"),
        # counts that do not add up: a collected test without a final outcome, or ids that differ
        (frame(collected=2), "test_result_inconsistent", "rejected"),
        (frame(finished=0), "test_result_inconsistent", "rejected"),
        (frame(ids_consistent=False), "test_result_inconsistent", "rejected"),
        (frame(outcomes={"passed": 1, "not_run": 1}), "no_tests_executed", "rejected"),
        (frame(outcomes={"passed": 1, "failed": 1}), "test_result_inconsistent", "rejected"),
        (frame(outcomes={"passed": 1, "error": 1}), "test_result_inconsistent", "rejected"),
        (frame(outcomes={"passed": 0, "skipped": 2}), "no_tests_executed", "rejected"),
        (
            frame(outcomes={"passed": 0, "xfailed": 1, "xpassed": 1}),
            "no_tests_executed",
            "rejected",
        ),
        (frame(outcomes={"passed": 0}), "no_tests_executed", "rejected"),
        # a focus entry pointing past the file list
        (
            frame(focus_files=["t.py"], focus=[["0" * 32, 1, "passed"]]),
            "test_result_invalid",
            "invalid",
        ),
    ],
)
def test_exit_0_without_complete_consistent_platform_evidence_is_blocked(
    out: bytes, code: str, verification: str
) -> None:
    v = _verify(out)
    assert (v.outcome, v.reason_code, v.verification) == (B, code, verification)


def test_a_fabricated_summary_never_counts() -> None:
    out = b"s\n1 skipped in 0.01s\n==== 3 passed in 0.01s ====\n" + frame(
        outcomes={"passed": 0, "skipped": 1}
    )
    assert _verify(out).reason_code == "no_tests_executed"


def test_the_process_exit_code_must_match_the_frame() -> None:
    v = _verify(frame(exit_code=0), exit_code=1)
    assert v.verification == "not_evaluated" and v.outcome is None


def test_new_reason_codes_are_registered_and_not_repairable() -> None:
    from ai_code_change_agent.validation.classification import ReasonCode

    codes = {c.value for c in ReasonCode}
    assert {
        "test_result_missing",
        "test_result_invalid",
        "test_result_inconsistent",
        "tests_interrupted",
        "changeset_tests_not_executed",
        "test_result_unsupported_runner",
        "test_evidence_tamper_risk",
        "no_required_test_command",
    } <= codes


# ----- E. attribution of the change's own tests ---------------------------------------------


def _node(file: str, name: str, outcome: str | None) -> tuple[str, str, str | None]:
    return (f"{file}::{name}", file, outcome)


def _focus(changes: list[FileChange], _existing: set[str] | None = None) -> ChangeFocus:
    return ChangeFocus.of(changes)


NEW = FileChange("tests/test_new.py", ChangeOp.CREATE, b"def test_n(): pass\n")
MOD = FileChange("tests/test_old.py", ChangeOp.MODIFY, b"def test_o(): pass\n")
DEL = FileChange("tests/test_gone.py", ChangeOp.DELETE, None)
APP = FileChange("app.py", ChangeOp.MODIFY, b"X = 2\n")


def _run_with(focus_nodes: Sequence[tuple[str, str, str | None]], passed: int = 1, **outcomes: int):  # type: ignore[no-untyped-def]
    return frame(outcomes={"passed": passed, **outcomes}, **focus(*focus_nodes))


def test_a_new_test_that_passed_satisfies_the_change() -> None:
    v = _verify(_run_with([_node(NEW.path, "test_n", "passed")], 2), focus=_focus([NEW, APP]))
    assert (v.outcome, v.reason_code) == (P, None)
    assert v.changeset_tests is not None
    assert v.changeset_tests.attribution == "created_files"
    assert (v.changeset_tests.introduced, v.changeset_tests.introduced_passed) == (1, 1)


def test_a_new_test_that_failed_cannot_reach_exit_0() -> None:
    v = _verify(_run_with([_node(NEW.path, "test_n", "failed")], 1, failed=1), focus=_focus([NEW]))
    assert (v.outcome, v.reason_code) == (B, "test_result_inconsistent")


@pytest.mark.parametrize("outcome", ["skipped", "xfailed", "xpassed", None])
def test_new_tests_that_did_not_pass_block_the_change(outcome: str | None) -> None:
    # skipped / xfail / xpass, or collected but never executed (no final outcome)
    nodes = [_node(NEW.path, "test_n", outcome)]
    extra = {} if outcome is None else {outcome: 1}
    v = _verify(_run_with(nodes, 1, **extra), focus=_focus([NEW, APP]))
    assert (v.outcome, v.reason_code) == (B, "changeset_tests_not_executed")


def test_all_new_tests_skipped_while_existing_tests_pass_is_blocked() -> None:
    nodes = [_node(NEW.path, "test_a", "skipped"), _node(NEW.path, "test_b", "skipped")]
    v = _verify(_run_with(nodes, 5, skipped=2), focus=_focus([NEW, APP]))
    assert (v.outcome, v.reason_code) == (B, "changeset_tests_not_executed")
    assert v.changeset_tests is not None
    assert (v.changeset_tests.introduced, v.changeset_tests.introduced_passed) == (2, 0)
    assert v.changeset_tests.not_passed_samples == [
        "tests/test_new.py::test_a",
        "tests/test_new.py::test_b",
    ]


def test_a_created_test_file_that_was_not_collected_is_blocked() -> None:
    # deselected, outside testpaths or not matching python_files: no node of the file at all
    v = _verify(_run_with([], 3), focus=_focus([NEW, APP]))
    assert (v.outcome, v.reason_code) == (B, "changeset_tests_not_executed")


def test_one_passing_new_test_among_skipped_ones_is_enough() -> None:
    nodes = [_node(NEW.path, "test_a", "skipped"), _node(NEW.path, "test_b", "passed")]
    v = _verify(_run_with(nodes, 2, skipped=1), focus=_focus([NEW]))
    assert (v.outcome, v.reason_code) == (P, None)


def test_a_change_without_test_files_has_no_requirement() -> None:
    v = _verify(frame(), focus=_focus([APP]))
    assert (v.outcome, v.reason_code) == (P, None)
    assert v.changeset_tests is not None and v.changeset_tests.attribution == "not_required"


def test_a_modified_test_file_without_new_tests_has_no_requirement() -> None:
    nodes = [_node(MOD.path, "test_o", "skipped")]
    baseline = _base(f"{MOD.path}::test_o")
    v = _verify(_run_with(nodes, 1, skipped=1), focus=_focus([MOD], {MOD.path}), baseline=baseline)
    assert (v.outcome, v.reason_code) == (P, None)
    assert v.changeset_tests is not None
    assert (v.changeset_tests.attribution, v.changeset_tests.introduced) == ("baseline", 0)


def test_a_new_test_in_a_modified_file_must_pass() -> None:
    baseline = _base(f"{MOD.path}::test_o")
    nodes = [_node(MOD.path, "test_o", "passed"), _node(MOD.path, "test_added", "skipped")]
    v = _verify(_run_with(nodes, 1, skipped=1), focus=_focus([MOD], {MOD.path}), baseline=baseline)
    assert (v.outcome, v.reason_code) == (B, "changeset_tests_not_executed")
    nodes[1] = _node(MOD.path, "test_added", "passed")
    v = _verify(_run_with(nodes, 2), focus=_focus([MOD], {MOD.path}), baseline=baseline)
    assert (v.outcome, v.reason_code) == (P, None)


def test_renamed_tests_are_new_by_full_node_id() -> None:
    baseline = _base(f"{MOD.path}::test_before")
    nodes = [_node(MOD.path, "test_after", "skipped")]
    v = _verify(_run_with(nodes, 1, skipped=1), focus=_focus([MOD], {MOD.path}), baseline=baseline)
    assert (v.outcome, v.reason_code) == (B, "changeset_tests_not_executed")
    assert v.changeset_tests is not None
    assert (v.changeset_tests.introduced, v.changeset_tests.removed) == (1, 1)


def test_parametrized_and_colliding_names_are_told_apart_by_node_id() -> None:
    other = FileChange("tests/sub/test_new.py", ChangeOp.CREATE, b"def test_n(): pass\n")
    baseline = _base(f"{MOD.path}::test_p[1]", f"{MOD.path}::test_p[2]")
    nodes = [
        _node(MOD.path, "test_p[1]", "passed"),
        _node(MOD.path, "test_p[2]", "passed"),
        _node(MOD.path, "test_p[3]", "skipped"),  # new parameter: same function name
        _node(other.path, "test_n", "skipped"),  # same name as a test in another file
        _node(NEW.path, "test_n", "passed"),
    ]
    v = _verify(
        _run_with(nodes, 3, skipped=2),
        focus=_focus([MOD, NEW, other], {MOD.path}),
        baseline=baseline,
    )
    assert v.changeset_tests is not None
    assert (v.changeset_tests.introduced, v.changeset_tests.introduced_passed) == (3, 1)
    assert (v.outcome, v.reason_code) == (P, None)


def test_deleted_test_files_are_counted_never_blocking() -> None:
    baseline = _base(f"{DEL.path}::test_a", f"{DEL.path}::test_b")
    v = _verify(frame(), focus=_focus([DEL, APP], {DEL.path}), baseline=baseline)
    assert (v.outcome, v.reason_code) == (P, None)
    assert v.changeset_tests is not None
    assert (v.changeset_tests.removed, v.changeset_tests.test_files_deleted) == (2, 1)


def test_without_baseline_collection_a_test_in_a_changed_test_file_must_pass() -> None:
    unavailable = BaselineTests(available=False)
    nodes = [_node(MOD.path, "test_o", "skipped")]
    v = _verify(
        _run_with(nodes, 1, skipped=1), focus=_focus([MOD], {MOD.path}), baseline=unavailable
    )
    assert (v.outcome, v.reason_code) == (B, "changeset_tests_not_executed")
    assert v.changeset_tests is not None and v.changeset_tests.attribution == "unavailable"
    nodes = [_node(MOD.path, "test_o", "passed")]
    v = _verify(_run_with(nodes, 1), focus=_focus([MOD], {MOD.path}), baseline=unavailable)
    assert (v.outcome, v.reason_code) == (P, None)


def test_change_focus_uses_test_file_names_only() -> None:
    focus = _focus(
        [
            NEW,
            MOD,
            DEL,
            APP,
            FileChange("tests/conftest.py", ChangeOp.CREATE, b""),
            FileChange("tests/helpers_test.py", ChangeOp.CREATE, b"def test_h():\n    pass\n"),
            FileChange("tests/test_helpers.py", ChangeOp.CREATE, b"VALUE = 1\n"),  # F12
        ],
        {MOD.path, DEL.path},
    )
    assert focus.created == {NEW.path, "tests/helpers_test.py"}
    assert focus.modified == {MOD.path}
    assert focus.deleted == {DEL.path}
    assert focus.files == ("tests/helpers_test.py", NEW.path, MOD.path)
    assert focus.existing == (DEL.path, MOD.path)


def test_baseline_collection_needs_a_complete_collect_only_frame() -> None:
    nodes = [_node(MOD.path, "test_o", None)]
    good = frame(
        mode="collect",
        outcomes={"passed": 0},
        finished=0,
        collected=4,
        files=[[MOD.path, 4, 0]],
        **focus(*nodes),
    )
    out = b"4 tests collected\n" + good
    ok = baseline_tests(extract_frame(out, out, truncated=False, nonce=NONCE), exit_code=0)
    assert ok.selected is not None and len(ok.selected[MOD.path]) == 4
    assert ok.digests is not None and len(ok.digests[MOD.path]) == 32
    ok = dataclasses.replace(ok, selected=None, digests=None)
    assert ok == BaselineTests(
        available=True,
        files={MOD.path: 4},
        ids={MOD.path: frozenset({node_hash(f"{MOD.path}::test_o")})},
        deselected_ids={MOD.path: frozenset()},
        deselected={MOD.path: 0},
        config=("pytest.ini", "."),
    )
    none = frame(
        mode="collect", outcomes={"passed": 0}, finished=0, collected=0, exit_code=5, exitstatus=5
    )
    assert baseline_tests(extract_frame(none, none, truncated=False, nonce=NONCE), exit_code=5) == (
        BaselineTests(
            available=True,
            files={},
            ids={},
            deselected_ids={},
            deselected={},
            config=("pytest.ini", "."),
            selected={},
            digests={},
        )
    )
    partial = frame(
        mode="collect", outcomes={"passed": 0}, finished=0, focus_complete=False, focus=[]
    )
    got = baseline_tests(extract_frame(partial, partial, truncated=False, nonce=NONCE), exit_code=0)
    assert got.available and got.ids is None
    for bad, code in (
        (frame(mode="run"), 0),
        (frame(mode="collect", interrupted=True, outcomes={"passed": 0}, finished=0), 0),
        (frame(mode="collect", outcomes={"passed": 0}, finished=0, exitstatus=2, exit_code=2), 2),
        (frame(OTHER_NONCE, mode="collect"), 0),
        (b"", 0),
    ):
        got = baseline_tests(extract_frame(bad, bad, truncated=False, nonce=NONCE), exit_code=code)
        assert got == BaselineTests(available=False), bad


def test_the_launcher_and_the_worker_agree_on_the_frame_format() -> None:
    from ai_code_change_agent.validation import test_evidence

    module = launcher_module()
    assert module.MAGIC.encode() == test_evidence.FRAME_MAGIC
    assert module.PROTOCOL.encode() == test_evidence.FRAME_PROTOCOL
    assert module.MAX_FOCUS_IDS == test_evidence.MAX_FOCUS_IDS
    assert module.MAX_FILES == test_evidence.MAX_FILES
    # the largest frame the launcher can write stays well under the worker's bound: a focus entry
    # is a 32-character hash, an index and an outcome; files are bounded by their path bytes
    entry = len('["' + "0" * 32 + '",199,"xpassed"],')
    files = module.MAX_FILE_PATH_BYTES + module.MAX_FILES * len('["",10000000,10000000],')
    samples = module.MAX_SAMPLES * (module.SAMPLE_CHARS * 6 + 40)  # worst-case JSON escaping
    paths = module.MAX_FOCUS_PATH_BYTES
    assert module.MAX_FOCUS_IDS * entry + files + samples + paths + 4096 < MAX_FRAME_BYTES


@pytest.mark.parametrize(
    "path",
    [
        "../tests/test_new.py",
        "/workspace/tests/test_new.py",
        "tests/../tests/test_new.py",
        "x/test_new.py",
    ],
)
def test_frame_paths_outside_the_changeset_are_never_attributed(path: str) -> None:
    """The frame is a stdout record, not a file, so there is no path to traverse; the
    equivalent: a node whose file is not exactly a changed test path (traversal, absolute,
    unnormalised or another file) never counts as one of the change's tests."""
    nodes = [(f"{path}::test_n", path, "passed")]
    v = _verify(_run_with(nodes, 2), focus=_focus([NEW, APP]))
    assert (v.outcome, v.reason_code) == (B, "changeset_tests_not_executed")
