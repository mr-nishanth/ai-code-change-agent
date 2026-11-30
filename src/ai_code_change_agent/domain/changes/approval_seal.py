"""HMAC seal for an approval. The key never goes in the table.

A DynamoDB writer can put any actor string and `actor_verified=true`. Delivery
accepts an approval only when this seal matches the attempt, repository, gate,
artifact hash, actor, and expiry. `actor_verified` is not an input.
"""

import hashlib
import hmac
import json
import re
import uuid
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from ai_code_change_agent.domain.changes.models import (
    AUTOMATIC_ACTOR,
    Approval,
    ApprovalDecision,
)

_OPERATOR = re.compile(r"cli:[A-Za-z0-9_.@-]{1,64}")
_SEAL_VERSION = 1


def format_timestamp(value: datetime) -> str:
    """Same text DynamoDB stores (`codec.encode_timestamp`), so a reload seals the same bytes."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamps must be timezone-aware")
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def actor_allowed(actor: str, extra: frozenset[str] = frozenset()) -> bool:
    """Operators are `cli:<name>`. Policy decisions use `policy:automatic`. Anything else
    needs an explicit allow-list entry."""
    return actor == AUTOMATIC_ACTOR or actor in extra or _OPERATOR.fullmatch(actor) is not None


def _mac(key: bytes, payload: dict[str, str]) -> str:
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    return hmac.new(key, body, hashlib.sha256).hexdigest()


def _approval_payload(
    approval: Approval, repository_id: uuid.UUID, expires_at: datetime
) -> dict[str, str]:
    return {
        "v": str(_SEAL_VERSION),
        "action": "approve" if approval.decision is ApprovalDecision.APPROVED else "reject",
        "actor": approval.actor,
        "artifact_sha256": approval.artifact_sha256,
        "attempt_id": str(approval.attempt_id),
        "decided_at": format_timestamp(approval.decided_at),
        "expires_at": format_timestamp(expires_at),
        "gate": approval.gate.value,
        "jti": str(approval.id),
        "repository_id": str(repository_id),
    }


class ApprovalAuthority:
    """Signs and checks approvals. Holds the key in process memory only."""

    def __init__(
        self,
        key: bytes,
        *,
        ttl: timedelta,
        extra_actors: frozenset[str] = frozenset(),
        now: Callable[[], datetime] | None = None,
    ) -> None:
        if len(key) < 32:
            raise ValueError("approval signing key must be at least 32 bytes")
        self._key = key
        self._ttl = ttl
        self._extra = extra_actors
        self._now = now or (lambda: datetime.now(UTC))

    def now(self) -> datetime:
        current = self._now()
        if current.tzinfo is None:
            raise ValueError("clock must be timezone-aware")
        return current

    def actor_allowed(self, actor: str) -> bool:
        return actor_allowed(actor, self._extra)

    def seal(self, approval: Approval, repository_id: uuid.UUID) -> Approval:
        expires_at = approval.decided_at + self._ttl
        sealed = replace(approval, repository_id=repository_id, expires_at=expires_at, seal=None)
        mac = _mac(self._key, _approval_payload(sealed, repository_id, expires_at))
        return replace(sealed, seal=mac)

    def authentic(self, approval: Approval, repository_id: uuid.UUID, *, now: datetime) -> bool:
        if (
            approval.seal is None
            or approval.expires_at is None
            or approval.repository_id != repository_id
            or approval.expires_at <= now
            or not self.actor_allowed(approval.actor)
        ):
            return False
        expected = _mac(self._key, _approval_payload(approval, repository_id, approval.expires_at))
        return hmac.compare_digest(expected, approval.seal)

    def revocation_seal(
        self, attempt_id: uuid.UUID, approval_id: uuid.UUID, repository_id: uuid.UUID
    ) -> str:
        return _mac(
            self._key,
            {
                "v": str(_SEAL_VERSION),
                "action": "revoke",
                "approval_id": str(approval_id),
                "attempt_id": str(attempt_id),
                "repository_id": str(repository_id),
            },
        )

    def revocation_authentic(
        self,
        attempt_id: uuid.UUID,
        approval_id: uuid.UUID,
        repository_id: uuid.UUID,
        seal: str,
    ) -> bool:
        expected = self.revocation_seal(attempt_id, approval_id, repository_id)
        return hmac.compare_digest(expected, seal)

    def use_seal(
        self,
        attempt_id: uuid.UUID,
        approval_id: uuid.UUID,
        repository_id: uuid.UUID,
        manifest_sha256: str,
    ) -> str:
        return _mac(
            self._key,
            {
                "v": str(_SEAL_VERSION),
                "action": "use",
                "approval_id": str(approval_id),
                "attempt_id": str(attempt_id),
                "manifest_sha256": manifest_sha256,
                "repository_id": str(repository_id),
            },
        )
