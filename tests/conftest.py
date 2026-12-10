from pathlib import Path

import httpx
import pytest

from ai_code_change_agent.core.config import Settings

_AMBIENT_AWS = (
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_SESSION_TOKEN",
    "AWS_PROFILE",
    "AWS_DEFAULT_PROFILE",
    "AWS_REGION",
    "AWS_DEFAULT_REGION",
    "AWS_ENDPOINT_URL",
    "AWS_BEARER_TOKEN_BEDROCK",
    "ACCA_BEDROCK_ENDPOINT_URL",
    "AWS_CONFIG_FILE",
    "AWS_SHARED_CREDENTIALS_FILE",
    "ACCA_AWS_REGION",
    "ACCA_DYNAMODB_TABLE_NAME",
    "ACCA_DYNAMODB_CHECKPOINT_TABLE_NAME",
    "ACCA_DYNAMODB_REPOSITORY_MAPPINGS_TABLE_NAME",
    "ACCA_SQS_JOB_QUEUE_NAME",
    "ACCA_S3_BUCKET_NAME",
)
# GitHub settings Settings reads (and the retired App names): a PAT or switch exported in the
# shell must never leak into, or change the outcome of, a test.
_AMBIENT_GITHUB = (
    "GITHUB_PAT_TOKEN",
    "GITHUB_PAT_TOKENS",
    "GITHUB_PAT_TOKEN_OWNER",
    "GIT_COMMIT_IDENTITY_NAME",
    "GIT_COMMIT_IDENTITY_EMAIL",
    "GITHUB_APP_ID",
    "GITHUB_APP_INSTALLATION_ID",
    "GITHUB_APP_PRIVATE_KEY_PATH",
)
# Configured Jira REST means outcome comments are posted: never from the developer's shell.
_AMBIENT_JIRA = ("JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN")
_WRITABLE_VENDORS = ("github.com", "githubusercontent.com", "atlassian.net")
# development/test Settings require a local AWS endpoint; tests never reach anything else.
LOCAL_AWS_ENDPOINT = "http://127.0.0.1:4566"


@pytest.fixture(autouse=True)
def _isolated_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Settings reads .env from the CWD; never let tests pick up the developer's real file.
    AWS variables from the shell (for example the dummy Floci credentials) are cleared too, so
    tests that need them set them explicitly and the outcome never depends on the shell."""
    monkeypatch.chdir(tmp_path)
    for name in (*_AMBIENT_AWS, *_AMBIENT_GITHUB, *_AMBIENT_JIRA):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ACCA_AWS_ENDPOINT_URL", LOCAL_AWS_ENDPOINT)


def _refuse_vendors(request: httpx.Request) -> None:
    host = request.url.host.rstrip(".")
    if any(host == name or host.endswith(f".{name}") for name in _WRITABLE_VENDORS):
        msg = f"a test tried to send a real request to {request.url.host}"
        raise httpx.ConnectError(msg, request=request)


@pytest.fixture(autouse=True)
def _no_real_github_or_jira(monkeypatch: pytest.MonkeyPatch) -> None:
    """Configured GitHub and Jira credentials mean writes are on: no real httpx transport may
    reach either. Mock transports are not affected."""
    send = httpx.HTTPTransport.handle_request
    send_async = httpx.AsyncHTTPTransport.handle_async_request

    def guarded(transport: httpx.HTTPTransport, request: httpx.Request) -> httpx.Response:
        _refuse_vendors(request)
        return send(transport, request)

    async def guarded_async(
        transport: httpx.AsyncHTTPTransport, request: httpx.Request
    ) -> httpx.Response:
        _refuse_vendors(request)
        return await send_async(transport, request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", guarded)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", guarded_async)


@pytest.fixture
def settings() -> Settings:
    return Settings.model_validate({"app_env": "test", "log_json": True})
