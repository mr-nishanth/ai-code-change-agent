"""Worker-side adapter: BrowserSession -> the application's BrowserPort/BrowserProvider (S2138)."""

import dataclasses
import re
import uuid
from collections import OrderedDict
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager
from typing import Any

from ai_code_change_agent.application.artifacts.ports import ScopedArtifacts
from ai_code_change_agent.application.browser.credentials import CredentialError, CredentialStore
from ai_code_change_agent.application.browser.evidence import (
    BrowserEvidenceContext,
    BrowserEvidenceSink,
    EvidenceStoreError,
    ScreenshotInvalidError,
    safe_page_url,
    safe_title,
    validate_screenshot_b64,
)
from ai_code_change_agent.application.browser.ports import BrowserPort, BrowserToolError
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.domain.browser.destinations import REFUSAL_CODES, DestinationPolicy
from ai_code_change_agent.domain.browser.targets import normalize_url
from ai_code_change_agent.execution.browser import protocol
from ai_code_change_agent.execution.browser.runner import secret_variants
from ai_code_change_agent.execution.browser.session import (
    BrowserCommandError,
    BrowserLimits,
    BrowserSession,
    BrowserSessionError,
)
from ai_code_change_agent.execution.docker.process import ProcessRunner

_MAX_MESSAGE = 300
_log = get_logger("browser_adapter")
MAX_FAILED_LOGINS_PER_ATTEMPT = 2
# refusals the runner gives BEFORE anything is typed: they cannot lock an account, so not counted
_NOT_TYPED = frozenset(
    {
        "login_host_mismatch", "login_insecure", "login_form_not_found", "login_form_untrusted",
        "invalid_arguments", "credential_unavailable",
    }
)  # fmt: skip


class LoginAttempts:
    """Failed logins per workflow ATTEMPT, across all its phase runs (each has a fresh session and a
    fresh tool budget) in this worker process, so a wrong or locked account is not retried phase
    after phase. In memory and bounded (the oldest attempts are forgotten first); a restarted
    worker starts again from zero. A login counts as failed unless the runner says logged_in, which
    is a heuristic (bound origin, no HTTP error status, no visible password field): a second-factor
    page without a password field releases the count like a success."""

    def __init__(self, limit: int = MAX_FAILED_LOGINS_PER_ATTEMPT, size: int = 1024) -> None:
        self._limit, self._size = limit, size
        self._counts: OrderedDict[uuid.UUID, int] = OrderedDict()

    def reserve(self, attempt: uuid.UUID) -> bool:
        """Count one more login for this attempt, if it has any left (before the request, so two
        concurrent phase runs cannot both take the last one)."""
        used = self._counts.get(attempt, 0)
        if used >= self._limit:
            return False
        self._counts[attempt] = used + 1
        self._counts.move_to_end(attempt)
        while len(self._counts) > self._size:
            self._counts.popitem(last=False)
        return True

    def release(self, attempt: uuid.UUID) -> None:
        """The login succeeded, or was refused before anything was typed: it does not count."""
        if self._counts.get(attempt, 0) > 0:
            self._counts[attempt] -= 1

    def used(self, attempt: uuid.UUID) -> int:
        return self._counts.get(attempt, 0)


def _origin(url: str) -> tuple[str, str, int] | None:
    parsed = normalize_url(url)
    return None if isinstance(parsed, str) else (parsed.scheme, parsed.host, parsed.port)


class SessionPort:
    """Translates session errors into fixed codes; closed once the phase is over. It is the only
    holder of credential values (inside `login`) and of the artifact sink."""

    def __init__(
        self,
        session: BrowserSession,
        *,
        credentials: CredentialStore | None = None,
        sink: BrowserEvidenceSink | None = None,
        screenshot_max_bytes: int = protocol.MAX_SCREENSHOT_BYTES,
        screenshots_enabled: bool = True,
        login_attempts: LoginAttempts | None = None,
        attempt_id: uuid.UUID | None = None,
    ) -> None:
        self._session: BrowserSession | None = session
        self._login_attempts = login_attempts if attempt_id is not None else None
        self._attempt_id = attempt_id
        self._credentials = credentials
        self._sink = sink
        self._max_bytes = screenshot_max_bytes
        self._screenshots_enabled = screenshots_enabled

    def close(self) -> None:
        self._session = None

    async def call(self, cmd: str, **args: Any) -> dict[str, Any]:
        if cmd == "login":  # only login() below may send credentials
            raise BrowserToolError("invalid_command")
        return await self._request(cmd, **args)

    async def _request(self, cmd: str, _scrub: tuple[str, ...] = (), **args: Any) -> dict[str, Any]:
        session = self._session
        if session is None:
            raise BrowserToolError("session_closed")
        try:
            return await session.request(cmd, **args)
        except BrowserCommandError as exc:
            text = exc.message
            # first, on the raw text (collapsing or cutting could hide a value); all values at
            # once, so one that is part of another cannot leave the rest of it behind; every
            # encoded form too (percent, JSON, HTML), not only the value as typed
            text = protocol.redact(text, [v for s in _scrub for v in secret_variants(s)])
            if exc.code == "destination_denied":  # only the policy's own code reaches the model
                code = next((w for w in re.findall(r"[a-z_]+", text) if w in REFUSAL_CODES), "")
                raise BrowserToolError(exc.code, code) from None
            raise BrowserToolError(exc.code, " ".join(text.split())[:_MAX_MESSAGE]) from None
        except BrowserSessionError as exc:
            raise BrowserToolError("browser_unavailable", exc.code) from None

    async def login(self, credential: str) -> dict[str, Any]:
        """The credential is resolved for the host of the page that is open RIGHT NOW (read from
        the runner), and the runner checks that host again before it types anything."""
        page = normalize_url(str((await self._request("info")).get("url", "")))
        if isinstance(page, str):
            raise BrowserToolError("login_host_mismatch")
        try:
            if self._credentials is None:
                raise CredentialError("credential_unavailable")
            secret = self._credentials.resolve(credential, page.host, page.port)
        except CredentialError:
            raise BrowserToolError("credential_unavailable") from None
        ledger, attempt = self._login_attempts, self._attempt_id
        if ledger is not None and attempt is not None and not ledger.reserve(attempt):
            _log.warning("browser_login_attempts_exhausted", attempt_id=str(attempt))
            raise BrowserToolError("login_attempts_exhausted")
        counted = True
        try:
            result = await self._request(
                "login",
                _scrub=(secret.password, secret.username),  # whatever the runner says, no value
                host=page.host,
                port=page.port,
                timeout_ms=protocol.DEFAULT_LOGIN_TIMEOUT_MS,
                username=secret.username,
                password=secret.password,
                allow_http=secret.allow_http,
            )
        except BrowserToolError as exc:
            counted = exc.code not in _NOT_TYPED
            raise
        else:
            counted = not result.get("logged_in")
        finally:
            if not counted and ledger is not None and attempt is not None:
                ledger.release(attempt)
        return {"logged_in": bool(result.get("logged_in")), "host_ok": bool(result.get("host_ok"))}

    async def capture(self, label: str) -> dict[str, Any]:
        if not self._screenshots_enabled:
            raise BrowserToolError("screenshots_disabled")
        before = _origin(str((await self._request("info")).get("url", "")))
        raw = await self._request("screenshot", full_page=False)
        try:
            shot = validate_screenshot_b64(str(raw.get("base64", "")), max_bytes=self._max_bytes)
        except ScreenshotInvalidError as exc:
            raise BrowserToolError("screenshot_invalid", exc.code) from None
        page = await self._request("info")
        url, host = safe_page_url(str(page.get("url", "")))
        if not host or _origin(str(page.get("url", ""))) != before:  # it moved: not evidence
            raise BrowserToolError("page_changed")
        out: dict[str, Any] = {
            "png_b64": str(raw["base64"]),
            "mime_type": shot.mime_type,
            "sha256": shot.sha256,
            "saved": False,
            "reason": "no_evidence_store" if self._sink is None else None,
            "artifact_id": None,
            "index": 0,
            "deduplicated": False,
            "host": host,
        }
        if self._sink is not None:
            try:
                stored = await self._sink.store(
                    shot, label=label, url=url, title=safe_title(str(page.get("title", "")))
                )
            except EvidenceStoreError as exc:
                _log.warning("browser_evidence_not_saved", code=exc.code)
                out["reason"] = exc.code
            else:
                out.update(
                    saved=True,
                    reason=None,
                    artifact_id=stored.evidence_artifact_id,
                    index=stored.index,
                    deduplicated=stored.deduplicated,
                )
        return out


class DockerBrowserProvider:
    """Each open() creates one new session (network, proxy, browser) and removes it on exit."""

    def __init__(
        self,
        *,
        runner: ProcessRunner,
        image: str,
        limits: BrowserLimits,
        policy: DestinationPolicy,
        ignore_hosts: frozenset[str] = frozenset(),
        ignore_https_errors: bool = False,
        deny_hosts: tuple[str, ...] = (),
        deny_ports: tuple[int, ...] = (),
        deny_ips: tuple[str, ...] = (),
        deny_cidrs: tuple[str, ...] = (),
        deny_private: bool = False,
        allow_cidrs: tuple[str, ...] = (),
        credentials: CredentialStore | None = None,
        artifacts: ScopedArtifacts | None = None,
        screenshots_enabled: bool = True,
        screenshot_max_bytes: int = protocol.MAX_SCREENSHOT_BYTES,
        max_screenshots: int = 10,
    ) -> None:
        self._runner, self._image, self._limits = runner, image, limits
        self._ignore_https_errors = ignore_https_errors
        self._deny_hosts, self._deny_ports = deny_hosts, deny_ports
        self._deny_ips, self._deny_cidrs = deny_ips, deny_cidrs
        self._deny_private, self._allow_cidrs = deny_private, allow_cidrs
        self._credentials, self._artifacts = credentials, artifacts
        self._screenshots_enabled = screenshots_enabled
        self._screenshot_max_bytes, self._max_screenshots = screenshot_max_bytes, max_screenshots
        self.policy = policy
        self.ignore_hosts = ignore_hosts
        self.login_attempts = LoginAttempts()  # failed logins per attempt, over its phase runs

    def credential_refs(self, hosts: Iterable[str]) -> tuple[str, ...]:
        return self._credentials.refs_for_hosts(hosts) if self._credentials else ()

    @asynccontextmanager
    async def open(
        self, evidence: BrowserEvidenceContext | None = None
    ) -> AsyncIterator[BrowserPort]:
        async with BrowserSession.open(
            runner=self._runner,
            image=self._image,
            limits=self._limits,
            ignore_https_errors=self._ignore_https_errors,
            deny_hosts=self._deny_hosts,
            deny_ports=self._deny_ports,
            deny_ips=self._deny_ips,
            deny_cidrs=self._deny_cidrs,
            deny_private=self._deny_private,
            allow_cidrs=self._allow_cidrs,
        ) as session:
            sink = None
            if evidence is not None and self._artifacts is not None and self._screenshots_enabled:
                sink = BrowserEvidenceSink(
                    self._artifacts,
                    dataclasses.replace(evidence, session_id=session.id),
                    max_screenshots=self._max_screenshots,
                )
            port = SessionPort(
                session,
                credentials=self._credentials,
                sink=sink,
                screenshot_max_bytes=self._screenshot_max_bytes,
                screenshots_enabled=self._screenshots_enabled,
                login_attempts=self.login_attempts,
                attempt_id=evidence.scope.attempt_id if evidence is not None else None,
            )
            try:
                yield port
            finally:
                port.close()
