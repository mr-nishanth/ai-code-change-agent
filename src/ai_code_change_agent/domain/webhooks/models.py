"""Value objects, outcomes and typed errors for webhook ingestion."""

from dataclasses import dataclass
from enum import StrEnum


class ProcessingStatus(StrEnum):
    ACCEPTED = "ACCEPTED"
    IGNORED = "IGNORED"


class IgnoreReason(StrEnum):
    EVENT_NOT_SUPPORTED = "event_not_supported"
    PROJECT_OUT_OF_SCOPE = "project_out_of_scope"
    ISSUE_TYPE_OUT_OF_SCOPE = "issue_type_out_of_scope"
    # Comment events (ADR-022). Recorded, never executed.
    COMMENT_NOT_A_COMMAND = "comment_not_a_command"  # an ordinary comment
    COMMENT_AUTHOR_NOT_ALLOWED = "comment_author_not_allowed"  # not an allowed revision author
    COMMENT_FROM_BOT = "comment_from_bot"  # the platform's own report
    COMMENT_EVENT_NOT_EXECUTED = "comment_event_not_executed"  # comment_updated / _deleted
    REVISION_REQUEST_UNKNOWN = "revision_request_unknown"  # no change request for the Story


class Outcome(StrEnum):
    ACCEPTED = "accepted"
    IGNORED = "ignored"
    DUPLICATE = "duplicate"
    # A known Jira comment id arrived again with a different body: recorded, never re-run.
    CONFLICT = "conflict"


class RejectionCode(StrEnum):
    CONTENT_TYPE_UNSUPPORTED = "content_type_unsupported"
    BODY_MISSING = "body_missing"
    SIGNATURE_MISSING = "signature_missing"
    SIGNATURE_MALFORMED = "signature_malformed"
    SIGNATURE_UNSUPPORTED_METHOD = "signature_unsupported_method"
    SIGNATURE_MISMATCH = "signature_mismatch"
    DELIVERY_ID_INVALID = "delivery_id_invalid"
    PAYLOAD_INVALID = "payload_invalid"
    DELIVERY_ID_CONFLICT = "delivery_id_conflict"


class WebhookRejected(Exception):  # noqa: N818 - domain term, not an error suffix
    """The request must be refused; carries only a machine-readable code."""

    def __init__(self, code: RejectionCode) -> None:
        super().__init__(code.value)
        self.code = code


class DeliveryIdReused(Exception):  # noqa: N818 - domain signal, not an error suffix
    """A recorded delivery id arrived again with a different body hash. Carries the stored hash
    (never a body); nothing was written."""

    def __init__(self, stored_sha256: str) -> None:
        super().__init__("delivery_id_reused")
        self.stored_sha256 = stored_sha256


class PersistenceError(Exception):
    """Storage failed. Message holds only an error class name (never driver text/DSN).

    Set by the adapter: `aws_code` names the AWS error code (or botocore exception name) when
    known; `transient` marks a failure a later run can clear (throttling, a 5xx or a connection
    failure that outlasted the adapter's own bounded retries), False for everything else."""

    def __init__(self, *args: object, transient: bool = False, aws_code: str | None = None) -> None:
        super().__init__(*args)
        self.transient = transient
        self.aws_code = aws_code  # the AWS error code or botocore exception name, when known


@dataclass(frozen=True)
class IssueRef:
    issue_id: str
    issue_key: str
    project_key: str
    issue_type: str


@dataclass(frozen=True)
class CommentRef:
    """A verified `/acca revise` comment event (ADR-022). `text` is the comment's plain text
    (untrusted, already bounded); `content_sha256` hashes comment id, author and text, so the
    same comment redelivered compares equal and an edited body under the same id does not."""

    comment_id: str
    author_account_id: str
    text: str
    content_sha256: str


@dataclass(frozen=True)
class ReceivedDelivery:
    """A verified delivery, ready to be recorded. Never holds the payload itself."""

    delivery_id: str
    payload_sha256: str
    event_type: str
    retry_count: int
    flow: str | None
    status: ProcessingStatus
    ignore_reason: IgnoreReason | None
    issue: IssueRef | None
    comment: CommentRef | None = None  # a revision command (ADR-022); None for Story events


@dataclass(frozen=True)
class WebhookResult:
    outcome: Outcome
    delivery_id: str
    reason: str | None = None
