"""JSON-lines browser runner, started inside the browser container (S2138).

Design: docs/S2138-DYNAMIC-BROWSER-ARCHITECTURE.md. Wire contract: protocol.py (mounted beside this
file; this module must not redefine any of it).

    python3 /runner/runner.py --proxy http://HOST:3128 [--ignore-https-errors]

Standalone on purpose: standard library plus Playwright only, so it runs from a read-only mount in
the image. Playwright is imported at run time because the host does not have it.

Two halves, so the protocol can be tested without a browser:
- serve() is the pure request loop: framing, validation, size bounds and error mapping;
- PlaywrightDriver does the browsing. Every command acts on ONE page of ONE fresh context.

Privacy: stdout carries protocol lines only. Diagnostics go to stderr and name commands and error
codes, never page text, typed text or select values (the worker may log stderr).
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import contextlib
import dataclasses
import html
import importlib
import importlib.metadata
import ipaddress
import itertools
import json
import re
import signal
import sys
import time
from collections.abc import Awaitable, Callable, Iterator
from typing import Any, Protocol
from urllib.parse import quote, quote_plus, unquote, unquote_plus, urlsplit

try:
    from ai_code_change_agent.execution.browser import protocol
except ImportError:  # standalone in the browser container: protocol.py is mounted beside this file
    import protocol  # type: ignore[import-not-found,no-redef]

Result = dict[str, Any]
Write = Callable[[bytes], None]
_READ_CHUNK = 65_536
_MAX_URL_CHARS = 8_192
_WHEEL_STEP = int(protocol.VIEWPORT[1] * 0.8)
_E = protocol.ErrorCode
_VALID_HOST = re.compile(r"[a-z0-9.:\[\]_-]{1,255}")  # the worker sends the canonical host
# A credential shorter than this is refused (the worker's loader refuses it too): every value
# that is typed must also be scrubbable from page text without mangling it.
_SECRET_MIN = protocol.MIN_CREDENTIAL_CHARS
# Text is scrubbed BEFORE it is cut to its limit (a cut could split a credential and let a prefix
# through), so this much more than the limit is kept until the scrub has run.
_SCRUB_SLACK = protocol.MAX_CREDENTIAL_CHARS

# command -> (required arguments, optional arguments)
_ARGS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "ping": (frozenset(), frozenset()),
    "open": (frozenset({"url"}), frozenset({"timeout_ms"})),
    "info": (frozenset(), frozenset()),
    "snapshot": (frozenset(), frozenset()),
    "click": (frozenset({"role", "name"}), frozenset({"timeout_ms"})),
    "fill": (frozenset({"label", "text"}), frozenset({"timeout_ms"})),
    "select": (frozenset({"label", "value"}), frozenset({"timeout_ms"})),
    "scroll": (frozenset({"direction"}), frozenset()),
    "screenshot": (frozenset(), frozenset({"full_page"})),
    "console": (frozenset(), frozenset()),
    "login": (
        frozenset({"host", "port", "username", "password"}),
        frozenset({"timeout_ms", "allow_http"}),
    ),
    "close": (frozenset(), frozenset()),
}
_EMPTY_STRING_OK = frozenset({"name", "text", "value"})


class RunnerError(Exception):
    """A failure the driver maps to a protocol error code; the message is sent to the model."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class BrowserDriver(Protocol):
    """What serve() needs from a browser. Timeouts arrive already defaulted and clamped."""

    async def open(self, url: str, timeout_ms: int) -> Result: ...
    async def info(self) -> Result: ...
    async def snapshot(self) -> Result: ...
    async def click(self, role: str, name: str, timeout_ms: int) -> Result: ...
    async def fill(self, label: str, text: str, timeout_ms: int) -> Result: ...
    async def select(self, label: str, value: str, timeout_ms: int) -> Result: ...
    async def scroll(self, direction: str) -> Result: ...
    async def screenshot(self, full_page: bool) -> Result: ...
    async def console(self) -> Result: ...
    async def login(
        self, host: str, port: int, username: str, password: str, allow_http: bool, timeout_ms: int
    ) -> Result: ...
    async def close(self) -> None: ...


def log(*parts: object) -> None:
    """Diagnostics to stderr. Callers pass codes and command names only."""
    print("browser-runner", *parts, file=sys.stderr, flush=True)


def _line(payload: dict[str, Any]) -> bytes:
    # ensure_ascii keeps every line a single physical line whatever the page contained.
    return (json.dumps(payload, separators=(",", ":")) + "\n").encode("ascii")


def _error(request_id: Any, code: str, message: str) -> dict[str, Any]:
    return {"id": request_id, "ok": False, "error": {"code": code, "message": message}}


def _valid_id(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, str) and 0 < len(value) <= protocol.MAX_ID_CHARS


def _parse_args(cmd: str, args: dict[str, Any]) -> dict[str, Any]:
    """Check argument names and types, and apply default/clamped timeouts."""
    required, optional = _ARGS[cmd]
    missing = required - args.keys()
    unknown = args.keys() - required - optional
    if missing or unknown:
        raise RunnerError(_E.INVALID_ARGUMENTS, f"{cmd}: bad argument names")
    checked: dict[str, Any] = {}
    for key, value in args.items():
        if key == "timeout_ms":
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise RunnerError(_E.INVALID_ARGUMENTS, "timeout_ms must be a positive integer")
        elif key == "port":
            if isinstance(value, bool) or not isinstance(value, int) or not 0 < value < 65536:
                raise RunnerError(_E.INVALID_ARGUMENTS, "port must be from 1 to 65535")
        elif key in ("full_page", "allow_http"):
            if not isinstance(value, bool):
                raise RunnerError(_E.INVALID_ARGUMENTS, f"{key} must be a boolean")
        elif not isinstance(value, str) or (not value and key not in _EMPTY_STRING_OK):
            raise RunnerError(_E.INVALID_ARGUMENTS, f"{key} must be a non-empty string")
        checked[key] = value
    default = (
        protocol.DEFAULT_NAVIGATION_TIMEOUT_MS
        if cmd == "open"
        else protocol.DEFAULT_LOGIN_TIMEOUT_MS
        if cmd == "login"
        else protocol.DEFAULT_ACTION_TIMEOUT_MS
    )
    if "timeout_ms" in required | optional:
        checked["timeout_ms"] = min(checked.get("timeout_ms", default), protocol.MAX_TIMEOUT_MS)
    return checked


async def _dispatch(driver: BrowserDriver, cmd: str, args: dict[str, Any]) -> Result:
    a = _parse_args(cmd, args)
    if cmd == "ping":
        return {}
    if cmd == "open":
        try:
            scheme = urlsplit(a["url"]).scheme.lower()
        except ValueError:
            raise RunnerError(_E.INVALID_ARGUMENTS, "url is not valid") from None
        if scheme not in protocol.ALLOWED_NAVIGATION_SCHEMES:
            raise RunnerError(_E.SCHEME_NOT_ALLOWED, "only http and https URLs can be opened")
        return await driver.open(a["url"], a["timeout_ms"])
    if cmd == "info":
        return await driver.info()
    if cmd == "snapshot":
        return await driver.snapshot()
    if cmd == "click":
        return await driver.click(a["role"], a["name"], a["timeout_ms"])
    if cmd == "fill":
        return await driver.fill(a["label"], a["text"], a["timeout_ms"])
    if cmd == "select":
        return await driver.select(a["label"], a["value"], a["timeout_ms"])
    if cmd == "scroll":
        if a["direction"] not in protocol.SCROLL_DIRECTIONS:
            raise RunnerError(_E.INVALID_ARGUMENTS, "direction must be up, down, top or bottom")
        return await driver.scroll(a["direction"])
    if cmd == "screenshot":
        return await driver.screenshot(a.get("full_page", False))
    if cmd == "console":
        return await driver.console()
    if cmd == "login":
        for key in ("username", "password"):
            if len(a[key]) > protocol.MAX_CREDENTIAL_CHARS:
                raise RunnerError(_E.INVALID_ARGUMENTS, f"{key} is too long")
            if len(a[key]) < _SECRET_MIN:  # it could not be scrubbed from page text
                raise RunnerError(_E.INVALID_ARGUMENTS, f"{key} is too short")
        if not _VALID_HOST.fullmatch(a["host"]):
            raise RunnerError(_E.INVALID_ARGUMENTS, "host is not valid")
        return await driver.login(
            a["host"],
            a["port"],
            a["username"],
            a["password"],
            a.get("allow_http", False),
            a["timeout_ms"],
        )
    await driver.close()  # cmd == "close"; the caller ends the loop
    return {}


async def _handle(driver: BrowserDriver, raw: bytes) -> tuple[dict[str, Any], bool]:
    """Answer one request line. Returns the response and whether the loop must end."""
    try:
        request = json.loads(raw)
    except (ValueError, RecursionError):  # includes bad UTF-8
        return _error(None, _E.INVALID_JSON, "request is not valid JSON"), False
    request_id = request.get("id") if isinstance(request, dict) else None
    if not _valid_id(request_id):
        return _error(
            None, _E.INVALID_REQUEST, "id must be an integer or a string of 1-64 chars"
        ), False
    cmd = request.get("cmd")
    args = request.get("args", {})
    if (
        not isinstance(cmd, str)
        or not isinstance(args, dict)
        or request.keys() - {"id", "cmd", "args"}
    ):
        return _error(request_id, _E.INVALID_REQUEST, "expected {id, cmd, args}"), False
    if cmd not in protocol.COMMANDS:
        return _error(request_id, _E.UNKNOWN_COMMAND, "unknown command"), False
    try:
        result = await _dispatch(driver, cmd, args)
    except RunnerError as exc:
        log(cmd, "error", exc.code)
        return _error(request_id, exc.code, exc.message), cmd == "close"
    except Exception as exc:  # a driver bug must not kill the session; its text may hold page data
        log(cmd, "error", _E.INTERNAL_ERROR, type(exc).__name__)
        return _error(request_id, _E.INTERNAL_ERROR, "internal error"), False
    return {"id": request_id, "ok": True, "result": result}, cmd == "close"


def _send(write: Write, response: dict[str, Any]) -> None:
    data = _line(response)
    if len(data) > protocol.MAX_RESPONSE_BYTES:
        data = _line(_error(response.get("id"), _E.RESPONSE_TOO_LARGE, "response is too large"))
    write(data)


async def serve(reader: asyncio.StreamReader, write: Write, driver: BrowserDriver) -> None:
    """Answer requests until `close` or EOF. Never reads more than one bounded line into memory."""
    buffer = bytearray()
    discarding = False  # inside an oversized line: drop bytes up to its newline
    while chunk := await reader.read(_READ_CHUNK):
        buffer += chunk
        while (end := buffer.find(b"\n")) >= 0:
            raw = bytes(buffer[:end])
            del buffer[: end + 1]
            if discarding:
                discarding = False
                continue
            if len(raw) > protocol.MAX_REQUEST_BYTES:
                _send(write, _error(None, _E.REQUEST_TOO_LARGE, "request is too large"))
                continue
            if not raw.strip():
                continue
            response, done = await _handle(driver, raw)
            _send(write, response)
            if done:
                return
        if discarding:
            buffer.clear()
        elif len(buffer) > protocol.MAX_REQUEST_BYTES:
            discarding = True
            buffer.clear()
            _send(write, _error(None, _E.REQUEST_TOO_LARGE, "request is too large"))
    # EOF: the worker went away. A final unterminated request is dropped on purpose.
    await driver.close()


# One call in the page: the form that owns the password field and every control that can submit it,
# each with the URL, method and target it would REALLY use (control attributes override the form).
_FORM_TARGETS_JS = """el => {
  const f = el.form;
  if (!f || f !== el.closest('form')) return {ok: false};
  // f.elements leaves out image buttons, so ask the document for every candidate and keep the
  // ones this form owns
  const controls = [...document.querySelectorAll('button, input')].filter(c =>
    c.form === f &&
    ((c.tagName === 'BUTTON' && c.type === 'submit') ||
     (c.tagName === 'INPUT' && (c.type === 'submit' || c.type === 'image'))));
  const own = {action: f.action, method: f.method || 'get', target: f.target || ''};
  // the IDL getters return the PAGE url (formAction) or a default when the attribute is absent:
  // only a control that has the attribute overrides the form
  const subs = controls.map(c => ({
    action: c.hasAttribute('formaction') ? c.formAction : f.action,
    method: c.hasAttribute('formmethod') ? c.formMethod : (f.method || 'get'),
    target: c.hasAttribute('formtarget') ? c.formTarget : (f.target || ''),
  }));
  return {ok: true, action: f.action, submits: subs.length ? subs : [own]};
}"""
# a navigation to a path like these changes state on a badly built site: refused even by GET
_STATE_CHANGING_PATH = re.compile(
    r"(?i)(?:log|sign)[\s_-]?(?:out|off)|(?<![a-z0-9])end[\s_-]?session|delet|remov|destroy|"
    r"unsubscrib|deactivat|terminat|revok|purg|cancel|disable|disconnect"
)
# The same words, as whole words of a query parameter's NAME (?delete=1, ?logout) or of the VALUE
# of a parameter that names an action (?action=remove, ?do=logout, ?op=cancel). A query word
# elsewhere (?q=delete+account, ?include_disabled=1) is not judged: a search must stay possible.
_STATE_CHANGING_WORDS = frozenset(
    {
        "logout", "logoff", "signout", "signoff", "endsession", "delete", "remove", "destroy",
        "unsubscribe",
        "deactivate", "terminate", "revoke", "purge", "cancel", "disable", "disconnect",
    }
)  # fmt: skip
_ACTION_KEYS = frozenset(
    {"action", "act", "do", "op", "operation", "cmd", "command", "task", "verb", "intent", "event"}
)
# names that MAY name an action but usually do not (?mode=dark, ?type=pdf, ?a=1, ?type=cancelled):
# refused only when the value is one of the action words as a whole word (?mode=delete, ?a=logout)
_WEAK_ACTION_KEYS = frozenset({"mode", "a", "m", "method", "type"})
# ?_method=DELETE (Rails, Laravel, Symfony) and override names some frameworks read from the query
_METHOD_OVERRIDE_KEYS = frozenset(
    {"_method", "__method", "_httpmethod", "x-http-method-override", "x-http-method",
     "x-method-override", "_x_method", "x_http_method_override"}
)  # fmt: skip
_LOGIN_RESET_SECONDS = protocol.LOGIN_RESET_TIMEOUT_MS / 1000
_USER_FIELDS = (
    "input:visible:not([type=password]):not([type=hidden]):not([type=checkbox])"
    ":not([type=radio]):not([type=submit]):not([type=button]):not([type=file])"
)
_SUBMIT_CONTROLS = (
    'button[type="submit"], input[type="submit"], input[type="image"], button:not([type])'
)
_SAFE_CODE = re.compile(r"[^a-z0-9_]")  # a proxy code reaches the agent only in this form


@dataclasses.dataclass
class _LoginGrant:
    action: str  # the login form's action as _request_target gives it: origin, path and query
    expires: float
    used: bool = False


def _fixed_point(text: str, decode: Callable[[str], str]) -> str:
    for _ in range(10):
        decoded = decode(text)
        if decoded == text:
            break
        text = decoded
    return text


def _words(text: str) -> set[str]:
    """Lower-case words of a name or value: camelCase, snake_case, kebab-case and dots split, and
    each adjacent pair joined too (log_out, sign-Out, logOut all give "logout")."""
    parts = re.findall(r"[a-z0-9]+", re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text).lower())
    return set(parts) | {a + b for a, b in itertools.pairwise(parts)}


def _query_pairs(query: str) -> Iterator[tuple[str, str]]:
    """(name, value) of each parameter, each decoded to a fixed point; the query is split both as
    sent and once fully decoded (a %26 that a server decodes before splitting hides a parameter)."""
    for text in (query, _fixed_point(query, unquote_plus)):
        for pair in re.split(r"[&;]", text):
            name, _, value = pair.partition("=")
            yield (
                _fixed_point(name, unquote_plus).strip().lower(),
                _fixed_point(value, unquote_plus).strip(),
            )


def _key_names(name: str) -> set[str]:
    """The names a framework may read a parameter as: action[]=, action[0]= and _method[]= are
    action and _method to PHP, Rails and Express; form[action]= is also its inner name action."""
    names = {re.sub(r"\[[^\]]*\]?", "", name).strip()}
    names.update(inner.strip() for inner in re.findall(r"\[([^\]]*)\]", name))
    return {n for n in names if n}


def _query_changes_state(query: str) -> bool:
    for name, value in _query_pairs(query):
        keys = _key_names(name)
        if keys & _METHOD_OVERRIDE_KEYS and value.upper() not in protocol.READ_ONLY_METHODS:
            return True  # a GET the server treats as DELETE, PUT or POST
        if _words(name) & _STATE_CHANGING_WORDS:
            return True
        bare = {k.lstrip("_") for k in keys}
        if bare & _ACTION_KEYS and (
            _STATE_CHANGING_PATH.search(value) or _words(value) & _STATE_CHANGING_WORDS
        ):
            return True
        if bare & _WEAK_ACTION_KEYS and _words(value) & _STATE_CHANGING_WORDS:
            return True
    return False


def _changes_state(url: str) -> bool:
    """The path (percent-decoded to a fixed point) says log out, delete, cancel, disable...; or the
    query asks for such an action (?action=remove, ?_method=DELETE, ?logout=1)."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return True  # not judged: refused
    if _STATE_CHANGING_PATH.search(_fixed_point(parts.path, unquote)):
        return True
    return _query_changes_state(parts.query)


def _host_of(url: str) -> str:
    try:
        host = (urlsplit(url).hostname or "").rstrip(".").lower()
    except ValueError:
        return ""
    with contextlib.suppress(ValueError):
        host = str(ipaddress.ip_address(host))
    return host


def _port_of(url: str) -> int:
    try:
        parts = urlsplit(url)
        return parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError:
        return -1


def _origin_path(url: str) -> str:
    try:
        parts = urlsplit(url)
        port = _port_of(url)
    except ValueError:
        return ""
    default = 443 if parts.scheme == "https" else 80
    host = _host_of(url)
    shown = f"[{host}]" if ":" in host else host
    netloc = shown if port == default else f"{shown}:{port}"
    return f"{parts.scheme.lower()}://{netloc}{parts.path or '/'}"


def secret_variants(value: str) -> frozenset[str]:
    """The forms in which a typed credential can come back in page text, a URL or an error
    message: as typed, percent-encoded (path and form style), as the inside of a JSON string, and
    HTML-escaped once and twice. Scrubbing only the raw value would let any of these through."""
    if not value:
        return frozenset()
    html_once = html.escape(value)
    return frozenset(
        (
            value,
            quote(value, safe=""),
            quote_plus(value),
            json.dumps(value)[1:-1],
            json.dumps(value, ensure_ascii=False)[1:-1],
            html_once,
            html.escape(html_once),
        )
    )


def _origin_of(url: str) -> str | None:
    """The serialised origin of an http(s) URL (default port left out), or None."""
    try:
        scheme = urlsplit(url).scheme.lower()
    except ValueError:
        return None
    host, port = _host_of(url), _port_of(url)
    if scheme not in ("http", "https") or not host or port < 0:
        return None
    shown = f"[{host}]" if ":" in host else host
    default = 443 if scheme == "https" else 80
    return f"{scheme}://{shown}" if port == default else f"{scheme}://{shown}:{port}"


def _cookie_domain_matches(host: str, domain: str) -> bool:
    domain = domain.lstrip(".").lower()
    return bool(domain) and (host == domain or host.endswith("." + domain))


def _request_target(url: str) -> str:
    """Origin, path AND query of a URL (no fragment: it is never sent): what a request really asks
    for. /session and /session?_method=DELETE are two targets."""
    try:
        query = urlsplit(url).query
    except ValueError:
        return ""
    base = _origin_path(url)
    return f"{base}?{query}" if base and query else base


class PlaywrightDriver:
    """One Chromium, one context, one page, behind the proxy."""

    def __init__(self, pw_module: Any, proxy: str, ignore_https_errors: bool) -> None:
        self._mod = pw_module
        self._proxy = proxy
        self._ignore_https_errors = ignore_https_errors
        self._playwright: Any = None
        self._browser: Any = None
        self._context: Any = None
        self._page: Any = None
        self._closed = False
        self._tasks: set[asyncio.Future[Any]] = set()
        self._messages: list[dict[str, str]] = []
        self._page_errors: list[str] = []
        self._truncated = False
        self._login_grant: _LoginGrant | None = None
        self._login_origin: tuple[str, str, int] | None = None  # set only while login() runs
        # set while a failed login's context is being discarded: EVERY request is refused until the
        # page that saw the typed value is closed (stays set if that fails: the runner then stops)
        self._quarantined = False
        self._secrets: set[str] = set()  # credentials used in this session: scrubbed from output
        self._seen_origins: set[str] = set()  # origins this context sent a request to
        self._guard: Any = None  # browser-wide CDP session that judges every redirect hop
        self.crashed = asyncio.Event()

    async def start(self) -> None:
        self._playwright = await self._mod.async_playwright().start()
        # bypass="<-loopback>" switches OFF Chromium's implicit proxy bypass for loopback and
        # link-local names, so a page cannot reach the container's own loopback or 169.254.x.x
        # around the policy proxy.
        self._browser = await self._playwright.chromium.launch(
            headless=True,
            chromium_sandbox=True,
            proxy={"server": self._proxy, "bypass": "<-loopback>"},
        )
        self._browser.on("disconnected", self._on_disconnected)
        await self._guard_redirects()
        await self._open_context()

    async def _guard_redirects(self) -> None:
        """Playwright calls a route handler only for the FIRST request of a redirect chain: a 307 or
        308 would repeat the login POST (password included) to wherever the server points, and a
        302 could take a GET to /logout, without _route ever seeing it (verified in a real
        browser: tests/integration/test_browser_login_redirect_docker.py). So every request is
        also paused once, browser-wide (every context, page, popup and frame), by Chromium's own
        Fetch interception: a first request is let on to the route handler, and every redirect hop
        is judged here by the same rules. If this cannot be set up the runner does not start."""
        self._guard = await self._browser.new_browser_cdp_session()
        self._guard.on("Fetch.requestPaused", self._on_request_paused)
        self._guard.on("close", self._on_guard_closed)
        await self._guard.send(
            "Fetch.enable", {"patterns": [{"urlPattern": "*", "requestStage": "Request"}]}
        )

    def _on_guard_closed(self, *_: Any) -> None:
        """Without the guard, redirect hops would go unjudged: the runner stops (fail closed)."""
        if not self._closed:
            log("redirect_guard_closed")
            self.crashed.set()

    def _on_request_paused(self, event: dict[str, Any]) -> None:
        self._spawn(self._answer_paused(event))

    async def _answer_paused(self, event: dict[str, Any]) -> None:
        try:
            allowed = self._hop_allowed(event)
        except Exception as exc:  # never leave a request unanswered: refuse it
            log("redirect_decision_failed", type(exc).__name__)
            allowed = False
        request_id = event.get("requestId")
        with contextlib.suppress(Exception):  # the target may be gone already
            if allowed:
                await self._guard.send("Fetch.continueRequest", {"requestId": request_id})
            else:
                await self._guard.send(
                    "Fetch.failRequest", {"requestId": request_id, "errorReason": "BlockedByClient"}
                )

    def _hop_allowed(self, event: dict[str, Any]) -> bool:
        """A first request goes on to _route (which decides it). A redirect hop must pass what
        _route would have asked of it as a request of its own: a web scheme, the login origin lock,
        a read-only method (a 307/308 keeps the method and the body: the one POST ever allowed is
        the login, so a repeat would send the password again) and, for a page, a path or query
        that does not change state. While a login runs, ANY request (first or hop) outside the
        bound origin is refused here too."""
        if self._quarantined:
            return False
        request = event.get("request") or {}
        url, method = str(request.get("url", "")), str(request.get("method", ""))
        if not self._inside_login_origin_url(url):  # a second layer behind _route's own lock
            return False
        if event.get("redirectedRequestId") is None:
            return True
        try:
            scheme = urlsplit(url).scheme.lower()
        except ValueError:
            return False
        page = str(event.get("resourceType", "")).lower() == "document"
        return (
            scheme in protocol.ALLOWED_REQUEST_SCHEMES
            and self._inside_login_origin_url(url)
            and method in protocol.READ_ONLY_METHODS
            and not (page and _changes_state(url))
        )

    async def _open_context(self) -> None:
        """A fresh context (no cookies, storage or scripts) with its page and every guard."""
        width, height = protocol.VIEWPORT
        # No permissions are granted (the default). Downloads and service workers are off.
        self._context = await self._browser.new_context(
            viewport={"width": width, "height": height},
            accept_downloads=False,
            service_workers="block",
            ignore_https_errors=self._ignore_https_errors,
        )
        self._context.set_default_navigation_timeout(protocol.DEFAULT_NAVIGATION_TIMEOUT_MS)
        self._context.set_default_timeout(protocol.DEFAULT_ACTION_TIMEOUT_MS)
        await self._context.route("**/*", self._route)
        # context.route never sees a WebSocket handshake: close every one (read-only browsing)
        await self._context.route_web_socket("**/*", self._block_web_socket)
        self._context.on("page", self._on_new_page)
        self._page = None  # the first page of a context is never a popup
        self._seen_origins = set()
        page = await self._context.new_page()
        page.on("dialog", lambda dialog: self._spawn(dialog.dismiss()))
        page.on("filechooser", lambda _chooser: None)  # a listener stops the native chooser
        page.on("console", self._on_console)
        page.on("pageerror", self._on_page_error)
        self._page = page

    async def _reset_context(self) -> None:
        """Replace the context after a failed login: whatever a page script kept (cookies, local
        storage, window.name) and the page that saw the typed value are gone. The OLD context is
        closed first and every request is refused until it is (its page still holds the typed
        value in the DOM or in script memory and must not get one more request out); only then is
        the new one opened. A failure leaves the quarantine on."""
        self._quarantined = True
        old = self._context
        self._messages, self._page_errors, self._truncated = [], [], False
        if old is not None:
            await old.close()
        await self._open_context()
        self._quarantined = False

    @property
    def version(self) -> str:
        return importlib.metadata.version("playwright")

    def _spawn(self, awaitable: Awaitable[Any]) -> None:
        task = asyncio.ensure_future(awaitable)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _on_disconnected(self, *_: Any) -> None:
        if not self._closed:
            self.crashed.set()

    def _on_new_page(self, page: Any) -> None:
        if self._page is not None and page is not self._page:  # a popup: refuse it
            self._spawn(page.close())

    async def _block_web_socket(self, ws: Any) -> None:
        await ws.close(code=1008, reason="read-only browsing")

    async def _route(self, route: Any) -> None:
        """Read-only browsing: only web schemes, and only requests that cannot change state by
        the HTTP contract (GET, HEAD). A form submit or a fetch/XHR POST, PUT, PATCH or
        DELETE is aborted whatever the page or the agent asks for. (A GET that a site wrongly
        uses for a change, such as /logout, is not stopped here.)"""
        request = route.request
        allowed = False
        try:
            scheme_ok = urlsplit(request.url).scheme.lower() in protocol.ALLOWED_REQUEST_SCHEMES
            allowed = (
                not self._quarantined
                and scheme_ok
                and self._inside_login_origin(request)
                and not self._is_state_changing_navigation(request)
                and (
                    request.method in protocol.READ_ONLY_METHODS or self._is_the_login_post(request)
                )
            )
        except Exception as exc:  # never leave a request unanswered: refuse it
            log("route_decision_failed", type(exc).__name__)
            allowed = False
        if allowed:
            origin = _origin_of(request.url)
            if origin is not None:  # cleared after a login unless it is the bound origin
                self._seen_origins.add(origin)
            await route.continue_()
        else:
            await route.abort()

    def _inside_login_origin(self, request: Any) -> bool:
        """While login() runs, every request that could carry or reveal the typed password stays on
        the bound origin: a script cannot redirect it, nor leak it by a GET to another host."""
        return self._inside_login_origin_url(request.url)

    def _inside_login_origin_url(self, url: str) -> bool:
        origin = self._login_origin
        if origin is None:
            return True
        parts = urlsplit(url)
        if parts.scheme in ("data", "blob", "about"):  # these never leave the browser
            return True
        return (parts.scheme, _host_of(url), _port_of(url)) == origin

    @staticmethod
    def _is_state_changing_navigation(request: Any) -> bool:
        """A GET that opens a page whose path says log out, delete, cancel...: some sites change
        state on GET, and a link is only a click away."""
        if request.resource_type != "document" or not request.is_navigation_request():
            return False
        return _changes_state(request.url)

    def _is_the_login_post(self, request: Any) -> bool:
        """The ONE exception to read-only browsing, and only while login() holds a grant: a POST
        that is a main-frame document navigation (a form submit, never fetch/XHR/beacon) to
        exactly the login form's own action URL (origin, path and query) on the bound host; used
        at most once. A 307/308 hop that would repeat the POST never comes here (Playwright does
        not route redirect hops): _hop_allowed refuses it."""
        grant = self._login_grant
        if grant is None or grant.used or time.monotonic() > grant.expires:
            return False
        if request.method != "POST" or request.resource_type != "document":
            return False
        if not request.is_navigation_request() or request.frame != self._page.main_frame:
            return False
        if _request_target(request.url) != grant.action:
            return False
        grant.used = True
        return True

    def _scrub(self, text: str) -> str:
        """Credentials of this session never leave the browser container in any output (every
        occurrence of each, overlapping values included, whatever the set's order)."""
        return protocol.redact(text, self._secrets)

    def _slack(self) -> int:
        """How much past a limit text is kept until it is scrubbed: enough for the longest form
        of any credential (an encoded form can be several times longer than the typed value)."""
        return max(_SCRUB_SLACK, max(map(len, self._secrets), default=0))

    def _scrubbed(self, text: str, limit: int) -> str:
        """Scrubbed, THEN cut to `limit`: a cut first could leave the start of a credential."""
        return self._scrub(text[: limit + self._slack()])[:limit]

    def _on_console(self, message: Any) -> None:
        if len(self._messages) >= protocol.MAX_CONSOLE_ENTRIES:
            self._truncated = True
            return
        # kept a little longer than the limit: console() scrubs it, then cuts it
        text = self._scrub(str(message.text)[: protocol.MAX_CONSOLE_TEXT + self._slack()])
        self._messages.append({"type": str(message.type), "text": text})

    def _on_page_error(self, error: Any) -> None:
        if len(self._page_errors) >= protocol.MAX_CONSOLE_ENTRIES:
            self._truncated = True
            return
        self._page_errors.append(
            self._scrub(str(error)[: protocol.MAX_CONSOLE_TEXT + self._slack()])
        )

    @contextlib.contextmanager
    def _mapped(self, failure_code: str) -> Iterator[None]:
        """Turn Playwright failures into protocol errors; keep only the first line of the text."""
        try:
            yield
        except RunnerError:
            raise
        except self._mod.TimeoutError:
            raise RunnerError(_E.TIMEOUT, "the operation timed out") from None
        except self._mod.Error as exc:
            if self._browser is not None and not self._browser.is_connected():
                raise RunnerError(_E.BROWSER_CRASHED, "the browser has crashed") from None
            first = (str(exc).strip().splitlines() or ["failed"])[0]
            raise RunnerError(failure_code, self._scrubbed(first, 200)) from None

    async def _locator(self, locator: Any) -> Any:
        if await locator.count() == 0:
            raise RunnerError(_E.ELEMENT_NOT_FOUND, "no element matches")
        return locator.first

    async def _state(self) -> Result:
        """URL and title as the page reports them, bounded: the page chooses both."""
        title = str(await self._page.title())
        return {
            "url": self._scrubbed(str(self._page.url), protocol.MAX_URL_CHARS),
            "title": self._scrubbed(title, protocol.MAX_TITLE_CHARS),
        }

    @staticmethod
    def _raise_if_refused(response: Any) -> None:
        """The policy proxy answers a refused page with 403 and X-ACCA-Deny (or 502 and
        X-ACCA-Error when it could not connect): Chromium shows that as an ordinary page, so say
        plainly why the agent got nothing."""
        headers = response.headers if response is not None else {}
        denied = _SAFE_CODE.sub("", str(headers.get("x-acca-deny", "")))[:60]
        if denied:
            raise RunnerError(_E.DESTINATION_DENIED, f"refused by the network policy: {denied}")
        failed = _SAFE_CODE.sub("", str(headers.get("x-acca-error", "")))[:60]
        if failed:
            raise RunnerError(_E.NAVIGATION_FAILED, f"the proxy could not reach it: {failed}")

    async def open(self, url: str, timeout_ms: int) -> Result:
        with self._mapped(_E.NAVIGATION_FAILED):
            response = await self._page.goto(url, timeout=timeout_ms)
            self._raise_if_refused(response)
            return {**await self._state(), "status": response.status if response else 0}

    async def info(self) -> Result:
        with self._mapped(_E.INTERNAL_ERROR):
            return await self._state()

    async def snapshot(self) -> Result:
        with self._mapped(_E.INTERNAL_ERROR):
            text = await self._page.locator("body").aria_snapshot(
                timeout=protocol.DEFAULT_ACTION_TIMEOUT_MS
            )
        truncated = len(text) > protocol.MAX_SNAPSHOT_CHARS
        return {"text": self._scrubbed(text, protocol.MAX_SNAPSHOT_CHARS), "truncated": truncated}

    async def click(self, role: str, name: str, timeout_ms: int) -> Result:
        with self._mapped(_E.INTERNAL_ERROR):
            target = await self._locator(
                self._page.get_by_role(role, name=name or None, exact=bool(name))
            )
            await target.click(timeout=timeout_ms)
            return await self._state()

    async def fill(self, label: str, text: str, timeout_ms: int) -> Result:
        with self._mapped(_E.INTERNAL_ERROR):
            target = await self._locator(self._page.get_by_label(label))
            await target.fill(text, timeout=timeout_ms)
        return {}

    async def select(self, label: str, value: str, timeout_ms: int) -> Result:
        with self._mapped(_E.INTERNAL_ERROR):
            target = await self._locator(self._page.get_by_label(label))
            await target.select_option(value, timeout=timeout_ms)
        return {}

    async def scroll(self, direction: str) -> Result:
        with self._mapped(_E.INTERNAL_ERROR):
            if direction == "top":
                await self._page.evaluate("window.scrollTo(0, 0)")
            elif direction == "bottom":
                await self._page.evaluate(
                    "window.scrollTo(0, document.documentElement.scrollHeight)"
                )
            else:
                await self._page.mouse.wheel(
                    0, _WHEEL_STEP if direction == "down" else -_WHEEL_STEP
                )
        return {}

    async def screenshot(self, full_page: bool) -> Result:
        with self._mapped(_E.INTERNAL_ERROR):
            data = await self._page.screenshot(
                type="png", full_page=full_page, timeout=protocol.DEFAULT_ACTION_TIMEOUT_MS
            )
        if len(data) > protocol.MAX_SCREENSHOT_BYTES:
            raise RunnerError(
                _E.RESPONSE_TOO_LARGE, "screenshot is too large; try without full_page"
            )
        return {
            "mime_type": "image/png",
            "base64": base64.b64encode(data).decode("ascii"),
            "bytes": len(data),
        }

    async def login(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        allow_http: bool,
        timeout_ms: int,
    ) -> Result:
        """Log in on the page that is open, bound to `host` and `port`. Only this method may
        submit a form. It checks the page and EVERY way the form can be submitted, locks all
        network traffic to the bound origin for the whole attempt (so a script can neither
        redirect the typed password elsewhere nor leak it by a GET), fills the two fields, opens
        the one-shot grant for the form's own action URL and submits. A login that did not end
        signed in leaves nothing behind: the page is replaced by about:blank. Nothing here is
        returned or logged: the result says whether the password field is gone and whether the
        page is still on the bound origin."""
        # every value typed is scrubbed from all output (`_dispatch` refused one too short for that)
        # every encoded form too (percent, JSON, HTML): a page can echo the value back in any
        self._secrets.update(secret_variants(username) | secret_variants(password))
        page = self._page
        signed_in = False
        try:
            with self._mapped(_E.INTERNAL_ERROR):
                try:
                    # the whole attempt (checks, both fills, the submit and its navigation) fits in
                    # timeout_ms; the reset after a failure has its own fixed bound, so the runner
                    # always answers inside the worker's limit (timeout_ms plus a margin)
                    async with asyncio.timeout(timeout_ms / 1000):
                        ok, host_ok = await self._attempt_login(
                            page, host, port, username, password, allow_http, timeout_ms
                        )
                        if ok:  # still under the origin lock: nothing has left yet
                            await self._clear_foreign_storage()
                        signed_in = ok
                except TimeoutError:
                    raise RunnerError(_E.TIMEOUT, "the login timed out") from None
                return {"logged_in": signed_in, "host_ok": host_ok}
        finally:
            self._login_grant = None
            if not signed_in:  # no typed value, and no script that read one, survives a failure
                # the origin lock stays on, and the reset refuses every request, until the page
                # that saw the typed value is closed
                try:
                    async with asyncio.timeout(_LOGIN_RESET_SECONDS):
                        await self._reset_context()
                except Exception:  # never hand the same page back
                    self.crashed.set()
            self._login_origin = None

    async def _clear_foreign_storage(self) -> None:
        """After a successful login, BEFORE the origin lock is lifted: a script on the login page
        (or in a frame of another origin that it posted the value to) could have stashed the typed
        password in local storage, IndexedDB, a cache or a cookie of another origin and send it
        out once requests may leave again. Every origin the context has seen (requests, frames,
        storage) other than the bound one is cleared through CDP Storage.clearDataForOrigin, and
        every cookie the bound host would not receive is deleted. Any failure raises: the login
        is then handled as failed and the whole context is replaced. Values held only in a live
        script's memory are not reached by this."""
        bound, context, page = self._login_origin, self._context, self._page
        if bound is None:
            raise RunnerError(_E.INTERNAL_ERROR, "no bound origin")
        origins = set(self._seen_origins)
        origins.update(o for o in map(_origin_of, (str(f.url) for f in page.frames)) if o)
        state = await context.storage_state(indexed_db=True)
        for entry in state.get("origins", []):
            origin = _origin_of(str(entry.get("origin", "")))
            if origin is not None:
                origins.add(origin)
        foreign = sorted(o for o in origins if not self._inside_login_origin_url(o))
        cookies = [
            c for c in state.get("cookies", []) if not _cookie_domain_matches(bound[1], c["domain"])
        ]
        cdp = await context.new_cdp_session(page)
        try:
            for origin in foreign:
                await cdp.send(
                    "Storage.clearDataForOrigin", {"origin": origin, "storageTypes": "all"}
                )
            for c in cookies:
                await cdp.send(
                    "Network.deleteCookies",
                    {"name": c["name"], "domain": c["domain"], "path": c.get("path", "/")},
                )
        finally:
            with contextlib.suppress(Exception):
                await cdp.detach()
        log("login_storage_cleared", len(foreign), len(cookies))

    async def _attempt_login(
        self,
        page: Any,
        host: str,
        port: int,
        username: str,
        password: str,
        allow_http: bool,
        timeout_ms: int,
    ) -> tuple[bool, bool]:
        here = urlsplit(str(page.url))
        if here.scheme not in ("http", "https") or _host_of(page.url) != host:
            raise RunnerError(_E.LOGIN_HOST_MISMATCH, "the page is not on the bound host")
        if _port_of(page.url) != port:
            raise RunnerError(_E.LOGIN_HOST_MISMATCH, "the page is not on the bound port")
        if (here.scheme == "http" or self._ignore_https_errors) and not allow_http:
            raise RunnerError(_E.LOGIN_INSECURE, "login over an unverified link is refused")
        pw = page.locator('input[type="password"]:visible')
        if await pw.count() != 1:
            raise RunnerError(_E.LOGIN_FORM_NOT_FOUND, "expected one visible password field")
        field = pw.first
        targets = await field.evaluate(_FORM_TARGETS_JS)
        action = self._check_login_targets(targets, here.scheme, host, port)
        form = field.locator("xpath=ancestor::form[1]")
        users = form.locator(_USER_FIELDS)
        if await users.count() == 0:
            raise RunnerError(_E.LOGIN_FORM_NOT_FOUND, "no username field")
        # from here nothing may leave the bound origin until the attempt (and its reset) is over
        self._login_origin = (here.scheme, host, port)
        step = max(1000, timeout_ms // 4)  # two fills and the navigation share timeout_ms
        await users.first.fill(username, timeout=step)
        await field.fill(password, timeout=step)
        self._login_grant = _LoginGrant(
            action=action,
            expires=time.monotonic() + timeout_ms / 1000,
        )
        submit = form.locator(_SUBMIT_CONTROLS)
        try:
            async with page.expect_navigation(
                timeout=timeout_ms // 2, wait_until="load"
            ) as navigation:
                if await submit.count() > 0:
                    await submit.first.click(timeout=step)
                else:
                    await field.press("Enter", timeout=step)
        except self._mod.TimeoutError:
            raise
        except self._mod.Error:  # the request was refused or left the bound origin
            raise RunnerError(_E.LOGIN_FAILED, "the login request failed") from None
        host_ok = _host_of(page.url) == host and _port_of(page.url) == port
        # "signed in" is a heuristic: on the bound origin, a page that is not an HTTP error (401,
        # 403 locked, 429, 5xx) and no visible password field. A second-factor or interstitial page
        # without a password field also passes: the agent must confirm with a snapshot.
        response = await navigation.value
        status_ok = response is None or int(response.status) < 400
        gone = await page.locator('input[type="password"]:visible').count() == 0
        return bool(host_ok and status_ok and gone), host_ok

    @staticmethod
    def _check_login_targets(targets: Any, scheme: str, host: str, port: int) -> str:
        """The password field's real form and EVERY submit control of it (a button's own
        formaction, formmethod and formtarget override the form's) must POST to the page's own
        origin, in this window, to one and the same URL (query included); and no control's URL may
        be an account or destructive action."""
        if not isinstance(targets, dict) or not targets.get("ok"):
            raise RunnerError(_E.LOGIN_FORM_UNTRUSTED, "the password field is not in its form")
        actions: set[str] = set()
        for item in targets["submits"]:
            url, method, target = str(item["action"]), str(item["method"]).lower(), item["target"]
            parts = urlsplit(url)
            if (
                method != "post"
                or target not in ("", "_self")
                or parts.scheme != scheme
                or _host_of(url) != host
                or _port_of(url) != port
            ):
                raise RunnerError(_E.LOGIN_FORM_UNTRUSTED, "the form does not post to the host")
            if _changes_state(url):  # EVERY control's URL, query included, is judged
                raise RunnerError(_E.LOGIN_FORM_UNTRUSTED, "the form is not a plain login form")
            actions.add(_request_target(url))
        if len(actions) != 1:  # one and the same URL, query included, whichever control submits
            raise RunnerError(_E.LOGIN_FORM_UNTRUSTED, "the form is not a plain login form")
        return next(iter(actions))

    async def console(self) -> Result:
        result = {
            "messages": [
                {**m, "text": self._scrubbed(m["text"], protocol.MAX_CONSOLE_TEXT)}
                for m in self._messages
            ],
            "page_errors": [
                self._scrubbed(e, protocol.MAX_CONSOLE_TEXT) for e in self._page_errors
            ],
            "truncated": self._truncated,
        }
        self._messages, self._page_errors, self._truncated = [], [], False
        return result

    async def close(self) -> None:
        """Idempotent. Each step is best effort: a half-dead browser must not block shutdown."""
        if self._closed:
            return
        self._closed = True
        for target in (self._page, self._context, self._browser):
            if target is not None:
                with contextlib.suppress(Exception):
                    await target.close()
        if self._playwright is not None:
            with contextlib.suppress(Exception):
                await self._playwright.stop()


def _stdout(data: bytes) -> None:
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


async def _stdin_reader() -> asyncio.StreamReader:
    loop = asyncio.get_running_loop()
    reader = asyncio.StreamReader()
    await loop.connect_read_pipe(lambda: asyncio.StreamReaderProtocol(reader), sys.stdin)
    return reader


async def run(proxy: str, ignore_https_errors: bool) -> int:
    try:
        driver = PlaywrightDriver(
            importlib.import_module("playwright.async_api"), proxy, ignore_https_errors
        )
        await driver.start()
    except Exception as exc:
        log("startup failed", type(exc).__name__)
        first = (str(exc).strip().splitlines() or ["startup failed"])[0][:200]
        _stdout(_line({"event": "fatal", "error": {"code": _E.INTERNAL_ERROR, "message": first}}))
        return 1
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    loop.add_signal_handler(signal.SIGTERM, stop.set)
    _stdout(
        _line(
            {"event": "ready", "version": protocol.PROTOCOL_VERSION, "playwright": driver.version}
        )
    )
    serving = asyncio.ensure_future(serve(await _stdin_reader(), _stdout, driver))
    crashed = asyncio.ensure_future(driver.crashed.wait())
    stopped = asyncio.ensure_future(stop.wait())
    try:
        await asyncio.wait({serving, crashed, stopped}, return_when=asyncio.FIRST_COMPLETED)
        if driver.crashed.is_set() and not serving.done():
            _stdout(_line({"event": "browser_crashed"}))
            return 3
        return 0
    finally:
        for task in (serving, crashed, stopped):
            task.cancel()
        await driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Browser runner (JSON lines on stdin/stdout)")
    parser.add_argument("--proxy", required=True, help="policy proxy URL, e.g. http://HOST:3128")
    parser.add_argument("--ignore-https-errors", action="store_true")
    options = parser.parse_args()
    sys.exit(asyncio.run(run(options.proxy, options.ignore_https_errors)))


if __name__ == "__main__":
    main()
