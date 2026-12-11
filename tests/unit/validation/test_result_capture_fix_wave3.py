"""Fix wave 3 of platform test result capture, worker side (validation/test_evidence.py, review 7):
the selection check compares WHICH tests every unchanged file collects (rootdir-independent id
hashes per file: every id the baseline selected must still be selected), not only how many (H1);
a file whose collection partly failed at baseline is still compared for the ids that did collect
(M1). When the ids do not fit the frame, per-file digests of the selected ids must be equal."""

from typing import Any

import pytest

from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.validation.test_evidence import BaselineTests, extract_frame
from tests.support.result_frames import NONCE, frame, id_hashes
from tests.unit.validation.test_result_capture_fix_wave2 import (
    SELECTION,
    B,
    P,
    _baseline,
    _extract,
    _verify,
    _work,
)

X = "tests/test_x.py"
OTHER = "tests/test_ok.py"


def _base(**kw: Any):  # type: ignore[no-untyped-def]
    return _baseline([[X, 2, 0], [OTHER, 1, 0]], file_ids={X: ["test_ok", "test_fail"]}, **kw)


def test_count_compensation_in_an_unchanged_file_is_blocked() -> None:
    """H1: test_fail hidden, test_ok parametrized twice: 2 items, as at baseline."""
    out = _work([[X, 2, 2], [OTHER, 1, 1]], file_ids={X: ["test_ok[1]", "test_ok[2]"]})
    v = _verify(out, _base())
    assert (v.outcome, v.reason_code, v.detail) == (B, SELECTION, "test_ids_dropped")


def test_a_duplicate_id_cannot_stand_in_for_a_hidden_one() -> None:
    hashes = id_hashes(X, "test_ok")
    out = _work([[X, 2, 2, 0, "0" * 32], [OTHER, 1, 1]], ids=[hashes[0] * 2, *_ids(OTHER, 1)])
    v = _verify(out, _base())
    assert (v.outcome, v.detail) == (B, "test_ids_dropped")


def _ids(path: str, count: int) -> list[str]:
    return ["".join(id_hashes(path, *(f"t{i}" for i in range(count))))]


def test_more_ids_in_an_unchanged_file_pass() -> None:
    out = _work([[X, 3, 3], [OTHER, 1, 1]], file_ids={X: ["test_ok", "test_fail", "test_ok_extra"]})
    assert _verify(out, _base()).outcome is P


def test_a_renamed_test_in_an_unchanged_file_is_blocked() -> None:
    out = _work([[X, 2, 2], [OTHER, 1, 1]], file_ids={X: ["test_ok", "test_fail_renamed"]})
    assert _verify(out, _base()).detail == "test_ids_dropped"


def test_a_test_moved_to_another_file_is_blocked() -> None:
    out = _work([[X, 1, 1], [OTHER, 2, 2]], file_ids={X: ["test_ok"], OTHER: ["t0", "test_fail"]})
    assert _verify(out, _base()).reason_code == SELECTION


def test_a_baseline_id_now_deselected_in_an_unchanged_file_is_blocked() -> None:
    out = _work([[X, 2, 2, 1], [OTHER, 1, 1]], file_ids={X: ["test_ok", "test_new"]}, deselected=1)
    assert _verify(out, _base()).reason_code == SELECTION


def test_a_file_the_change_modifies_is_not_compared_by_id() -> None:
    edit = FileChange(
        X, ChangeOp.MODIFY, b"def test_ok():\n    pass\n\ndef test_two():\n    pass\n"
    )
    out = _work([[X, 2, 2], [OTHER, 1, 1]], file_ids={X: ["test_ok", "test_two"]})
    assert _verify(out, _base(), changes=[edit]).outcome is P


@pytest.mark.parametrize("side", ["work", "baseline"])
def test_without_ids_equal_digests_pass_and_different_ones_fail_closed(side: str) -> None:
    same = {X: ["test_ok", "test_fail"]}
    grown = {X: ["test_ok", "test_fail", "test_more"]}
    base_kw: dict[str, Any] = {"ids_complete": False} if side == "baseline" else {}
    work_kw: dict[str, Any] = {"ids_complete": False} if side == "work" else {}
    base = _base(**base_kw)
    assert base.available
    ok = _work([[X, 2, 2], [OTHER, 1, 1]], file_ids=same, **work_kw)
    assert _verify(ok, base).outcome is P
    more = _work([[X, 3, 3], [OTHER, 1, 1]], file_ids=grown, **work_kw)
    v = _verify(more, base)
    assert (v.outcome, v.detail) == (B, "selection_unverifiable")


def test_a_baseline_without_ids_or_digests_fails_closed() -> None:
    base = BaselineTests(available=True, files={X: 1}, deselected={})
    out = _work([[X, 1, 1]])
    assert _verify(out, base).detail == "selection_unverifiable"


# ----- M1: a partly errored file is still compared ---------------------------------------------


def test_deselection_in_a_partly_errored_file_is_compared() -> None:
    """A class-level collection error names the file; the module's other items did collect."""
    base = _baseline(
        [[X, 2, 0]], file_ids={X: ["test_ok", "test_fail"]}, collection_errors=[X], exit_code=2,
        interrupted=True,
    )  # fmt: skip
    assert base.available and base.errored == frozenset({X})
    out = _work([[X, 2, 2, 1]], file_ids={X: ["test_ok", "TestC::test_v[v1]"]}, deselected=1)
    v = _verify(out, base)
    assert (v.outcome, v.reason_code) == (B, SELECTION)
    no_deselect_count = _work([[X, 2, 2]], file_ids={X: ["test_ok", "TestC::test_v[v1]"]})
    assert _verify(no_deselect_count, base).detail == "test_ids_dropped"
    repaired = _work([[X, 3, 3]], file_ids={X: ["test_ok", "test_fail", "TestC::test_v[v1]"]})
    assert _verify(repaired, base).outcome is P


def test_a_file_that_collected_nothing_at_baseline_is_still_exempt_from_id_comparison() -> None:
    base = _baseline([[OTHER, 1, 0]], collection_errors=[X], exit_code=2, interrupted=True)
    out = _work([[OTHER, 1, 1], [X, 1, 1]], file_ids={X: ["test_only_part"]})
    assert _verify(out, base).outcome is P


# ----- the frame (protocol v4) -----------------------------------------------------------------


def _state(out: bytes) -> str:
    return extract_frame(out, out, truncated=False, nonce=NONCE).state


@pytest.mark.parametrize(
    "overrides",
    [
        {"ids": []},  # complete but not one per file
        {"ids": ["abc"]},  # not 16-hex hashes
        {"ids": ["ABCDEF0123456789"]},
        {"ids_complete": False, "ids": ["0123456789abcdef"]},
        {"files": [[X, 1, 1, 0, "z" * 32]], "ids": ["0123456789abcdef"]},  # not a digest
        {"protocol": 3},
    ],
)
def test_malformed_id_lists_invalidate_the_frame(overrides: dict[str, Any]) -> None:
    out = frame(**{"files": [[X, 1, 1]], **overrides})
    assert _state(out) == "invalid"


def test_a_well_formed_frame_with_ids_is_found() -> None:
    assert _state(frame(files=[[X, 1, 1]])) == "found"
    assert _state(frame(files=[[X, 1, 1]], ids_complete=False)) == "found"
    assert _extract(frame(files=[[X, 1, 1]])).frame is not None
