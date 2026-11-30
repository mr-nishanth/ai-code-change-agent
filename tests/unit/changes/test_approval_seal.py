"""H2: a DynamoDB writer cannot forge an approval the worker will accept."""

import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from ai_code_change_agent.application.changes.opening import open_change_service
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.domain.changes.approval_seal import ApprovalAuthority
from ai_code_change_agent.domain.changes.errors import (
    ApprovalRequiredError,
    ChangeValidationError,
)
from ai_code_change_agent.domain.changes.models import (
    Approval,
    ApprovalDecision,
    ApprovalGate,
)
from ai_code_change_agent.domain.changes.states import AttemptStatus
from tests.support.changes import MemoryChanges

S = AttemptStatus
KEY = b"k" * 32
SHA = "ab" * 32
OTHER = "cd" * 32
FINAL = ApprovalGate.FINAL


def authority(**kw: object) -> ApprovalAuthority:
    return ApprovalAuthority(KEY, ttl=timedelta(hours=1), **kw)  # type: ignore[arg-type]


async def waiting(mem: MemoryChanges, svc: object) -> uuid.UUID:
    repo, profile = uuid.uuid4(), uuid.uuid4()
    req = mem.add_request(repository_id=repo, profile_version_id=profile)
    attempt = await svc.start_attempt(req.id)  # type: ignore[attr-defined]
    mem.force(
        attempt.id,
        status=S.AWAITING_FINAL_APPROVAL,
        manifest_sha256=SHA,
        plan_sha256=OTHER,
        base_commit_sha="c" * 40,
    )
    return uuid.UUID(str(attempt.id))


def test_a_changed_payload_an_expired_seal_and_the_wrong_repository_do_not_verify() -> None:
    auth = authority()
    attempt_id, repo = uuid.uuid4(), uuid.uuid4()
    raw = Approval(
        attempt_id,
        FINAL,
        SHA,
        ApprovalDecision.APPROVED,
        "cli:op",
        decided_at=datetime(2026, 11, 30, tzinfo=UTC),
    )
    sealed = auth.seal(raw, repo)
    assert auth.authentic(sealed, repo, now=sealed.decided_at) is True
    changed = Approval(
        sealed.attempt_id,
        sealed.gate,
        OTHER,
        sealed.decision,
        sealed.actor,
        id=sealed.id,
        decided_at=sealed.decided_at,
        repository_id=sealed.repository_id,
        expires_at=sealed.expires_at,
        seal=sealed.seal,
    )
    assert auth.authentic(changed, repo, now=sealed.decided_at) is False
    assert auth.authentic(sealed, uuid.uuid4(), now=sealed.decided_at) is False
    assert sealed.expires_at is not None
    assert auth.authentic(sealed, repo, now=sealed.expires_at + timedelta(seconds=1)) is False
    copied = Approval(
        uuid.uuid4(),
        sealed.gate,
        sealed.artifact_sha256,
        sealed.decision,
        sealed.actor,
        id=sealed.id,
        decided_at=sealed.decided_at,
        repository_id=sealed.repository_id,
        expires_at=sealed.expires_at,
        seal=sealed.seal,
    )
    assert auth.authentic(copied, repo, now=sealed.decided_at) is False
    assert auth.authentic(replace(sealed, actor="cli:other"), repo, now=sealed.decided_at) is False
    assert (
        auth.authentic(replace(sealed, gate=ApprovalGate.PLAN), repo, now=sealed.decided_at)
        is False
    )
    assert auth.authentic(replace(sealed, seal="00" * 32), repo, now=sealed.decided_at) is False
    other = ApprovalAuthority(b"b" * 32, ttl=timedelta(hours=1))
    assert other.authentic(sealed, repo, now=sealed.decided_at) is False


@pytest.mark.asyncio
async def test_a_table_writer_cannot_forge_replace_or_reuse_an_approval() -> None:
    mem = MemoryChanges()
    svc = mem.service(authority=authority())
    attempt_id = await waiting(mem, svc)
    good, _ = await svc.decide(attempt_id, FINAL, SHA, ApprovalDecision.APPROVED, "cli:op")
    forged = Approval(
        attempt_id,
        FINAL,
        SHA,
        ApprovalDecision.APPROVED,
        "cli:attacker",
        actor_verified=True,
        caller_identity="arn:aws:iam::123456789012:user/attacker",
        decided_at=good.decided_at + timedelta(seconds=5),
    )
    mem.state.approvals.append(forged)
    usable = await svc.approvals(attempt_id)
    assert [row.id for row in usable] == [good.id]
    moved = await svc.transition(attempt_id, S.DELIVERING)
    assert moved.status is S.DELIVERING
    await svc.authorize_delivery(attempt_id, SHA)
    await svc.authorize_delivery(attempt_id, SHA)
    with pytest.raises(ApprovalRequiredError, match="final_approval_required"):
        await svc.authorize_delivery(attempt_id, OTHER)
    mem.state.uses[(attempt_id, good.id)] = (OTHER, "0" * 64)
    with pytest.raises(ApprovalRequiredError, match="approval_replayed"):
        await svc.authorize_delivery(attempt_id, SHA)


@pytest.mark.asyncio
async def test_revocation_expiry_and_a_disallowed_actor_fail_closed() -> None:
    mem = MemoryChanges()
    svc = mem.service(authority=authority())
    attempt_id = await waiting(mem, svc)
    with pytest.raises(ChangeValidationError, match="actor_not_authorised"):
        await svc.decide(attempt_id, FINAL, SHA, ApprovalDecision.APPROVED, "bot:nope")
    with pytest.raises(ApprovalRequiredError):
        await svc.authorize_delivery(attempt_id, SHA)
    good, _ = await svc.decide(attempt_id, FINAL, SHA, ApprovalDecision.APPROVED, "cli:op")
    await svc.revoke(attempt_id, good.id)
    with pytest.raises(ApprovalRequiredError):
        await svc.transition(attempt_id, S.DELIVERING)
    assert await svc.approvals(attempt_id) == []
    mem.state.revocations[(attempt_id, good.id)] = "00" * 32
    with pytest.raises(ApprovalRequiredError):
        await svc.transition(attempt_id, S.DELIVERING)
    del mem.state.revocations[(attempt_id, good.id)]
    # DeleteItem of the revocation row restores the seal. The worker policy denies that delete.
    assert await svc.approvals(attempt_id) != []


@pytest.mark.asyncio
async def test_without_an_authority_the_existing_hash_bound_path_still_delivers() -> None:
    mem = MemoryChanges()
    svc = mem.service()
    attempt_id = await waiting(mem, svc)
    await svc.decide(attempt_id, FINAL, SHA, ApprovalDecision.APPROVED, "cli:op")
    moved = await svc.transition(attempt_id, S.DELIVERING)
    assert moved.status is S.DELIVERING
    await svc.authorize_delivery(attempt_id, SHA)


def test_staging_and_delivery_refuse_to_start_without_a_signing_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ACCA_AWS_ENDPOINT_URL", raising=False)
    staging = Settings(
        _env_file=None,
        app_env="staging",
        llm_provider="bedrock",
        jira_webhook_secret="x",
        jira_project_keys="SHOP",
    )
    with pytest.raises(ConfigurationError, match="APPROVAL_SIGNING_KEY"):
        open_change_service(staging, lambda: None)  # type: ignore[arg-type, return-value]
    local = Settings(
        _env_file=None,
        app_env="test",
        ACCA_AWS_ENDPOINT_URL="http://127.0.0.1:4566",
        code_change_delivery_enabled=True,
        github_pr_create_enabled=True,
        github_app_id=1,
        github_app_installation_id=2,
        github_app_private_key_path="/opt/github-app.pem",
    )
    with pytest.raises(ConfigurationError, match="APPROVAL_SIGNING_KEY"):
        open_change_service(local, lambda: None)  # type: ignore[arg-type, return-value]
    production = Settings(
        _env_file=None,
        app_env="production",
        llm_provider="bedrock",
        jira_webhook_secret="x",
        jira_project_keys="SHOP",
    )
    with pytest.raises(ConfigurationError, match="APPROVAL_SIGNING_KEY"):
        open_change_service(production, lambda: None)  # type: ignore[arg-type, return-value]
    development = Settings(
        _env_file=None,
        app_env="development",
        ACCA_AWS_ENDPOINT_URL="http://127.0.0.1:4566",
    )
    open_change_service(development, lambda: None)  # type: ignore[arg-type, return-value]
    short = Settings(
        _env_file=None,
        app_env="development",
        ACCA_AWS_ENDPOINT_URL="http://127.0.0.1:4566",
        code_change_delivery_enabled=True,
        github_pr_create_enabled=True,
        github_app_id=1,
        github_app_installation_id=2,
        github_app_private_key_path="/opt/github-app.pem",
        approval_signing_key="short-key",
    )
    with pytest.raises(ConfigurationError, match="at least 32 bytes"):
        open_change_service(short, lambda: None)  # type: ignore[arg-type, return-value]
    blank = Settings(
        _env_file=None,
        app_env="development",
        ACCA_AWS_ENDPOINT_URL="http://127.0.0.1:4566",
        approval_signing_key="   ",
    )
    assert blank.approval_signing_key is None
