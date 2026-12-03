"""Story attachments on the real S3 artifact store (Floci): dedupe, manifest reload without
downloads, and recovery when a stored blob is missing or holds other bytes. Every test gets its own
bucket (unique name) and scope; nothing shared is touched."""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest

from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
from ai_code_change_agent.application.artifacts.service import ArtifactService
from ai_code_change_agent.application.attachments.collector import AttachmentCollector
from ai_code_change_agent.application.jira.models import JiraAttachment, JiraIssue
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.domain import attachments as rules
from ai_code_change_agent.execution.s3_artifacts import ARTIFACT_S3_PREFIX, S3ArtifactStore
from ai_code_change_agent.integrations.aws import AwsClients
from tests.support import attachment_files as files
from tests.support.floci import unique_name

A, D = files.png(1, 1), files.png(4, 4)
PDF = files.pdf(2, 300_000)
LIMITS = rules.Limits(
    rules.SUPPORTED_TYPES, 5_000_000, 13_000_000, 2,
    context_tokens=128_000, request_bytes=rules.request_limit("bedrock"),
)  # fmt: skip


class Reader:
    def __init__(self, content: dict[str, bytes]) -> None:
        self.content, self.calls = content, []  # type: ignore[var-annotated]

    async def get_attachment_content(self, attachment_id: str, *, max_bytes: int) -> bytes:
        self.calls.append(attachment_id)
        return self.content[attachment_id]


def _issue() -> JiraIssue:
    items = [("1", "a.png", "image/png", A), ("2", "b.png", "image/png", A),
             ("3", "c.png", "image/png", A), ("4", "spec.pdf", "application/pdf", PDF)]  # fmt: skip
    return JiraIssue(
        id="1", key="KAN-77",
        attachments=tuple(
            JiraAttachment(id=i, filename=n, mime_type=m, size=len(c)) for i, n, m, c in items
        ),
    )  # fmt: skip


CONTENT = {"1": A, "2": A, "3": A, "4": PDF}


@pytest.fixture
def aws(floci: str) -> AwsClients:
    return AwsClients(Settings(_env_file=None, app_env="test", ACCA_AWS_ENDPOINT_URL=floci))


@pytest.fixture
def bucket(aws: AwsClients) -> Iterator[str]:
    name = unique_name("acca-att")
    aws.s3.create_bucket(Bucket=name)
    try:
        yield name
    finally:  # only this test's own bucket
        for page in aws.s3.get_paginator("list_objects_v2").paginate(Bucket=name):
            for entry in page.get("Contents", []):
                aws.s3.delete_object(Bucket=name, Key=entry["Key"])
        aws.s3.delete_bucket(Bucket=name)


@pytest.fixture
def artifacts(aws: AwsClients, bucket: str) -> ArtifactService:
    return ArtifactService(S3ArtifactStore(aws.s3, bucket, max_artifact_bytes=5_000_000))


def _blob_key(scope: ArtifactScope, artifact_id: str) -> str:
    return f"{ARTIFACT_S3_PREFIX}{scope.request_id}/{scope.attempt_id}/{artifact_id}.blob"


async def _blobs(artifacts: ArtifactService, scope: ArtifactScope) -> list[Any]:
    return [m for m in await artifacts.list(scope) if m.kind is ArtifactKind.JIRA_ATTACHMENT]


async def test_twins_are_stored_once_and_the_distinct_pdf_is_kept(
    artifacts: ArtifactService,
) -> None:
    scope = ArtifactScope(uuid.uuid4(), uuid.uuid4())
    reader = Reader(CONTENT)
    bundle = await AttachmentCollector(reader, artifacts, LIMITS, model_supported=True).collect(
        _issue(), scope
    )
    assert [i.attachment_id for i in bundle.inputs] == ["1", "4"]
    assert {(n.attachment_id, n.reason) for n in bundle.notes} == {("2", "duplicate"),
                                                                   ("3", "duplicate")}  # fmt: skip
    assert len(await _blobs(artifacts, scope)) == 2


async def test_a_second_phase_reloads_the_manifest_with_zero_downloads(
    artifacts: ArtifactService,
) -> None:
    scope = ArtifactScope(uuid.uuid4(), uuid.uuid4())
    reader = Reader(CONTENT)
    collector = AttachmentCollector(reader, artifacts, LIMITS, model_supported=True)
    first = await collector.collect(_issue(), scope)
    calls = list(reader.calls)
    again = await collector.collect(_issue(), scope)
    assert again == first and reader.calls == calls
    other = ArtifactScope(uuid.uuid4(), uuid.uuid4())  # another attempt never reuses these blobs
    await collector.collect(_issue(), other)
    assert len(reader.calls) == 2 * len(calls)


@pytest.mark.parametrize("damage", ["delete", "replace"])
async def test_a_missing_or_wrong_blob_is_fetched_again_once(
    aws: AwsClients, bucket: str, artifacts: ArtifactService, damage: str
) -> None:
    scope = ArtifactScope(uuid.uuid4(), uuid.uuid4())
    reader = Reader(CONTENT)
    collector = AttachmentCollector(reader, artifacts, LIMITS, model_supported=True)
    first = await collector.collect(_issue(), scope)
    pdf_blob = next(m for m in await _blobs(artifacts, scope) if m.size == len(PDF))
    key = _blob_key(scope, pdf_blob.id)
    if damage == "delete":
        aws.s3.delete_object(Bucket=bucket, Key=key)
    else:
        aws.s3.put_object(Bucket=bucket, Key=key, Body=files.pdf(2, 300_000)[:-7] + b"%%EOF\n\n")
    downloads = len(reader.calls)
    healed = await collector.collect(_issue(), scope)
    assert [i.content for i in healed.inputs] == [i.content for i in first.inputs]
    assert len(reader.calls) > downloads  # re-fetched through the authenticated reader
    after = len(reader.calls)
    assert await collector.collect(_issue(), scope) == healed  # the new manifest wins
    assert len(reader.calls) == after
