"""The workflow end to end with mixed attachment fates: every skipped attachment, including one the
model provider refused during a phase, is named with its reason in the agent's prompt input and in
the delivered Jira report."""

from pathlib import Path
from typing import Any

from ai_code_change_agent.agents.coding.configuration import StoryContext
from ai_code_change_agent.application.attachments.collector import (
    MODEL_REJECTED,
    AttachmentCollector,
)
from ai_code_change_agent.application.jira.errors import JiraPermissionError
from ai_code_change_agent.application.jira.models import JiraAttachment, JiraIssue
from ai_code_change_agent.domain import attachments as rules
from tests.support import attachment_files as files
from tests.support.workflow import FakeJira, make_rig

GOOD, REFUSED = files.png(1, 1), files.png(2, 2)
CORRUPT = files.png(3, 3)[:-6]
LIMITS = rules.Limits(rules.SUPPORTED_TYPES, 1_000_000, 5_000_000, 5, context_tokens=128_000)


class _Jira(FakeJira):
    downloads: list[str]

    async def get_issue(self, issue_ref: str) -> JiraIssue:
        issue = await super().get_issue(issue_ref)
        items = [
            ("1", "good.png", GOOD), ("2", "refused.png", REFUSED), ("3", "broken.png", CORRUPT),
            ("4", "private.png", GOOD[:-1] + b"\x00"), ("5", "copy.png", GOOD),
        ]  # fmt: skip
        return issue.model_copy(
            update={
                "attachments": tuple(
                    JiraAttachment(id=i, filename=n, mime_type="image/png", size=len(c))
                    for i, n, c in items
                )
            }
        )

    async def get_attachment_content(self, attachment_id: str, *, max_bytes: int) -> bytes:
        self.downloads = [*getattr(self, "downloads", []), attachment_id]
        if attachment_id == "4":
            raise JiraPermissionError(operation="get_attachment_content")
        return {"1": GOOD, "2": REFUSED, "3": CORRUPT, "5": GOOD}[attachment_id]


async def test_every_skip_reason_reaches_the_prompt_input_and_the_jira_report(
    tmp_path: Path,
) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    jira = _Jira()
    rig.deps.jira = jira
    rig.deps.attachments = AttachmentCollector(jira, rig.artifacts, LIMITS, model_supported=True)
    seen: list[StoryContext] = []
    plan = rig.agent.plan

    async def refusing_plan(story: StoryContext, *args: Any, **kwargs: Any) -> Any:
        # what CodingAgent does after a provider 400 isolates one attachment (probe and drop)
        seen.append(story)
        refused = tuple(a for a in story.attachments if a.attachment_id == "2")
        if refused:
            assert story.on_attachments_rejected is not None
            await story.on_attachments_rejected(refused)
        return await plan(story, *args, **kwargs)

    rig.agent.plan = refusing_plan  # type: ignore[method-assign]
    await rig.runner.start(rig.attempt_id)
    planning = seen[0]
    assert [a.attachment_id for a in planning.attachments] == ["1", "2"]
    assert {(n.attachment_id, n.reason) for n in planning.unavailable_attachments} == {
        ("3", "corrupt"), ("4", "download_jira_permission_denied"), ("5", "duplicate"),
    }  # fmt: skip
    # the implementation phase no longer receives the refused attachment
    implementation = rig.agent.stories[-1]
    assert [a.attachment_id for a in implementation.attachments] == ["1"]
    assert ("2", MODEL_REJECTED) in {
        (n.attachment_id, n.reason) for n in implementation.unavailable_attachments
    }
    (report,) = [text for _, text in rig.reporter.reports]
    assert "Story attachments not used by the agent:" in report
    for line in (
        "refused.png (image/png): rejected_by_model_provider",
        "broken.png (image/png): corrupt",
        "private.png (image/png): download_jira_permission_denied",
        "copy.png (image/png): duplicate",
    ):
        assert line in report
    assert "good.png" not in report
    assert sorted(jira.downloads) == ["1", "2", "3", "4", "5"]  # each once, across both phases
