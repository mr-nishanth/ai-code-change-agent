"""Send a signed `jira:issue_created` delivery built from a REAL, existing Jira Story.

    uv run python -m scripts.jira_webhook_simulator.cli --issue KAN-35 [--target local-api]
        [--url URL] [--delivery-id ID] [--dry-run]

Unlike scripts/send_test_webhook.py (synthetic key, id and summary; no Jira call), this reads the
Story from Jira Cloud with the same read-only REST client the worker uses
(JIRA_BASE_URL/JIRA_EMAIL/JIRA_API_TOKEN from Settings) and puts its real id, key, project, issue
type, summary, description and other fields into the event, the way Jira Cloud would. It never
creates or edits a Jira issue, and it never falls back to a synthetic Story: when the fetch fails,
nothing is sent.

The body is serialized exactly once and those bytes are signed
(`X-Hub-Signature: sha256=<HMAC-SHA256>` with JIRA_WEBHOOK_SECRET) and sent. The issue's project
is checked against JIRA_PROJECT_KEYS before sending, like the webhook does (every issue type is
accepted), and its Summary declaration against the repository mapping table, like the worker does
(also with --dry-run, so Floci must be up). --target local-api (the default) posts to the invoke
URL of the HTTP API deployed on Floci by scripts/deploy_webhook_lambda_floci.py; --url overrides it
(loopback only).

The webhook stores only the delivery and a job; the worker later re-reads the authoritative Story
by its key. Credentials and the secret are never printed. Exit codes: 0 accepted or duplicate
(or dry run), 1 failure, 2 refused before sending (bad key, project or repository declaration).
"""

import argparse
import asyncio
import hashlib
import hmac
import json
import re
import sys
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

import httpx
from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:  # run as a file: make the scripts package importable
    sys.path.insert(0, str(PROJECT_ROOT))

from ai_code_change_agent.application.jira.errors import JiraIntegrationError  # noqa: E402
from ai_code_change_agent.application.repositories.diagnostics import live_guidance  # noqa: E402
from ai_code_change_agent.application.repositories.live_resolver import (  # noqa: E402
    selection_failure,
)
from ai_code_change_agent.application.repositories.summary_selection import (  # noqa: E402
    RepositoryMappingReader,
    resolve_summary,
)
from ai_code_change_agent.cli.stores import CliStores  # noqa: E402
from ai_code_change_agent.core.config import Settings  # noqa: E402
from ai_code_change_agent.domain.repositories.selection import (  # noqa: E402
    RepositorySelectionError,
)
from ai_code_change_agent.domain.webhooks.models import PersistenceError  # noqa: E402
from ai_code_change_agent.integrations.jira.authentication import BasicAuthenticator  # noqa: E402
from ai_code_change_agent.integrations.jira.client import (  # noqa: E402
    JiraClientConfig,
    JiraHttpClient,
)
from ai_code_change_agent.integrations.jira.issues import BASE_FIELDS  # noqa: E402
from scripts.deploy_webhook_lambda_floci import DeployError, load_settings  # noqa: E402
from scripts.send_test_webhook import local_url  # noqa: E402

EVENT = "jira:issue_created"
ISSUE_KEY = re.compile(r"[A-Z][A-Z0-9_]{1,31}-[1-9][0-9]{0,9}")
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
EXIT_OK, EXIT_FAILED, EXIT_REFUSED = 0, 1, 2


class RefusedError(Exception):
    """The Story or the request is not one the webhook would accept; nothing was sent."""


def fetch_issue(
    settings: Settings, issue_key: str, *, transport: httpx.AsyncBaseTransport | None = None
) -> dict[str, Any]:
    """The raw Jira REST issue (`GET /rest/api/3/issue/{key}`), read-only, same client and limits
    as the worker. Raises DeployError without Jira REST settings and JiraIntegrationError on
    failure."""
    base_url, email, token = settings.jira_base_url, settings.jira_email, settings.jira_api_token
    if not (base_url and email and token):
        raise DeployError("JIRA_BASE_URL, JIRA_EMAIL and JIRA_API_TOKEN must be set (in .env)")
    fields = [*BASE_FIELDS]
    if settings.jira_options_field:
        fields.append(settings.jira_options_field)
    config = JiraClientConfig(
        base_url=base_url,
        connect_timeout_seconds=settings.jira_connect_timeout_seconds,
        read_timeout_seconds=settings.jira_read_timeout_seconds,
        max_retries=settings.jira_max_retries,
        max_response_bytes=settings.jira_max_response_bytes,
    )

    async def run() -> dict[str, Any]:
        client = JiraHttpClient(config, BasicAuthenticator(email, token), transport=transport)
        try:
            return await client.get_json(
                f"/rest/api/3/issue/{quote(issue_key, safe='')}",
                params={"fields": ",".join(fields)},
                operation="simulator_get_issue",
            )
        finally:
            await client.aclose()

    return asyncio.run(run())


def check_story(issue: dict[str, Any], issue_key: str, settings: Settings) -> None:
    """The fetched issue is the requested one, in an allowed project (any issue type)."""
    fields = issue.get("fields")
    if not isinstance(fields, dict) or not issue.get("id") or not issue.get("key"):
        raise RefusedError("Jira returned an issue without id, key or fields")
    if issue["key"] != issue_key:  # moved issues answer under their new key
        msg = f"Jira returned {issue['key']} for {issue_key} (moved issue?); use the new key"
        raise RefusedError(msg)
    project = (fields.get("project") or {}).get("key")
    if project not in settings.jira_project_keys:
        allowed = ", ".join(sorted(settings.jira_project_keys)) or "none"
        raise RefusedError(f"project {project} is not in JIRA_PROJECT_KEYS ({allowed})")


def repository_mappings(settings: Settings) -> RepositoryMappingReader:
    return CliStores(settings).repository_mappings()


def check_repositories(issue: dict[str, Any], settings: Settings) -> None:
    """The Summary declares only mapped, enabled repositories, decided exactly as the worker
    does. A delivery it would BLOCK still uses up the Story, so it is not sent."""
    summary = issue["fields"].get("summary")
    try:
        asyncio.run(resolve_summary(summary, repository_mappings(settings)))
    except RepositorySelectionError as exc:
        failed = selection_failure(exc)
        detail = f" ({failed.detail})" if failed.detail != failed.failure_code else ""
        guidance = "".join(f"\n  {line}" for line in live_guidance(failed))
        msg = f"repository not selected: {failed.failure_code}{detail}.{guidance}"
        raise RefusedError(msg) from None


def printable(text: object, limit: int = 200) -> str:
    """Jira text made safe for a terminal: control and escape characters dropped, length capped."""
    clean = "".join(ch for ch in str(text or "") if ch.isprintable()).strip()
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"


def build_event(issue: dict[str, Any], *, now_ms: int | None = None) -> dict[str, Any]:
    """A Jira Cloud-shaped `jira:issue_created` envelope carrying the real issue as Jira sent it."""
    return {
        "timestamp": now_ms if now_ms is not None else int(time.time() * 1000),
        "webhookEvent": EVENT,
        "issue_event_type_name": "issue_created",
        "issue": {
            "id": str(issue["id"]),
            "self": issue.get("self"),
            "key": issue["key"],
            "fields": issue["fields"],
        },
    }


def serialize(event: dict[str, Any]) -> bytes:
    """The one serialization of the event: these exact bytes are signed and sent."""
    return json.dumps(event, separators=(",", ":"), ensure_ascii=False).encode()


def signature(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def require_loopback(url: str) -> None:
    """The simulator only targets the local stack, never a public or remote URL."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or parts.hostname not in LOOPBACK_HOSTS:
        raise RefusedError("--url must be an http(s) URL on 127.0.0.1 or localhost")


def describe_response(response: httpx.Response) -> tuple[int, str]:
    """(exit code, one sanitized line). Only the documented fields of the reply are shown."""
    try:
        data = response.json()
    except ValueError:
        data = None
    if response.status_code in (200, 202) and isinstance(data, dict):
        status = data.get("status")
        delivery = data.get("deliveryId")
        reason = f" ({data['reason']})" if data.get("reason") else ""
        if status == "accepted":
            return EXIT_OK, f"accepted: delivery {delivery} stored with an intake job{reason}"
        if status == "duplicate":
            return EXIT_OK, f"duplicate: delivery {delivery} already received; no new job{reason}"
        if status == "ignored":
            return EXIT_FAILED, f"ignored by the webhook: delivery {delivery}{reason}"
    if isinstance(data, dict) and isinstance(data.get("error"), dict):
        return EXIT_FAILED, f"rejected: {data['error'].get('code')}"
    return EXIT_FAILED, "unexpected reply from the webhook"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch a real Jira Story and post a signed jira:issue_created delivery for it."
    )
    parser.add_argument("--issue", required=True, help="existing Jira issue key, e.g. KAN-35")
    parser.add_argument(
        "--target",
        choices=["local-api"],
        default="local-api",
        help="local-api: the webhook HTTP API deployed on Floci (default)",
    )
    parser.add_argument("--url", help="loopback webhook URL overriding --target")
    parser.add_argument("--delivery-id", help="X-Atlassian-Webhook-Identifier (default: new)")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="fetch, validate, build and sign, but do not send",
    )
    args = parser.parse_args(argv)
    issue_key = args.issue.strip().upper()
    if not ISSUE_KEY.fullmatch(issue_key):
        print(f"refused: {args.issue!r} is not a Jira issue key like KAN-35", file=sys.stderr)
        return EXIT_REFUSED
    try:
        settings = load_settings()
        secret = settings.jira_webhook_secret
        if secret is None:
            raise DeployError("JIRA_WEBHOOK_SECRET is not set (in .env)")
        if args.url:
            require_loopback(args.url)
        issue = fetch_issue(settings, issue_key)
        check_story(issue, issue_key, settings)
        check_repositories(issue, settings)
    except RefusedError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return EXIT_REFUSED
    except JiraIntegrationError as exc:
        print(f"Jira fetch failed: {exc.code}; nothing was sent", file=sys.stderr)
        return EXIT_FAILED
    except DeployError as exc:
        print(f"simulator failed: {exc}", file=sys.stderr)
        return EXIT_FAILED
    except (PersistenceError, ClientError, BotoCoreError) as exc:
        reason = type(exc).__name__
        print(f"repository mappings not readable: {reason}; nothing was sent", file=sys.stderr)
        return EXIT_FAILED

    fields = issue["fields"]
    body = serialize(build_event(issue))
    delivery_id = args.delivery_id or str(uuid.uuid4())
    headers = {
        "Content-Type": "application/json",
        "X-Hub-Signature": signature(body, secret.get_secret_value()),
        "X-Atlassian-Webhook-Identifier": delivery_id,
    }
    print(
        f"story {issue['key']} (id {issue['id']}, project {fields['project']['key']}, "
        f"{fields['issuetype']['name']}): {printable(fields.get('summary'))}"
    )
    print(f"event {EVENT}, {len(body)} bytes, body sha256 {hashlib.sha256(body).hexdigest()[:16]}")
    print(f"delivery {delivery_id}")
    if args.dry_run:
        print("dry run: signed, not sent")
        return EXIT_OK
    try:
        url = args.url or local_url()
    except (DeployError, ClientError) as exc:
        print(f"simulator failed: {exc}", file=sys.stderr)
        return EXIT_FAILED
    except BotoCoreError as exc:  # Floci unreachable
        print(f"simulator failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_FAILED
    print(f"POST {url}")
    try:
        response = httpx.post(url, content=body, headers=headers, timeout=60.0)
    except httpx.HTTPError as exc:
        print(f"send failed: {type(exc).__name__}", file=sys.stderr)
        return EXIT_FAILED
    code, line = describe_response(response)
    print(f"HTTP {response.status_code}: {line}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
