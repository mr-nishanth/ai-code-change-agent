# ADR-014: Floci as the local AWS emulator

> 2026-12-10: the `ACCA_` prefix was dropped from every environment variable; the AWS region and endpoint are `APP_AWS_REGION` and `APP_AWS_ENDPOINT_URL`.

Status: accepted (2026-11-27), extended by [ADR-015](ADR-015-dynamodb-sqs-s3-persistence.md); the API
container it mentions was replaced by the webhook Lambda ([ADR-016](ADR-016-native-lambda-webhook-ingress.md)). The
Docker-socket exception below amends the [ARCHITECTURE.md](../ARCHITECTURE.md#future-worker-deployment-proposed-not-implemented)
guidance; the owner should confirm its wording. Current architecture:
[architecture/HLD.md](../architecture/HLD.md), [architecture/LLD.md](../architecture/LLD.md).

> Superseded in part: [`infra/terraform/aws`](../../infra/terraform/aws) is now applied to Floci (never to AWS) by `make aws-local-test`, which also uses services listed as removed below, such as Secrets Manager and CloudWatch ([DEPLOY.md](../aws/DEPLOY.md)).

## Context

The application persists to DynamoDB, SQS and S3 (ADR-015). Development and tests need those services
without a real AWS account, real credentials or a path to real AWS.

## Decision

- **Floci 2.5.0 is the local AWS emulator, for development and test only.** It runs in its own Compose file,
  [`infra/docker-compose.yml`](../../infra/docker-compose.yml), as project `acca-floci`, pinned by
  digest. It is a Compose project of its own; no infrastructure as code in this repository has been applied
  (`infra/terraform/local` is validate-only against Floci).
- **What uses it.** The webhook Lambda (deployed to Floci by `scripts/deploy_webhook_lambda_floci.py`;
  Floci runs it as a sibling container on the `acca-floci` network, endpoint `http://acca-floci:4566`;
  ADR-016) and the worker and CLI (host, `http://127.0.0.1:4566`) through `ACCA_AWS_ENDPOINT_URL`, which Settings
  require in development and test and refuse in staging and production (ADR-015 endpoint guard). Also the
  `floci` pytest marker (`tests/integration/floci/`, helper `tests/support/floci.py`), the idempotent
  bootstrap (`infra/floci/init/`) and the validate-only Terraform. Sandboxes never reach it
  (`--network none`).
- **Separate project and network.** Floci and every container it spawns (Lambda runtimes, the web console) sit on the `acca-floci` network and are labelled `floci=true`.
- **Loopback ports only.** `127.0.0.1:4566` (AWS APIs) only. The Floci entrypoint listens on `0.0.0.0`
  inside the container, so the loopback host binding is the exposure control.
- **Dummy credentials only.** `test`/`test`, region `us-east-1`. Tests build an explicit boto3
  Session; scripts unset `AWS_PROFILE` and session variables and point `AWS_CONFIG_FILE` and
  `AWS_SHARED_CREDENTIALS_FILE` at `/dev/null`. Settings, scripts, tests and the Terraform endpoint
  variable refuse any non-loopback endpoint, so a real account is unreachable even when a developer has
  credentials configured.
- **Explicit Docker-socket exception.** [ARCHITECTURE.md](../ARCHITECTURE.md#future-worker-deployment-proposed-not-implemented)
  says: *"Do not mount the Docker socket into a general-purpose container, and never into a sandbox."*
  Floci needs `/var/run/docker.sock` to run the webhook Lambda and the web console as sibling containers. It is
  granted to **this one container only**, on these terms:
  - Floci is a single-purpose local emulator, not a general-purpose container, and runs only on a
    developer machine; never in CI against shared daemons, never in staging or production;
  - the socket is never mounted into the sandboxes, the dependency resolver or any
    container Floci spawns;
  - the socket gives Floci root-equivalent control of the host Docker daemon (it can start, stop and
    remove any container, including live sandboxes). Floci's own reconciliation only touches containers
    labelled `floci=true`; heavy Floci tests are run only when no agent run or live sandbox is active;
  - stop Floci (`docker compose -f infra/docker-compose.yml down`, or `make floci-down`, which stops it and keeps its volume) when it is not in use.
- **Storage:** `FLOCI_STORAGE_MODE=persistent` in the dedicated volume.
- **Only the services the application uses.** The ECR, ECS, RDS, Secrets Manager and CloudWatch resources,
  ports and emulator tests of the first version were removed; nothing in the application called them.
- **Only documented Floci 2.5.0 settings** in `infra/docker-compose.yml`.

## Consequences

- `uv run pytest` (`make test`) runs the DynamoDB, SQS and S3 tests only with Floci up and bootstrapped (`make floci-up floci-bootstrap`); Floci tests
  skip with a reason when Floci is absent.
- The architecture guards (`tests/unit/test_architecture.py`) confine `boto3` to
  `integrations/aws/` and `persistence/dynamodb/` (plus the Bedrock factory).
- What a real AWS deployment still needs is listed in
  [AWS-DEPLOYMENT-READINESS.md](../aws/AWS-DEPLOYMENT-READINESS.md).

## Rejected alternatives

- **Overlay on the application's `compose.yaml`** (removed with the API container by ADR-016;
  `-f compose.yaml -f infra/docker-compose.yml`): merged into project `ai-code-change-agent` and put
  Floci-spawned containers on the application network.
- **LocalStack or several single-service emulators:** more infrastructure for the same proof.
- **Mock mode** (`FLOCI_SERVICES_ECS_MOCK`, `FLOCI_SERVICES_RDS_MOCK`): would avoid the socket but runs
  no containers, so the emulator's container-backed services would prove nothing.
