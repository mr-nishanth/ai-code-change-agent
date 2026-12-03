"""Story attachments for the coding agent: select, download, validate and store, once per attempt.

The collector turns Jira attachment metadata into `AttachmentBundle`: the attachments the agent
may see (bytes plus safe metadata) and a note for every attachment it may not, with the exact
reason. Bytes come only from the authenticated Jira REST API by attachment id, and are stored as
attempt-scoped artifacts (S3) with a JSON manifest. The planning and implementation phases share
that manifest, so a file is downloaded once per attempt and read back (hash-checked) afterwards.

Failure policy (docs/S2137-MULTIMODAL-ATTACHMENTS.md):
- transient Jira errors (timeouts, 429, 5xx) and storage errors propagate: the phase fails and the
  job retries under its existing policy;
- permanent per-attachment problems (401/403/404, wrong type, signature, size, count) skip that
  attachment with a reason that the agent sees; nothing is pretended to be understood.
"""

import json
from dataclasses import dataclass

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
        stored = await self._stored(scope)
        if stored is not None:
            try:
                return await self._reload(stored, scope)
            except (ArtifactNotFoundError, ArtifactIntegrityError):
                # A stored blob is gone or corrupt: do not fail every retry forever. Fetch the
                # files again through the same authenticated, size-limited path; the new
                # manifest supersedes the broken one (the latest manifest wins).
                _log.warning("jira_attachment_blob_unavailable_refetching", issue_key=issue.key)
        return await self._ingest(issue, candidates, scope)

    async def skipped(self, scope: ArtifactScope) -> tuple[AttachmentNote, ...]:
        """The skipped-attachment notes of this attempt's stored manifest (nothing downloaded or
        reloaded): what the delivered report must state. Empty before any collection."""
        stored = await self._stored(scope)
        if stored is None:
            return ()
        return tuple(
            AttachmentNote(
                str(r["attachment_id"]), str(r["name"]), str(r["mime_type"]), str(r["reason"])
            )
            for r in _records(stored.get("skipped"))
        )

    async def _ingest(
        self, issue: JiraIssue, candidates: list[rules.Candidate], scope: ArtifactScope
    ) -> AttachmentBundle:
        chosen, rejected = rules.select(candidates, self._limits)
        inputs: list[AttachmentInput] = []
        reasons: dict[str, str] = {k: v.value for k, v in rejected.items()}
        records: list[dict[str, object]] = []
        seen: set[str] = set()
        for candidate in chosen:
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
            digest = rules.sha256(content)
            if digest in seen:  # the same bytes twice would waste the count and size budgets
                reasons[candidate.attachment_id] = rules.Rejection.DUPLICATE.value
                continue
            seen.add(digest)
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
            records.append(
                {
                    "attachment_id": item.attachment_id,
                    "filename": candidate.filename,  # original name: metadata only
                    "name": item.name,
                    "mime_type": item.mime_type,
                    "size": item.size,
                    "sha256": digest,
                    "artifact_id": meta.id,
                }
            )
        notes = tuple(
            _note(c, reasons[c.attachment_id]) for c in candidates if c.attachment_id in reasons
        )
        manifest = {
            "version": MANIFEST_VERSION,
            "issue_key": issue.key,
            "stored": records,
            "skipped": [
                {"attachment_id": n.attachment_id, "name": n.name, "mime_type": n.mime_type,
                 "reason": n.reason}
                for n in notes
            ],
        }  # fmt: skip
        await self._artifacts.put(
            scope, ArtifactKind.JIRA_ATTACHMENTS, json.dumps(manifest, sort_keys=True).encode()
        )
        _log.info(
            "jira_attachments_collected",
            issue_key=issue.key,
            stored=len(inputs),
            skipped=[(n.attachment_id, n.reason) for n in notes],
        )
        return AttachmentBundle(tuple(inputs), notes)

    async def _stored(self, scope: ArtifactScope) -> dict[str, object] | None:
        metas = [
            m for m in await self._artifacts.list(scope) if m.kind is ArtifactKind.JIRA_ATTACHMENTS
        ]
        if not metas:
            return None
        latest = max(metas, key=lambda m: m.created_at)
        data = json.loads(await self._artifacts.get(scope, latest.id))
        return data if isinstance(data, dict) else None

    async def _reload(self, manifest: dict[str, object], scope: ArtifactScope) -> AttachmentBundle:
        """A later phase of the same attempt: the stored files, hash-checked, and the same notes."""
        inputs: list[AttachmentInput] = []
        notes: list[AttachmentNote] = []
        for record in _records(manifest.get("stored")):
            content = await self._artifacts.get(scope, str(record["artifact_id"]))
            name = str(record["name"])
            if rules.sha256(content) != record["sha256"]:
                notes.append(
                    AttachmentNote(str(record["attachment_id"]), name, str(record["mime_type"]),
                                   "stored_hash_mismatch")
                )  # fmt: skip
                continue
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


def _records(value: object) -> list[dict[str, object]]:
    return [r for r in value if isinstance(r, dict)] if isinstance(value, list) else []


def _note(candidate: rules.Candidate, reason: str) -> AttachmentNote:
    return AttachmentNote(
        attachment_id=candidate.attachment_id,
        name=rules.safe_name(candidate.filename, candidate.attachment_id),
        mime_type=candidate.mime_type,
        reason=reason,
    )
