# Getting started: setup and run

## Fresh-clone checklist

Run every command from the repository root (`make` does; `.env` is read from the current directory). Clone into a path with **no spaces and no non-ASCII characters**: the workspace mount refuses such a path (`workspace_root_characters_unsupported`).

```bash
git clone <repository-url> ~/code/ai-code-change-agent && cd ~/code/ai-code-change-agent
make doctor                              # read-only: uv, Python 3.12, Docker CLI and daemon, CPU architecture, CA variables; needs only python3
sh scripts/install-uv-macos.sh           # only if doctor reports uv missing: asks "brew install uv? [y/N]"; refuses without a terminal unless --yes
make install                             # uv sync --locked
make graphify-setup                      # pre-commit hook that keeps the committed code graph current (GRAPHIFY.md)
cp .env.example .env && chmod 600 .env   # fill in values (section 2); never commit .env
make infra-up infra-bootstrap            # Floci, then tables, queue + DLQ, bucket (idempotent); `make local-prepare` also deploys the webhook Lambda
make image-build                         # execution image; skipped when the tag exists, FORCE=1 rebuilds; behind TLS inspection see "Corporate CA" below
# no registration step: grant the repository to its owner's GitHub PAT ("Only select repositories", GITHUB_PAT_TOKENS) and select it in the Story's "Target Repositories" field (JIRA_REPOSITORY_FIELD)
make worker-start                        # optional: make run-story starts the worker itself when none runs
make run-story ISSUE=KAN-123 DRY_RUN=1   # checks + read-only preflight; sends nothing
make run-story ISSUE=KAN-123             # sends the signed event; no terminal prompt, no retyped key
```

Notes:
- `make doctor` and the `uv` targets tell you what to do when `uv` is missing (`brew install uv` or the official instructions) instead of failing with `make: uv: No such file`. `python3 scripts/doctor.py --explain "<error text>"` classifies a pasted error (missing uv, TLS verification, missing Python, network). The minimum `uv` version doctor checks is 0.9.0; that number is not yet verified against this lock file.
- `make image-check` runs before `worker`, `worker-start` and `run-story` (including `DRY_RUN=1`). With the image missing they stop with `Run: make image-build`. `make image-status` shows the execution and browser image, tag and short id. `make image-build-browser` builds the optional browser image.
- **Storage paths.** `WORKSPACE_ROOT` and `ARTIFACT_ROOT` take an absolute path, `~/...` or an explicit `./...` relative to the checkout (not to the current directory). `.env.example` ships `./var/workspaces` and `./var/artifacts`, so a fresh clone needs no edit. A bare `var/x`, `..` and `~otheruser` are refused. `REFERENCE_SOURCES_FILE` and `LLM_PRICING_FILE` also resolve relative to the checkout. `BROWSER_CREDENTIALS_FILE` stays absolute only. An absolute path copied from another laptop fails with `storage_root_parent_missing`; use the `./var/...` form.
- **`make run-story` and external writes.** It no longer asks you to retype the key: `ISSUE=` is the target and `DRY_RUN=1` is the way to inspect first. If `CODE_CHANGE_DELIVERY_ENABLED`, `GITHUB_PR_CREATE_ENABLED` or `JIRA_REPORTING_ENABLED` are true, the worker **opens a real draft PR and posts a real Jira comment**; the summary prints "External writes enabled by configuration" first. Set those flags to `false` to run without external writes. The workflow's own approval gates and budget still apply.

### Naming the repository in a Story

A Story needs no registration. It selects its repositories in the Jira multi-select field configured as `JIRA_REPOSITORY_FIELD` (for example "Target Repositories", `customfield_10067`), and the fine-grained PAT **of each repository's owner** decides whether ACCA may touch it (setup: [SETUP-GITHUB-PAT.md](SETUP-GITHUB-PAT.md)). The description is never read for a repository ([ADR-021](decisions/ADR-021-owner-scoped-credentials-and-jira-field-repository-selection.md)).

- Each option's value is exactly `owner/repo`: owner of letters, digits and single hyphens (at most 39), repository `[A-Za-z0-9._-]` (1 to 100, never `.`, `..`, a trailing `.` or a `.git` suffix). A Jira administrator creates one option per repository.
- **One** selected value is a single-repository run; **several** are a multi-repository fan-out in selection order ([MULTI-REPOSITORY.md](MULTI-REPOSITORY.md)).
- Find the field id read-only: `GET /rest/api/3/field/search?query=Target%20Repositories` (or `GET /rest/api/3/issue/KAN-n?fields=customfield_10067`); see [SETUP-JIRA-WEBHOOK.md](SETUP-JIRA-WEBHOOK.md#target-repositories-field).

Example Story:

```text
Summary: Reject negative quantities in the cart API
Target Repositories: acme/shop-service      (the Jira field, not a description line)
Description:
Adding a negative quantity to the cart must return HTTP 422 instead of silently clamping it.
Acceptance: a test in tests/test_cart.py covers it; existing tests still pass.
```

Selection rules (`domain/repositories/selection.py`; deterministic, no model, no network, no project-mapping fallback and no default repository): the canonical owner/name casing and the immutable GitHub repository id come from GitHub, not from the Story; a value is never repaired (no wrapping punctuation, URL or separator is stripped) and an invalid value is never echoed into Jira.

**Migrating existing Stories:** a Story that names its repository only with a `Repository: owner/repo` description line no longer starts (`repository_field_empty` or `repository_field_missing`). Select the repositories in the field and file a new Story; an existing description line is ignored (it can no longer override or add a repository).

If intake cannot start, the Jira comment says `Reason: <code> (<owner/repo>)`, `Fix: ...` and `Retryable: no`. Codes and fixes:

| Code | Cause | Fix |
|---|---|---|
| `repository_field_missing` | Jira did not return the field (wrong id, not on the screen or context) | fix `JIRA_REPOSITORY_FIELD` or the field's configuration |
| `repository_field_empty` | no repository selected | select at least one, then create a new Story |
| `repository_field_invalid_type` | the field is not a (multi-)select list | configure a multi-select field |
| `repository_reference_invalid` | an option is a URL, `.git`, has another separator, bad characters or shape | a Jira administrator fixes the option to `owner/repo` |
| `repository_reference_duplicate` | the same repository selected twice (case-insensitive) | select it once |
| `github_owner_not_configured` | no token for the repository's owner (nothing was sent) | add a token for that owner to `GITHUB_PAT_TOKENS`, restart the worker |
| `repository_not_accessible` | GitHub answered 404 (or another refusal): misspelt, deleted, or **not selected in the owner's PAT** (a public repository must also be in that token's list) | fix the option; add the repository to that token's "Only select repositories" |
| `github_access_denied` | 403, or no read permission | check the token's selection and permissions; an organisation may need to approve the token |
| `github_push_permission_missing` | GitHub reports no write permission for the token user | grant write access |
| `github_grant_unverifiable` | a public repository, and the owner's token's repository list (`GET /user/repos`) could not be read | check the token (organisation approval, SSO) |
| `dependency_ambiguous_repository` | a bare dependency name matches two selected repositories (`acme/api`, `globex/api`) | write `owner/name` in "Depends on" |
| `github_credential_invalid` | 401: expired, revoked or mistyped token of that owner | issue a new token, update `GITHUB_PAT_TOKENS`, restart the worker |
| `github_rate_limited` | 429, or 403 with a rate-limit signal | **retried automatically**; `Retry-After` / `x-ratelimit-reset` honoured (cap 900 s) |
| `github_unavailable` | 5xx, timeout, transport error, unusable body | **retried automatically** |
| `repository_profile_unsupported` | repository archived, or its primary language is reported as not Python | unarchive it or name a Python repository (a repository reporting no language is accepted) |
| `repository_identity_changed` | a retry found the stored name now answering with another repository id | file a new Story |

Retries (`JOB_MAX_ATTEMPTS`, default 3) re-check live but keep the stored identity (provider, owner/name, GitHub repository id, default branch). A Story that is edited to another repository after intake does not change the target. The terminal codes `repository_operation_not_authorized`, `github_required_permission_missing`, `github_token_invalid`, `repository_identity_changed` and `repository_archived` can also appear later, from the baseline read or delivery; see [SETUP-GITHUB-PAT.md](SETUP-GITHUB-PAT.md#diagnosing-github-permission-errors).

There is no repository registry (ADR-020): nothing is registered, mapped or enabled, and `make run-story` runs the same live check in its preflight. An attempt that has no stored target (it can only be an old local row) fails closed with `repository_target_missing`; file the Story again.

### Corporate CA and TLS inspection (Netskope and similar)

Behind a TLS-inspecting proxy the Python wheel index and the base-image build fail certificate verification. The project never turns verification off (no `--trusted-host`, no `verify=False`, no insecure flags). Instead:

1. Ask IT for your organisation's **root CA PEM** and keep it outside the repository, for example `~/certs/corp-root.pem`. It is never committed.
2. For `uv` on your machine: `export UV_NATIVE_TLS=1` (use the macOS keychain) or `export SSL_CERT_FILE=~/certs/corp-root.pem`.
3. For the project's containers: set `ACCA_CORPORATE_CA_FILE=~/certs/corp-root.pem` (absolute or `~/`; relative paths are refused) in `.env` and in the shell that runs `make image-build`.
   - **Image build:** the PEM is passed as the BuildKit secret `corporate_ca` and exists only inside the dependency-install step, as a temporary bundle (system bundle plus your CA) deleted in the same step. It is not in any layer, `/tmp` or environment of the image, and `update-ca-certificates` is not used. Hash checking stays on.
   - **Dependency resolver:** certificate blocks only are taken from the PEM (keys and other text dropped, at most 1 MiB), added to the resolver container's default trust store in a private 0600 temporary file, mounted read-only with `PIP_CERT` and `SSL_CERT_FILE`, and removed afterwards. The installer, the coding sandbox and the egress proxy are unchanged.

Troubleshooting dependency failures:

| Code | Meaning | What to do |
|---|---|---|
| `dependency_tls_certificate_error` (TLS_CERTIFICATE_ERROR) | the resolver rejected the index certificate | set `ACCA_CORPORATE_CA_FILE` to the root PEM of the inspecting proxy (if it is already set, it is the wrong or incomplete root) |
| `dependency_wheel_unavailable` (WHEEL_UNAVAILABLE) | no matching wheel, and no TLS or network marker | the package has no wheel for this platform or version; not a certificate problem |
| `dependency_network_error` (DEPENDENCY_NETWORK_ERROR) | the detail is a reason token such as `proxy_denied`, `name_resolution`, `connection_refused`, `timeout` | check network, VPN and the proxy allow-list for the index host |

Not verified: a real Netskope-intercepted fetch (the tests use a throwaway CA and a local HTTPS index), the checklist on a second laptop, and the host-side metadata check (`dependency_metadata_unavailable` can still occur under interception, because it runs in the worker's own trust store; point `SSL_CERT_FILE` at the PEM for the worker if it does).

## 1. Prerequisites

- **Local tools:** Python 3.12, [uv](https://docs.astral.sh/uv/), Docker Desktop (`make doctor` checks them), ngrok only for the optional Jira Cloud webhook test. Optional debugging tools: [DOCKER-DEBUGGING.md](DOCKER-DEBUGGING.md).
- **Accounts:** a Jira Cloud site, a GitHub fine-grained personal access token granted to the repositories you want to change ([SETUP-GITHUB-PAT.md](SETUP-GITHUB-PAT.md)), and an Anthropic API key (local) or AWS Bedrock access (staging and production).

## 2. Install and configure

```bash
make install                                # uv sync --locked
cp .env.example .env && chmod 600 .env      # fill in values; never commit .env; read from the current directory
```

Minimum `.env` values:
- **AWS (local Floci):** `ACCA_AWS_ENDPOINT_URL=http://127.0.0.1:4566` (required in development and test) and the `ACCA_*` table, queue and bucket names (the `.env.example` defaults match the bootstrap).
- **Jira:** `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_WEBHOOK_SECRET`, `JIRA_PROJECT_KEYS`.
- **GitHub:** `GITHUB_PAT_TOKENS` (one fine-grained PAT per repository owner, JSON `{"owner":"github_pat_..."}`; each: Metadata read, Contents read/write, Pull requests read/write), or the legacy `GITHUB_PAT_TOKEN` with `GITHUB_PAT_TOKEN_OWNER` (required with it; an old `.env` with only `GITHUB_PAT_TOKEN` fails at startup until the owner is set). Which to use, formats and three worked examples: [CONFIGURATION.md](CONFIGURATION.md#repository-field-and-github-tokens-how-to-configure).
- **Repository field:** `JIRA_REPOSITORY_FIELD` (the "Target Repositories" multi-select id, `customfield_<number>`; required by the worker).
- **Model:** `LLM_PROVIDER=anthropic`, `LLM_MODEL=claude-haiku-5-5`, `ANTHROPIC_API_KEY`. For production use `LLM_PROVIDER=bedrock` with `BEDROCK_REGION` and AWS credentials.
- **Workspaces:** `WORKSPACE_ROOT`, `ARTIFACT_ROOT` (absolute, `~/...` or `./...` in the checkout; the example ships `./var/workspaces` and `./var/artifacts`) and `WORKSPACE_IMAGE`.
- **Delivery:** `CODE_CHANGE_DELIVERY_ENABLED=true`, `GITHUB_PR_CREATE_ENABLED=true`, `JIRA_REPORTING_ENABLED=true`.

All variables are described in [CONFIGURATION.md](CONFIGURATION.md).

## 3. Local AWS (Floci), images and the webhook Lambda

```bash
make infra-up                         # Floci: DynamoDB, SQS, S3 on 127.0.0.1:4566
make infra-bootstrap                  # tables, job queue + DLQ, bucket (idempotent)
make image-build                      # ai-code-change-agent/execution-python:0.3.0 (skipped when present; FORCE=1 rebuilds)
make image-build-browser              # restricted browser image (S2138; optional until browser access is enabled)
make lambda-deploy-local              # webhook Lambda + HTTP API on Floci (section 10)
```

DynamoDB starts empty; the bootstrap creates the tables from `infra/floci/schema/` ([ADR-015](decisions/ADR-015-dynamodb-sqs-s3-persistence.md)). Floci data lives in its own volume until `docker compose -f infra/docker-compose.yml down -v`. Do not add `--remove-orphans` to `docker compose` for this project: it removes containers an older checkout left in the project.

There is no API container or HTTP server: webhook intake is a native Lambda behind an HTTP API ([ADR-016](decisions/ADR-016-native-lambda-webhook-ingress.md)). Section 10 explains what the deploy script creates, how to test it and how to tear it down.

Only Python repositories are supported; the Python image is the only execution image.

## 4. Jira webhook

```bash
ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566   # <apiId> from the deploy script; gives https://<id>.ngrok-free.dev
```

Never run a plain `ngrok http 4566`: it publishes all of Floci (DynamoDB, S3, IAM, and the Lambda configuration that holds the webhook secret) without authentication. With `--host-header` the tunnel reaches only this API, and any other path gets 404. See section 10, step 3.

In Jira, go to Settings → System → WebHooks:
- **URL:** `https://<id>.ngrok-free.dev/webhooks/jira`;
- **Event:** issue created;
- **Secret:** the value of `JIRA_WEBHOOK_SECRET`.

Details are in [SETUP-JIRA-WEBHOOK.md](SETUP-JIRA-WEBHOOK.md).

## 5. Choose repositories (no registration)

1. Create a fine-grained PAT **per repository owner** with **Only select repositories** and add the repository to it ([SETUP-GITHUB-PAT.md](SETUP-GITHUB-PAT.md)); put it in `GITHUB_PAT_TOKENS` under that owner. Granting it is the whole onboarding step.
2. Add the repository as an `owner/repo` option of the Jira "Target Repositories" field and select it in each Story (see "Naming the repository in a Story" above). The built-in default Python profile is used (there are no per-repository profiles, test commands or limits).
3. Check the token read-only: `make github-verify`.

## 6. Run the worker

```bash
make worker-start                              # background, log var/log/worker.log, caffeinate on macOS; make worker-stop stops it
caffeinate -i uv run ai-code-change worker     # or in the foreground; Ctrl+C stops it (make worker does the same)
```

The worker refuses to start when the execution image is missing (`Run: make image-build`). It prints a cost report per attempt and a session summary when it stops. Each job it claims is logged as `job_claimed` with `job_id`, `kind`, `attempt` and `max_attempts` (never the payload).

## 7. Create a Story

Single repository: select one `owner/repo` in the "Target Repositories" field and describe the change:

```text
Add a /health endpoint with a test.
```

Several repositories ([MULTI-REPOSITORY.md](MULTI-REPOSITORY.md)): select each one in the field (selection order is kept); the description may annotate them:

```text
Repositories:
- Repository: <owner>/backend
  Role: backend
  Responsibility: ...
- Repository: <owner>/client
  Role: client
  Depends on: backend
```

Result: the Story gets a Jira comment and each repository gets a draft PR to review.

Attachments: screenshots (PNG, JPEG, GIF, WebP) and PDF specifications attached to the Story are given to
the agent as evidence. Each file may be up to 5 MiB, with at most 5 files and 13,000,000 bytes per Story
(`JIRA_ATTACHMENT_*` in [CONFIGURATION.md](CONFIGURATION.md)). Other files are skipped, and the agent is
told which ones and why. `make run-story ISSUE=.. DRY_RUN=1` previews which attachments would be sent or
skipped ([S2137-MULTIMODAL-ATTACHMENTS.md](S2137-MULTIMODAL-ATTACHMENTS.md)).

## 8. Operate

```bash
uv run ai-code-change costs --issue <KEY>               # LLM cost per stage, attempt, repository
uv run ai-code-change changes show <attempt-id>
uv run ai-code-change changes reject <attempt-id> --gate PLAN --sha256 <hash> --reason "why"  # manual mode
uv run ai-code-change changes retry-child <child-id>    # re-run one failed repository of a Story
```

## 9. Quality checks

```bash
uv run pytest                      # unit + integration (coverage >= 90%; Floci up and bootstrapped)
uv run pytest -m floci -rs         # DynamoDB, SQS, S3 and checkpoint tests only
uv run pytest -m docker            # Docker sandbox tests (run when no worker sandbox is active)
uv run ruff check . && uv run ruff format --check . && uv run mypy
```

## 10. Local POC demo on Floci

Shortcut: the `Makefile` runs the steps below. `make local-prepare` does steps 1 and 2, and `make run-story ISSUE=..` does a whole local run without ngrok. For the optional Jira Cloud test (step 3), `make tunnel-start` opens the pinned tunnel and `make tunnel-status` prints the Jira webhook URL. `make local-down` stops the worker and the tunnel.

```bash
make local-prepare                     # Floci + bootstrap + webhook Lambda/HTTP API (no worker, no ngrok)
make run-story ISSUE=KAN-123 DRY_RUN=1 # environment checks + read-only preflight
make run-story ISSUE=KAN-123           # sends the event, starts the worker and follows the run (no key retyping; real PR and Jira writes if enabled)
make story-status ISSUE=KAN-123        # state of that Story's request and attempt
make local-status                      # Floci resources, Lambda/API, queue depth, worker
make local-down                        # stop the worker; `make infra-down` stops Floci
```

No ngrok is needed for a local run. The manual steps below include the optional Jira Cloud tunnel (level 3),
a separate test of real webhook delivery. Workflow, test levels and every target: [LOCAL-POC.md](LOCAL-POC.md).

The manual steps:

The whole flow runs locally with no real AWS: Jira → ngrok → Floci HTTP API (payload 2.0) → webhook Lambda on Floci → DynamoDB on Floci → worker → sandbox → draft PR → Jira report.

1. **Start Floci and bootstrap it** (section 3):

   ```bash
   docker compose -f infra/docker-compose.yml up -d --wait
   sh infra/floci/init/bootstrap.sh
   ```

2. **Deploy the webhook Lambda** to Floci. Run it again after a code or `.env` change: it updates the resources in place.

   ```bash
   uv run python scripts/deploy_webhook_lambda_floci.py
   ```

   The script refuses any endpoint that is not loopback and uses the dummy credentials `test`/`test`. It builds `dist/webhook-lambda.zip` for the host architecture (Floci runs functions on the Docker host's architecture), then creates or updates three resources:
   - the role `acca-local-webhook-lambda`, with the Terraform policy. Floci stores the policy but does not enforce IAM;
   - the function `acca-local-jira-webhook` (python3.12, 256 MB, 10 s). It reaches DynamoDB at `http://acca-floci:4566` from its container on the `acca-floci` network;
   - the HTTP API `acca-local-webhook`: `POST /webhooks/jira`, AWS_PROXY payload 2.0, auto-deploy `$default` stage.

   The function's `JIRA_WEBHOOK_SECRET`, `JIRA_PROJECT_KEYS`, `JIRA_WEBHOOK_EVENT`, `JOB_MAX_ATTEMPTS`, `LOG_LEVEL` and `ACCA_DYNAMODB_TABLE_NAME` come from your Settings (`.env`). The secret is never printed. The script prints the function ARN, the API id, the local invoke URLs and the ngrok command:

   ```text
   invoke URL (path form): POST http://127.0.0.1:4566/execute-api/<apiId>/$default/webhooks/jira
   invoke URL (host form): POST http://<apiId>.execute-api.localhost.floci.io:4566/webhooks/jira
   expose to Jira: ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566
   ```

3. **Expose the route to Jira** with the printed command:

   ```bash
   ngrok http 4566 --host-header=<apiId>.execute-api.localhost.floci.io:4566
   ```

   Set the Jira webhook URL to `https://<id>.ngrok-free.dev/webhooks/jira`, with event *issue created* and the `JIRA_WEBHOOK_SECRET` value as the secret (section 4). Keep `--host-header`. It sends every tunnelled request to this API, so the tunnel reaches only `POST /webhooks/jira`, and any other path gets 404. A plain `ngrok http 4566` publishes all of Floci, without authentication: DynamoDB, S3, IAM and the rest.

4. **Start the worker** (section 6): `caffeinate -i uv run ai-code-change worker`.

5. **Send a test webhook**, without Jira. The script signs a synthetic `jira:issue_created` delivery with your secret and posts it to the local invoke URL:

   ```bash
   uv run python scripts/send_test_webhook.py                     # HTTP 200 {"status": "accepted", ...}
   uv run python scripts/send_test_webhook.py --delivery-id <id>  # the same delivery again: "duplicate"
   uv run python scripts/send_test_webhook.py --url https://<id>.ngrok-free.dev/webhooks/jira   # through the tunnel
   ```

   Options: `--project` (default: the alphabetically first of `JIRA_PROJECT_KEYS`), `--issue-key`, `--issue-id`, `--issue-type` (default `Story`; any type is accepted). The script never calls Jira or GitHub. The worker does: it reads the issue from Jira. With the worker running, pass a real Story's key and id. A random issue key gives a job that fails.

6. **Watch the job.** The worker logs `job_claimed` for the `code_change.intake` job, and the request is in DynamoDB on Floci:

   ```bash
   export AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_DEFAULT_REGION=us-east-1   # dummy, this shell only
   aws --endpoint-url http://127.0.0.1:4566 dynamodb query --table-name acca-local-app --index-name GSI1 \
     --key-condition-expression 'GSI1PK = :k' --expression-attribute-values '{":k":{"S":"ISSUEKEY#<KEY>"}}' \
     --query 'Items[].PK.S' --output text
   uv run ai-code-change costs --issue <KEY>
   ```

   The draft PR and the Jira comment follow as in section 7.

7. **Tear down:** stop ngrok and the worker (Ctrl+C), then delete the function, the HTTP API and the role. Nothing else is deleted:

   ```bash
   uv run python scripts/deploy_webhook_lambda_floci.py --delete
   ```

   Floci and its data stay up. `docker compose -f infra/docker-compose.yml down` stops Floci, and `down -v` also wipes its data.
