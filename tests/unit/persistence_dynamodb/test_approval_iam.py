"""Worker DeleteItem must not cover revocation or consumption partitions."""

import uuid

from ai_code_change_agent.persistence.dynamodb.access_policy import (
    approval_delete_statements,
    delete_item_permitted,
)
from ai_code_change_agent.persistence.dynamodb.keys import approval_revocation, approval_use

TABLE = "arn:aws:dynamodb:us-east-1:123456789012:table/acca"


def test_revocation_and_consumption_are_outside_the_delete_allow() -> None:
    attempt_id, approval_id = uuid.uuid4(), uuid.uuid4()
    revocation = approval_revocation(attempt_id, approval_id)
    consumption = approval_use(attempt_id, approval_id)
    assert revocation.pk.startswith("APRX#")
    assert consumption.pk.startswith("APRU#")
    assert revocation.pk != consumption.pk
    assert delete_item_permitted(revocation.pk) is False
    assert delete_item_permitted(consumption.pk) is False
    assert delete_item_permitted("REQ#story") is True
    assert delete_item_permitted("CHILDATT#attempt") is True
    assert delete_item_permitted("JOB#job") is False
    statements = approval_delete_statements(TABLE)
    deny = next(item for item in statements if item["Effect"] == "Deny")
    condition = deny["Condition"]
    assert isinstance(condition, dict)
    patterns = condition["ForAnyValue:StringLike"]["dynamodb:LeadingKeys"]
    assert "APRX#*" in patterns and "APRU#*" in patterns
