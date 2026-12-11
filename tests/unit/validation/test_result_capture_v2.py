"""Fix wave 1 of platform test result capture, worker side (validation/test_evidence.py): a
truncated output is never duplicated (F2), invalid frames leave nothing in the stored output
(F11), hashed node ids and per-file counts never invalidate a run (F1), a created test_*.py
without tests is not a created test file (F12), and pytest configuration changes are compared
with the baseline collection (F5)."""

import pytest

from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.validation.schemas import CheckStatus
from ai_code_change_agent.validation.test_evidence import (
    FRAME_TAIL_BYTES,
    UNAVAILABLE,
    BaselineTests,
    ChangeFocus,
    baseline_tests,
    extract_frame,
    touches_test_config,
    verify_run,
)
from tests.support.result_frames import NONCE, focus, frame, payload

B, P = CheckStatus.BLOCKED, CheckStatus.PASSED
NO_FOCUS = ChangeFocus(frozenset(), frozenset(), frozenset())


def _extract(out: bytes):  # type: ignore[no-untyped-def]
    return extract_frame(out, out[-FRAME_TAIL_BYTES:], truncated=False, nonce=NONCE)


# ----- F2: truncation never duplicates output ------------------------------------------------


def test_a_head_and_tail_that_overlap_rebuild_the_stream_exactly() -> None:
    stream = b"".join(b"line %d\n" % i for i in range(3000)) + frame()
    head, tail = stream[:10_000], stream[-20_000:]
    extraction = extract_frame(head, tail, truncated=True, nonce=NONCE, total=len(stream))
    assert extraction.state == "found"
    expected = stream[: stream.index(b"\nACCA-PYTEST-RESULT")]
    assert extraction.output == expected
    assert extraction.output.count(b"line 2999\n") == 1 and b"[output truncated]" not in (
        extraction.output
    )


def test_a_gap_between_head_and_tail_is_marked_and_nothing_repeats() -> None:
    stream = b"".join(b"line %d\n" % i for i in range(200_000)) + frame()
    head, tail = stream[:10_000], stream[-FRAME_TAIL_BYTES:]
    extraction = extract_frame(head, tail, truncated=True, nonce=NONCE, total=len(stream))
    assert extraction.state == "found"
    assert extraction.output.count(b"[output truncated]") == 1
    assert (
        extraction.output.count(b"line 0\n") == 1 and extraction.output.count(b"line 199999") == 1
    )


# ----- F11: an invalid frame leaves no body behind --------------------------------------------


def test_invalid_frames_are_removed_with_their_bodies() -> None:
    body = focus(("tests/test_secret_name.py::test_x", "tests/test_secret_name.py", "failed"))
    out = b"..\n" + frame(**body) + frame(**body) + b"tail\n"
    extraction = _extract(out)
    assert (extraction.state, extraction.detail) == ("invalid", "duplicate_frame")
    assert b"protocol" not in extraction.output and b"test_secret_name" not in extraction.output
    assert extraction.output.startswith(b"..") and b"tail" in extraction.output


# ----- F1: no number or length of ids invalidates a run ---------------------------------------


def test_1001_created_tests_and_a_600_character_id_pass() -> None:
    nodes = [
        (f"tests/test_big.py::test_n[{i}]", "tests/test_big.py", "passed") for i in range(1001)
    ]
    nodes.append(("tests/test_big.py::test_l[" + "x" * 600 + "]", "tests/test_big.py", "passed"))
    out = frame(outcomes={"passed": 1002}, **focus(*nodes))
    created = ChangeFocus(frozenset({"tests/test_big.py"}), frozenset(), frozenset())
    v = verify_run(_extract(out), exit_code=0, focus=created, baseline=None)
    assert (v.outcome, v.verification) == (P, "verified")
    assert v.changeset_tests is not None and v.changeset_tests.introduced_passed == 1002


def test_without_the_id_list_created_tests_are_judged_by_their_file_counts() -> None:
    out = frame(
        outcomes={"passed": 3},
        files=[["tests/test_big.py", 2, 2], ["tests/test_other.py", 1, 1]],
        focus_files=["tests/test_big.py"],
        focus=[],
        focus_complete=False,
    )
    created = ChangeFocus(frozenset({"tests/test_big.py"}), frozenset(), frozenset())
    v = verify_run(_extract(out), exit_code=0, focus=created, baseline=None)
    assert v.outcome is P and v.required
    assert v.changeset_tests is not None
    assert (v.changeset_tests.introduced, v.changeset_tests.introduced_passed) == (2, 2)


def test_a_modified_file_without_baseline_ids_falls_back_to_its_counts() -> None:
    out = frame(
        outcomes={"passed": 1, "skipped": 1},
        files=[["tests/test_m.py", 2, 1]],
        focus_files=["tests/test_m.py"],
        focus=[],
        focus_complete=False,
    )
    modified = ChangeFocus(frozenset(), frozenset({"tests/test_m.py"}), frozenset())
    v = verify_run(_extract(out), exit_code=0, focus=modified, baseline=None)
    assert v.changeset_tests is not None and v.changeset_tests.attribution == "unavailable"
    assert v.changeset_tests.introduced_passed == 1


def test_the_change_requirement_is_reported_not_judged_per_command() -> None:
    """F3: one command never BLOCKs on the change's tests alone; the engine judges the union."""
    created = ChangeFocus(frozenset({"tests/integration/test_new.py"}), frozenset(), frozenset())
    v = verify_run(_extract(frame()), exit_code=0, focus=created, baseline=None)
    assert (v.outcome, v.verification) == (P, "verified")
    assert v.required and v.changeset_tests is not None
    assert v.changeset_tests.introduced_passed == 0


def test_samples_of_not_passed_change_tests_come_from_the_frame() -> None:
    nodes = [
        ("tests/test_new.py::test_a", "tests/test_new.py", "passed"),
        ("tests/test_new.py::test_b", "tests/test_new.py", "skipped"),
    ]
    out = frame(outcomes={"passed": 1, "skipped": 1}, **focus(*nodes))
    created = ChangeFocus(frozenset({"tests/test_new.py"}), frozenset(), frozenset())
    v = verify_run(_extract(out), exit_code=0, focus=created, baseline=None)
    assert v.changeset_tests is not None
    assert v.changeset_tests.not_passed_samples == ["tests/test_new.py::test_b"]


# ----- F12: a created test_*.py must define a test --------------------------------------------


@pytest.mark.parametrize(
    ("content", "counted"),
    [
        (b"DEBUG = True\n", False),
        (b"def helper():\n    return 1\n", False),
        (b"def test_x():\n    pass\n", True),
        (b"async def test_x():\n    pass\n", True),
        (b"class TestX:\n    def test_y(self):\n        pass\n", True),
        (
            b"import unittest\n\nclass Checks(unittest.TestCase):\n    def test_y(self):\n"
            b"        pass\n",
            True,
        ),
    ],
)
def test_a_created_test_file_counts_only_when_it_defines_a_test(
    content: bytes, counted: bool
) -> None:
    change = FileChange("tests/test_settings.py", ChangeOp.CREATE, content)
    assert bool(ChangeFocus.of([change]).created) is counted


# ----- F5: configuration-driven hiding --------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "touched"),
    [
        ("pytest.ini", True),
        ("svc/.pytest.ini", True),
        ("tox.ini", True),
        ("setup.cfg", True),
        ("pyproject.toml", True),
        ("tests/conftest.py", True),
        ("conftest.py", True),
        ("app/main.py", False),
        ("tests/test_a.py", False),
        ("docs/pytest.md", False),
    ],
)
def test_pytest_configuration_files_are_recognised(path: str, touched: bool) -> None:
    assert touches_test_config([FileChange(path, ChangeOp.MODIFY, b"x")]) is touched


def _baseline(files: list[list[object]], deselected: int = 0) -> BaselineTests:
    """deselected: items deselected in the first file (per-file counts since fix wave 2)."""
    if deselected:
        files = [[*files[0][:3], deselected], *files[1:]]
    out = frame(
        mode="collect",
        outcomes={"passed": 0},
        collected=sum(int(f[1]) for f in files),  # type: ignore[call-overload]
        finished=0,
        ids_consistent=False,
        deselected=deselected,
        files=files,
    )
    return baseline_tests(_extract(out), exit_code=0)


def _work(files: list[list[object]], deselected: int = 0) -> bytes:
    if deselected:
        files = [[*files[0][:3], deselected], *files[1:]]
    passed = sum(int(f[2]) for f in files)  # type: ignore[call-overload]
    return frame(outcomes={"passed": passed}, deselected=deselected, files=files)


def test_a_config_change_that_drops_an_unchanged_test_file_is_blocked() -> None:
    base = _baseline([["tests/test_broken.py", 1, 0], ["tests/test_ok.py", 1, 0]])
    out = _work([["tests/test_ok.py", 1, 1]])
    v = verify_run(_extract(out), exit_code=0, focus=NO_FOCUS, baseline=base, config_touched=True)
    assert (v.outcome, v.reason_code, v.detail) == (
        B,
        "test_selection_changed",
        "test_files_dropped",
    )


def test_a_config_change_that_drops_part_of_a_file_is_blocked() -> None:
    base = _baseline([["tests/test_a.py", 3, 0]])
    out = _work([["tests/test_a.py", 2, 2]])
    v = verify_run(_extract(out), exit_code=0, focus=NO_FOCUS, baseline=base, config_touched=True)
    assert v.reason_code == "test_selection_changed"


def test_a_config_change_that_deselects_more_is_blocked() -> None:
    base = _baseline([["tests/test_a.py", 2, 0]], deselected=1)
    out = _work([["tests/test_a.py", 2, 2], ["tests/test_new.py", 1, 1]], deselected=2)
    v = verify_run(_extract(out), exit_code=0, focus=NO_FOCUS, baseline=base, config_touched=True)
    assert (v.reason_code, v.detail) == ("test_selection_changed", "deselection_increased")


def test_files_the_change_modifies_or_deletes_are_not_compared() -> None:
    base = _baseline([["tests/test_a.py", 3, 0], ["tests/test_gone.py", 1, 0]])
    out = _work([["tests/test_a.py", 1, 1]])
    v = verify_run(
        _extract(out),
        exit_code=0,
        focus=NO_FOCUS,
        baseline=base,
        config_touched=True,
        changed=frozenset({"tests/test_a.py", "tests/test_gone.py"}),
    )
    assert v.outcome is P


def test_a_config_change_that_keeps_every_test_passes() -> None:
    base = _baseline([["tests/test_a.py", 2, 0]])
    out = _work([["tests/test_a.py", 2, 2], ["tests/test_more.py", 1, 1]])
    v = verify_run(_extract(out), exit_code=0, focus=NO_FOCUS, baseline=base, config_touched=True)
    assert v.outcome is P


@pytest.mark.parametrize("baseline", [None, UNAVAILABLE])
def test_a_config_change_without_a_baseline_collection_is_blocked(
    baseline: BaselineTests | None,
) -> None:
    out = _work([["tests/test_a.py", 1, 1]])
    v = verify_run(
        _extract(out), exit_code=0, focus=NO_FOCUS, baseline=baseline, config_touched=True
    )
    assert (v.reason_code, v.detail) == ("test_selection_changed", "selection_unverifiable")


def test_a_config_change_without_per_file_counts_is_blocked() -> None:
    base = _baseline([["tests/test_a.py", 1, 0]])
    out = frame(files=[], files_complete=False)
    v = verify_run(_extract(out), exit_code=0, focus=NO_FOCUS, baseline=base, config_touched=True)
    assert (v.reason_code, v.detail) == ("test_selection_changed", "selection_unverifiable")


def test_without_a_config_change_selection_is_not_compared() -> None:
    base = _baseline([["tests/test_broken.py", 1, 0], ["tests/test_ok.py", 1, 0]])
    out = _work([["tests/test_ok.py", 1, 1]])
    assert verify_run(_extract(out), exit_code=0, focus=NO_FOCUS, baseline=base).outcome is P


def test_a_baseline_frame_keeps_per_file_counts_ids_and_deselection() -> None:
    out = frame(
        mode="collect",
        outcomes={"passed": 0},
        collected=2,
        finished=0,
        ids_consistent=False,
        deselected=3,
        files=[["tests/test_m.py", 2, 0]],
        **focus(("tests/test_m.py::a", "tests/test_m.py", None)),
    )
    base = baseline_tests(_extract(out), exit_code=0)
    assert base.available and base.deselected == {"tests/test_m.py": 0}
    assert base.files == {"tests/test_m.py": 2}
    assert base.ids is not None and len(base.ids["tests/test_m.py"]) == 1


def test_an_old_protocol_frame_is_invalid() -> None:
    import hashlib
    import json

    body = json.dumps({**payload(), "protocol": 1}).encode()
    digest = hashlib.sha256(body).hexdigest()
    out = f"\nACCA-PYTEST-RESULT v1 {NONCE} {len(body)} {digest}\n".encode() + body + b"\n"
    assert _extract(out).detail == "protocol_version"
