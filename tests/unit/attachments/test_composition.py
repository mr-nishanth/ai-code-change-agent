"""build_attachment_collector: disabled, missing Jira REST, limits and model capability."""

from typing import Any

from ai_code_change_agent.application.attachments.collector import AttachmentCollector
from ai_code_change_agent.composition import build_attachment_collector
from ai_code_change_agent.core.config import Settings


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "app_env": "test",
        "ACCA_AWS_ENDPOINT_URL": "http://127.0.0.1:4566",
        "llm_provider": "anthropic",
        "llm_model": "claude-haiku-5-5",
        **overrides,
    }
    return Settings(**values)  # type: ignore[arg-type]


READER: Any = object()
ARTIFACTS: Any = object()


def test_disabled_or_without_jira_rest_there_is_no_collector() -> None:
    assert (
        build_attachment_collector(_settings(jira_attachments_enabled=False), READER, ARTIFACTS)
        is None
    )
    assert build_attachment_collector(_settings(), None, ARTIFACTS) is None


def test_limits_come_from_settings_and_never_exceed_the_artifact_limit() -> None:
    collector = build_attachment_collector(
        _settings(
            jira_attachment_max_bytes=10_000_000,
            artifact_max_bytes=2_000_000,
            jira_attachment_allowed_types="image/png,IMAGE/JPEG",
            jira_attachment_max_count=2,
        ),
        READER,
        ARTIFACTS,
    )
    assert isinstance(collector, AttachmentCollector)
    limits = collector._limits
    assert limits.max_bytes == 2_000_000 and limits.max_count == 2
    assert limits.allowed_types == {"image/png", "image/jpeg"}
    assert collector._model_supported is True


def test_an_unknown_allowed_type_is_a_configuration_error() -> None:
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="JIRA_ATTACHMENT_ALLOWED_TYPES"):
        _settings(jira_attachment_allowed_types="image/svg+xml")
