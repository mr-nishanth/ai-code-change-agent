"""The human-facing part of attachment and browser-evidence handling, built by the harness.

What the Story's attachments did not give the agent, and which browser screenshots were stored,
must reach the delivered report deterministically; the model is never relied on to mention them.
Pure and bounded: only safe names, fixed reason codes, artifact ids and hashes, never content,
page text or URL queries.
"""

import re
from collections.abc import Iterable

from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactMeta
from ai_code_change_agent.application.attachments.collector import AttachmentNote
from ai_code_change_agent.application.jira.comment_lines import safe_line

_MAX_ITEMS = 10
# Jira's declared type is untrusted text: only a plain type/subtype is shown (never a URL or query)
_MIME = re.compile(r"[a-z0-9][a-z0-9.+-]{0,39}/[a-z0-9][a-z0-9.+-]{0,59}")


def _shown_type(mime_type: str) -> str:
    return mime_type if _MIME.fullmatch(mime_type) else "other"


def attachment_report_section(
    notes: Iterable[AttachmentNote], artifacts: Iterable[ArtifactMeta]
) -> str:
    """Text lines for the delivered report: attachments that were skipped or failed (with their
    fixed reason), and the stored browser screenshots (artifact id and short SHA-256). Empty when
    there is nothing to say."""
    skipped = list(notes)
    shots = [a for a in artifacts if a.kind is ArtifactKind.BROWSER_SCREENSHOT]
    lines: list[str] = []
    if skipped:
        lines.append("Story attachments not used by the agent:")
        lines += [
            "- " + safe_line(f"{n.name} ({_shown_type(n.mime_type)}): {n.reason}", 200)
            for n in skipped[:_MAX_ITEMS]
        ]
        if len(skipped) > _MAX_ITEMS:
            lines.append(f"- and {len(skipped) - _MAX_ITEMS} more")
    if shots:
        lines.append("Browser screenshot evidence (stored attempt artifacts):")
        lines += [f"- {s.id} sha256 {s.sha256[:12]}" for s in shots[:_MAX_ITEMS]]
        if len(shots) > _MAX_ITEMS:
            lines.append(f"- and {len(shots) - _MAX_ITEMS} more")
    return "".join(f"{line}\n" for line in lines)
