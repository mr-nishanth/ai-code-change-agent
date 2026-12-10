"""The browser capability the agent receives (S2138). The worker owns the session; the agent only
sees this port, never Docker, a process, a network client or a credential.

One port instance is one disposable session for one agent phase: after the provider's context
exits every call fails with `session_closed`.
"""

from collections.abc import Iterable, Sequence
from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol

from ai_code_change_agent.application.browser.evidence import BrowserEvidenceContext
from ai_code_change_agent.domain.browser.destinations import DestinationPolicy


class BrowserToolError(Exception):
    """A browser command failed. `code` is a fixed, model-safe code (never a stack trace);
    `message` is a short bounded reason (for a refused page: the policy's reason)."""

    def __init__(self, code: str, message: str = "") -> None:
        self.code = code
        self.message = message
        super().__init__(code)


class BrowserPort(Protocol):
    """One runner command (see execution/browser/protocol.py) and its result, plus the two
    operations that need the worker's trusted side."""

    async def call(self, cmd: str, **args: Any) -> dict[str, Any]: ...

    async def login(self, credential: str) -> dict[str, Any]:
        """Log in with the credential REFERENCE on the page that is open, if that reference is
        bound to that page's host. Returns {logged_in, host_ok}; never a credential value."""
        ...

    async def capture(self, label: str) -> dict[str, Any]:
        """Screenshot of the current page, validated and (when an evidence sink is configured)
        stored as an artifact. Returns {png_b64, mime_type, sha256, saved, reason, artifact_id,
        index, deduplicated, host}."""
        ...


class BrowserProvider(Protocol):
    """Opens a fresh disposable browser session; the context exit removes everything. `targets`
    are the job's own URLs: the only private destinations the session may reach."""

    policy: DestinationPolicy  # the hard-deny rules a Story's URLs are checked against
    ignore_hosts: frozenset[str]  # hosts that are never application targets (the Jira site)

    def open(
        self, evidence: BrowserEvidenceContext | None = None, *, targets: Sequence[str] = ()
    ) -> AbstractAsyncContextManager[BrowserPort]: ...

    def credential_refs(self, hosts: Iterable[str]) -> tuple[str, ...]:
        """Credential reference names usable on these hosts (names only)."""
        ...
