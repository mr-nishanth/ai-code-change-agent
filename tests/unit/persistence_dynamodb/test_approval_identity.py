"""Approval rows written before caller_identity existed still load."""

import uuid
from datetime import UTC, datetime

from ai_code_change_agent.persistence.dynamodb.change_store import _approval
from ai_code_change_agent.persistence.dynamodb.codec import encode_timestamp


def test_an_approval_row_without_caller_identity_still_loads() -> None:
    loaded = _approval(
        {
            "attempt_id": str(uuid.uuid4()),
            "gate": "FINAL",
            "artifact_sha256": "ab" * 32,
            "decision": "APPROVED",
            "actor": "cli:op",
            "actor_verified": False,
            "id": str(uuid.uuid4()),
            "decided_at": encode_timestamp(datetime(2026, 11, 1, tzinfo=UTC)),
        }
    )
    assert loaded.caller_identity is None
    assert loaded.actor == "cli:op" and loaded.actor_verified is False
