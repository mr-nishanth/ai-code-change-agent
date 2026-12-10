"""Every api.github.com request of the worker goes through `GitHubRequestPolicy.send`.

One policy object per process (built in the composition root, shared by the live repository
check, the baseline reader and the publisher, which use the repository owner's fine-grained PAT)
applies:

* **Rate limits.** A 403 or 429 is a rate limit when GitHub says so: the primary limit
  (`x-ratelimit-remaining: 0`, reset at the epoch in `x-ratelimit-reset`), the secondary
  ("abuse") limit (a message that mentions a secondary rate limit or abuse detection, with or
  without `Retry-After`), or any 429. The wait is `Retry-After` (seconds or an HTTP date), else the
  reset time measured against the response's own `Date` (so a skewed local clock does not
  matter), else one minute for a secondary limit (GitHub's guidance). Malformed headers are
  ignored, never raised. Waits are capped at one hour (the primary window) and get random
  jitter, so the jobs that share the token do not come back in the same second.
* **No blocked worker slot.** A read whose wait is at most `inline_wait_cap_seconds` (setting
  ACCA_GITHUB_RATE_LIMIT_INLINE_WAIT_SECONDS, default 30 s) waits once, inline, and is sent
  again. A longer wait raises `GitHubRateLimitedError` with the delay: the caller maps it to its
  retryable code, so the job is rescheduled through the queue's retry path (visibility timeout and
  backoff) and the slot is free meanwhile. A write that was rate limited is never re-sent here:
  GitHub did not apply it, and the publisher's next run re-reads the remote state (branch, open
  pull request) before any write, so a retry never duplicates a pull request.
* **No thundering herd, per owner.** GitHub counts a rate limit per credential, and ACCA has one
  credential per repository owner (integrations/github/authentication.py). A rate-limited answer
  closes that credential's gate until the limit resets: every other request of this process with
  the same credential (any job) then waits inline (short) or is rescheduled at once (long),
  without spending a request GitHub would refuse anyway. Another owner's requests are not held.
  The gate is keyed by a one-way digest of the Authorization header, never by the token itself.
* **Transient errors.** Idempotent reads (GET) are retried a bounded number of times on a 500,
  502, 503 or 504 and on timeouts or transport failures (DNS, TLS, connection reset), with
  jittered backoff; then the caller's own retryable code applies. Writes are never retried here
  (their outcome is unknown; the publisher reconciles).
* **Request budget.** `request_budget(n)` bounds how many requests one job may send (setting
  ACCA_GITHUB_MAX_REQUESTS_PER_JOB): a multi-repository fan-out or a loop can never drain the
  token's hourly quota. Exceeding it raises `GitHubRequestBudgetError` (terminal).

Nothing here logs or returns a token, a header value or a response body.
"""

import asyncio
import contextlib
import contextvars
import hashlib
import json as jsonlib
import math
import random
import re
import time
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from ai_code_change_agent.core.logging import get_logger

API_BASE = "https://api.github.com"  # the only GitHub API host; never from a Story or a model
GITHUB_RATE_LIMITED = "github_rate_limited"
GITHUB_REQUEST_BUDGET_EXCEEDED = "github_request_budget_exceeded"
SECONDARY_DEFAULT_SECONDS = 60.0  # GitHub: wait at least one minute after a secondary limit
MAX_WAIT_SECONDS = 3600.0  # the primary limit's window; a longer wait means a skewed clock
MAX_JITTER_SECONDS = 15.0
READ_RETRY_DELAYS = (0.5, 1.5)  # bounded retries of an idempotent read (5xx, timeout, transport)
RETRYABLE_STATUSES = frozenset({500, 502, 503, 504})
_ASCII_INT = re.compile(r"[0-9]{1,12}")  # never str.isdigit(): it accepts "²"
_MAX_MESSAGE_BYTES = 64 * 1024
_SECONDARY_WORDS = (
    "secondary rate limit",
    "abuse detection",
    "abuse mechanism",
    "api rate limit exceeded",
)
_log = get_logger("github_http")

Sleep = Callable[[float], Awaitable[None]]


@dataclass(frozen=True)
class RateLimit:
    """How long GitHub asked us to wait (jitter included) and when the limit resets (UTC)."""

    wait_seconds: float
    reset_at: datetime
    secondary: bool


class GitHubRateLimitedError(Exception):
    """A rate limit whose wait is longer than the inline cap (or a rate-limited write). The
    message is the fixed code only."""

    def __init__(self, limit: RateLimit) -> None:
        super().__init__(GITHUB_RATE_LIMITED)
        self.code = GITHUB_RATE_LIMITED
        self.limit = limit
        self.retry_after_seconds = limit.wait_seconds
        self.reset_at = limit.reset_at


class GitHubRequestBudgetError(Exception):
    """The job sent as many GitHub requests as it may (ACCA_GITHUB_MAX_REQUESTS_PER_JOB)."""

    def __init__(self) -> None:
        super().__init__(GITHUB_REQUEST_BUDGET_EXCEEDED)
        self.code = GITHUB_REQUEST_BUDGET_EXCEEDED


# ---- parsing (pure; malformed values are ignored, never raised) ------------------------------
def _int_header(response: httpx.Response, name: str) -> int | None:
    value = response.headers.get(name, "").strip()
    return int(value) if _ASCII_INT.fullmatch(value) else None


def http_date_epoch(value: str | None) -> float | None:
    """An HTTP date as epoch seconds; None when absent or malformed."""
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError, OverflowError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    try:
        return parsed.timestamp()
    except (OverflowError, OSError, ValueError):
        return None


def response_message(response: httpx.Response) -> str:
    """The lower-cased `message` of a JSON error body; '' for HTML, truncated or other bodies."""
    try:
        raw = response.content
    except httpx.ResponseNotRead:
        return ""
    if not raw or len(raw) > _MAX_MESSAGE_BYTES:
        return ""
    try:
        body = jsonlib.loads(raw)
    except (ValueError, UnicodeDecodeError):
        return ""
    message = body.get("message") if isinstance(body, dict) else None
    return message.lower() if isinstance(message, str) else ""


def classify(
    response: httpx.Response, *, now: float, rand: Callable[[], float] = random.random
) -> RateLimit | None:
    """The rate limit a response reports, or None. `now`: the local wall clock (epoch seconds),
    used only when the response carries no usable `Date`."""
    status = response.status_code
    if status not in (403, 429):
        return None
    remaining = _int_header(response, "x-ratelimit-remaining")
    retry_after_raw = response.headers.get("retry-after", "").strip()
    message = response_message(response)
    secondary = any(word in message for word in _SECONDARY_WORDS)
    primary = remaining == 0
    server_now = http_date_epoch(response.headers.get("date"))
    reference = server_now if server_now is not None else now
    wait: float | None = None
    reset_epoch: float | None = None
    if _ASCII_INT.fullmatch(retry_after_raw):
        wait = float(int(retry_after_raw))
    elif (when := http_date_epoch(retry_after_raw)) is not None:
        wait = when - reference
    if not (status == 429 or primary or secondary or wait is not None):
        return None  # a plain 403 (garbage Retry-After included): access, permission or SSO
    reset = _int_header(response, "x-ratelimit-reset")
    if wait is None and primary and reset is not None:
        wait = reset - reference
        reset_epoch = float(reset)
    if wait is None:
        wait = SECONDARY_DEFAULT_SECONDS
    wait = min(max(math.ceil(wait), 1.0), MAX_WAIT_SECONDS)
    jitter = rand() * min(MAX_JITTER_SECONDS, max(1.0, wait * 0.1))
    if reset_epoch is None or not now - 60 <= reset_epoch <= now + MAX_WAIT_SECONDS + 60:
        reset_epoch = now + wait  # the local estimate when GitHub gave none (or a skewed one)
    return RateLimit(
        wait_seconds=round(wait + jitter, 3),
        reset_at=datetime.fromtimestamp(reset_epoch, UTC),
        secondary=secondary and not primary,
    )


# ---- per-job request budget ------------------------------------------------------------------
class _Budget:
    __slots__ = ("grants", "left")

    def __init__(self, limit: int) -> None:
        self.left = limit
        # per job (one intake = one preflight): each owner's granted repository ids, read once
        self.grants: dict[str, frozenset[int]] = {}

    def spend(self) -> None:
        if self.left <= 0:
            raise GitHubRequestBudgetError
        self.left -= 1


_BUDGET: contextvars.ContextVar[_Budget | None] = contextvars.ContextVar(
    "github_request_budget", default=None
)


@contextlib.contextmanager
def request_budget(limit: int) -> Iterator[None]:
    """Every GitHub request sent inside this block (and in tasks it starts) counts against
    `limit`. Nested blocks keep the outer budget (one job, one budget)."""
    if _BUDGET.get() is not None:
        yield
        return
    token = _BUDGET.set(_Budget(limit))
    try:
        yield
    finally:
        _BUDGET.reset(token)


def job_grants() -> dict[str, frozenset[int]] | None:
    """The current job's cache of granted repository ids per owner (None outside a job)."""
    budget = _BUDGET.get()
    return None if budget is None else budget.grants


def requests_left() -> int | None:
    budget = _BUDGET.get()
    return None if budget is None else budget.left


# ---- the policy --------------------------------------------------------------------------------
def gate_key(headers: dict[str, str]) -> str:
    """The rate-limit gate of one credential: a one-way digest of its Authorization header (one
    credential per owner), '' for an unauthenticated request. Never the token itself."""
    value = headers.get("Authorization", "")
    return hashlib.sha256(value.encode()).hexdigest()[:32] if value else ""


class GitHubRequestPolicy:
    """Shared by every GitHub client of one process (see the module docstring)."""

    def __init__(
        self,
        *,
        inline_wait_cap_seconds: float = 30.0,
        read_retry_delays: tuple[float, ...] = READ_RETRY_DELAYS,
        sleep: Sleep = asyncio.sleep,
        clock: Callable[[], float] = time.time,
        rand: Callable[[], float] = random.random,
    ) -> None:
        self._cap = max(0.0, inline_wait_cap_seconds)
        self._delays = tuple(read_retry_delays)
        self._sleep = sleep
        self._clock = clock
        self._rand = rand
        # per credential (digest of the Authorization header): the latest limit and the wall-clock
        # epoch until which no request is sent with that credential
        self._gates: dict[str, tuple[float, RateLimit]] = {}

    @property
    def inline_wait_cap_seconds(self) -> float:
        return self._cap

    def _note(self, key: str, limit: RateLimit) -> None:
        until = self._clock() + limit.wait_seconds
        current = self._gates.get(key)
        if current is None or until > current[0]:
            self._gates[key] = (until, limit)

    def _gated(self, key: str) -> RateLimit | None:
        """The limit still in force for this credential, with fresh jitter, or None."""
        found = self._gates.get(key)
        if found is None:
            return None
        left = found[0] - self._clock()
        if left <= 0:
            del self._gates[key]
            return None
        jitter = self._rand() * min(MAX_JITTER_SECONDS, max(1.0, left * 0.1))
        return RateLimit(round(left + jitter, 3), found[1].reset_at, found[1].secondary)

    async def _backoff(self, retry: int) -> None:
        base = self._delays[retry]
        await self._sleep(round(base * (0.5 + self._rand()), 3))  # jittered: 0.5x to 1.5x

    async def send(
        self,
        client: httpx.AsyncClient,
        method: str,
        url: str,
        *,
        headers: dict[str, str],
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> httpx.Response:
        """Send one request under the policy. Returns any non-rate-limited response (the caller
        maps statuses); raises GitHubRateLimitedError, GitHubRequestBudgetError, or the httpx
        error of a write (or of a read whose retries ran out)."""
        idempotent = method == "GET"
        key = gate_key(headers)
        waited = False
        retry = 0
        while True:
            if (gate := self._gated(key)) is not None:
                if waited or gate.wait_seconds > self._cap:
                    raise GitHubRateLimitedError(gate)  # nothing is sent into a known limit
                await self._sleep(gate.wait_seconds)
                waited = True
                continue
            budget = _BUDGET.get()
            if budget is not None:
                budget.spend()
            try:
                response = await client.request(
                    method, url, headers=headers, json=json, params=params
                )
            except httpx.HTTPError:
                if idempotent and retry < len(self._delays):
                    await self._backoff(retry)
                    retry += 1
                    continue
                raise
            limit = classify(response, now=self._clock(), rand=self._rand)
            if limit is not None:
                self._note(key, limit)
                _log.warning(
                    "github_rate_limited",
                    status=response.status_code,
                    secondary=limit.secondary,
                    wait_seconds=limit.wait_seconds,
                    reset_at=limit.reset_at.isoformat(timespec="seconds"),
                    write=not idempotent,
                )
                if idempotent and not waited and limit.wait_seconds <= self._cap:
                    await self._sleep(limit.wait_seconds)
                    waited = True
                    continue
                raise GitHubRateLimitedError(limit)
            if (
                idempotent
                and response.status_code in RETRYABLE_STATUSES
                and retry < len(self._delays)
            ):
                await self._backoff(retry)
                retry += 1
                continue
            return response
