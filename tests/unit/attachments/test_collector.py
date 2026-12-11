"""AttachmentCollector: select, download, validate, store once per attempt, and explain skips."""

import json
import uuid
from pathlib import Path

import pytest

from ai_code_change_agent.application.artifacts.errors import (
    ArtifactIntegrityError,
    ArtifactNotFoundError,
)
from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
from ai_code_change_agent.application.artifacts.service import ArtifactService
from ai_code_change_agent.application.attachments.collector import (
    MODEL_UNSUPPORTED,
    AttachmentCollector,
    model_supports_attachments,
)
from ai_code_change_agent.application.jira.errors import (
    JiraAuthenticationError,
    JiraIssueNotFoundError,
    JiraPermissionError,
    JiraServiceUnavailableError,
    JiraTimeoutError,
)
from ai_code_change_agent.application.jira.models import JiraAttachment, JiraIssue
from ai_code_change_agent.domain import attachments as rules
from tests.support import attachment_files as files
from tests.support.local_artifact_store import LocalFilesystemArtifactStore

LIMITS = rules.Limits(rules.SUPPORTED_TYPES, 10_000, 25_000, 4)
CONTENT = {"10001": files.png(), "10002": files.jpeg(), "10003": files.pdf()}


class _Reader:
    def __init__(
        self, content: dict[str, bytes], errors: dict[str, Exception] | None = None
    ) -> None:
        self.content = content
        self.errors = errors or {}
        self.calls: list[str] = []

    async def get_attachment_content(self, attachment_id: str, *, max_bytes: int) -> bytes:
        self.calls.append(attachment_id)
        if attachment_id in self.errors:
            raise self.errors[attachment_id]
        return self.content[attachment_id]


def _issue(*attachments: JiraAttachment) -> JiraIssue:
    return JiraIssue(id="10050", key="KAN-50", attachments=attachments)


def _att(attachment_id: str, name: str, mime: str, size: int | None = None) -> JiraAttachment:
    content = CONTENT.get(attachment_id, b"")
    return JiraAttachment(
        id=attachment_id, filename=name, mime_type=mime, size=len(content) if size is None else size
    )


PNG = _att("10001", "layout.png", "image/png")
JPG = _att("10002", "photo.jpg", "image/jpeg")
PDF = _att("10003", "spec.pdf", "application/pdf")


@pytest.fixture
def artifacts(tmp_path: Path) -> ArtifactService:
    return ArtifactService(LocalFilesystemArtifactStore(tmp_path / "a"))


@pytest.fixture
def scope() -> ArtifactScope:
    return ArtifactScope(uuid.uuid4(), uuid.uuid4())


def _collector(
    reader: _Reader, artifacts: ArtifactService, *, model: bool = True
) -> AttachmentCollector:
    return AttachmentCollector(reader, artifacts, LIMITS, model_supported=model)


async def test_no_attachments_means_no_download_and_no_artifact(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    reader = _Reader({})
    bundle = await _collector(reader, artifacts).collect(_issue(), scope)
    assert bundle.inputs == () and bundle.notes == () and reader.calls == []
    assert await artifacts.list(scope) == []


async def test_one_image_is_validated_stored_and_returned(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    bundle = await _collector(_Reader(CONTENT), artifacts).collect(_issue(PNG), scope)
    (item,) = bundle.inputs
    assert (item.attachment_id, item.name, item.mime_type) == (
        "10001", "layout.png", "image/png",
    )  # fmt: skip
    assert item.content == files.png() and item.sha256 == rules.sha256(files.png())
    kinds = sorted(m.kind for m in await artifacts.list(scope))
    assert kinds == [ArtifactKind.JIRA_ATTACHMENT, ArtifactKind.JIRA_ATTACHMENTS]
    stored = next(m for m in await artifacts.list(scope) if m.kind is ArtifactKind.JIRA_ATTACHMENT)
    assert stored.id.startswith("art_") and "layout" not in stored.id  # opaque object key
    assert await artifacts.get(scope, stored.id) == files.png()


async def test_multiple_images_and_a_pdf_keep_jira_order(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    bundle = await _collector(_Reader(CONTENT), artifacts).collect(_issue(PNG, JPG, PDF), scope)
    assert [(i.attachment_id, i.mime_type.startswith("image/")) for i in bundle.inputs] == [
        ("10001", True), ("10002", True), ("10003", False),
    ]  # fmt: skip


async def test_rejected_attachments_are_never_downloaded_and_are_explained(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    exe = _att("10009", "tool.exe", "application/x-msdownload", 10)
    big = _att("10008", "huge.png", "image/png", 50_000)
    renamed = _att("10007", "shot.png", "image/jpeg", 10)
    reader = _Reader(CONTENT)
    bundle = await _collector(reader, artifacts).collect(_issue(PNG, exe, big, renamed), scope)
    assert [i.attachment_id for i in bundle.inputs] == ["10001"]
    assert {(n.attachment_id, n.reason) for n in bundle.notes} == {
        ("10009", "type_not_allowed"), ("10008", "too_large"), ("10007", "extension_mismatch"),
    }  # fmt: skip
    assert reader.calls == ["10001"]


async def test_content_that_does_not_match_its_type_is_skipped_not_stored(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    fake_png = files.pdf()
    reader = _Reader({"10001": fake_png})
    att = _att("10001", "layout.png", "image/png", len(fake_png))
    bundle = await _collector(reader, artifacts).collect(_issue(att), scope)
    assert bundle.inputs == ()
    assert [n.reason for n in bundle.notes] == ["signature_mismatch"]
    kinds = [m.kind for m in await artifacts.list(scope)]
    assert ArtifactKind.JIRA_ATTACHMENT not in kinds


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (
            JiraAuthenticationError(operation="get_attachment_content"),
            "download_jira_authentication_failed",
        ),
        (
            JiraPermissionError(operation="get_attachment_content"),
            "download_jira_permission_denied",
        ),
        (
            JiraIssueNotFoundError(operation="get_attachment_content"),
            "download_jira_issue_not_found",
        ),
    ],
)
async def test_permanent_download_failures_skip_that_attachment(
    artifacts: ArtifactService, scope: ArtifactScope, error: Exception, reason: str
) -> None:
    reader = _Reader(CONTENT, {"10001": error})
    bundle = await _collector(reader, artifacts).collect(_issue(PNG, JPG), scope)
    assert [i.attachment_id for i in bundle.inputs] == ["10002"]
    assert [(n.attachment_id, n.reason.split(":")[0]) for n in bundle.notes] == [("10001", reason)]


@pytest.mark.parametrize(
    "error",
    [
        JiraTimeoutError("request_timeout", operation="get_attachment_content"),
        JiraServiceUnavailableError("server_error", operation="get_attachment_content"),
    ],
)
async def test_transient_download_failures_fail_the_phase_for_a_retry(
    artifacts: ArtifactService, scope: ArtifactScope, error: Exception
) -> None:
    with pytest.raises(type(error)):
        await _collector(_Reader(CONTENT, {"10001": error}), artifacts).collect(_issue(PNG), scope)
    assert await artifacts.list(scope) == []  # no manifest: the retry starts clean


async def test_storage_failure_propagates(scope: ArtifactScope) -> None:
    class _Broken:
        async def put(self, *args: object) -> object:
            raise OSError("s3 down")

        async def list(self, scope: ArtifactScope) -> list[object]:
            return []

    collector = AttachmentCollector(_Reader(CONTENT), _Broken(), LIMITS, model_supported=True)  # type: ignore[arg-type]
    with pytest.raises(OSError, match="s3 down"):
        await collector.collect(_issue(PNG), scope)


async def test_a_second_phase_reuses_the_stored_files_without_downloading(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    reader = _Reader(CONTENT)
    exe = _att("10009", "tool.exe", "application/x-msdownload", 10)
    first = await _collector(reader, artifacts).collect(_issue(PNG, PDF, exe), scope)
    second = await _collector(reader, artifacts).collect(_issue(PNG, PDF, exe), scope)
    assert reader.calls == ["10001", "10003"]  # downloaded once
    assert second == first
    kinds = [m.kind for m in await artifacts.list(scope)]
    assert (
        kinds.count(ArtifactKind.JIRA_ATTACHMENT) == 2
        and kinds.count(ArtifactKind.JIRA_ATTACHMENTS) == 1
    )


async def test_a_stored_file_that_disagrees_with_its_manifest_is_fetched_again_once(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    """A hash mismatch is recovered like a missing object (it used to become a permanent
    stored_hash_mismatch note and the agent lost the file)."""
    await _collector(_Reader(CONTENT), artifacts).collect(_issue(PNG), scope)
    manifest_meta = next(
        m for m in await artifacts.list(scope) if m.kind is ArtifactKind.JIRA_ATTACHMENTS
    )
    manifest = json.loads(await artifacts.get(scope, manifest_meta.id))
    manifest["stored"][0]["sha256"] = "0" * 64
    other = ArtifactScope(scope.request_id, scope.attempt_id)
    await artifacts.put(other, ArtifactKind.JIRA_ATTACHMENTS, json.dumps(manifest).encode())
    reader = _Reader(CONTENT)
    bundle = await _collector(reader, artifacts).collect(_issue(PNG), scope)
    assert reader.calls == ["10001"]  # one re-download through the authenticated path
    assert [i.attachment_id for i in bundle.inputs] == ["10001"] and bundle.notes == ()
    again = _Reader(CONTENT)
    assert await _collector(again, artifacts).collect(_issue(PNG), scope) == bundle
    assert again.calls == []  # the new manifest superseded the broken one


async def test_the_manifest_records_hashes_ids_and_original_names(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    await _collector(_Reader(CONTENT), artifacts).collect(_issue(PNG), scope)
    meta = next(m for m in await artifacts.list(scope) if m.kind is ArtifactKind.JIRA_ATTACHMENTS)
    manifest = json.loads(await artifacts.get(scope, meta.id))
    (record,) = manifest["stored"]
    assert manifest["issue_key"] == "KAN-50"
    assert record["attachment_id"] == "10001" and record["filename"] == "layout.png"
    assert record["sha256"] == rules.sha256(files.png()) and record["artifact_id"].startswith(
        "art_"
    )


async def test_an_unsupported_model_gets_no_attachments_and_says_why(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    reader = _Reader(CONTENT)
    bundle = await _collector(reader, artifacts, model=False).collect(_issue(PNG, PDF), scope)
    assert bundle.inputs == () and reader.calls == []
    assert {n.reason for n in bundle.notes} == {MODEL_UNSUPPORTED}


@pytest.mark.parametrize(
    ("provider", "model", "expected"),
    [
        ("anthropic", "claude-haiku-5-5", True),
        ("bedrock", "us.anthropic.claude-haiku-4-5-20251001-v1:0", True),
        ("bedrock", "anthropic.claude-3-haiku-20240307-v1:0", True),
        ("bedrock", "amazon.titan-text-lite-v1", False),
        ("openai", "gpt-x", False),
    ],
)
def test_model_capability(provider: str, model: str, expected: bool) -> None:
    assert model_supports_attachments(provider, model) is expected


async def test_the_same_bytes_attached_twice_are_stored_and_sent_once(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    twin = _att("10001", "copy.png", "image/png")
    twin = JiraAttachment(id="10004", filename="copy.png", mime_type="image/png", size=twin.size)
    reader = _Reader({**CONTENT, "10004": files.png()})
    bundle = await _collector(reader, artifacts).collect(_issue(PNG, twin), scope)
    assert [i.attachment_id for i in bundle.inputs] == ["10001"]
    assert [(n.attachment_id, n.reason) for n in bundle.notes] == [("10004", "duplicate")]
    kinds = [m.kind for m in await artifacts.list(scope)]
    assert kinds.count(ArtifactKind.JIRA_ATTACHMENT) == 1


class _Broken:
    """An artifact store that has lost (or corrupted) the stored attachment blobs."""

    def __init__(self, inner: ArtifactService, error: Exception) -> None:
        self._inner, self._error, self.broken = inner, error, False

    async def put(self, *a: object, **k: object):  # type: ignore[no-untyped-def]
        return await self._inner.put(*a, **k)  # type: ignore[arg-type]

    async def list(self, scope: ArtifactScope):  # type: ignore[no-untyped-def]
        return await self._inner.list(scope)

    async def get(self, scope: ArtifactScope, artifact_id: str) -> bytes:
        metas = {m.id: m for m in await self._inner.list(scope)}
        if self.broken and metas[artifact_id].kind is ArtifactKind.JIRA_ATTACHMENT:
            raise self._error
        return await self._inner.get(scope, artifact_id)


@pytest.mark.parametrize("error", [ArtifactNotFoundError(), ArtifactIntegrityError()])
async def test_a_missing_or_corrupt_stored_blob_is_fetched_again_not_failed_forever(
    artifacts: ArtifactService, scope: ArtifactScope, error: Exception
) -> None:
    store = _Broken(artifacts, error)
    reader = _Reader(CONTENT)
    collector = AttachmentCollector(reader, store, LIMITS, model_supported=True)  # type: ignore[arg-type]
    first = await collector.collect(_issue(PNG), scope)
    store.broken = True
    again = await collector.collect(_issue(PNG), scope)
    assert reader.calls == ["10001", "10001"]  # fetched again through the authenticated reader
    assert [i.content for i in again.inputs] == [i.content for i in first.inputs]
    store.broken = False
    third = await collector.collect(_issue(PNG), scope)  # the new manifest is the latest
    assert third.inputs == again.inputs and reader.calls == ["10001", "10001"]


async def test_a_blob_that_cannot_be_fetched_again_is_reported_not_retried_forever(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    store = _Broken(artifacts, ArtifactNotFoundError())
    await AttachmentCollector(_Reader(CONTENT), store, LIMITS, model_supported=True).collect(  # type: ignore[arg-type]
        _issue(PNG), scope
    )
    store.broken = True
    gone = _Reader({}, {"10001": JiraPermissionError()})
    bundle = await AttachmentCollector(gone, store, LIMITS, model_supported=True).collect(  # type: ignore[arg-type]
        _issue(PNG), scope
    )
    assert bundle.inputs == () and [n.reason for n in bundle.notes] == [
        "download_jira_permission_denied"
    ]


async def test_skipped_notes_and_screenshots_are_rendered_for_the_delivered_report(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    from ai_code_change_agent.application.attachments.report import attachment_report_section

    exe = _att("10009", "tool.exe", "application/x-msdownload", 10)
    collector = _collector(_Reader(CONTENT), artifacts)
    await collector.collect(_issue(PNG, exe), scope)
    shot = await artifacts.put(scope, ArtifactKind.BROWSER_SCREENSHOT, files.png())
    metas = await artifacts.list(scope)
    text = attachment_report_section(await collector.skipped(scope), metas)
    assert "tool.exe (application/x-msdownload): type_not_allowed" in text
    assert f"{shot.id} sha256 {shot.sha256[:12]}" in text
    assert "layout.png" not in text  # a used attachment is not a skip
    assert attachment_report_section((), []) == ""
