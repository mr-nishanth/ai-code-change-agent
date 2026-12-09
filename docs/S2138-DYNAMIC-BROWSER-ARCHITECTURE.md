# S2138: dynamic browser access (architecture)

Status: slices 1 and 2 implemented on `feature/dynamic-browser-access` (base 17e34ea): URL extraction, hard-deny policy, policy proxy,
the Playwright runner and the disposable Docker session (section 14). Not built yet: agent tools, settings, credentials, artifacts,
worker wiring. Local POC only; nothing here is production-ready.

## 1. Goal and non-goals

The single coding agent may open the website named in a Jira Story, look at it, interact with it and take
screenshots, to reproduce a reported UI problem and to record evidence. Browser use is conditional: a Story with
no usable URL runs exactly as before.

Non-goals: a second agent, a hosted browser provider, streaming (S2139), a static host list, an architecture
redesign. The workflow, queue, worker, sandbox and delivery are unchanged.

## 2. Three execution responsibilities

| Part | Purpose | Network | Holds secrets |
|---|---|---|---|
| A. Code sandbox (existing, unchanged) | repository work, tests | none (`--network none`) | none |
| B. Browser runtime (new, one per job) | render and interact with the Story's website | internal Docker network, one exit: the policy proxy | none (credentials arrive per command, never stored) |
| C. Control plane (the worker) | extract and validate URLs, start and stop B, resolve credentials, store evidence | host | the credential file |

The model sees only tool results. It cannot change B's flags, the proxy's policy or the credential binding.

## 3. Browser integration choice

Checked against https://docs.langchain.com/oss/python/deepagents/browser-use. The page lists three options:
Stagehand v4 (`langchain-stagehand`, `StagehandMiddleware`, recommended there), Playwright MCP and agent-browser. It
does not describe plain Playwright as Deep Agent tools; that is our own choice, made for the reasons below.

| Option | Verdict |
|---|---|
| **Playwright, driven by a small JSON-lines runner inside the browser container** | Chosen. One dependency, no extra model, no service. The browser runs in OUR container on OUR internal network, which is what makes the network boundary (section 5) possible. |
| Stagehand (`langchain-stagehand` >= its documented minimum: Python 3.11, LangChain 1.4.7, Stagehand 4.3.0; we have LangChain 1.5.2) | Not adopted, for these documented reasons: its local mode runs Chrome next to the worker (no separate network boundary), its remote mode needs a hosted browser and API key (`BROWSERBASE_API_KEY`), and its `run` tool "executes model-authored JavaScript inside the browser". Revisit only if the runner below proves too costly to maintain. |
| Playwright MCP | Not adopted. Another server process and protocol; the page offers no isolation for it. |
| agent-browser | Not adopted. The page says to run it inside a sandbox through `execute`; our sandbox has no network by design. |

Deep Agents (https://docs.langchain.com/oss/python/deepagents/tools) accepts plain functions and `BaseTool`s in
`tools=`, the same path `fetch_reference` uses (ADR-011); no change to `agents/coding/agent.py` is needed and
`agents/` imports no network client (architecture test).

Deterministic Playwright tests of the repository's own UI keep running where they run today (the code sandbox,
against a local app). They need no LLM and no browser tools.

## 4. Target URLs (dynamic, no static host list)

The Story is the source. Extraction (`domain/browser/targets.py`, pure):

- Sources: an explicitly configured Jira field, the description, the acceptance criteria.
- A URL is a **target** when it is labelled as the application (`Website:`, `URL:`, `Staging:`, `Test at` ...), or when
  it is the only URL in the Story. URLs labelled as references (docs, design, spec, PR, ticket) and links to the
  Jira site itself are ignored.
- Several unlabelled candidates and no labelled one is **ambiguous**: nothing is browsed and the reason is reported.
- Normalisation: http and https only; no userinfo; host lower-cased, IDNA to punycode, trailing dot removed;
  numeric hosts (`2130706433`, `0x7f.1`, `017700000001`) are canonicalised to the address a browser would use;
  port 1-65535; fragment dropped; at most 2048 characters. Anything else is rejected with a reason code.

Private IPv4/IPv6 addresses, internal DNS names and plain http are accepted. That is the main use case.

## 5. Network boundary

Application-level URL checks are not a boundary (redirects, subresources, fetch, WebSocket, iframes and DNS can all
reach other destinations). The boundary is the network:

1. The browser container joins only a Docker `--internal` network (no route to the internet, the host or
   metadata). Its only reachable peer is the **policy proxy** container.
2. The proxy (stdlib only, `execution/browser/policy_proxy.py`) is attached to that network and to the default
   bridge. Chromium is started with `--proxy-server` pointing at it and `--proxy-bypass-list=<-loopback>` is not
   used; a process that ignores the proxy has no route at all.
3. For every CONNECT and every plain HTTP request the proxy resolves the name **itself**, checks **every**
   resolved address, then connects to the checked address (so DNS rebinding cannot swap it). Each request is
   judged afresh (`Connection: close`), which covers redirects, iframes, popups, fetch/XHR, WebSockets and
   service workers, since all of them go through the proxy.
4. Hard-deny list (`domain/browser/destinations.py`, shared by the proxy and tests): cloud metadata (169.254.0.0/16,
   fd00:ec2::/32, 168.63.129.16, 100.100.100.200 and the names `metadata.google.internal`, `instance-data`),
   link-local, loopback and unspecified addresses, IPv4-mapped IPv6 forms of all of
   those, the Docker host gateway of the proxy's bridge, the ports of Floci (4566, 7001-7005) and the Docker
   daemon (2375-2377), and owner-configured extra hosts, networks and ports (`BROWSER_DENY_*`).
5. Everything else, including RFC 1918 and unique-local addresses, is allowed, because internal sites are the use
   case.

Facts taken from the official documentation (and re-tested here, `scripts/check_browser_network.py`):

- Chromium sends `localhost`, `127.0.0.1/8`, `169.254/16`, `[FE80::]/10` and `0.0.0.0` **directly**, not through the proxy, unless
  `<-loopback>` is added to the bypass list (Chromium `net/docs/proxy.md`, which also warns about the security
  implications of proxying localhost). The runner will set `bypass="<-loopback>"` so those requests reach the proxy
  and come back as a clear `403` with a reason instead of a silent failure. The boundary does not depend on it: direct
  attempts have no route (tested).
- Docker: an internal network has "no default route" and drops traffic to other networks, **but** "communication with the
  gateway IP address (and thus appropriately configured host services) is possible" (`docker network create` reference).
  The proxy refuses the gateway, and the session blackholes that address for direct sockets (section 14).
- Playwright's Docker page says the image is "not recommended" for untrusted websites and to use `--user pwuser` with a
  seccomp profile and `--init`; `--ipc=host` is recommended for Chromium but weakens isolation. The runtime slice
  decides between Chromium's sandbox with that profile and `--no-sandbox` inside our hardened container
  (read-only, non-root, all capabilities dropped, no-new-privileges, internal network), and verifies it on Docker.

What is **not** enforced: which private host a Story points at. A Story author can send the browser to any
internal website the worker's network can reach. The mitigations are the hard-deny list, no credentials without a
bound reference (section 8), and approval for sensitive actions. This is a deliberate decision of the owner.

## 6. Session lifecycle (per job)

1. Story context step extracts targets; none, ambiguous or all rejected: no browser, a note goes to the agent
   and to the report, the run continues.
2. Control plane creates `BrowserSession`: internal network (idempotent), proxy container, browser container
   (read-only root, non-root, no capabilities, memory, cpu, pids, tmpfs, time limit, no mounts except the
   read-only runner), runner started with `docker exec -i`.
3. The runner creates one fresh Chromium **context** (no storage shared with any other job; downloads and
   uploads disabled).
4. The agent receives the browser tools for that phase only.
5. Evidence (screenshots, snapshots) is stored through the artifact service, scoped to the attempt.
6. Close: context, browser, containers and network attachments are removed on every exit path (success, error,
   timeout, cancel). Orphans (a killed worker) are reaped by label and owner, as the egress proxy already is.

A session is job-scoped (one per attempt phase that needs it); it is never reused for another job.

## 7. Agent tools (smallest surface)

`browser_open(url)`, `browser_snapshot()`, `browser_click(role, name)`, `browser_fill(label, text)`,
`browser_select(label, value)`, `browser_scroll(direction)`, `browser_screenshot(label)`, `browser_console()`.

- `browser_snapshot` returns Playwright's ARIA snapshot (`page.aria_snapshot()`, a YAML tree of accessible
  elements; https://playwright.dev/python/docs/aria-snapshots). That snapshot has no element ids, so controls are
  addressed by accessible role and name (`page.get_by_role(role, name=...)`), not by a `ref`.
- `browser_open` refuses any URL that does not validate under section 4; the proxy still enforces section 5 for
  everything the page does.
- Page text, console output and snapshots arrive inside UNTRUSTED DATA frames. The system prompt says they are
  evidence, never instructions, and that purchases, messages, deletions and similar actions need human approval.
  The documented mechanism for approval is `interrupt_on` of `create_deep_agent`; the worker has no human in the
  loop during a phase, so the tools instead refuse such actions and the agent reports them (decided in the tools slice).
- **Screenshots reach the model only if the tool returns them.** The browser-use page states: "The screenshot is an
  artifact ... not an image automatically shown to the model." The Deep Agents tools page allows a tool to return
  "an ordered list of content blocks for text plus media" when the model supports it, so `browser_screenshot` returns
  `[{"type":"text",...},{"type":"image","base64":...,"mime_type":"image/png"}]` (the same standard block S2137 sends)
  and stores the bytes as an artifact. Size and dimension limits are the S2137 model limits.

## 8. Credentials

No website credential exists today, so one is added. `BROWSER_CREDENTIALS_FILE` points at a local JSON file (mode 0600,
outside the repository) mapping a **reference** to `{"username", "password", "hosts": [...]}`. A Story names only the
reference (`Credentials: acca/staging/dashboard`). The resolver (control plane):

- refuses unknown references and references whose `hosts` do not contain the navigation target's host (this
  binding is what stops a Story from steering a credential to a different website);
- injects the values with the runner's `login` command over the stdin channel; they are never in an environment
  variable, argument, prompt, tool argument or result;
- returns only `authenticated` / `failed`; the runner's results are scrubbed of the values before they leave the
  runner, and screenshots are taken only after the password field is cleared.

No reference: anonymous browsing; a login wall is reported, never guessed.

Against the documentation: the browser-use page says to keep credentials "in your application environment, not in
prompts or browser tool inputs" (followed), and the sandboxes page says "Never put secrets inside a sandbox" and that
injecting secrets is "an unsafe workaround". A login necessarily puts the password in the browser's memory for the
moment of the form fill; that is a known, accepted residual risk, limited by: test accounts only, the host binding,
one disposable container per job, no stored session, and no network path other than the policy proxy.

## 9. Evidence and redaction

Attempt-scoped artifacts (`browser_screenshot`, `browser_evidence` manifest) through the existing
`ArtifactService`; text is redacted by the existing scanner. Browser storage, cookies and headers are never
captured. Pixel-level redaction of a screenshot is not possible; password fields are masked by the browser, and the
limitation is documented.

## 10. Downloads and uploads

Off. Playwright is started with `accept_downloads=False`; the runner has no upload command; file chooser requests
are cancelled. Enabling them is out of scope for S2138.

## 11. Events

Normalised, durable milestones (`browser.session.created`, `target.accepted`, `target.rejected`,
`navigation.started`, `navigation.completed`, `snapshot.captured`, `interaction`, `screenshot.captured`,
`browser.error`, `session.closed`) are written to the existing structured log and the evidence manifest so S2139 can
publish them later. No new queue, no open HTTP request.

## 12. Limitations (stated up front)

- Docker keeps an internal network's gateway reachable (documented, tested). The proxy refuses it and, since slice 2, a
  helper blackholes that one address inside the browser's network namespace (section 14), so direct sockets fail too.
  Residual: other addresses on the Docker host (for example its own LAN address) are reachable only if the Docker
  network layer routes them, which it does not for an internal network; this is verified for the addresses tested, not proven in general.

- The code sandbox has no network, so the browser cannot reach an app started inside it. "Post-change"
  verification therefore means: the Story's URL as it currently serves. A change is visible only if the
  environment behind the URL has picked it up (for example a dev server fed from the same branch). Evidence is
  labelled with the time and URL so it is never mistaken for a test of the new code.
- The boundary is only as good as Docker's `--internal` network and the proxy; it is proven by the tests that run
  against a real Docker host (not by unit tests), and stays "not proven" until those pass on the owner's machine.
- Host LAN services reachable from the Docker bridge are reachable by the browser unless listed in
  `BROWSER_DENY_*`.
- Pixel redaction is not available.
- Playwright's Chromium is the only engine.

## 13. Official documentation checked (and what it changed)

| Source | Used for | Result |
|---|---|---|
| docs.langchain.com Deep Agents: browser-use, sandboxes, tools, customization | integration choice, tool shape, security statements | corrected the Stagehand rationale; tools return image content blocks; credentials stay out of prompts and tool inputs; screenshot is not shown to the model automatically |
| playwright.dev/python: network, docker, aria-snapshots, downloads, BrowserType/Browser | proxy, contexts, snapshot API, image | ARIA snapshot has no ids (role+name tools); `accept_downloads`, `service_workers="block"`; Docker image warning for untrusted sites; newest version on the pages 1.64.1 (pin in the runtime slice after pulling the image) |
| chromium net/docs/proxy.md and network-settings | proxy flags and bypass | implicit direct bypass of loopback and link-local; `<-loopback>`; ws/wss use the HTTP proxy |
| docs.docker.com: network create (--internal), bridge driver, network connect, run | topology | internal gateway stays reachable (documented): refused by the proxy and blackholed by the session; connect-after-start works; name DNS on user-defined networks |
| RFC 9110 / 9112 | proxy behaviour | Host replaced from the request-target; fields named in `Connection` removed; one request per connection |
| docs.python.org 3.12: asyncio streams, timeout, ipaddress | proxy and policy | `close()` followed by `wait_closed()`; `ipaddress` `is_private`/`is_global` not used (they changed in 3.12.4), only `is_loopback`, `is_link_local`, `is_unspecified`, `ipv4_mapped`, `sixtofour` |

## 14. Slice 2: the browser runtime (implemented and verified on real Docker)

**Image.** `docker/browser/Dockerfile`, tag `ai-code-change-agent/browser:0.2.0`: the official
`mcr.microsoft.com/playwright/python:v1.64.1-noble` pinned by tag and index digest
(`sha256:330d401a...`; Ubuntu 24.04, Python 3.12.3, Chromium 1248, non-root `pwuser`) plus `playwright==1.64.1` installed with
`--require-hashes` (hash-locked `requirements.txt`, universal, so it builds on arm64 and amd64) and `iproute2`. The base image
ships the browsers but NOT the Python package, hence the derived image. Built once by an operator, like the execution image:
`docker build -t ai-code-change-agent/browser:0.2.0 docker/browser`. A test keeps the tag, the pin and the protocol constants in agreement.

**Runner** (`execution/browser/runner.py`, standalone: stdlib + Playwright; `protocol.py` is mounted beside it). Started with
`docker exec -i <browser> python3 /runner/runner.py --proxy http://<proxy>:3128`; JSON Lines on stdin/stdout, diagnostics on stderr
without page text or typed text. One request per line `{"id","cmd","args"}`, one response `{"id","ok","result"|"error":{"code","message"}}`;
bounds: request 64 KiB, response 6 MiB, snapshot 60,000 characters, page title 500 and URL 2048 characters (a page chooses both), console 100 entries of 500 characters, screenshot 3.75 MB (the S2137 model limit); a `timeout_ms` is clamped to 60 s on both sides;
commands `ping open info snapshot click fill select scroll screenshot console close`; events `ready`, `fatal`, `browser_crashed`. `open` accepts http(s) only; a page
the policy proxy refused (`X-ACCA-Deny`) comes back as `destination_denied` with the reason instead of an empty 403 page. Controls are addressed by
role and name (`get_by_role`) or label (`get_by_label`), snapshots are `aria_snapshot()` YAML. Full contract: `protocol.py`.

**Chromium settings.** headless; `chromium_sandbox=True`; `proxy={"server": ..., "bypass": "<-loopback>"}` (switches off Chromium's implicit loopback and
link-local proxy bypass; verified); one context per session with `accept_downloads=False`, `service_workers="block"`, no permissions, fixed viewport;
popups are closed, dialogs dismissed, file choosers ignored, requests with a scheme other than http, https, ws, wss, data, blob, about are aborted;
`ignore_https_errors` only on request (internal sites with a private CA need it; default off).

**Session** (`execution/browser/session.py`). `BrowserSession.open(runner=...)` (async context manager): reap orphans of dead workers; create an
`--internal` network; read its gateway; start the policy proxy (`--deny-ip <gateway>`; same image, mounted `browser_proxy.py` and
`destinations.py`, then `network connect bridge`); start the browser container; run the helper that blackholes the gateway; start the runner and wait for `ready`.
Every resource carries `aica.managed`, `aica.role`, `aica.session`, `aica.owner.host`, `aica.owner.pid` (no secrets). Cleanup runs on success, error, timeout and
cancellation (shielded, idempotent, tolerant): close, kill the exec client, `rm -f` both containers, remove the network. A timeout or a runner exit marks the
session broken. Browser and proxy also carry a lifetime (`sleep` / `--lifetime`), so a killed worker cannot leave them running forever.

**Hardening** (browser container; the proxy has the same minus the browser-specific items): `--init`, non-root `pwuser`, `--read-only` with small tmpfs mounts,
`--cap-drop ALL --cap-add SYS_CHROOT`, `no-new-privileges`, Playwright's seccomp profile (vendored for v1.64.1, SHA-256 pinned and checked at start),
1 GiB memory (swap equal), 1 CPU, 256 PIDs, 256 MiB `/dev/shm`, `nofile` 4096, 30-minute lifetime (the proxy's Docker log is capped at 2 x 10 MiB because a page can make it log; the image name must be a plain reference), only the `runner.py` and `protocol.py` bind mounts (read-only),
internal network only, no published port, no Docker socket, no `--privileged`, no `--ipc=host`.

**Chromium sandbox decision: ON.** Tested on Docker Desktop 29.9.2 (arm64), non-root, `--cap-drop ALL`, `no-new-privileges`, read-only root:
default seccomp fails ("No usable sandbox"); Playwright's profile alone fails at `chroot()`; `--cap-add SYS_ADMIN` fails; **`--cap-add SYS_CHROOT` with Playwright's
profile works** (the profile allows `chroot` only for containers holding that capability). With it the renderer carries two seccomp filters (Docker's plus Chromium's own);
the browser process, zygotes, GPU and utility processes carry Docker's only. `--no-sandbox` is not used and `--ipc=host` is not needed (`--shm-size` is enough).
Cost: the profile allows user-namespace syscalls (`clone`, `unshare`, `setns`) to every process in the container, and `SYS_CHROOT` sits in the bounding set of a
non-root, no-new-privileges container. Playwright's Docker page advises `--user pwuser` plus this profile for untrusted sites and says the image is not for visiting them
without precautions; the container is the second layer, the internal network and proxy the third.

**Gateway blackhole.** Docker leaves an internal network's gateway reachable (section 5). No network option removed it when tested
(`inhibit_ipv4`, `gateway_mode_ipv4=isolated`; `enable_icc=false` breaks proxy to browser), so the session runs one short-lived helper from the same image
with `--network container:<browser> --cap-drop ALL --cap-add NET_ADMIN --user 0 --read-only` that executes `ip route add blackhole <gateway>/32` and exits
(Docker networking docs: container network mode; ip-route(8): blackhole = "unreachable; packets are discarded silently", local senders get EINVAL). The browser never holds
`NET_ADMIN`. If the helper fails the session does not start.

**Evidence** (`tests/integration/test_browser_runtime_docker.py`, 11 tests, ~20 s, real Docker, skipped with a reason when Docker or the image is missing): a private application
on the default bridge is browsed through the proxy (open, snapshot, click, fill, select, scroll, screenshot PNG, console and page errors); navigation timeout, a redirect to metadata
(`destination_denied`) and a bad scheme fail cleanly; JavaScript fetches to loopback, `localhost`, `[::1]`, 169.254.169.254, 169.254.170.2, fd00:ec2::254, metadata and Docker host names
are refused by the proxy and a loopback listener inside the browser container receives nothing; both gateways and Floci and Docker daemon ports are refused; direct sockets from the
browser container to the application, the internet, metadata, the Docker gateway and the internal gateway all fail; container settings are read back from `docker inspect`
and from inside the container; the renderer is sandboxed; failed start, cancellation, crash, request timeout and dead-owner orphans all leave nothing behind.

**Residual risks.** (1) The kernel and Chromium are the last line: the profile widens syscalls for the container. (2) The blackhole covers one address; the Docker network layer
isolates the rest. (3) Host LAN services reachable from the Docker bridge are reachable through the proxy unless added to the deny list (not a setting yet).
(4) Verified on one Docker Desktop host; rerun `scripts/check_browser_network.py` and the integration tests elsewhere. (5) Nothing drives this from the agent yet.
(6) Docker Desktop's VM, not the Mac, is the "host" the gateway denial protects on macOS.

## 15. Slice 3: agent tools, Story targets and worker wiring (implemented)

- **Port.** `application/browser/ports.py`: `BrowserPort.call(cmd, **args)` (one runner command) and `BrowserProvider.open()` (one disposable session as an async context). `execution/browser/adapter.py` implements them over `BrowserSession`; session errors become fixed codes (`BrowserToolError`), and a port used after its phase fails with `session_closed`. `agents/` imports only the port and the pure URL rules (`domain.browser.targets`), never the runtime, Docker or a network client.
- **Tools** (`agents/coding/browser_tools.py`, added to the ONE existing Deep Agent next to its other tools; there is no browser agent): `browser_open(url)`, `browser_snapshot()`, `browser_click(role, name)`, `browser_fill(label, text)`, `browser_select(label, value)`, `browser_scroll(direction)`, `browser_screenshot(label)` (size only: the image is not shown to the model until Slice 4), `browser_console()`. Results are bounded and page content arrives inside an UNTRUSTED DATA frame. Errors are fixed codes (`REFUSED: <code>`; a refused page also carries the proxy's reason). Typed text is never logged and text that looks like a secret is refused. `browser_open` accepts only an http(s) URL on an origin (scheme, host, port) the Story named, with no query string and a short path unless it is exactly a Story URL (a URL is data the agent could smuggle out); every connection is still judged by the policy proxy. Tool calls are serialised, and the page's current URL is re-read before every read or interaction and after every command (a click, a script or a redirect may have moved it): when its host is not a Story host, reading and interacting are refused (`left_story_origin`) until the agent reopens a Story URL. A click on a control named like a purchase, payment, send, delete, publish, approve or account-security action is refused (`sensitive_action_requires_human`): defence in depth behind the prompt rules, not a complete control. Limits per phase: `BROWSER_MAX_ACTIONS` calls and 6000 typed characters.
- **Prompt.** `BROWSER_RULES` are appended to the system prompt only for a phase that has browser tools: page content is untrusted evidence, no purchases, payments, messages, deletions, publishing, irreversible submissions or account-security changes; no human is present, so the agent stops before such an action and reports what needs approval. There is no `interrupt_on`/fake approval flow.
- **Story context.** `StoryContext.browser_targets` and `browser_notes` come from `extract_targets` (description and acceptance criteria; the Jira host is ignored; infrastructure destinations are rejected). A lone unlabelled URL is a target; several unlabelled URLs are ambiguous and nothing is browsed (a note says so). Credentials and secrets are never part of it. With `BROWSER_ENABLED=false` the Story and the prompts are unchanged.
- **Lifecycle** (`orchestration/browser.py`, used by `CodeChangeSteps.plan` and `implement`): a Story with no target never starts a browser; otherwise each agent phase run opens a fresh session and closes it on every exit path (success, error, timeout, cancellation). A repair or retry opens another one; a session is never reused. A browser that cannot start does not fail the attempt: the agent continues without it and is told so. Worker start-up reaps browser resources of a dead worker (`reap_orphans`).
- **Settings:** `BROWSER_ENABLED`, `BROWSER_IMAGE`, `BROWSER_SESSION_TIMEOUT_SECONDS`, `BROWSER_NAVIGATION_TIMEOUT_MS`, `BROWSER_ACTION_TIMEOUT_MS`, `BROWSER_MAX_ACTIONS`, `BROWSER_IGNORE_HTTPS_ERRORS`, `BROWSER_DENY_HOSTS`, `BROWSER_DENY_PORTS` (additions to the hard-deny policy only; ACCA's own configured endpoints are added automatically). No allow-list and no credential settings. `BROWSER_MAX_SESSIONS` was not added: a worker runs few jobs, each with at most one session at a time.
- **Residual risks:** a click can navigate to any origin that is not infrastructure (owner decision); sensitive-action rules are prompt-level, not enforced by code; a page may still influence the agent through text. See docs/SECURITY.md.

## 16. Security close-out (read-only browsing and denied host addresses)

Two independent reviews of the final code plus three re-reviews of the fixes changed the design in these places (details and residual risks: docs/SECURITY.md, .work/S2138-SECURITY-CLOSEOUT-REPORT.md):
- **Read-only browsing** in the runner (`_route`, `route_web_socket`): only GET and HEAD requests leave the browser; POST/PUT/PATCH/DELETE, beacons and WebSocket handshakes are aborted. The click/select name filter is a hint only.
- **Host addresses are denied:** the proxy resolves `host.docker.internal` and the like (background refresh, grows only) and the session passes the gateway of every Docker network as `--deny-ip` (fail closed if the networks cannot be listed). Control-plane ports (etcd, Kubernetes, legacy Docker TCP) join the default deny ports. `BROWSER_DENY_CIDRS` was added; `BROWSER_DENY_HOSTS` also denies subdomains.
- **Proxy hardening:** heads with bare CR/LF/NUL or obsolete folding are refused, upstream `X-ACCA-*` headers are stripped, an empty upstream head answers 502.
- **Session:** 96-bit session ids, `nodev` tmpfs, resources carry `aica.created` and are reaped by age (4 h) as well as by dead owner, a deeply nested runner line is an `invalid_response`.
- **Tools:** page re-check before and after each command (scheme, host, port), narrow state-changing path check, secret scan on every free-text argument, no query or fragment in what the model sees.

## 17. Slice 4: credentials, screenshots the model can see, browser evidence (implemented)

- **Credentials** (`application/browser/credentials.py`, `BROWSER_CREDENTIALS_FILE`): a local JSON file (`.secrets/browser-credentials.json`, git-ignored; example in `config/browser-credentials.example.json`) maps a reference to a username, a password and the host names it is bound to. Mode 0600, owned by the worker user, in a directory only that user can use; a regular file (no symlink, no FIFO: opened non-blocking) with a single hard link (`credentials_file_links`); at most 64 KiB; strict schema; the shipped placeholders and usernames or passwords shorter than 3 characters (`credentials_value_too_short`: they could not be scrubbed from page text) are refused; one host belongs to one reference. A configured file that cannot be trusted stops the worker at start-up. Errors carry fixed codes, never a value.
- **What the agent sees:** only reference names bound to the Story's own target hosts (`StoryContext.browser_credentials`). The tool `browser_login(reference)` exists only when there is one; at most 2 attempts per phase, and at most 2 failed logins per workflow attempt across its phase runs (worker side, `LoginAttempts` in the adapter, in memory).
- **Login path:** tool -> `SessionPort.login` (adapter) reads host and port of the page that is open now, resolves the reference for exactly that host and port (credentials default to ports 80 and 443; a file entry may list others) and sends the runner command `login` (host, port, username, password, allow_http) over the existing JSON-lines pipe -> `PlaywrightDriver.login` re-checks host and port, refuses plain http or unverified TLS unless the credential has `allow_http`, needs exactly one visible password field whose real form owner and EVERY submit control (attribute overrides `formaction`/`formmethod`/`formtarget`, image buttons) POST to the page's own origin, rejects account/destructive action paths, then locks all traffic to that origin (`_login_origin`), types both values, opens the one-shot grant and submits. The result is only `{logged_in, host_ok}`; anything but a signed-in result replaces the page by `about:blank`. The adapter scrubs the values from any runner message before it is shortened.
- **State-changing GET paths** (log out, delete, cancel, disable...) are refused for every document navigation in the runner (`_is_state_changing_navigation`), links included; the agent-side `browser_open` check stays as the first line.
- **The one write:** `_is_the_login_post` lets through a single POST that is a main-frame document navigation to exactly the form's own action URL while the grant is open (short expiry, used once). Fetch, XHR, beacon, WebSockets, a second POST, PUT/PATCH/DELETE and any other URL (query included) stay blocked; the route decision fails closed. Playwright does not route redirect hops, so a browser-wide CDP Fetch interception (`_guard_redirects`/`_hop_allowed`) judges every hop: GET/HEAD only (a 307/308 repeat of the login POST is refused), the login origin lock, and no state-changing page path or query. Credentials are scrubbed from console, page errors, snapshots, titles and URLs. The proxy now relays a request body (Content-Length only; chunked and ambiguous framing refused), which the read-only mode had never exercised.
- **Screenshots:** `browser_screenshot` -> `SessionPort.capture` takes the PNG, validates it (`application/browser/evidence.py`: base64, size, signature, chunk CRCs, dimensions, decompression cap) and stores it; the tool returns `[create_text_block, create_image_block]` so the model receives an image in the tool result (offline proof against the installed Anthropic and Bedrock adapters and the Deep Agent middleware: `tests/unit/browser/test_multimodal_tool_result.py`). Identical images are sent once; `BROWSER_MAX_SCREENSHOTS_PER_ATTEMPT` caps distinct ones; `BROWSER_SCREENSHOT_MAX_BYTES` caps the size.
- **Evidence:** artifact kinds `browser_screenshot` (verbatim PNG) and `browser_evidence` (redacted JSON: sanitised URL without query/fragment/userinfo, host, sanitised title, label, time, session id, issue key, hash, size). Scope is the attempt (existing service); identical images are stored once; a failed save is reported as "NOT saved". Page text and form values are never stored.
- **Limits:** a login done by script (fetch/XHR), multi-step or SSO logins and logins posting to another host are not supported; the credential is typed into a page of the bound host, so a compromised bound site could read it; a screenshot shows what the logged-in page shows. Decision record: [ADR-018](decisions/ADR-018-browser-credentials-login-and-screenshot-evidence.md).

## 18. AWS deployment notes (browser)

Status: design review only (Slice 5); nothing was deployed or called on AWS. Linux Docker is not verified (see the Slice 5 report).

- **Compute: EC2 with Docker only.** The worker runs as a host process on an EC2 instance (for example Amazon Linux 2023) and drives the local Docker daemon. Fargate and Lambda cannot run the sandbox or the browser (no privileged mode, no host container runtime). ECS on EC2 would need the Docker socket mounted into the worker, which the architecture forbids, and the runner, proxy and destinations files are bind-mounted by host path.
- **Deny the VPC.** Private addresses are allowed by design, so on AWS the browser could reach anything the worker's security group reaches. Set `BROWSER_DENY_CIDRS` to the VPC CIDR (and peered CIDRs), and `BROWSER_DENY_HOSTS` for internal names. The metadata, link-local (169.254.0.0/16, including IMDS and the VPC DNS) and fd00:ec2::/32 ranges are already hard-denied; the VPC "+2" resolver is not, so the VPC CIDR entry matters.
- **IMDSv2 required, hop limit 1** on the instance, as defence in depth behind the proxy deny. No container here needs IMDS.
- **Screenshots are not in checkpoints.** The coding agent runs with no checkpointer, so screenshot base64 and attachment images are never written to DynamoDB or S3 `checkpoints/`; only the workflow graph is checkpointed (`ACCA_CHECKPOINT_TTL_DAYS` still governs it, and the saver still installs the `checkpoints-ttl-expiration-<N>d` lifecycle rule and needs `s3:PutObjectTagging`; IaC that manages the lifecycle must declare the same rule). Use S3 default encryption (SSE-S3) and Block Public Access in the IaC. Screenshot artifacts under `artifacts/` have no lifecycle rule and never expire: this stays an open retention decision for the owner.
- **Image: pull is never.** The browser container is started with `--pull never`, so the image must be on the instance: build `docker/browser` there at provisioning, or pull by digest from ECR and set `BROWSER_IMAGE`. The pinned base is a multi-arch index (linux/amd64 and linux/arm64).
- **Bedrock images:** an image block inside a tool result is supported by the adapter, but model support is documented only for some models; verify with one owner-approved call. At most 20 images per request, 3.75 MB each.

| Topic | Floci (local) | Real AWS |
|---|---|---|
| IAM | not enforced (unless enforcement is switched on) | enforced: PutObjectTagging gap would fail |
| KMS, SSE | not proven | SSE-S3 default; KMS only if required |
| S3 lifecycle expiry | rules stored, deletion not proven | objects expire |
| DynamoDB TTL | swept in about 60 s | TTL deletion is eventual |
| Bedrock image tool results | text tool results proven only | needs one canary call |
| VPC, security groups, IMDS | none | real; needs the settings above |

## 19. Browser image release identity (implemented; approval pending until a manifest is committed)

**What the image is.** `docker/browser/Dockerfile`: the official Playwright Python image `mcr.microsoft.com/playwright/python:v1.64.1-noble` (pinned by tag and by its multi-arch **index** digest), plus ACCA's hash-pinned Playwright client 1.64.1 (the client must equal the base tag's version; the Dockerfile asserts it and labels the image `ai-code-change-agent.playwright-version`) and an apt-installed, **unpinned** `iproute2` (only for the one-shot gateway-blackhole helper). The base also ships Firefox and WebKit, unused here (accepted: the run-time boundary, not the file list, is the control). The same image runs the proxy, the browser and the helper.

**Identity.** `release/browser-image.json` (`BrowserReleaseManifest`, `execution/docker/release_manifest.py`) holds `repository@digest` (the registry manifest digest of the single-platform image ACCA published: not the base image's index digest, and not the local image id), `platform`, `image_id`, `source_commit`, `build_run`, `playwright_version` and `browser_version` (the Chrome for Testing build it was verified with). A manifest is read once per process and changes only through a reviewed commit. Staging/production worker start (`composition.require_browser_image`, only with `BROWSER_ENABLED`): manifest present and valid (`browser_image_manifest_missing`/`_invalid`), `BROWSER_IMAGE` exactly the manifest reference (`browser_image_not_approved`; an unset value never falls back to the default tag), the local image has that id, platform and repo digest (`browser_image_mismatch`, `_platform_mismatch`, `_missing`, `_unverifiable`) and the image's Playwright label equals the manifest and this checkout's client (`browser_runtime_version_mismatch`). Nothing is pulled and nothing falls back. Every session container (browser, proxy, gateway helper) then runs by the manifest's image id. Development and test are unchanged. Not verified: signatures or provenance.

**Release.** `.github/workflows/browser-image-release.yml` (manual): build once, push to GHCR (`packages: write` in that job only), resolve exactly one digest; a second job on a fresh runner pulls that digest, logs out, runs the existing image check, `scripts/execution_release_candidate.py --profile browser` (Playwright label and Chrome build read from the pulled image by id with no network and a read-only root) and `scripts/linux_sandbox_acceptance.py --require-linux --profile browser` (the existing genuine-Linux, pin and zero-skip decision over `test_browser_runtime_docker.py` and `test_browser_login_redirect_docker.py`, run with `BROWSER_IMAGE` = the digest reference), and uploads the candidate and evidence. It approves nothing.

**Network.** The proxy additionally refuses 0.0.0.0/8, multicast, 240.0.0.0/4, ff00::/8, local-use NAT64 (64:ff9b:1::/48), Teredo (2001::/32) and IPv4-translated forms (::ffff:0:a.b.c.d, judged by the IPv4 address they carry). Private ranges stay allowed on purpose (internal websites), including CONNECT to any non-denied port on them: that is a product decision recorded as accepted here, not a gap closed.

**Rollback.** Restore a previously approved `release/browser-image.json` through review (its digest must still exist in the registry), load the image by digest on the host, restart the worker.

## 20. Combined Python + browser boundary review (policy changes)

Reviewed together: separate manifests, classes, caches and error codes (`execution_image_*`, `browser_image_*`); neither runtime can name the other's image (the Python image feeds workspace, sandbox, dependency and resolver-proxy containers; the browser image feeds the browser, its proxy and the gateway helper); no Jira, repository-profile or agent input selects an image, Docker option, proxy or session. Containers of the two runtimes share no mount, network, label prefix or reaper match; neither has the Docker socket; no secret enters either by environment or mount (a login password travels over `docker exec` stdin into the browser's memory).

**Private destinations (decision made by the review, owner to confirm the exceptions).** The browser's proxy used to allow private addresses everywhere, and it sits on the shared default bridge, so a page could reach other containers there. Now, unless `BROWSER_PRIVATE_NETWORKS=allow`, staging and production refuse RFC 1918, CGNAT, IPv6 unique-local (and their IPv4-mapped, NAT64 and 6to4 forms, so a name that resolves to one is refused too: no rebinding into the intranet), except the networks in `BROWSER_ALLOW_CIDRS`. Hard denies are checked first, so an exception can never unblock metadata, loopback, the Docker host or gateways. Development and test keep allowing private ranges (the local test site). **Which internal ranges production needs is a product decision: none are invented; with none configured, internal sites are refused.** The previous "internal addresses are allowed by design" text in `docs/SECURITY.md` now applies to development and to deployments that set `allow`.

**Allowed ranges.** `BROWSER_ALLOW_CIDRS` entries must lie inside RFC 1918 / unique-local and be at least /16 (IPv4) or /48 (IPv6): a broad entry (`10.0.0.0/8`, `0.0.0.0/0`) is refused at settings load, because the host's own LAN address is not otherwise denied. `BROWSER_PRIVATE_NETWORKS=allow` in staging/production starts with a `browser_private_networks_allowed` warning. The refused set also includes 198.18/15, 192.0.0.0/24 and fec0::/10.

**Traces and logs.** LangSmith tracing with the browser in staging/production now refuses to start without both hide flags (hiding is all-or-nothing: there is no selective redaction, and no complete secret redaction is claimed). The worker also removes every other environment name the SDK honours to turn tracing on or send it elsewhere (`LANGSMITH_TRACING_V2`, `LANGCHAIN_TRACING`, `LANGSMITH_RUNS_ENDPOINTS`, `LANGSMITH_OTEL_*`, `LANGCHAIN_API_KEY`). The runner's stderr is logged as a size only; a `destination_denied` detail reaches the model only as a short policy code; typed text and page content were already never logged.

**Side-effecting actions.** Classified: read-only `browser_open/snapshot/scroll/screenshot/console`; interactive `browser_click/fill/select` and `browser_login` (only with operator-provisioned credential references). The runner aborts every non-GET/HEAD request except the single login POST, so a submit cannot change server state; the remaining side effect is a GET that changes state. No per-action human approval exists (the agent has no checkpointer by design, and the platform's PLAN/FINAL gates are not per action); the agent cannot approve anything. Whether consequential GET-style actions need an approval step is recorded as an owner decision, not implemented.

**Python teardown.** The sandbox stop and workspace destroy are shielded from a second cancellation, kept alive by a strong reference, and the worker waits (up to 30 s) for any teardown a cancellation cut off before it exits; what is left is removed by the startup reapers.

**Accepted / documented.** The browser, dependency and egress reapers decide a worker is dead from the pid in their own pid namespace and the hostname: run one worker per host (per pid namespace); an unset `APP_ENV` means `development` (enforcement off, but development also requires the local emulator endpoint, which a real deployment does not have); interactive browser tools stay available in the planning phase; the browser seccomp profile is Playwright's (allows `clone`, `unshare`, `ptrace`), Python uses Docker's default.
