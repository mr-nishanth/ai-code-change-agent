"""Wire protocol and fixed settings of the browser runtime.

Standard library only: the same file is mounted next to `runner.py` inside the browser container and
imported by the worker-side session, so both sides agree on one source of truth.

Transport: JSON Lines over `docker exec -i` (stdin = requests, stdout = responses). Stdout carries
protocol lines only; diagnostics go to stderr and never contain page text, typed text or secrets.

    request  {"id": <int|str, at most 64 chars>, "cmd": "<command>", "args": {...}}
    response {"id": <same>, "ok": true,  "result": {...}}
             {"id": <same|null>, "ok": false, "error": {"code": "<ErrorCode>", "message": "..."}}
    events   {"event": "ready", "version": 1, "playwright": "<version>"}   first line, once
             {"event": "fatal", "error": {...}}                             startup failed, exit 1
             {"event": "browser_crashed"}                                   then exit 3

Commands (arguments in brackets are optional):
    ping                                     -> {}
    open {url, [timeout_ms]}                 -> {url, title, status}   http(s) only; a page the
                                                 policy proxy refused is destination_denied
    info                                     -> {url, title}
    snapshot                                 -> {text, truncated}      ARIA snapshot (YAML), bounded
    click {role, name, [timeout_ms]}         -> {url, title}           accessible role + name
    fill {label, text, [timeout_ms]}         -> {}
    select {label, value, [timeout_ms]}      -> {}
    scroll {direction: up|down|top|bottom}   -> {}
    screenshot {[full_page]}                 -> {mime_type, base64, bytes}   PNG, bounded
    login {host, username, password,
           [allow_http, timeout_ms]}         -> {logged_in, host_ok}     the ONLY command that may
                                                 submit a form: one POST navigation to the login
                                                 form's own action on the bound host; the worker's
                                                 credential broker supplies the values
    console                                  -> {messages, page_errors, truncated}  since last call
    close                                    -> {}                     then the runner exits 0
"""

from __future__ import annotations

from collections.abc import Iterable

PROTOCOL_VERSION = 1
MAX_REQUEST_BYTES = 65_536
MAX_RESPONSE_BYTES = 6_291_456  # a PNG at the model limit (3.75 MB) is 5.0 MB as base64
MAX_ID_CHARS = 64
MAX_SNAPSHOT_CHARS = 60_000
MAX_CONSOLE_ENTRIES = 100
MAX_URL_CHARS = (
    2048  # a page chooses its URL and title: both are bounded before they reach the model
)
MAX_TITLE_CHARS = 500
MAX_CONSOLE_TEXT = 500
MAX_SCREENSHOT_BYTES = 3_750_000  # the S2137 model input limit for one image
DEFAULT_NAVIGATION_TIMEOUT_MS = 20_000
DEFAULT_ACTION_TIMEOUT_MS = 8_000
DEFAULT_LOGIN_TIMEOUT_MS = 15_000
MAX_CREDENTIAL_CHARS = 256
MIN_CREDENTIAL_CHARS = 3  # a shorter value could not be scrubbed from page text: refused
# A failed login is followed by a context reset bounded by this; the whole login answers within its
# timeout_ms plus this, which stays inside the worker's margin (session._TIMEOUT_MARGIN).
LOGIN_RESET_TIMEOUT_MS = 5_000
MAX_TIMEOUT_MS = 60_000
VIEWPORT = (1280, 800)
PROXY_PORT = 3128

COMMANDS = frozenset(
    {
        "ping", "open", "info", "snapshot", "click", "fill", "select", "scroll",
        "screenshot", "console", "login", "close",
    }
)  # fmt: skip
SCROLL_DIRECTIONS = frozenset({"up", "down", "top", "bottom"})
READ_ONLY_METHODS = frozenset({"GET", "HEAD"})  # every other request is aborted
ALLOWED_NAVIGATION_SCHEMES = frozenset({"http", "https"})
# Requests a page may make; anything else (file:, ftp:, chrome:...) is aborted by the runner.
ALLOWED_REQUEST_SCHEMES = frozenset({"http", "https", "data", "blob", "about"})

# The browser image (docker/browser/Dockerfile) and the seccomp profile shipped with it.
DEFAULT_IMAGE = "ai-code-change-agent/browser:0.2.0"
PLAYWRIGHT_VERSION = "1.64.1"
PLAYWRIGHT_LABEL = "ai-code-change-agent.playwright-version"  # on the image; must equal the version
SECCOMP_SHA256 = "cc3e61cabda6bbc1e53e54d27ba4d55a9d3be829b6dd1a596f4a7b31b1cc7849"


def redact(text: str, secrets: Iterable[str], mark: str = "[redacted]") -> str:
    """Every occurrence of every secret replaced by `mark`, whatever the order of `secrets` (a set's
    order changes with PYTHONHASHSEED): all occurrences are found in the ORIGINAL text, overlapping
    ones merged, and each merged span replaced once. Replacing one secret after another would let a
    shorter value that is part of a longer one (username "alice", password "alice-pw-123") cut the
    longer one first and leave its rest ("-pw-123") behind."""
    spans: list[tuple[int, int]] = []
    for secret in secrets:
        if not secret:
            continue
        at = text.find(secret)
        while at >= 0:
            spans.append((at, at + len(secret)))
            at = text.find(secret, at + 1)
    if not spans:
        return text
    spans.sort()
    out: list[str] = []
    done = 0  # text before this index is already in out
    start, end = spans[0]
    for s, e in spans[1:]:
        if s <= end:  # overlapping or touching: one span
            end = max(end, e)
            continue
        out += (text[done:start], mark)
        done, (start, end) = end, (s, e)
    out += (text[done:start], mark, text[end:])
    return "".join(out)


class ErrorCode:
    INVALID_JSON = "invalid_json"
    INVALID_REQUEST = "invalid_request"
    REQUEST_TOO_LARGE = "request_too_large"
    UNKNOWN_COMMAND = "unknown_command"
    INVALID_ARGUMENTS = "invalid_arguments"
    SCHEME_NOT_ALLOWED = "scheme_not_allowed"
    NAVIGATION_FAILED = "navigation_failed"
    DESTINATION_DENIED = (
        "destination_denied"  # the policy proxy refused the page (reason in message)
    )
    TIMEOUT = "timeout"
    ELEMENT_NOT_FOUND = "element_not_found"
    RESPONSE_TOO_LARGE = "response_too_large"
    LOGIN_HOST_MISMATCH = "login_host_mismatch"  # the page is not on the host the login is bound to
    LOGIN_FORM_NOT_FOUND = (
        "login_form_not_found"  # not exactly one visible password field in a form
    )
    LOGIN_FORM_UNTRUSTED = "login_form_untrusted"  # form posts elsewhere, by GET, or downgrades
    LOGIN_INSECURE = "login_insecure"  # plain http without the credential's explicit allow_http
    LOGIN_FAILED = "login_failed"  # the submit was refused or went to another origin (SSO, 307)
    BROWSER_CRASHED = "browser_crashed"
    INTERNAL_ERROR = "internal_error"
