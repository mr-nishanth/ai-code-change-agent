# ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence

> 2026-12-10: the browser is now on by default (`BROWSER_ENABLED=true`); it still starts only for an issue that names a website.

Status: accepted (2026-12-02, milestone S2138 slice 4). Design: [S2138-DYNAMIC-BROWSER-ARCHITECTURE.md](../S2138-DYNAMIC-BROWSER-ARCHITECTURE.md);
threats and residual risks: [SECURITY.md](../SECURITY.md).

## Context

Browsing is read-only (GET and HEAD only; ADR in S2138 section 16). An internal site usually needs a login, which is a
POST, and a screenshot is only useful if the model really receives the image. There is no human in a run to approve
anything, so a credential or a write must never depend on the model behaving.

## Decision

- **Credentials live in a local file the agent cannot reach** (`BROWSER_CREDENTIALS_FILE`, mode 0600, a regular file owned
  by the worker's user in a directory only that user can use; strict schema; placeholder values refused). Each reference
  names a username, a password and the host names it is bound to; one host belongs to one reference. It is read once at
  worker start-up by `application/browser/credentials.py` (a configured file that cannot be trusted stops the worker).
  There is no secret manager and no new service.
- **The agent sees reference names only**, and only those bound to the Story's own target hosts. `browser_login(reference)`
  carries no value. The adapter (`execution/browser/adapter.py`) reads the host of the page that is open NOW, resolves the
  reference for that host (unknown reference and wrong host are the same answer) and only then sends the `login` command to
  the runner over the existing JSON-lines pipe (never argv, environment, logs or a tool result). The ordinary `call` path
  cannot send `login`.
- **The runner owns the sensitive step** (`PlaywrightDriver.login`). It checks again that the page is on the bound host,
  refuses plain http unless the credential says `allow_http`, requires exactly one visible password field inside a form
  that POSTs to the same origin, types the two values and submits.
- **Nothing typed can leave the origin.** From the first fill until the attempt ends the runner aborts every request that
  is not to the bound origin (a script cannot redirect the password or leak it by a GET), and it checks the form's real owner
  and EVERY submit control (a button's own `formaction`/`formmethod`/`formtarget`, image buttons), not only the form. A
  login that does not end signed in replaces the whole browser context (no cookies, storage or scripts survive).
- **The only write the browser can make is that one request.** While `login` runs the runner holds a one-shot grant: a POST
  that is a main-frame document navigation (a form submit, never fetch, XHR or beacon), to exactly the form's own action
  URL, at most once and only before a short expiry. Every redirect hop is judged by a browser-wide CDP Fetch interception, because Playwright routes only the first request of a chain (a 307/308 that would repeat the POST is refused; verified in a real browser);
  page script cannot use the grant; WebSockets, PUT, PATCH and DELETE stay blocked. Everything the runner returns, the
  console, snapshots, titles and URLs are scrubbed of the credential values.
- **Screenshots are real image content.** `browser_screenshot` returns a list of LangChain standard content blocks
  (`create_text_block` plus `create_image_block`), the form every installed provider adapter converts into a native image in
  the tool result (verified offline against the Anthropic and Bedrock adapters and the Deep Agent middleware). The PNG is
  validated (signature, chunk CRCs, dimensions, decompression cap, size limit) before anything else; an identical image is
  sent once; the number per phase is capped.
- **Evidence uses the existing artifact store.** Kinds `browser_screenshot` (the PNG, stored verbatim like attachments) and
  `browser_evidence` (JSON: sanitised URL without query or fragment, host, sanitised title, label, time, session, issue key,
  hash). Keys are attempt-scoped by the existing service; identical images are stored once; a store failure is reported to
  the agent as "NOT saved", never as saved.

## Consequences

- A login that needs script (fetch/XHR) instead of a form POST does not work; a login form posting to another host is
  refused; multi-step or SSO logins are not supported.
- The credential is typed into a page the Story chose: a hostile page on the bound host could read it before submit. The host
  binding limits where it goes, not what a compromised bound site does with it.
- A screenshot can show anything the logged-in page shows (personal data); it is stored, sent to the model and may reach
  checkpoints and traces according to their existing settings.
  (Superseded: the coding agent now runs with no checkpointer, so screenshots are not in checkpoints.)
