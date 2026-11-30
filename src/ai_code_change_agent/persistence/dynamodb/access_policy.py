"""DeleteItem rules for approval revocation and consumption.

`dynamodb:LeadingKeys` constrains the partition key only. Revocation (`APRX#`) and
consumption (`APRU#`) used to share `REQ#` with the active-attempt guard, so an allow
for `REQ#*` also allowed deleting them. They now have their own partitions.

This is the statement set a worker role must include. It is not a complete worker
policy (GetItem, PutItem, Query, and the rest stay as docs/SECURITY.md describes).
Floci does not enforce IAM. An identity with `dynamodb:*` (the local root credentials)
can still delete these rows. Staging has to attach this policy before that control
is real.
"""

import fnmatch

# Partitions the application actually deletes: the active-attempt guard and a
# superseded child-attempt link.
DELETE_ALLOW_LEADING_KEYS = ("REQ#*", "CHILDATT#*")
# Explicit deny. Deny wins over an allow in the same account.
DENY_DELETE_LEADING_KEYS = ("APRX#*", "APRU#*")


def delete_item_permitted(partition_key: str) -> bool:
    """Whether the worker DeleteItem statements allow this partition key."""
    if any(fnmatch.fnmatchcase(partition_key, pattern) for pattern in DENY_DELETE_LEADING_KEYS):
        return False
    return any(fnmatch.fnmatchcase(partition_key, pattern) for pattern in DELETE_ALLOW_LEADING_KEYS)


def approval_delete_statements(table_arn: str) -> list[dict[str, object]]:
    """IAM statements. Attach them to the worker role. Do not use them as the only policy."""
    return [
        {
            "Sid": "DeleteOnlyGuardPartitions",
            "Effect": "Allow",
            "Action": "dynamodb:DeleteItem",
            "Resource": table_arn,
            "Condition": {
                "ForAllValues:StringLike": {
                    "dynamodb:LeadingKeys": list(DELETE_ALLOW_LEADING_KEYS),
                }
            },
        },
        {
            "Sid": "DenyApprovalControlDeletes",
            "Effect": "Deny",
            "Action": "dynamodb:DeleteItem",
            "Resource": table_arn,
            "Condition": {
                "ForAnyValue:StringLike": {
                    "dynamodb:LeadingKeys": list(DENY_DELETE_LEADING_KEYS),
                }
            },
        },
    ]
