"""Delivery errors: fixed codes only (never paths, content, command output or secrets)."""

from ai_code_change_agent.application.errors import WorkflowError

# The Git host refused a write the token is not permitted to make (a 403 on a write). The
# operation names the missing fine-grained permission: "contents" (blobs, tree, commit, branch:
# Contents read and write) or "pull_requests" (the draft pull request: Pull requests read/write).
REQUIRED_PERMISSION_MISSING = "github_required_permission_missing"
PERMISSION_OPERATIONS = frozenset({"contents", "pull_requests"})
# The repository answered 403/404 to a live re-check after the Story's target was authorised: the
# token's grant was removed (or the repository deleted) mid-run.
OPERATION_NOT_AUTHORIZED = "repository_operation_not_authorized"


class DeliveryError(WorkflowError):
    code = "delivery_error"

    def __init__(
        self,
        code: str | None = None,
        *,
        operation: str | None = None,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(code)
        self.operation = operation  # a fixed word (PERMISSION_OPERATIONS) or None
        self.retry_after_seconds = retry_after_seconds  # a rate limit's wait (job backoff)


# Failures where a remote write may have happened: never retried automatically; the next delivery
# call reconciles remote state (lookups before any write).
UNKNOWN_OUTCOME_CODE = "delivery_outcome_unknown"
