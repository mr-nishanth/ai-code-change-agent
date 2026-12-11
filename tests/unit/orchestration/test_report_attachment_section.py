"""The Jira report states skipped attachments and stored screenshot evidence itself (never left
to the model), is unchanged without an attachment collector, and is never blocked by an unreadable
attachment manifest."""

from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
from ai_code_change_agent.application.attachments.collector import (
    AttachmentBundle,
    AttachmentNote,
)
from ai_code_change_agent.domain.changes.states import AttemptStatus
from tests.support.workflow import Rig, make_rig

S = AttemptStatus
NOTE = AttachmentNote("a1", "design.psd", "image/vnd.adobe.photoshop", "unsupported_type")
SKIPPED = "Issue attachments not used by the agent:"
SHOTS = "Browser screenshot evidence (stored attempt artifacts):"


class _Attachments:
    def __init__(self, notes: tuple[AttachmentNote, ...] = (), fail: bool = False) -> None:
        self.notes, self.fail = notes, fail

    async def collect(self, issue: Any, scope: Any) -> AttachmentBundle:
        return AttachmentBundle()

    async def skipped(self, scope: Any) -> tuple[AttachmentNote, ...]:
        if self.fail:
            raise RuntimeError("manifest unreadable")
        return self.notes


async def _rig(tmp_path: Path, attachments: Any, *, failing: bool) -> Rig:
    rig = await make_rig(tmp_path, approval_mode="automatic", max_repairs=0)
    rig.deps.attachments = attachments
    if failing:
        rig.agent.edits = [{"app/greeting.py": b"x = 1\n", ".github/workflows/ci.yml": b"x"}]
    return rig


async def _report(rig: Rig, *, shot: bool = False) -> str:
    if shot:
        att = await rig.deps.changes.get_attempt(rig.attempt_id)
        await rig.artifacts.put(
            ArtifactScope(att.request_id, att.id), ArtifactKind.BROWSER_SCREENSHOT, b"\x89PNG-test"
        )
    await rig.runner.start(rig.attempt_id)
    ((_, text),) = rig.reporter.reports
    return text


@pytest.mark.parametrize("failing", [False, True])
async def test_the_report_lists_skipped_attachments_and_screenshot_evidence(
    tmp_path: Path, failing: bool
) -> None:
    rig = await _rig(tmp_path, _Attachments((NOTE,)), failing=failing)
    text = await _report(rig, shot=True)
    assert ("validation_failed" in text) is failing
    assert SKIPPED in text and "- design.psd (image/vnd.adobe.photoshop): unsupported_type" in text
    assert SHOTS in text and "sha256 " in text


@pytest.mark.parametrize("failing", [False, True])
async def test_the_attachment_section_starts_on_its_own_line(tmp_path: Path, failing: bool) -> None:
    rig = await _rig(tmp_path, _Attachments((NOTE,)), failing=failing)
    text = await _report(rig)
    assert f"\n{SKIPPED}" in text and f".{SKIPPED}" not in text


def test_an_untrusted_mime_type_is_shown_only_as_a_plain_type() -> None:
    from ai_code_change_agent.application.attachments.report import attachment_report_section

    notes = (
        AttachmentNote("a1", "x.bin", "https://evil.example/p?token=abc", "unsupported_type"),
        AttachmentNote("a2", "y.bin", "image/vnd.adobe.photoshop", "unsupported_type"),
    )
    out = attachment_report_section(notes, ())
    assert "evil.example" not in out and "token" not in out
    assert "- x.bin (other): unsupported_type" in out
    assert "- y.bin (image/vnd.adobe.photoshop): unsupported_type" in out


@pytest.mark.parametrize("failing", [False, True])
async def test_without_attachments_the_report_has_no_attachment_lines(
    tmp_path: Path, failing: bool
) -> None:
    rig = await _rig(tmp_path, None, failing=failing)
    text = await _report(rig)
    assert text and SKIPPED not in text and SHOTS not in text


@pytest.mark.parametrize("failing", [False, True])
async def test_an_unreadable_manifest_does_not_block_the_report(
    tmp_path: Path, failing: bool
) -> None:
    rig = await _rig(tmp_path, _Attachments(fail=True), failing=failing)
    text = await _report(rig)
    assert text and SKIPPED not in text and SHOTS not in text
    assert (await rig.deps.changes.get_attempt(rig.attempt_id)).status in (
        S.COMPLETED,
        S.FAILED,
    )
