"""Which workflow step failures are temporary (B3).

A step that fails on a temporary infrastructure cause must not end its attempt: it raises
`TransientStepError` (orchestration/steps.py), the worker retries the job with backoff within its
attempt budget, and the graph re-enters the failed step from its last checkpoint. When the budget
runs out the job's dead hook ends the attempt FAILED (`job_attempts_exhausted`, or
`delivery_outcome_unknown` in DELIVERING) and reports it once.

Deliberately narrow, and matched by type (plus the integration's own fixed code), never by message:
only failures the adapters already mark as temporary after their own bounded retries count. Any
other exception, including an unknown one, stays terminal: the step fails the attempt as before.

* DynamoDB: `PersistenceError.transient` (throttling, InternalServerError, ServiceUnavailable,
  connection failures and timeouts);
* S3: `ArtifactStorageError.transient` (5xx, throttling, connection failures and timeouts), also
  underneath a hash-verified read that wrapped it; never a missing, corrupt or refused object;
* Jira: `JiraIntegrationError.retryable` (429, 500/502/503/504, timeouts);
* model provider: `is_transient_model_error` on the cause of the agent's `AgentRunError`
  (timeouts, connection failures, rate limiting, overloaded or 5xx);
* GitHub reads: `BaselineError` or `DeliveryError` with a provider code
  below (5xx, rate limit, timeouts; a write whose outcome is unknown has its own code and error),
  and the live repository check's `RepositoryAccessError` when it is `retryable`
  (`github_rate_limited`, `github_unavailable`).

Every other GitHub code is terminal: no credential for the owner (`github_owner_not_configured`),
an invalid token (`github_token_invalid`, `github_credential_invalid`), refused or revoked access
(`github_access_denied`, `repository_not_accessible`, `repository_operation_not_authorized`), a
missing token permission (`github_required_permission_missing`,
`github_push_permission_missing`) and an unsupported repository
(`repository_profile_unsupported`). Retrying cannot fix any of them."""

from ai_code_change_agent.application.artifacts.errors import ArtifactStorageError
from ai_code_change_agent.application.delivery.errors import DeliveryError
from ai_code_change_agent.application.git_providers.ports import RepositoryAccessError
from ai_code_change_agent.application.jira.errors import JiraIntegrationError
from ai_code_change_agent.application.workspaces.errors import BaselineError, WorkspaceLimitError
from ai_code_change_agent.domain.webhooks.models import PersistenceError
from ai_code_change_agent.providers.llm.factory import is_transient_model_error

# Fixed codes the GitHub adapters give a read that failed for a temporary cause.
GITHUB_TRANSIENT_CODES = frozenset(
    {
        "provider_unavailable",
        "provider_timeout",
        "provider_rate_limited",
        "github_rate_limited",  # the live repository check (integrations/github/repositories.py)
        "github_unavailable",
    }
)
_MAX_CAUSES = 5  # how far down a `raise ... from` chain to look


def _transient(exc: BaseException) -> bool:
    if isinstance(exc, WorkspaceLimitError):
        # workspace_limit_exceeded, workspace_file_count_exceeded, workspace_disk_space_low:
        # permanent; a retry of the same change hits the same limit (and a full host disk needs
        # an operator), so the attempt fails with the code and its report hint.
        return False
    if isinstance(exc, PersistenceError | ArtifactStorageError):
        return exc.transient
    if isinstance(exc, JiraIntegrationError):
        return exc.retryable
    if isinstance(exc, BaselineError | DeliveryError):
        return exc.code in GITHUB_TRANSIENT_CODES
    if isinstance(exc, RepositoryAccessError):
        return exc.retryable and exc.code in GITHUB_TRANSIENT_CODES
    return is_transient_model_error(exc)


def transient_cause(exc: BaseException) -> BaseException | None:
    """The temporary failure behind `exc` (itself or an explicit cause, e.g. the provider error an
    `AgentRunError` wraps, or the S3 outage under a verified read), or None when it is permanent."""
    current: BaseException | None = exc
    for _ in range(_MAX_CAUSES):
        if current is None:
            return None
        if _transient(current):
            return current
        current = current.__cause__
    return None
