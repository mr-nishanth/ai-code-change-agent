# Jira webhook setup

Configure one Jira webhook that sends issue creation events (every issue type) to the webhook ingress: an API Gateway HTTP API route `POST /webhooks/jira` that invokes the native Python webhook Lambda ([ADR-016](decisions/ADR-016-native-lambda-webhook-ingress.md)).

| Item | Value |
|---|---|
| Jira site | `JIRA_BASE_URL` |
| Project keys | `JIRA_PROJECT_KEYS` (comma-separated; scope only: the issue names its repositories in its Summary, below) |
| Issue types | **All**: Story, Bug, Task, Epic and custom types (for example Feature). Only `JIRA_PROJECT_KEYS` scopes; there is no issue-type setting |
| Events | `jira:issue_created` (`JIRA_WEBHOOK_EVENT`); optionally **Comment: created** (`comment_created`, fixed; no setting) for review revisions ([below](#review-revisions-revise)). Leave **Comment: updated / deleted** unticked (they are recorded and ignored anyway) |
| Webhook name and JQL | Not visible to this project; check in Jira (Settings, System, WebHooks). Recommended JQL: `project in (<your keys>)` (every issue type is supported; add an `issuetype in (...)` clause only if you want to limit which types Jira sends; the same filter scopes comment events) |
| Callback URL | AWS: the `webhook_url` output of `infra/terraform/aws` ([aws/DEPLOY.md](aws/DEPLOY.md)). Locally: `https://<ngrok-host>/webhooks/jira` through `ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566` (`<apiId>` is printed by `scripts/deploy_webhook_lambda_floci.py`; `make tunnel-start` starts this tunnel and `make tunnel-status` prints the resulting URL). Never a plain `ngrok http 4566`, which exposes all of Floci |
| HMAC secret | `JIRA_WEBHOOK_SECRET` (the same secret value as before; configure the same value in the Jira webhook "Secret" field) |

## Repository declaration in the Summary

No Jira custom field is needed to choose repositories (the only optional field is the "Add tests" checkbox, [below](#task-option-add-tests-optional)). The issue's repositories come **only** from the keywords at the start of its Summary, for example `[billing] Fix invoice rounding` or `[automation, billing] Migrate the workflow` ([ADR-023](decisions/ADR-023-summary-keyword-repository-mapping.md)). Keywords are mapped to repositories by an operator. Format, mapping commands and refusal codes: [MULTI-REPOSITORY.md](MULTI-REPOSITORY.md#choosing-repositories-summary-keywords).

**Migration:** the former "Target Repositories" field and its setting are no longer read; remove the setting from `.env`. An issue without a declaration is refused with `repository_declaration_missing`; file a new issue.

## Task option: Add tests (optional)

By default no test is written or run. To let an issue ask for tests, create a **Checkboxes** custom field with one option named exactly `Add tests`, add it to the project's create and edit screens (by hand: team-managed projects cannot get fields through the API), set `JIRA_OPTIONS_FIELD=customfield_<number>` and restart the worker. Any other checked option blocks the attempt (`task_option_unrecognised`). The description is never read for an option.

## Request contract

- **Method and body:** `POST`, `Content-Type: application/json`, body at most `JIRA_WEBHOOK_MAX_BODY_BYTES`.
- **Signature:** header `X-Hub-Signature: sha256=<hex HMAC of the raw body>`, verified in constant time over the exact bytes received.
- **Delivery id:** header `X-Atlassian-Webhook-Identifier` is required and used for dedupe. `X-Atlassian-Webhook-Retry` and `X-Atlassian-Webhook-Flow` are recorded.
- **Payload:** the envelope `webhookEvent` plus `issue.id`, `issue.key`, `issue.fields.project.key` and `issue.fields.issuetype.name`. A `comment_created` delivery also needs `comment.id`, `comment.author.accountId` and `comment.body` (ADF or a string); its project comes from `issue.fields.project.key`, else from the issue key, and its type is checked only when present. The payload itself is never stored, only its SHA-256 (and, for a comment, a hash of id, author and text).

## Responses and duplicate behaviour

| Case | Result |
|---|---|
| Accepted | 200 `{"status":"accepted"}`. One receipt, one request and one intake job, in one transaction. |
| Same delivery id again, same body | 200 `duplicate`. Nothing new is written. |
| Same delivery id again, **different body** (checked after the signature, by SHA-256) | 422 `delivery_id_conflict` (not 409: Jira retries 409 up to five times). No job, outbox entry or guard is created or changed; a warning `webhook_delivery_id_reused` logs the delivery id, issue key and the first 12 characters of both hashes (never the body). Atlassian documents the identifier as the same across retries but not that retried bodies are identical; 422 is not in its retry list, so a conflicting delivery is not re-sent. |
| New delivery id for the same issue | 200 `duplicate`. Recorded as `DUPLICATE_ISSUE`; no second request or job. |
| Out of scope (project or event) | 200 `ignored`, with the reason recorded |
| Comment: ordinary text, `/revise` without usable feedback, platform report, `comment_updated`/`comment_deleted`, issue without a request | 200 `ignored` (`comment_not_a_command`, `comment_command_invalid`, `comment_from_bot`, `comment_event_not_executed`, `revision_request_unknown`); never executed |
| Comment: valid `/revise` on a known issue (any author; the worker authorises) | 200 `accepted`: comment guard, revision record and `code_change.revise` job in one transaction |
| Same comment again (new delivery id) | 200 `duplicate` (`DUPLICATE_COMMENT`), no second job |
| Same comment id with **another body** | 200 `conflict` (`COMMENT_CONFLICT`, warning `webhook_comment_conflict`), never re-run |
| Bad or missing signature | 401 with a generic body |
| Method other than `POST`, or another path | 404 from API Gateway (only `POST /webhooks/jira` is routed); the handler itself answers 405 for a non-POST event |
| Malformed request | 400 (`body_missing`, `delivery_id_invalid`, `payload_invalid`, or `event_invalid` / `body_encoding_invalid` for a malformed API Gateway event) |
| Wrong content type | 415 |
| Body too large | 413 |
| Webhook not configured | 503 |
| Database error or unexpected exception | 500 `internal_error` with no detail |

## Verification procedure (local)

1. Follow steps 1 to 4 of the [Local POC demo on Floci](#local-poc-demo-on-floci) below (Floci, deploy, the `--host-header` ngrok tunnel, the worker).
2. Create an issue of any type (for example a Bug) in `KAN`.
3. Expect, in the DynamoDB application table, one delivery record, one request item, and a `code_change.intake` job. There are no SQL tables named `jira_deliveries`, `code_change_requests` or `jobs`.

**Webhook delivery from real Jira** has not been recorded by this procedure. Webhook intake has been verified with unit tests of the Lambda handler (HTTP API payload 2.0 events) and DynamoDB integration tests on Floci. Outcome comments, which use the REST token and not the webhook, are a separate check in the next section.

## Review revisions (`/revise`)

[ADR-022](decisions/ADR-022-same-pr-review-revision.md). After ACCA opened a draft pull request for an issue (any type), its reporter or assignee can ask for a change **on the same pull request** with a Jira comment on that issue:

```
/revise Rename greet() to farewell() and update its test
```

- **Syntax:** the comment must **begin** with `/revise` (case-insensitive), followed by the feedback (required, at most 4000 characters, fixed; it may span lines). No feedback or a longer one is ignored by the webhook (recorded `comment_command_invalid`, no job). Text that merely contains `/revise` later in the comment is an ordinary comment.
- **Who (dynamic, no setting):** only the issue's **reporter or assignee**, read from Jira REST when the worker runs the revision and again right before the push. Anyone else gets one short reply (`revision_not_authorized`) and nothing runs. The author comes from the signed payload and must match Jira's REST copy; naming an account in the comment does nothing. ACCA's own account is always ignored. No accountId list needs to be configured: enabling **Comment: created** on the webhook is the only setup.
- **Jira setup:** tick **Comment: created** on the same admin webhook (same URL, same secret, same JQL). Leave updated/deleted unticked. The REST account needs **Browse Projects** to re-read the comment and **Add Comments** for the reply.
- **Same issue vs new issue:** a revision is for follow-up review findings on the open draft PR of a single-repository issue: same issue, same branch, one new commit, no second PR. File a **new issue** for new scope, for a closed or merged PR, for a multi-repository issue (refused with `revision_multirepo_unsupported`), when the revision limit is reached, or when someone pushed to the PR branch (`pr_head_changed`: a person decides first).
- **What happens:** the worker re-reads the comment, checks the PR is open and still at the head ACCA delivered, reserves a revision slot (`AGENT_MAX_REVIEW_REVISIONS`, default 3 per PR; consumed only when the agent starts), runs a new attempt from the PR head with the feedback as untrusted input (plan, gates, validation, FINAL gate as configured), fast-forwards the branch (never a force push) and posts one result comment (`revision-<id>-result`). A refused authorised command gets one short reply (`revision-<id>-rejected`). If the revision asks for tests that cannot run (packages cannot be installed) and the pull request's tests had passed, nothing is pushed (`revision_tests_not_runnable`).
- **Edits and deletions:** do not edit a revision comment: ACCA re-reads it before the claim, before every agent run and before the push; an edit seen then is refused (`revision_comment_edited`), and costs a slot only if the agent had already started. Post a new one instead. Editing or deleting a comment after its revision ran changes nothing; an edit is never re-run. A comment deleted before the worker reads it is refused (`revision_comment_unavailable`). A role/group-restricted comment or a Jira Service Management internal note is refused (`revision_comment_restricted`).
- **Local check without Jira:** `uv run python scripts/send_test_webhook.py --revise "fix it" --author <accountId> --issue-key KAN-n --issue-id <id>` posts a signed `comment_created` delivery for an existing issue.

## Reporting (optional)

With Jira REST configured, ACCA adds one outcome comment through `POST /rest/api/3/issue/{key}/comment`. The API token's account needs the **Add Comments** permission in `KAN`. Verified live on KAN-7, KAN-8 and KAN-9. Multi-repository parents also read the issue comments (`GET /rest/api/3/issue/{key}/comment`) to reconcile an uncertain POST, so the account also needs **Browse Projects**.

## Local POC demo on Floci

No real AWS is needed: Floci runs the HTTP API and the webhook Lambda, and ngrok exposes the one route to Jira. The full walkthrough, including the worker and teardown, is in [GETTING-STARTED.md](GETTING-STARTED.md#10-local-poc-demo-on-floci).

Shortcut: `make local-up` runs steps 1, 2 and 4 (Floci, bootstrap, Lambda deploy, the worker), `make tunnel-start` runs step 3 (the `--host-header` tunnel) and `make tunnel-status` prints the Jira webhook URL. Nothing configures Jira: copy that URL into the Jira webhook settings yourself. `make local-down` stops the worker and the tunnel. This is the optional test of real Jira Cloud delivery. A local end-to-end run needs no tunnel: `make run-issue ISSUE=..` (docs/LOCAL-POC.md). The steps below are what the targets run.

1. Start Floci and bootstrap it (`make floci-up`, `make floci-bootstrap`): `docker compose -f infra/docker-compose.yml up -d --wait`, then `sh infra/floci/init/bootstrap.sh`.
2. Deploy the Lambda (`make lambda-deploy`): `uv run python scripts/deploy_webhook_lambda_floci.py`. This creates or updates the function `acca-local-jira-webhook`, the HTTP API `acca-local-webhook` and the role `acca-local-webhook-lambda` on Floci only. The webhook settings come from `.env` and the secret is never printed. The script prints the API id and the local invoke URL `http://127.0.0.1:4566/execute-api/<apiId>/$default/webhooks/jira`.
3. Run `ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566` (`make tunnel-start` runs it in the background with the API id filled in; `make tunnel-status` prints the public URL) and set the Jira webhook URL to `https://<ngrok-host>/webhooks/jira`, with event *issue created* and secret `JIRA_WEBHOOK_SECRET`. Do not drop `--host-header`: a plain `ngrok http 4566` exposes every Floci service (DynamoDB, S3, IAM) without authentication. With the header, any path except `POST /webhooks/jira` gets 404.
4. Start the worker: `caffeinate -i uv run ai-code-change worker` (`make worker-start` runs it in the background under `caffeinate`, log in `var/log/worker.log`; `make logs` follows it, `make worker-stop` stops it gracefully).
5. Check the route without Jira: `uv run python scripts/send_test_webhook.py` (`make test-webhook`) posts a signed synthetic `jira:issue_created` delivery and prints `HTTP 200 {"status": "accepted", ...}`. Repeating it with `--delivery-id <id>` gives `duplicate`. Use `--url https://<ngrok-host>/webhooks/jira` to go through the tunnel. The worker reads the issue from Jira, so with the worker running, pass a real issue's `--issue-key` and `--issue-id`. The delivery creates a real request and intake job, so `make test-webhook` (no arguments) leaves a job for the worker to pick up.
6. Create an issue (any type, for example a Bug) in Jira. Expect the delivery, request and `code_change.intake` job in `acca-local-app`, the worker's `job_claimed` log, then the draft PR and the Jira comment.
7. Tear down with `make local-down` (worker and tunnel), then `make lambda-delete` (`uv run python scripts/deploy_webhook_lambda_floci.py --delete`). It removes only the function, the HTTP API and the role.
