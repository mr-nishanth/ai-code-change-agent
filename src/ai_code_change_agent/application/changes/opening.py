"""Build the change service with the approval seal when the process is allowed to deliver."""

from datetime import timedelta

from ai_code_change_agent.application.changes.service import CodeChangeService, UowFactory
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.domain.changes.approval_seal import ApprovalAuthority


def open_change_service(settings: Settings, uow: UowFactory) -> CodeChangeService:
    """Staging, production, and any process with both delivery flags on must hold a signing key.
    Without it the service is not constructed. Development and test with delivery off keep the
    unsigned path so local tests that never publish stay unchanged."""
    authority: ApprovalAuthority | None = None
    secret = settings.approval_signing_key
    if secret is not None:
        raw = secret.get_secret_value().encode()
        if len(raw) < 32:
            raise ConfigurationError("APPROVAL_SIGNING_KEY must be at least 32 bytes")
        authority = ApprovalAuthority(
            raw,
            ttl=timedelta(seconds=settings.approval_ttl_seconds),
            extra_actors=settings.approval_authorized_actors,
        )
    if settings.approval_seal_required() and authority is None:
        raise ConfigurationError(
            "APPROVAL_SIGNING_KEY is required when APP_ENV is staging or production, "
            "or when CODE_CHANGE_DELIVERY_ENABLED and GITHUB_PR_CREATE_ENABLED are both true"
        )
    return CodeChangeService(uow, max_repairs=settings.max_repair_attempts, authority=authority)
