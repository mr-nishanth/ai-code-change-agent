"""Jira side: the mapper keeps attachment metadata only, and the reader downloads by id through
the authenticated client with redirect=false and a streaming size cap."""

from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from ai_code_change_agent.application.jira.errors import (
    JiraAuthenticationError,
    JiraInvalidIssueReferenceError,
    JiraIssueNotFoundError,
    JiraResponseError,
    JiraTimeoutError,
)
from ai_code_change_agent.integrations.jira.authentication import BasicAuthenticator
from ai_code_change_agent.integrations.jira.client import JiraClientConfig, JiraHttpClient
from ai_code_change_agent.integrations.jira.issues import BASE_FIELDS, JiraCloudIssueReader
from ai_code_change_agent.integrations.jira.mapper import map_issue
from tests.support import attachment_files as files

BASE = "https://example.atlassian.net"


def _raw(attachments: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {"summary": "s"}
    if attachments is not None:
        fields["attachment"] = attachments
    return {"id": "10050", "key": "KAN-50", "fields": fields}


def _att(**over: Any) -> dict[str, Any]:
    item = {
        "id": "10200",
        "filename": "layout.png",
        "mimeType": "image/png",
        "size": 1234,
        "created": "2026-12-01T10:00:00.000+0000",
        "author": {"accountId": "acc-1", "displayName": "Dev", "emailAddress": "x@y.z"},
        "content": "https://evil.example/steal",
        "thumbnail": "https://evil.example/thumb",
    }
    item.update(over)
    return item


def test_story_without_attachments_maps_to_an_empty_tuple() -> None:
    assert map_issue(_raw(None), {}).attachments == ()
    assert map_issue(_raw([]), {}).attachments == ()


def test_attachment_metadata_is_kept_and_urls_are_dropped() -> None:
    issue = map_issue(
        _raw([_att(), _att(id=10201, filename="spec.pdf", mimeType="application/pdf")]), {}
    )
    first, second = issue.attachments
    assert (first.id, first.filename, first.mime_type, first.size) == (
        "10200",
        "layout.png",
        "image/png",
        1234,
    )
    assert first.author_account_id == "acc-1" and first.created_at is not None
    assert second.id == "10201"  # numeric ids are accepted
    assert "evil.example" not in issue.model_dump_json()


@pytest.mark.parametrize(
    "bad",
    [
        _att(id="../1"),
        _att(id="abc"),
        _att(size=-1),
        _att(size=True),
        _att(filename=None),
        _att(mimeType=""),
        "not-an-object",
    ],
)
def test_malformed_attachment_entries_are_dropped_with_a_warning(bad: Any) -> None:
    issue = map_issue(_raw([bad, _att(id="10300")]), {})
    assert [a.id for a in issue.attachments] == ["10300"]
    assert "attachment_invalid" in issue.warnings


def test_issue_fields_request_includes_attachments() -> None:
    assert "attachment" in BASE_FIELDS


def _reader(handler: Any, retries: int = 0) -> JiraCloudIssueReader:
    async def no_sleep(seconds: float) -> None:
        return None

    client = JiraHttpClient(
        JiraClientConfig(BASE, 1.0, 1.0, retries, 1_000_000),
        BasicAuthenticator("bot@example.com", SecretStr("tok")),
        transport=httpx.MockTransport(handler),
        sleep=no_sleep,
    )
    return JiraCloudIssueReader(client, field_map={}, comment_page_size=10, max_comments=10)


async def test_download_uses_the_id_path_redirect_false_and_auth() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=files.png(), headers={"content-type": "image/png"})

    content = await _reader(handler).get_attachment_content("10200", max_bytes=10_000)
    assert content == files.png()
    (request,) = seen
    assert request.method == "GET"
    assert request.url.host == "example.atlassian.net"
    assert request.url.path == "/rest/api/3/attachment/content/10200"
    assert request.url.params["redirect"] == "false"
    assert request.headers["Authorization"].startswith("Basic ")


async def test_download_refuses_a_non_numeric_id_before_any_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request expected")

    with pytest.raises(JiraInvalidIssueReferenceError):
        await _reader(handler).get_attachment_content("../issue/1", max_bytes=10)


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (httpx.Response(401), JiraAuthenticationError),
        (httpx.Response(404), JiraIssueNotFoundError),
        (
            httpx.Response(303, headers={"location": "https://api.media.atlassian.com/x"}),
            JiraResponseError,
        ),
        (httpx.Response(200, content=b"x" * 101), JiraResponseError),  # over max_bytes, streamed
        (
            httpx.Response(200, content=b"x", headers={"content-length": "999999"}),
            JiraResponseError,
        ),
    ],
)
async def test_download_errors_map_to_jira_errors(
    response: httpx.Response, error: type[Exception]
) -> None:
    with pytest.raises(error):
        await _reader(lambda request: response).get_attachment_content("10200", max_bytes=100)


async def test_download_timeouts_are_retried_then_raised_as_retryable() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(JiraTimeoutError) as raised:
        await _reader(handler, retries=2).get_attachment_content("10200", max_bytes=100)
    assert calls == 3 and raised.value.retryable
