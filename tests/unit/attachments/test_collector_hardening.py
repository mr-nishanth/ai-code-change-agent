"""AttachmentCollector hardening: budgets on unique files, dedupe provenance and download cap,
context and request-size budgets, recovery of stored blobs, partial failures with a reason each,
the provider-rejection record, safe names and logs without content or credentials."""

import base64
import json
import re
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from structlog.testing import capture_logs

from ai_code_change_agent.agents.coding.agent import task_message
from ai_code_change_agent.agents.coding.configuration import (
    StoryAttachment,
    StoryAttachmentNote,
    StoryContext,
)
from ai_code_change_agent.agents.coding.prompts import planning_task
from ai_code_change_agent.application.artifacts.errors import ArtifactNotFoundError
from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
from ai_code_change_agent.application.artifacts.service import ArtifactService
from ai_code_change_agent.application.attachments.collector import (
    MODEL_REJECTED,
    AttachmentBundle,
    AttachmentCollector,
)
from ai_code_change_agent.application.attachments.report import attachment_report_section
from ai_code_change_agent.application.jira.errors import (
    JiraIssueNotFoundError,
    JiraPermissionError,
    JiraRateLimitError,
    JiraServiceUnavailableError,
    JiraTimeoutError,
)
from ai_code_change_agent.application.jira.models import JiraAttachment, JiraIssue
from ai_code_change_agent.domain import attachments as rules
from tests.support import attachment_files as files
from tests.support.local_artifact_store import LocalFilesystemArtifactStore

A, B, C, D = files.png(1, 1), files.png(2, 3), files.png(3, 2), files.png(4, 4)


class Reader:
    def __init__(self, content: dict[str, bytes], errors: Mapping[str, Exception] | None = None):
        self.content, self.errors, self.calls = content, errors or {}, []  # type: ignore[var-annotated]

    async def get_attachment_content(self, attachment_id: str, *, max_bytes: int) -> bytes:
        self.calls.append(attachment_id)
        if attachment_id in self.errors:
            raise self.errors[attachment_id]
        return self.content[attachment_id]


def att(attachment_id: str, name: str, content: bytes, mime: str = "image/png") -> JiraAttachment:
    return JiraAttachment(id=attachment_id, filename=name, mime_type=mime, size=len(content))


def issue(*attachments: JiraAttachment) -> JiraIssue:
    return JiraIssue(id="1", key="KAN-9", attachments=attachments)


def limits(**over: Any) -> rules.Limits:
    base: dict[str, Any] = {
        "allowed_types": rules.SUPPORTED_TYPES,
        "max_bytes": 5_000_000,
        "max_total_bytes": 13_000_000,
        "max_count": 5,
    }
    return rules.Limits(**{**base, **over})


@pytest.fixture
def artifacts(tmp_path: Path) -> ArtifactService:
    return ArtifactService(LocalFilesystemArtifactStore(tmp_path / "a"))


@pytest.fixture
def scope() -> ArtifactScope:
    return ArtifactScope(uuid.uuid4(), uuid.uuid4())


def collector(reader: Reader, artifacts: Any, **over: Any) -> AttachmentCollector:
    return AttachmentCollector(reader, artifacts, limits(**over), model_supported=True)


async def manifest(artifacts: ArtifactService, scope: ArtifactScope) -> dict[str, Any]:
    metas = [m for m in await artifacts.list(scope) if m.kind is ArtifactKind.JIRA_ATTACHMENTS]
    latest = max(metas, key=lambda m: m.created_at)
    data: dict[str, Any] = json.loads(await artifacts.get(scope, latest.id))
    return data


def reasons(bundle: AttachmentBundle) -> dict[str, str]:
    return {n.attachment_id: n.reason for n in bundle.notes}


# ----- dedupe ----------------------------------------------------------------------------------------
async def test_three_twins_and_one_distinct_file_at_a_count_of_two_keep_the_distinct_file(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    reader = Reader({"1": A, "2": A, "3": A, "4": D})
    jira = issue(
        att("1", "a.png", A), att("2", "b.png", A), att("3", "c.png", A), att("4", "d.png", D)
    )
    with capture_logs() as logs:
        bundle = await collector(reader, artifacts, max_count=2).collect(jira, scope)
    assert [i.attachment_id for i in bundle.inputs] == ["1", "4"]
    assert reasons(bundle) == {"2": "duplicate", "3": "duplicate"}
    stored = (await manifest(artifacts, scope))["stored"]
    assert [(r["attachment_id"], r["also_attached_as"]) for r in stored] == [
        ("1", ["2", "3"]), ("4", []),
    ]  # fmt: skip
    dupes = [e for e in logs if e["event"] == "jira_attachment_duplicate"]
    assert [(e["attachment_id"], e["same_as"]) for e in dupes] == [("2", "1"), ("3", "1")]


async def test_duplicates_cannot_cause_unbounded_downloads(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    content = {str(i): A for i in range(10)} | {"99": D}
    reader = Reader(content)
    jira = issue(*[att(str(i), f"{i}.png", A) for i in range(10)], att("99", "d.png", D))
    bundle = await collector(reader, artifacts, max_count=2).collect(jira, scope)
    assert len(reader.calls) == 4  # 2 x max_count
    assert reasons(bundle)["99"] == "too_many" and reasons(bundle)["5"] == "too_many"


async def test_dedupe_is_by_bytes_never_by_name_or_size(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    assert len(B) == len(C) and B != C  # same size, different bytes
    reader = Reader({"1": B, "2": C, "3": A, "4": D})
    jira = issue(
        att("1", "same.png", B), att("2", "same.png", C),  # same filename, different bytes
        att("3", "x.png", A), att("4", "y.png", D),
    )  # fmt: skip
    bundle = await collector(reader, artifacts).collect(jira, scope)
    assert [i.attachment_id for i in bundle.inputs] == ["1", "2", "3", "4"] and bundle.notes == ()
    names = [b["name"] for b in task_message("t", tuple(_story_attachments(bundle))).content[1:]
             if isinstance(b, dict) and b["type"] == "file"]  # fmt: skip
    assert names == []  # images carry no name; documents below
    pdf1, pdf2 = files.pdf(1), files.pdf(2)
    reader2 = Reader({"7": pdf1, "8": pdf2})
    docs = issue(att("7", "spec.pdf", pdf1, "application/pdf"),
                 att("8", "spec.pdf", pdf2, "application/pdf"))  # fmt: skip
    other = ArtifactScope(uuid.uuid4(), uuid.uuid4())
    bundle2 = await collector(reader2, artifacts).collect(docs, other)
    blocks = task_message("t", tuple(_story_attachments(bundle2))).content
    assert [b["name"] for b in blocks if isinstance(b, dict) and b["type"] == "file"] == [
        "attachment-7", "attachment-8",
    ]  # fmt: skip


def _story_attachments(bundle: AttachmentBundle) -> list[StoryAttachment]:
    return [
        StoryAttachment(i.attachment_id, i.name, i.mime_type, i.size, i.sha256, i.content)
        for i in bundle.inputs
    ]


async def test_dedupe_is_stable_under_jira_order_changes(tmp_path: Path) -> None:
    store = ArtifactService(LocalFilesystemArtifactStore(tmp_path / "o"))
    first = [att("1", "a.png", A), att("2", "b.png", A), att("3", "d.png", D)]
    results = []
    for order in (first, list(reversed(first))):
        reader = Reader({"1": A, "2": A, "3": D})
        scope = ArtifactScope(uuid.uuid4(), uuid.uuid4())
        bundle = await collector(reader, store).collect(issue(*order), scope)
        results.append(({i.sha256 for i in bundle.inputs}, sorted(reasons(bundle).values())))
    assert results[0] == results[1] == ({rules.sha256(A), rules.sha256(D)}, ["duplicate"])


async def test_the_same_attachment_listed_twice_is_downloaded_once(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    reader = Reader({"1": A})
    bundle = await collector(reader, artifacts).collect(
        issue(att("1", "a.png", A), att("1", "a.png", A)), scope
    )
    assert reader.calls == ["1"] and [i.attachment_id for i in bundle.inputs] == ["1"]
    assert bundle.notes == ()


async def test_a_restarted_attempt_reloads_with_zero_downloads_and_another_scope_never_reuses(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    reader = Reader({"1": A, "2": A})
    jira = issue(att("1", "a.png", A), att("2", "b.png", A))
    first = await collector(reader, artifacts).collect(jira, scope)
    again = await collector(reader, artifacts).collect(jira, scope)  # redelivery / restart
    assert again == first and reader.calls == ["1", "2"]
    other_story = ArtifactScope(uuid.uuid4(), uuid.uuid4())  # another Story or attempt
    await collector(reader, artifacts).collect(jira, other_story)
    assert reader.calls == ["1", "2", "1", "2"]  # its own downloads, its own blobs
    blobs = [m for m in await artifacts.list(other_story) if m.kind is ArtifactKind.JIRA_ATTACHMENT]
    assert len(blobs) == 1


# ----- budgets -------------------------------------------------------------------------------------
async def test_a_pdf_beyond_the_context_budget_is_skipped_visibly_and_others_kept(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    small, huge = files.pdf(3), files.pdf(14)  # 14 x 4,600 = 64,400 > 64,000
    reader = Reader({"1": small, "2": huge, "3": A})
    jira = issue(att("1", "a.pdf", small, "application/pdf"),
                 att("2", "b.pdf", huge, "application/pdf"), att("3", "c.png", A))  # fmt: skip
    bundle = await collector(reader, artifacts, context_tokens=128_000).collect(jira, scope)
    assert [i.attachment_id for i in bundle.inputs] == ["1", "3"]
    (reason,) = reasons(bundle).items()
    assert reason[0] == "2" and reason[1].startswith("exceeds_model_context_budget: estimated ")
    assert "about 13 PDF pages fit a 128000-token window" in reason[1]  # actionable
    alone = ArtifactScope(uuid.uuid4(), uuid.uuid4())
    without = await collector(Reader({"2": huge}), artifacts).collect(
        issue(jira.attachments[1]), alone
    )
    assert [i.attachment_id for i in without.inputs] == ["2"]  # unchecked without a window


async def test_a_file_that_would_overflow_the_provider_request_is_skipped_not_truncated(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    big = files.png_of_size(1_600_000)  # ~2.13 MB as base64
    reader = Reader({"1": A, "2": big, "3": D})
    jira = issue(att("1", "a.png", A), att("2", "big.png", big), att("3", "d.png", D))
    bundle = await collector(reader, artifacts, request_bytes=3_000_000).collect(jira, scope)
    assert [i.attachment_id for i in bundle.inputs] == ["1", "3"]
    assert reasons(bundle) == {"2": "request_too_large_for_provider"}
    assert reader.calls == ["1", "3"]  # decided before download
    assert next(i for i in bundle.inputs if i.attachment_id == "3").content == D  # intact


async def test_many_images_near_the_bedrock_limit_stop_before_it(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    images = {str(i): files.png_of_size(3_400_000, i + 1, 1) for i in range(5)}
    reader = Reader(images)
    jira = issue(*[att(k, f"{k}.png", v) for k, v in images.items()])
    bundle = await collector(
        reader, artifacts, max_total_bytes=25_000_000, request_bytes=rules.request_limit("bedrock")
    ).collect(jira, scope)
    assert len(bundle.inputs) == 4 and reasons(bundle) == {"4": "request_too_large_for_provider"}
    message = task_message("t", tuple(_story_attachments(bundle)))
    assert len(json.dumps(message.content)) < rules.PROVIDER_REQUEST_LIMITS["bedrock"]


# ----- recovery of stored blobs ---------------------------------------------------------------------
class Tampering:
    """Wraps the artifact service; returns other bytes (or raises) for stored attachment blobs."""

    def __init__(self, inner: ArtifactService) -> None:
        self.inner, self.mode = inner, ""

    async def put(self, *a: Any, **k: Any) -> Any:
        return await self.inner.put(*a, **k)

    async def list(self, scope: ArtifactScope) -> Any:
        return await self.inner.list(scope)

    async def get(self, scope: ArtifactScope, artifact_id: str) -> bytes:
        kinds = {m.id: m.kind for m in await self.inner.list(scope)}
        data = await self.inner.get(scope, artifact_id)
        if kinds[artifact_id] is ArtifactKind.JIRA_ATTACHMENT:
            if self.mode == "missing":
                raise ArtifactNotFoundError
            if self.mode == "wrong_bytes":
                return files.png(9, 9)
        return data


@pytest.mark.parametrize("mode", ["missing", "wrong_bytes"])
async def test_a_missing_or_wrong_blob_is_fetched_again_once(
    artifacts: ArtifactService, scope: ArtifactScope, mode: str
) -> None:
    store = Tampering(artifacts)
    reader = Reader({"1": A, "2": D})
    jira = issue(att("1", "a.png", A), att("2", "d.png", D))
    first = await collector(reader, store).collect(jira, scope)
    store.mode = mode
    again = await collector(reader, store).collect(jira, scope)
    assert reader.calls == ["1", "2", "1", "2"] and again.inputs == first.inputs


async def test_a_manifest_size_that_disagrees_with_the_blob_is_fetched_again(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    reader = Reader({"1": A})
    jira = issue(att("1", "a.png", A))
    await collector(reader, artifacts).collect(jira, scope)
    data = await manifest(artifacts, scope)
    data["stored"][0]["size"] = len(A) + 1
    await artifacts.put(scope, ArtifactKind.JIRA_ATTACHMENTS, json.dumps(data).encode())
    bundle = await collector(reader, artifacts).collect(jira, scope)
    assert reader.calls == ["1", "1"] and [i.content for i in bundle.inputs] == [A]


async def test_a_failing_blob_put_propagates_without_a_manifest(scope: ArtifactScope) -> None:
    class FailingPut:
        async def put(self, *a: Any, **k: Any) -> Any:
            raise OSError("s3 put failed")

        async def list(self, scope: ArtifactScope) -> list[Any]:
            return []

    with pytest.raises(OSError, match="s3 put failed"):
        await collector(Reader({"1": A}), FailingPut()).collect(issue(att("1", "a.png", A)), scope)


@pytest.mark.parametrize(
    "error",
    [
        JiraTimeoutError("request_timeout", operation="get_attachment_content"),
        JiraRateLimitError("rate_limited", operation="get_attachment_content"),
        JiraServiceUnavailableError("server_error", operation="get_attachment_content"),
    ],
)
async def test_transient_download_errors_raise_for_the_job_retry_even_after_successes(
    artifacts: ArtifactService, scope: ArtifactScope, error: Exception
) -> None:
    reader = Reader({"1": A, "2": D}, {"2": error})
    with pytest.raises(type(error)):
        await collector(reader, artifacts).collect(
            issue(att("1", "a.png", A), att("2", "d.png", D)), scope
        )
    kinds = [m.kind for m in await artifacts.list(scope)]
    assert ArtifactKind.JIRA_ATTACHMENTS not in kinds  # no manifest: the retry starts clean


# ----- partial failures: one reason each, reaching the prompt and the report --------------------------
async def test_each_attachment_gets_its_own_fate_and_reason(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    bad_crc = bytearray(B)
    bad_crc[B.index(b"IDAT") + 5] ^= 0xFF
    big = files.png_of_size(1_600_000, 5, 5)
    content = {
        "1": A, "2": bytes(bad_crc), "4": C, "5": D, "7": A, "8": big, "9": files.encrypted_pdf(),
        "10": files.pdf(14),
    }  # fmt: skip
    errors = {"4": JiraPermissionError(operation="get_attachment_content"),
              "5": JiraIssueNotFoundError(operation="get_attachment_content")}  # fmt: skip
    table = [
        (att("1", "ok.png", A), None),
        (att("2", "corrupt.png", bytes(bad_crc)), "corrupt"),
        (att("3", "notes.docx", b"x" * 10, "application/msword"), "type_not_allowed"),
        (att("4", "secret.png", C), "download_jira_permission_denied"),
        (att("5", "gone.png", D), "download_jira_issue_not_found"),
        (JiraAttachment(id="6", filename="huge.png", mime_type="image/png", size=6_000_000),
         "too_large"),
        (att("7", "copy.png", A), "duplicate"),
        (att("8", "big.png", big), "request_too_large_for_provider"),
        (att("9", "locked.pdf", files.encrypted_pdf(), "application/pdf"), "encrypted_pdf"),
        (att("10", "manual.pdf", files.pdf(14), "application/pdf"),
         "exceeds_model_context_budget"),
    ]  # fmt: skip
    reader = Reader(content, errors)
    secret = "Basic dXNlcjp0b2tlbg=="  # what an auth header would look like
    with capture_logs() as logs:
        bundle = await collector(
            reader, artifacts, max_count=10, request_bytes=3_000_000, context_tokens=128_000
        ).collect(issue(*[a for a, _ in table]), scope)
    assert [i.attachment_id for i in bundle.inputs] == ["1"]
    expected = {a.id: r for a, r in table if r is not None}
    assert {k: v.split(":")[0] for k, v in reasons(bundle).items()} == expected
    # the agent prompt names every unavailable attachment with its reason
    story = StoryContext(
        "KAN-9", "s", None, (), "acme/shop", "a" * 40,
        attachments=tuple(_story_attachments(bundle)),
        unavailable_attachments=tuple(
            StoryAttachmentNote(n.attachment_id, n.name, n.mime_type, n.reason)
            for n in bundle.notes
        ),
    )  # fmt: skip
    prompt = planning_task(story)
    report = attachment_report_section(
        await collector(reader, artifacts).skipped(scope), await artifacts.list(scope)
    )
    for reason in expected.values():
        assert reason in prompt and reason in report
    text = str(logs)
    for data in content.values():
        assert base64.b64encode(data).decode()[:40] not in text
    assert secret not in text and "Authorization" not in text


# ----- provider rejection record --------------------------------------------------------------------
async def test_a_provider_rejected_attachment_moves_to_the_skipped_notes(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    reader = Reader({"1": A, "2": D})
    jira = issue(att("1", "a.png", A), att("2", "d.png", D))
    col = collector(reader, artifacts)
    await col.collect(jira, scope)
    await col.record_rejected(scope, ["2"])
    notes = await col.skipped(scope)
    assert [(n.attachment_id, n.reason) for n in notes] == [("2", MODEL_REJECTED)]
    later = await col.collect(jira, scope)  # the implementation phase
    assert [i.attachment_id for i in later.inputs] == ["1"] and reader.calls == ["1", "2"]
    assert "d.png" in attachment_report_section(notes, []) and MODEL_REJECTED in (
        attachment_report_section(notes, [])
    )
    await col.record_rejected(
        ArtifactScope(uuid.uuid4(), uuid.uuid4()), ["2"]
    )  # no manifest: no-op


# ----- names -----------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "filename", ["../../etc/passwd.png", "..\\..\\win.png", "スクリーンショット.png", "a b?.png"]
)
async def test_hostile_or_unicode_filenames_become_safe_names_and_opaque_keys(
    artifacts: ArtifactService, filename: str
) -> None:
    scope = ArtifactScope(uuid.uuid4(), uuid.uuid4())
    bundle = await collector(Reader({"1": A}), artifacts).collect(
        issue(att("1", filename, A)), scope
    )
    (item,) = bundle.inputs
    assert re.fullmatch(r"[A-Za-z0-9._-]+", item.name) and "/" not in item.name
    assert ".." not in item.name
    blob = next(m for m in await artifacts.list(scope) if m.kind is ArtifactKind.JIRA_ATTACHMENT)
    assert re.fullmatch(r"art_[0-9a-f]{32}", blob.id)


# ----- review fixes: hidden pages, manifest recovery and ordering, twins, unique notes ----------------
async def test_an_object_stream_pdf_is_budgeted_by_its_real_pages(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    hidden = files.objstm_pdf(80, size=600_000)
    reader = Reader({"1": hidden})
    jira = issue(att("1", "book.pdf", hidden, "application/pdf"))
    bundle = await collector(reader, artifacts, context_tokens=128_000).collect(jira, scope)
    assert bundle.inputs == ()
    assert reasons(bundle)["1"].startswith("exceeds_model_context_budget: estimated 368000 ")


async def test_an_unreadable_page_count_says_so_in_the_reason(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    opaque = files.pdf(0, 700_000)
    reader = Reader({"1": opaque})
    bundle = await collector(reader, artifacts, context_tokens=128_000).collect(
        issue(att("1", "scan.pdf", opaque, "application/pdf")), scope
    )
    assert reasons(bundle)["1"].endswith("page count unreadable, estimated from file size")


async def test_an_unreadable_manifest_takes_the_refetch_path(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    reader = Reader({"1": A})
    jira = issue(att("1", "a.png", A))
    await collector(reader, artifacts).collect(jira, scope)
    meta = next(m for m in await artifacts.list(scope) if m.kind is ArtifactKind.JIRA_ATTACHMENTS)

    class LostManifest(Tampering):
        async def get(self, scope: ArtifactScope, artifact_id: str) -> bytes:
            if artifact_id == meta.id:
                raise ArtifactNotFoundError
            return await self.inner.get(scope, artifact_id)

    store = LostManifest(artifacts)
    bundle = await collector(reader, store).collect(jira, scope)
    assert reader.calls == ["1", "1"] and [i.content for i in bundle.inputs] == [A]
    again = await collector(reader, store).collect(jira, scope)  # the new manifest is readable
    assert again == bundle and reader.calls == ["1", "1"]


async def test_the_highest_manifest_revision_wins_whatever_the_clock(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    reader = Reader({"1": A, "2": D})
    jira = issue(att("1", "a.png", A), att("2", "d.png", D))
    col = collector(reader, artifacts)
    await col.collect(jira, scope)
    await col.record_rejected(scope, ["2"])  # revision 2
    current = await manifest(artifacts, scope)
    assert current["revision"] == 2
    stale = {**current, "revision": 1, "skipped": []}  # written later by a skewed clock
    await artifacts.put(scope, ArtifactKind.JIRA_ATTACHMENTS, json.dumps(stale).encode())
    notes = await col.skipped(scope)
    assert [(n.attachment_id, n.reason) for n in notes] == [("2", MODEL_REJECTED)]


async def test_twins_of_a_refused_file_share_its_refusal_and_ids_are_noted_once(
    artifacts: ArtifactService, scope: ArtifactScope
) -> None:
    reader = Reader({"1": A, "2": A, "3": D})
    jira = issue(att("1", "a.png", A), att("2", "b.png", A), att("2", "b.png", A),
                 att("3", "d.png", D))  # fmt: skip
    col = collector(reader, artifacts)
    bundle = await col.collect(jira, scope)
    assert [n.attachment_id for n in bundle.notes] == ["2"]  # one note per id
    await col.record_rejected(scope, ["1"])
    notes = {n.attachment_id: n.reason for n in await col.skipped(scope)}
    assert notes == {"1": MODEL_REJECTED, "2": MODEL_REJECTED}
