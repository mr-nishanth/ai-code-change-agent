"""Send one signed synthetic Jira `jira:issue_created` delivery to the webhook (no Jira, no GitHub),
or with --revise a `comment_created` delivery carrying an `/acca revise` command (ADR-022).

    uv run python scripts/send_test_webhook.py [--url URL] [--project KEY] [--issue-key KEY]
        [--issue-id ID] [--issue-type Story] [--delivery-id ID]
        [--revise FEEDBACK --author ACCOUNT_ID [--comment-id ID]]

The body is signed like Jira Cloud does (`X-Hub-Signature: sha256=<HMAC-SHA256 of the raw body>`)
with JIRA_WEBHOOK_SECRET from Settings (.env, read in-process; never printed) and carries a fresh
`X-Atlassian-Webhook-Identifier` unless --delivery-id repeats one. Without --url it posts to the
local invoke URL of the HTTP API deployed by scripts/deploy_webhook_lambda_floci.py. Prints the
HTTP status and the response body.

An accepted delivery records a request and an intake job in the application table; a running
worker then picks the job up and reads the issue from Jira, so use a real issue's key and id when
the worker runs, or expect that job to fail."""

import argparse
import hashlib
import hmac
import json
import secrets
import sys
import uuid
from pathlib import Path

import httpx
from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:  # run as a file: make the scripts package importable
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.deploy_webhook_lambda_floci import (  # noqa: E402
    FLOCI_ENDPOINT,
    DeployError,
    Deployment,
    Names,
    find_api_ids,
    floci_clients,
    load_settings,
)

EVENT = "jira:issue_created"


def local_url(endpoint: str = FLOCI_ENDPOINT, api_name: str = Names().api) -> str:
    """The path-form invoke URL of the deployed HTTP API on Floci."""
    ids = find_api_ids(floci_clients(endpoint), api_name)
    if len(ids) != 1:
        msg = f"expected one HTTP API named {api_name} on Floci, found {len(ids)}; deploy first"
        raise DeployError(msg)
    return Deployment(function_arn="", api_id=ids[0], endpoint=endpoint).path_url


def payload(project: str, issue_key: str, issue_id: str, issue_type: str) -> bytes:
    return json.dumps(
        {
            "webhookEvent": EVENT,
            "issue": {
                "id": issue_id,
                "key": issue_key,
                "fields": {
                    "summary": "Synthetic issue from scripts/send_test_webhook.py",
                    "project": {"key": project},
                    "issuetype": {"name": issue_type},
                },
            },
        }
    ).encode()


def comment_payload(
    project: str, issue_key: str, issue_id: str, comment_id: str, author: str, text: str
) -> bytes:
    """A `comment_created` delivery whose ADF body starts with the given text."""
    return json.dumps(
        {
            "webhookEvent": "comment_created",
            "issue": {"id": issue_id, "key": issue_key, "fields": {"project": {"key": project}}},
            "comment": {
                "id": comment_id,
                "author": {"accountId": author},
                "body": {
                    "type": "doc",
                    "version": 1,
                    "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}],
                },
            },
        }
    ).encode()


def signature(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="POST one signed synthetic Jira delivery.")
    parser.add_argument("--url", help="webhook URL (default: the local Floci invoke URL)")
    parser.add_argument(
        "--project", help="Jira project key (default: alphabetically first of JIRA_PROJECT_KEYS)"
    )
    parser.add_argument("--issue-key", help="issue key (default: <project>-<random number>)")
    parser.add_argument("--issue-id", help="numeric issue id (default: random)")
    parser.add_argument("--issue-type", default="Story")
    parser.add_argument("--delivery-id", help="X-Atlassian-Webhook-Identifier (default: new)")
    parser.add_argument(
        "--revise",
        metavar="FEEDBACK",
        help="send '/acca revise FEEDBACK' as comment_created on --issue-key/--issue-id",
    )
    parser.add_argument("--author", help="the comment author's Jira accountId (with --revise)")
    parser.add_argument("--comment-id", help="numeric comment id (default: random)")
    args = parser.parse_args(argv)
    if args.revise is not None and not (args.author and args.issue_key and args.issue_id):
        print("send failed: --revise needs --author, --issue-key and --issue-id", file=sys.stderr)
        return 1
    try:
        settings = load_settings()
        secret = settings.jira_webhook_secret
        if secret is None:
            raise DeployError("JIRA_WEBHOOK_SECRET is not set (in .env)")
        project = args.project or min(settings.jira_project_keys, default="")
        if not project:
            raise DeployError("pass --project or set JIRA_PROJECT_KEYS")
        url = args.url or local_url()
    except (DeployError, ClientError) as exc:
        print(f"send failed: {exc}", file=sys.stderr)
        return 1
    except BotoCoreError as exc:  # Floci unreachable, timeouts: no traceback
        print(f"send failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    number = 900_000 + secrets.randbelow(100_000)
    issue_key = args.issue_key or f"{project}-{number}"
    issue_id = args.issue_id or str(number)
    delivery_id = args.delivery_id or str(uuid.uuid4())
    if args.revise is not None:
        comment_id = args.comment_id or str(800_000 + secrets.randbelow(100_000))
        event = f"comment_created (comment {comment_id} by {args.author})"
        text = f"/acca revise {args.revise}"
        body = comment_payload(project, issue_key, issue_id, comment_id, args.author, text)
    else:
        event = EVENT
        body = payload(project, issue_key, issue_id, args.issue_type)
    headers = {
        "Content-Type": "application/json",
        "X-Hub-Signature": signature(body, secret.get_secret_value()),
        "X-Atlassian-Webhook-Identifier": delivery_id,
    }
    print(f"POST {url}")
    print(f"delivery {delivery_id}: {event} {issue_key} (id {issue_id}, {args.issue_type})")
    try:
        response = httpx.post(url, content=body, headers=headers, timeout=60.0)
    except httpx.HTTPError as exc:
        print(f"send failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(f"HTTP {response.status_code}")
    print(response.text)
    return 0 if response.status_code == 200 else 1


if __name__ == "__main__":
    raise SystemExit(main())
