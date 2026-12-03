"""Story attachments for the coding agent: select, download, validate and store, once per attempt.

The collector turns Jira attachment metadata into `AttachmentBundle`: the attachments the agent
may see (bytes plus safe metadata) and a note for every attachment it may not, with the exact
reason. Bytes come only from the authenticated Jira REST API by attachment id, and are stored as
attempt-scoped artifacts (S3) with a JSON manifest. The planning and implementation phases share
that manifest, so a file is downloaded once per attempt and read back (hash-checked) afterwards.

Failure policy (docs/S2137-MULTIMODAL-ATTACHMENTS.md):
- transient Jira errors (timeouts, 429, 5xx) and storage errors propagate: the phase fails and the
  job retries under its existing policy;
- permanent per-attachment problems (401/403/404, wrong type, signature, size, count, budgets)
  skip that attachment with a reason that the agent sees; nothing is pretended to be understood;
- a stored blob that is missing, corrupt, or disagrees with the manifest (hash or size) is fetched
  again once through the same authenticated path; the new manifest supersedes the old one.

Budgets (count, raw total, documents, the provider's request size and the model's context) are
spent only on UNIQUE accepted files: duplicates (same SHA-256 of the original bytes) are found after
download and cost nothing but the download, which is capped at twice the count limit.
"""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from ai_code_change_agent.application.artifacts.errors import (
    ArtifactIntegrityError,
    ArtifactNotFoundError,
)
from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
from ai_code_change_agent.application.artifacts.ports import ScopedArtifacts
from ai_code_change_agent.application.jira.errors import JiraIntegrationError
from ai_code_change_agent.application.jira.models import JiraIssue
from ai_code_change_agent.application.jira.ports import JiraAttachmentReader
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.domain import attachments as rules

_log = get_logger("jira.attachments")
MANIFEST_VERSION = 1
MODEL_UNSUPPORTED = "model_lacks_multimodal_input"
# The provider refused this attachment on its own (the agent's probe-and-drop path).
MODEL_REJECTED = rules.Rejection.PROVIDER_REJECTED.value


@dataclass(frozen=True)
class AttachmentInput:
    """One validated attachment as the agent receives it."""

    attachment_id: str
    name: str  # safe_name(): no path, [A-Za-z0-9._-] only
    mime_type: str
    size: int
    sha256: str
    content: bytes

    @property
    def is_image(self) -> bool:
        return self.mime_type in rules.IMAGE_TYPES


@dataclass(frozen=True)
class AttachmentNote:
    """An attachment the agent does not receive, and why."""

    attachment_id: str
    name: str
    mime_type: str
    reason: str


@dataclass(frozen=True)
class AttachmentBundle:
    inputs: tuple[AttachmentInput, ...] = ()
    notes: tuple[AttachmentNote, ...] = ()


def model_supports_attachments(provider: str, model: str) -> bool:
    """Images and PDFs as input: Claude models on the Anthropic API or on Bedrock (model ids and
    inference profiles such as us.anthropic.claude-...)."""
    name = model.lower()
    if provider == "anthropic":
        return name.startswith("claude-")
    if provider == "bedrock":
        return "anthropic.claude" in name
    return False


class AttachmentCollector:
    def __init__(
        self,
        reader: JiraAttachmentReader,
        artifacts: ScopedArtifacts,
        limits: rules.Limits,
        *,
        model_supported: bool,
    ) -> None:
        self._reader = reader
        self._artifacts = artifacts
        self._limits = limits
        self._model_supported = model_supported

    async def collect(self, issue: JiraIssue, scope: ArtifactScope) -> AttachmentBundle:
        if not issue.attachments:
            return AttachmentBundle()
        candidates = [
            rules.Candidate(a.id, a.filename, rules.normalized_type(a.mime_type), a.size)
            for a in issue.attachments
        ]
        if not self._model_supported:
            return AttachmentBundle(notes=tuple(_note(c, MODEL_UNSUPPORTED) for c in candidates))
        stored, revision = await self._latest(scope)
        if stored is not None:
            try:
                return await self._reload(stored, scope)
            except (ArtifactNotFoundError, ArtifactIntegrityError):
                # A stored blob is gone or corrupt: do not fail every retry forever. Fetch the
                # files again through the same authenticated, size-limited path; the new
                # manifest (a higher revision) supersedes the broken one.
                _log.warning("jira_attachment_blob_unavailable_refetching", issue_key=issue.key)
        elif revision > 1:  # manifests exist but none is readable: the same recovery
            _log.warning("jira_attachment_manifest_unreadable_refetching", issue_key=issue.key)
        return await self._ingest(issue, candidates, scope, revision)

    async def skipped(self, scope: ArtifactScope) -> tuple[AttachmentNote, ...]:
        """The skipped-attachment notes of this attempt's stored manifest (nothing downloaded or
        reloaded): what the delivered report must state. Empty before any collection."""
        stored, _ = await self._latest(scope)
        if stored is None:
            return ()
        return tuple(
            AttachmentNote(
                str(r["attachment_id"]), str(r["name"]), str(r["mime_type"]), str(r["reason"])
            )
            for r in _records(stored.get("skipped"))
        )

    async def record_rejected(self, scope: ArtifactScope, attachment_ids: Iterable[str]) -> None:
        """The model provider refused these attachments: move them from the manifest's stored
        files to its skipped notes (reason MODEL_REJECTED) in a new manifest, so the delivered
        report states it and a later phase of this attempt does not send them again."""
        ids = set(attachment_ids)
        stored, revision = await self._latest(scope)
        if stored is None or not ids:
            return
        kept = [r for r in _records(stored.get("stored")) if str(r["attachment_id"]) not in ids]
        moved = [r for r in _records(stored.get("stored")) if str(r["attachment_id"]) in ids]
        # copies of a refused file were "duplicate" of something the model never saw: they share
        # the refusal
        twins = {str(t) for r in moved for t in _list(r.get("also_attached_as"))}
        skipped = [
            {**s, "reason": MODEL_REJECTED} if str(s["attachment_id"]) in twins else s
            for s in _records(stored.get("skipped"))
        ] + [
            {"attachment_id": r["attachment_id"], "name": r["name"], "mime_type": r["mime_type"],
             "reason": MODEL_REJECTED}
            for r in moved
        ]  # fmt: skip
        await self._put_manifest(scope, str(stored.get("issue_key", "")), kept, skipped, revision)
        _log.warning("jira_attachments_rejected_by_model", attachment_ids=sorted(ids | twins))

    async def _put_manifest(
        self,
        scope: ArtifactScope,
        issue_key: str,
        stored: list[dict[str, object]],
        skipped: list[dict[str, object]],
        revision: int,
    ) -> None:
        manifest = {
            "version": MANIFEST_VERSION,
            # strictly increasing per attempt: the highest revision wins, whatever the clocks of
            # the workers that wrote the manifests say
            "revision": revision,
            "issue_key": issue_key,
            "stored": stored,
            "skipped": skipped,
        }
        await self._artifacts.put(
            scope, ArtifactKind.JIRA_ATTACHMENTS, json.dumps(manifest, sort_keys=True).encode()
        )

    async def _ingest(
        self,
        issue: JiraIssue,
        candidates: list[rules.Candidate],
        scope: ArtifactScope,
        revision: int = 1,
    ) -> AttachmentBundle:
        inputs: list[AttachmentInput] = []
        reasons: dict[str, str] = {}
        records: list[dict[str, object]] = []
        kept_by_digest: dict[str, dict[str, object]] = {}
        used = rules.Budget()
        downloads = 0
        # Duplicates cost a download before they can be recognised; this cap keeps a Story with
        # many copies of one file from causing unbounded downloads.
        max_downloads = 2 * self._limits.max_count
        unique = list({c.attachment_id: c for c in reversed(candidates)}.values())[::-1]
        for candidate in unique:  # Jira order (first listing of an id): earlier wins a budget
            reason = rules.check_metadata(candidate, self._limits) or rules.fits(
                candidate, self._limits, used
            )
            if reason is None and downloads >= max_downloads:
                reason = rules.Rejection.TOO_MANY
            if reason is not None:
                reasons[candidate.attachment_id] = reason.value
                continue
            downloads += 1
            try:
                content = await self._reader.get_attachment_content(
                    candidate.attachment_id, max_bytes=self._limits.max_bytes
                )
            except JiraIntegrationError as exc:
                if exc.retryable:
                    raise  # transient: the phase fails and the job retries
                reasons[candidate.attachment_id] = f"download_{exc.code}"
                continue
            problem = rules.check_content(candidate, content)
            if problem is not None:
                reasons[candidate.attachment_id] = problem.value
                continue
            # Dedupe on the original bytes only (never the filename or size), within this
            # attempt's scope; the kept record names every id that carried the same file.
            digest = rules.sha256(content)
            if digest in kept_by_digest:
                kept = kept_by_digest[digest]
                twins = kept["also_attached_as"]
                assert isinstance(twins, list)  # noqa: S101 - built below
                twins.append(candidate.attachment_id)
                reasons[candidate.attachment_id] = rules.Rejection.DUPLICATE.value
                _log.info(
                    "jira_attachment_duplicate",
                    attachment_id=candidate.attachment_id,
                    same_as=kept["attachment_id"],
                )
                continue
            tokens = rules.estimated_tokens(candidate.mime_type, content)
            over = rules.fits_context(tokens, self._limits, used)
            if over is not None:
                reasons[candidate.attachment_id] = rules.context_budget_reason(
                    candidate, content, tokens, self._limits, used
                )
                continue
            used = used.add(candidate, tokens)
            meta = await self._artifacts.put(scope, ArtifactKind.JIRA_ATTACHMENT, content)
            item = AttachmentInput(
                attachment_id=candidate.attachment_id,
                name=rules.safe_name(candidate.filename, candidate.attachment_id),
                mime_type=candidate.mime_type,
                size=len(content),
                sha256=digest,
                content=content,
            )
            inputs.append(item)
            record: dict[str, object] = {
                "attachment_id": item.attachment_id,
                "filename": candidate.filename,  # original name: metadata only
                "name": item.name,
                "mime_type": item.mime_type,
                "size": item.size,
                "sha256": digest,
                "artifact_id": meta.id,
                "also_attached_as": [],  # provenance: other Jira ids with the same bytes
            }
            kept_by_digest[digest] = record
            records.append(record)
        notes = tuple(
            _note(c, reasons[c.attachment_id]) for c in unique if c.attachment_id in reasons
        )
        skipped: list[dict[str, object]] = [
            {"attachment_id": n.attachment_id, "name": n.name, "mime_type": n.mime_type,
             "reason": n.reason}
            for n in notes
        ]  # fmt: skip
        await self._put_manifest(scope, issue.key, records, skipped, revision)
        _log.info(
            "jira_attachments_collected",
            issue_key=issue.key,
            stored=len(inputs),
            skipped=[(n.attachment_id, n.reason) for n in notes],
        )
        return AttachmentBundle(tuple(inputs), notes)

    async def _latest(self, scope: ArtifactScope) -> tuple[dict[str, object] | None, int]:
        """The current manifest of this attempt (highest revision, then newest) and the revision
        the next manifest must carry. A manifest that is missing, corrupt or not JSON is skipped
        (a storage outage still propagates); with none readable, collect() fetches again."""
        metas = [
            m for m in await self._artifacts.list(scope) if m.kind is ArtifactKind.JIRA_ATTACHMENTS
        ]
        readable: list[tuple[int, Any, str, dict[str, object]]] = []
        for meta in metas:
            try:
                data = json.loads(await self._artifacts.get(scope, meta.id))
            except (ArtifactNotFoundError, ArtifactIntegrityError, ValueError):
                continue
            if isinstance(data, dict):
                revision = data.get("revision")
                rank = revision if isinstance(revision, int) else 0
                readable.append((rank, meta.created_at, meta.id, data))
        top = max((r[0] for r in readable), default=0)
        next_revision = max(top, len(metas)) + 1
        if not readable:
            return None, next_revision
        return max(readable, key=lambda r: r[:3])[3], next_revision

    async def _reload(self, manifest: dict[str, object], scope: ArtifactScope) -> AttachmentBundle:
        """A later phase of the same attempt: the stored files, hash-checked, and the same notes.
        A blob that disagrees with its manifest record (hash or size) is treated like a missing
        or corrupt object: ArtifactIntegrityError, and collect() fetches the files again once."""
        inputs: list[AttachmentInput] = []
        notes: list[AttachmentNote] = []
        for record in _records(manifest.get("stored")):
            content = await self._artifacts.get(scope, str(record["artifact_id"]))
            name = str(record["name"])
            size = record.get("size")
            if rules.sha256(content) != record["sha256"] or (
                isinstance(size, int) and size != len(content)
            ):
                raise ArtifactIntegrityError
            inputs.append(
                AttachmentInput(
                    attachment_id=str(record["attachment_id"]),
                    name=name,
                    mime_type=str(record["mime_type"]),
                    size=len(content),
                    sha256=str(record["sha256"]),
                    content=content,
                )
            )
        for record in _records(manifest.get("skipped")):
            notes.append(
                AttachmentNote(str(record["attachment_id"]), str(record["name"]),
                               str(record["mime_type"]), str(record["reason"]))
            )  # fmt: skip
        return AttachmentBundle(tuple(inputs), tuple(notes))


def _list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _records(value: object) -> list[dict[str, object]]:
    return [r for r in value if isinstance(r, dict)] if isinstance(value, list) else []


def _note(candidate: rules.Candidate, reason: str) -> AttachmentNote:
    return AttachmentNote(
        attachment_id=candidate.attachment_id,
        name=rules.safe_name(candidate.filename, candidate.attachment_id),
        mime_type=candidate.mime_type,
        reason=reason,
    )
