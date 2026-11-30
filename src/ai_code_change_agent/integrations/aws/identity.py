"""Operator identity from STS GetCallerIdentity, on the application's boto3 session."""

import re
from typing import Any

# GetCallerIdentity Arn. Rejects anything else so a bad payload cannot be stored as verified.
_ARN = re.compile(r"arn:[A-Za-z0-9:/=+\-_.@,]{1,2048}")


class CallerIdentityError(Exception):
    """STS did not return a usable caller Arn. The message is a fixed code, not the AWS error."""

    def __init__(self) -> None:
        super().__init__("sts_caller_identity_unavailable")


def caller_arn(sts: Any) -> str:
    """The Arn from GetCallerIdentity. Raises CallerIdentityError on any failure."""
    try:
        response = sts.get_caller_identity()
    except Exception as exc:
        raise CallerIdentityError from exc
    arn = response.get("Arn") if isinstance(response, dict) else None
    if not isinstance(arn, str) or _ARN.fullmatch(arn) is None:
        raise CallerIdentityError
    return arn
