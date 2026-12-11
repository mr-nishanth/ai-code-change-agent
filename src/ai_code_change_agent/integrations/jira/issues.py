"""Jira Cloud implementation of the read-only `JiraIssueReader` port."""

import re
from urllib.parse import quote

from ai_code_change_agent.application.jira.errors import (
    JiraInvalidIssueReferenceError,
    JiraResponseError,
)
from ai_code_change_agent.application.jira.models import (
    JiraComment,
    JiraCommentList,
    JiraIssue,
)
from ai_code_change_agent.integrations.jira.client import JiraHttpClient
from ai_code_change_agent.integrations.jira.mapper import comment_page_items, map_comment, map_issue
from ai_code_change_agent.integrations.jira.pagination import Page, collect_pages

# Canonical upper-case issue key (e.g. ABC-123) or a numeric issue id. Anything else is refused
# before a URL is built, so a reference can never alter the request path or query.
_ISSUE_REF = re.compile(r"[A-Z][A-Z0-9_]{1,31}-[1-9][0-9]{0,9}|[1-9][0-9]{0,18}")

BASE_FIELDS = (
    "summary",
    "description",
    "environment",
    "issuetype",
    "project",
    "status",
    "priority",
    "labels",
    "components",
    "assignee",
    "reporter",
    "created",
    "updated",
    "attachment",
)
_ATTACHMENT_ID = re.compile(r"[1-9][0-9]{0,18}")
_COMMENT_ID = re.compile(r"[1-9][0-9]{0,19}")
_ACCOUNT_ID = re.compile(r"[A-Za-z0-9:_-]{1,128}")


class JiraCloudIssueReader:
    def __init__(
        self,
        client: JiraHttpClient,
        *,
        field_map: dict[str, str],
        comment_page_size: int,
        max_comments: int,
    ) -> None:
        self._client = client
        self._field_map = dict(field_map)
        self._page_size = comment_page_size
        self._max_comments = max_comments
        self._account_id: str | None = None

    @property
    def field_ids(self) -> tuple[str, ...]:
        return tuple(sorted(set(self._field_map.values())))

    @property
    def is_closed(self) -> bool:
        return self._client.is_closed

    async def aclose(self) -> None:
        await self._client.aclose()

    @staticmethod
    def _path(issue_ref: str, suffix: str = "") -> str:
        if not _ISSUE_REF.fullmatch(issue_ref):
            raise JiraInvalidIssueReferenceError()
        return f"/rest/api/3/issue/{quote(issue_ref, safe='')}{suffix}"

    async def get_issue(self, issue_ref: str) -> JiraIssue:
        path = self._path(issue_ref)
        raw = await self._client.get_json(
            path,
            params={"fields": ",".join((*BASE_FIELDS, *self.field_ids))},
            operation="get_issue",
        )
        return map_issue(raw, self._field_map)

    async def get_attachment_content(self, attachment_id: str, *, max_bytes: int) -> bytes:
        """One attachment's bytes, by its numeric id only (never a URL from the payload).
        `redirect=false` makes Jira answer with the content instead of a redirect to its media
        service, which the client would refuse."""
        if not _ATTACHMENT_ID.fullmatch(attachment_id):
            raise JiraInvalidIssueReferenceError()
        return await self._client.get_bytes(
            f"/rest/api/3/attachment/content/{attachment_id}",
            params={"redirect": "false"},
            operation="get_attachment_content",
            max_bytes=max_bytes,
        )

    async def get_comment(self, issue_ref: str, comment_id: str) -> JiraComment:
        """One comment, authoritative (`GET /rest/api/3/issue/{key}/comment/{id}`, ADR-022): a
        deleted comment or one the platform account may not see is 404 (JiraIssueNotFoundError).
        `expand=properties` so a Jira Service Management internal note reads as restricted."""
        if not _COMMENT_ID.fullmatch(comment_id):
            raise JiraInvalidIssueReferenceError()
        raw = await self._client.get_json(
            self._path(issue_ref, f"/comment/{comment_id}"),
            params={"expand": "properties"},
            operation="get_comment",
        )
        comment = map_comment(raw)
        if comment.id != comment_id:
            raise JiraResponseError("malformed_comment", operation="get_comment")
        return comment

    async def get_current_account_id(self) -> str:
        """The platform account's own Jira accountId (`GET /rest/api/3/myself`, cached): its
        comments are never a command, whatever they say."""
        if self._account_id is None:
            raw = await self._client.get_json("/rest/api/3/myself", operation="myself")
            account = raw.get("accountId") if isinstance(raw, dict) else None
            if not isinstance(account, str) or not _ACCOUNT_ID.fullmatch(account):
                raise JiraResponseError("malformed_myself", operation="myself")
            self._account_id = account
        return self._account_id

    async def get_comments(self, issue_ref: str) -> JiraCommentList:
        path = self._path(issue_ref, "/comment")

        async def fetch(start: int, size: int) -> Page[object]:
            raw = await self._client.get_json(
                path,
                params={"startAt": start, "maxResults": size, "orderBy": "created"},
                operation="get_comments",
            )
            items, total = comment_page_items(raw)
            return Page(items=list(items), total=total)

        collected, total, truncated = await collect_pages(
            fetch, page_size=self._page_size, max_items=self._max_comments
        )
        comments: list[JiraComment] = []
        warnings: list[str] = []
        for index, raw_comment in enumerate(collected):
            try:
                comments.append(map_comment(raw_comment))
            except JiraResponseError:
                warnings.append(f"comment_malformed:{index}")
        return JiraCommentList(
            items=tuple(comments), total=total, truncated=truncated, warnings=tuple(warnings)
        )
