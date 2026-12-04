"""ADR-022 webhook side: `comment_created` with an `/acca revise` command (rulings R4, R6, R13).

A valid command on an issue ACCA already has a request for becomes a revise job, whoever wrote it:
the Lambda does not authorise (the worker allows only the issue's reporter or assignee and replies
to anyone else). Ordinary comments, invalid commands, the bot's reports, edits and deletions are
recorded and never executed. Every Jira issue type is accepted."""

import json
from typing import Any

import pytest

from ai_code_change_agent.application.webhooks.payload import adf_text, comment_event
from ai_code_change_agent.application.webhooks.receive import ReceiveJiraWebhook
from ai_code_change_agent.domain.webhooks.models import (
    IgnoreReason,
    Outcome,
    RejectionCode,
    WebhookRejected,
)
from ai_code_change_agent.domain.webhooks.policy import EventKind, ScopePolicy
from ai_code_change_agent.domain.webhooks.revision_command import (
    CommandError,
    ReviseCommand,
    is_command,
    parse_revise,
)
from ai_code_change_agent.integrations.jira.webhook import JiraCloudSignatureVerifier
from tests.support.jira import (
    ALLOWED_ACCOUNT,
    EVENT,
    OTHER_ACCOUNT,
    PROJECT,
    SECRET,
    body_bytes,
    comment_payload,
    headers,
)
from tests.support.memory_repo import InMemoryWebhookRepository


def policy() -> ScopePolicy:
    return ScopePolicy(EVENT, frozenset({PROJECT}))


async def story_known(
    issue_type: str = "Story",
) -> tuple[ReceiveJiraWebhook, InMemoryWebhookRepository]:
    repo = InMemoryWebhookRepository()
    svc = ReceiveJiraWebhook(JiraCloudSignatureVerifier(SECRET), repo, policy())
    story = body_bytes(issue_type=issue_type)
    assert (await svc.handle(story, headers(story, delivery_id="story-1"))).outcome is (
        Outcome.ACCEPTED
    )
    return svc, repo


async def send(svc: ReceiveJiraWebhook, data: dict[str, Any], delivery_id: str = "c-1") -> Any:
    body = json.dumps(data).encode()
    return await svc.handle(body, headers(body, delivery_id=delivery_id))


async def test_a_revise_command_on_a_known_issue_becomes_one_revision_job() -> None:
    svc, repo = await story_known()
    res = await send(svc, comment_payload())
    assert res.outcome is Outcome.ACCEPTED and res.reason is None
    recorded = repo.deliveries["c-1"]
    assert recorded.comment is not None and recorded.comment.comment_id == "20001"
    assert recorded.comment.author_account_id == ALLOWED_ACCOUNT
    assert repo.revision_jobs == ["20001"] and repo.jobs == ["10001"]  # no second request


@pytest.mark.parametrize("issue_type", ["Story", "Bug", "Task", "Feature", "Epic"])
async def test_every_issue_type_accepts_intake_and_a_revise_command(issue_type: str) -> None:
    svc, repo = await story_known(issue_type)
    res = await send(svc, comment_payload(issue_type=issue_type))
    assert res.outcome is Outcome.ACCEPTED and repo.revision_jobs == ["20001"]
    assert repo.deliveries["story-1"].issue.issue_type == issue_type  # type: ignore[union-attr]


@pytest.mark.parametrize(
    "text",
    ["Looks good to me!", "please /acca revise this", "  ", "acca revise x", "/accarevise x"],
)
async def test_an_ordinary_comment_is_recorded_and_never_executed(text: str) -> None:
    svc, repo = await story_known()
    res = await send(svc, comment_payload(text))
    assert res.outcome is Outcome.IGNORED and res.reason == IgnoreReason.COMMENT_NOT_A_COMMAND
    assert repo.revision_jobs == [] and repo.deliveries["c-1"].comment is None


@pytest.mark.parametrize(
    "text", ["/acca revise", "/acca revize fix it", "/ACCA help", "/acca revise " + "x" * 4001]
)
async def test_an_invalid_command_is_recorded_and_never_queued(text: str) -> None:
    """Anyone may comment, so an invalid command never costs a job (bounded spam)."""
    svc, repo = await story_known()
    res = await send(svc, comment_payload(text))
    assert res.outcome is Outcome.IGNORED and res.reason == IgnoreReason.COMMENT_COMMAND_INVALID
    assert repo.revision_jobs == []


async def test_the_lambda_does_not_authorise_the_author_the_worker_does() -> None:
    """Any author's valid command on a known issue is forwarded; the worker refuses an author
    who is neither reporter nor assignee (revision_not_authorized) and replies."""
    svc, repo = await story_known()
    res = await send(svc, comment_payload(author=OTHER_ACCOUNT))
    assert res.outcome is Outcome.ACCEPTED and repo.revision_jobs == ["20001"]
    assert repo.deliveries["c-1"].comment.author_account_id == OTHER_ACCOUNT  # type: ignore[union-attr]


async def test_the_platforms_own_report_is_never_a_command() -> None:
    svc, repo = await story_known()
    text = "/acca revise loop\nReport ID: aica-report-attempt-1"
    res = await send(svc, comment_payload(text))
    assert res.reason == IgnoreReason.COMMENT_FROM_BOT and repo.revision_jobs == []


@pytest.mark.parametrize("missing", ["issue", "comment"])
async def test_a_comment_event_without_its_issue_or_comment_is_refused(missing: str) -> None:
    svc, repo = await story_known()
    data = comment_payload()
    del data[missing]
    body = json.dumps(data).encode()
    with pytest.raises(WebhookRejected) as exc:
        await svc.handle(body, headers(body, delivery_id="c-1"))
    assert exc.value.code is RejectionCode.PAYLOAD_INVALID and repo.revision_jobs == []


@pytest.mark.parametrize("bad", [{"id": "x1"}, {"author": {}}, {"author": {"accountId": "a b"}}])
async def test_a_malformed_comment_is_refused(bad: dict[str, Any]) -> None:
    svc, _ = await story_known()
    data = comment_payload()
    data["comment"].update(bad)
    body = json.dumps(data).encode()
    with pytest.raises(WebhookRejected):
        await svc.handle(body, headers(body, delivery_id="c-1"))


async def test_a_redelivered_comment_is_a_duplicate_and_runs_once() -> None:
    svc, repo = await story_known()
    first = await send(svc, comment_payload(), "c-1")
    same_delivery = await send(svc, comment_payload(), "c-1")
    new_delivery_id = await send(svc, comment_payload(), "c-2")  # Jira's manual retry
    assert first.outcome is Outcome.ACCEPTED
    assert same_delivery.outcome is Outcome.DUPLICATE
    assert new_delivery_id.outcome is Outcome.DUPLICATE
    assert repo.revision_jobs == ["20001"]


async def test_the_same_comment_id_with_another_body_is_a_conflict_and_never_re_run() -> None:
    svc, repo = await story_known()
    await send(svc, comment_payload("/acca revise one"), "c-1")
    res = await send(svc, comment_payload("/acca revise two"), "c-2")
    assert res.outcome is Outcome.CONFLICT and repo.revision_jobs == ["20001"]


@pytest.mark.parametrize("event", ["comment_updated", "comment_deleted"])
async def test_comment_updates_and_deletions_are_recorded_and_never_executed(event: str) -> None:
    svc, repo = await story_known()
    await send(svc, comment_payload("/acca revise one"), "c-1")
    res = await send(svc, comment_payload("/acca revise edited", event=event), "c-2")
    assert res.outcome is Outcome.IGNORED
    assert res.reason == IgnoreReason.COMMENT_EVENT_NOT_EXECUTED
    assert repo.revision_jobs == ["20001"]  # the processed comment is not re-run


async def test_a_comment_on_a_story_without_a_request_is_ignored() -> None:
    svc, repo = await story_known()
    res = await send(svc, comment_payload(issue_id="99999", key="TST-9"))
    assert res.outcome is Outcome.IGNORED and res.reason == "revision_request_unknown"
    assert repo.revision_jobs == []


async def test_a_comment_in_another_project_is_out_of_scope() -> None:
    svc, repo = await story_known()
    res = await send(svc, comment_payload(project="OTHER", key="OTHER-1"))
    assert res.reason == IgnoreReason.PROJECT_OUT_OF_SCOPE and repo.revision_jobs == []


async def test_a_payload_without_project_and_type_takes_the_project_from_the_key() -> None:
    svc, repo = await story_known()
    res = await send(svc, comment_payload(project=None, issue_type=None))
    assert res.outcome is Outcome.ACCEPTED and repo.revision_jobs == ["20001"]


async def test_a_plain_string_body_is_read_like_adf() -> None:
    svc, _ = await story_known()
    res = await send(svc, comment_payload("/acca revise fix the typo", as_adf=False))
    assert res.outcome is Outcome.ACCEPTED


def test_the_story_event_and_the_comment_events_are_classified() -> None:
    p = policy()
    assert p.classify("jira:issue_created") is EventKind.STORY
    assert p.classify("comment_created") is EventKind.REVISION
    assert p.classify("comment_updated") is EventKind.COMMENT_IGNORED
    assert p.classify("comment_deleted") is EventKind.COMMENT_IGNORED
    assert p.classify("jira:issue_updated") is EventKind.UNSUPPORTED


def test_adf_text_and_the_content_hash() -> None:
    doc = {"type": "doc", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": "/acca revise a"},
                                          {"type": "hardBreak"}, {"type": "text", "text": "b"}]},
        {"type": "bulletList", "content": [{"type": "listItem", "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": "c"}]}]}]},
    ]}  # fmt: skip
    assert adf_text(doc) == "/acca revise a\nb\nc\n\n"
    nested: dict[str, Any] = {"type": "text", "text": "deep"}
    for _ in range(100):
        nested = {"type": "paragraph", "content": [nested]}
    assert "deep" not in adf_text(nested)  # bounded depth
    a = comment_event(comment_payload("/acca revise x")).comment
    b = comment_event(comment_payload("/acca revise y")).comment
    assert a.content_sha256 != b.content_sha256
    assert (
        a.content_sha256 == comment_event(comment_payload("/acca revise x")).comment.content_sha256
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("/acca revise Rename greet", ReviseCommand("Rename greet")),
        ("  /ACCA Revise:  fix it \n second line ", ReviseCommand("fix it \n second line")),
        ("/acca revise\nmulti\nline", ReviseCommand("multi\nline")),
        ("/acca revise", CommandError.FEEDBACK_MISSING),
        ("/acca revise    \n  ", CommandError.FEEDBACK_MISSING),
        ("/acca revised x", CommandError.UNKNOWN_COMMAND),
        ("/acca merge", CommandError.UNKNOWN_COMMAND),
        ("hello /acca revise x", CommandError.NOT_A_COMMAND),
        ("/accax revise x", CommandError.NOT_A_COMMAND),
        ("/acca revise " + "x" * 101, CommandError.FEEDBACK_TOO_LONG),
        ("/acca revise a\u202eb\x00c", ReviseCommand("abc")),
    ],
)
def test_the_revise_command_parser(text: str, expected: object) -> None:
    assert parse_revise(text, max_chars=100) == expected
    assert is_command(text) is (expected is not CommandError.NOT_A_COMMAND)
