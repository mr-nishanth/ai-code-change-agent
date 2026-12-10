from pathlib import Path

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
    "GITHUB_ALLOW_CLASSIC_TOKENS",
    "GIT_COMMIT_IDENTITY_NAME",
    "GIT_COMMIT_IDENTITY_EMAIL",
    "GITHUB_PR_CREATE_ENABLED",
    "CODE_CHANGE_DELIVERY_ENABLED",
    "GITHUB_APP_ID",
    "GITHUB_APP_INSTALLATION_ID",
    "GITHUB_APP_PRIVATE_KEY_PATH",
)
# development/test Settings require a local AWS endpoint; tests never reach anything else.
LOCAL_AWS_ENDPOINT = "http://127.0.0.1:4566"


@pytest.fixture(autouse=True)
def _isolated_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Settings reads .env from the CWD; never let tests pick up the developer's real file.
    AWS variables from the shell (for example the dummy Floci credentials) are cleared too, so
    tests that need them set them explicitly and the outcome never depends on the shell."""
    monkeypatch.chdir(tmp_path)
    for name in (*_AMBIENT_AWS, *_AMBIENT_GITHUB):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ACCA_AWS_ENDPOINT_URL", LOCAL_AWS_ENDPOINT)


@pytest.fixture
def settings() -> Settings:
    return Settings.model_validate({"app_env": "test", "log_json": True})
