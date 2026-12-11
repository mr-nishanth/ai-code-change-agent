"""The whole workflow with Story attachments: the worker re-reads the Story, collects its
attachments once per attempt, and both agent phases receive them; without attachments nothing
changes."""

from pathlib import Path
from typing import Any

from ai_code_change_agent.agents.coding.configuration import StoryContext
from ai_code_change_agent.application.artifacts.models import ArtifactKind
from ai_code_change_agent.application.attachments.collector import AttachmentCollector
from ai_code_change_agent.application.jira.models import JiraAttachment, JiraIssue
from ai_code_change_agent.domain import attachments as rules
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.orchestration.steps import CodeChangeSteps
from tests.support import attachment_files as files
from tests.support.workflow import FakeJira, make_rig

LIMITS = rules.Limits(rules.SUPPORTED_TYPES, 1_000_000, 5_000_000, 5)


class _JiraWithAttachments(FakeJira):
    async def get_issue(self, issue_ref: str) -> JiraIssue:
        issue = await super().get_issue(issue_ref)
        return issue.model_copy(
            update={
                "attachments": (
                    JiraAttachment(id="10001", filename="layout.png", mime_type="image/png",
                                   size=len(files.png())),
                    JiraAttachment(id="10002", filename="run.sh", mime_type="text/x-sh", size=9),
                )
            }
        )  # fmt: skip

    async def get_attachment_content(self, attachment_id: str, *, max_bytes: int) -> bytes:
        self.downloads = [*getattr(self, "downloads", []), attachment_id]
        return files.png()


def _record(rig: Any) -> list[StoryContext]:
    seen: list[StoryContext] = []
    plan, implement = rig.agent.plan, rig.agent.implement

    async def recording_plan(story: StoryContext, *args: Any, **kwargs: Any) -> Any:
        seen.append(story)
        return await plan(story, *args, **kwargs)

    async def recording_implement(story: StoryContext, *args: Any, **kwargs: Any) -> Any:
        seen.append(story)
        return await implement(story, *args, **kwargs)

    rig.agent.plan, rig.agent.implement = recording_plan, recording_implement
    return seen


async def test_both_phases_receive_the_validated_attachments_downloaded_once(
    tmp_path: Path,
) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    jira = _JiraWithAttachments()
    rig.deps.jira = jira
    rig.deps.attachments = AttachmentCollector(jira, rig.artifacts, LIMITS, model_supported=True)
    seen = _record(rig)
    await rig.runner.start(rig.attempt_id)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert att.status is not AttemptStatus.FAILED
    assert len(seen) >= 2
    for story in seen:
        assert [(a.attachment_id, a.mime_type) for a in story.attachments] == [
            ("10001", "image/png")
        ]
        assert [(n.attachment_id, n.reason) for n in story.unavailable_attachments] == [
            ("10002", "type_not_allowed")
        ]
    assert jira.downloads == ["10001"]
    kinds = [m.kind for m in await rig.artifacts.list(CodeChangeSteps._scope(att))]
    assert kinds.count(ArtifactKind.JIRA_ATTACHMENT) == 1
    assert kinds.count(ArtifactKind.JIRA_ATTACHMENTS) == 1


async def test_without_a_collector_the_story_is_text_only_as_before(tmp_path: Path) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    seen = _record(rig)
    await rig.runner.start(rig.attempt_id)
    assert seen and all(s.attachments == () and s.unavailable_attachments == () for s in seen)
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    kinds = [m.kind for m in await rig.artifacts.list(CodeChangeSteps._scope(att))]
    assert ArtifactKind.JIRA_ATTACHMENTS not in kinds
