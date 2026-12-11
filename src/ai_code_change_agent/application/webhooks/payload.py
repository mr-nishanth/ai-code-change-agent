"""Strict parsing of Jira Cloud webhook JSON. Runs only AFTER signature verification."""

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictStr, ValidationError

from ai_code_change_agent.domain.webhooks.models import (
    CommentRef,
    IssueRef,
    RejectionCode,
    WebhookRejected,
)

# A comment's plain text is cut here before anything uses it (the command needs only its start;
# the feedback limit is far smaller). The worker re-reads the comment from Jira anyway.
MAX_COMMENT_TEXT = 32_000
_ADF_MAX_DEPTH = 32


class _Envelope(BaseModel):
    model_config = ConfigDict(extra="ignore")
    webhook_event: StrictStr = Field(alias="webhookEvent", min_length=1, max_length=100)


class _Project(BaseModel):
    model_config = ConfigDict(extra="ignore")
    key: StrictStr = Field(min_length=1, max_length=64)


class _IssueType(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: StrictStr = Field(min_length=1, max_length=64)


class _Fields(BaseModel):
    model_config = ConfigDict(extra="ignore")
    project: _Project
    issuetype: _IssueType | None = None  # recorded only: every issue type is accepted


class _Issue(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: StrictStr = Field(pattern=r"^[0-9]{1,20}$")
    key: StrictStr = Field(pattern=r"^[A-Z][A-Z0-9_]{0,63}-[0-9]{1,10}$")
    fields: _Fields


class _IssueEvent(BaseModel):
    model_config = ConfigDict(extra="ignore")
    issue: _Issue


def _invalid() -> WebhookRejected:
    return WebhookRejected(RejectionCode.PAYLOAD_INVALID)


def load_json(raw: bytes) -> Any:
    try:
        return json.loads(raw)
    except (ValueError, RecursionError):
        raise _invalid() from None


def envelope_event(data: Any) -> str:
    try:
        return _Envelope.model_validate(data).webhook_event
    except ValidationError:
        raise _invalid() from None


def issue_ref(data: Any) -> IssueRef:
    try:
        issue = _IssueEvent.model_validate(data).issue
    except ValidationError:
        raise _invalid() from None
    return IssueRef(
        issue_id=issue.id,
        issue_key=issue.key,
        project_key=issue.fields.project.key,
        issue_type=issue.fields.issuetype.name if issue.fields.issuetype else "",
    )


# ----- comment events (ADR-022) ---------------------------------------------------------------


class _CommentAuthor(BaseModel):
    model_config = ConfigDict(extra="ignore")
    account_id: StrictStr = Field(alias="accountId", pattern=r"^[A-Za-z0-9:_-]{1,128}$")


class _Comment(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: StrictStr = Field(pattern=r"^[0-9]{1,20}$")
    author: _CommentAuthor
    body: str | dict[str, Any] | None = None


class _CommentFields(BaseModel):
    model_config = ConfigDict(extra="ignore")
    project: _Project | None = None
    issuetype: _IssueType | None = None


class _CommentIssue(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: StrictStr = Field(pattern=r"^[0-9]{1,20}$")
    key: StrictStr = Field(pattern=r"^[A-Z][A-Z0-9_]{0,63}-[0-9]{1,10}$")
    fields: _CommentFields | None = None


class _CommentEvent(BaseModel):
    model_config = ConfigDict(extra="ignore")
    issue: _CommentIssue
    comment: _Comment


@dataclass(frozen=True)
class CommentEvent:
    """A parsed comment event: the issue it belongs to (project from the payload, else from the
    key; the type only when the payload names it) and the comment."""

    issue_id: str
    issue_key: str
    project_key: str
    issue_type: str | None
    comment: CommentRef


def adf_text(node: Any, depth: int = 0) -> str:
    """Plain text of an Atlassian Document Format value (or the string itself). Paragraph-like
    blocks end with a newline; unknown nodes contribute their text children only. Bounded depth."""
    if isinstance(node, str):
        return node
    if depth > _ADF_MAX_DEPTH or not isinstance(node, dict):
        return ""
    if node.get("type") == "text" and isinstance(node.get("text"), str):
        return str(node["text"])
    if node.get("type") == "hardBreak":
        return "\n"
    children = node.get("content")
    if not isinstance(children, list):
        return ""
    text = "".join(adf_text(child, depth + 1) for child in children)
    if node.get("type") in {"paragraph", "heading", "codeBlock", "listItem", "blockquote"}:
        text += "\n"
    return text


def comment_content_sha256(comment_id: str, author_account_id: str, text: str) -> str:
    material = f"{comment_id}\n{author_account_id}\n{text}".encode()
    return hashlib.sha256(material).hexdigest()


def comment_event(data: Any) -> CommentEvent:
    try:
        event = _CommentEvent.model_validate(data)
    except ValidationError:
        raise _invalid() from None
    text = adf_text(event.comment.body)[:MAX_COMMENT_TEXT] if event.comment.body else ""
    fields = event.issue.fields
    project = fields.project.key if fields and fields.project else event.issue.key.split("-")[0]
    issue_type = fields.issuetype.name if fields and fields.issuetype else None
    author = event.comment.author.account_id
    return CommentEvent(
        issue_id=event.issue.id,
        issue_key=event.issue.key,
        project_key=project,
        issue_type=issue_type,
        comment=CommentRef(
            comment_id=event.comment.id,
            author_account_id=author,
            text=text,
            content_sha256=comment_content_sha256(event.comment.id, author, text),
        ),
    )
