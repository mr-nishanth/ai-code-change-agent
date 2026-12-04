"""Key builders for every entity of the application table (DYNAMODB-DATA-MODEL.md section 4).

Each builder returns a `Key` (`PK`, `SK`); index builders return the `GSI<n>PK`/`GSI<n>SK`
attributes to merge into an item (sparse indexes: only items that belong in an index carry its
keys). UUIDs are normalised to lowercase canonical strings and timestamps use the codec's
fixed-width UTC form, so keys sort correctly as strings. Components must be non-empty; a component
that is followed by more key material in the same attribute must not contain `#`, so prefixes
(`begins_with`) stay unambiguous."""

import uuid
from dataclasses import dataclass
from datetime import datetime

from ai_code_change_agent.persistence.dynamodb.codec import encode_timestamp, encode_uuid

SEP = "#"
Id = uuid.UUID | str

# Sort-key prefixes inside the change aggregate (PK = REQ#<rid>) and other collections.
SK_REQUEST = "REQUEST"
SK_ATTEMPT = "ATT#"
SK_ACTIVE = "ACTIVE#"
SK_APPROVAL = "APR#"
SK_PARENT = "PARENT"
SK_CHILD = "CHILD#"
SK_THREAD = "THREAD#"
SK_GUARD = "GUARD"
SK_POINTER = "PTR"
SK_REVISION = "REV#"  # same-PR review revision record (ADR-022)
SK_REVISION_SLOT = "REVSLOT#"  # one per revision number of a request (the revision budget)

GSI_LIST_ATTEMPT = "LIST#ATTEMPT"
GSI_LIST_REPORT = "LIST#JIRAREPORT"
GSI_DISPATCH = "DISPATCH"  # GSI3: outbox, the job's message was never sent
GSI_SWEEP = "SWEEP"  # GSI3: non-terminal job whose message was sent; watched by the sweep
GSI_DEAD = "DEADHOOK"  # GSI3: DEAD job whose kind's on_dead hook has not run yet
GSI_REPORT = "REPORTDUE"  # GSI3: Jira report not yet posted (PENDING / IN_PROGRESS)


@dataclass(frozen=True, order=True)
class Key:
    pk: str
    sk: str

    def as_dict(self) -> dict[str, str]:
        return {"PK": self.pk, "SK": self.sk}

    @classmethod
    def of(cls, item: dict[str, object]) -> "Key":
        pk, sk = item.get("PK"), item.get("SK")
        if not isinstance(pk, str) or not isinstance(sk, str):
            raise ValueError("item has no string PK/SK")
        return cls(pk, sk)


def _last(value: str) -> str:
    """A final component: anything non-empty."""
    if not isinstance(value, str) or not value:
        raise ValueError("key component must be a non-empty string")
    return value


def _inner(value: str) -> str:
    """A component followed by more key material: non-empty and without the separator."""
    if SEP in _last(value):
        raise ValueError("key component must not contain '#'")
    return value


def _id(value: Id) -> str:
    return encode_uuid(value)


def _ts(value: datetime) -> str:
    return encode_timestamp(value)


def _join(*parts: str) -> str:
    return SEP.join(parts)


# Webhook intake


def delivery(delivery_id: str) -> Key:
    return Key(_join("DELIVERY", _last(delivery_id)), "DELIVERY")


def issue_guard(jira_issue_id: str) -> Key:
    return Key(_join("JIRAISSUE", _last(jira_issue_id)), SK_GUARD)


def comment_guard(jira_comment_id: str) -> Key:
    """One per Jira comment, ever (ADR-022): a redelivered or re-sent comment never runs twice."""
    return Key(_join("JIRACOMMENT", _last(jira_comment_id)), SK_GUARD)


# Change aggregate


def request_pk(request_id: Id) -> str:
    return _join("REQ", _id(request_id))


def request(request_id: Id) -> Key:
    return Key(request_pk(request_id), SK_REQUEST)


def request_gsi1(jira_issue_key: str, created_at: datetime, request_id: Id) -> dict[str, str]:
    return {
        "GSI1PK": _join("ISSUEKEY", _last(jira_issue_key)),
        "GSI1SK": _join("REQ", _ts(created_at), _id(request_id)),
    }


def issue_key_gsi1pk(jira_issue_key: str) -> str:
    return _join("ISSUEKEY", _last(jira_issue_key))


def attempt(request_id: Id, attempt_id: Id) -> Key:
    return Key(request_pk(request_id), SK_ATTEMPT + _id(attempt_id))


def attempt_gsi2(created_at: datetime, attempt_id: Id) -> dict[str, str]:
    return {"GSI2PK": GSI_LIST_ATTEMPT, "GSI2SK": _join(_ts(created_at), _id(attempt_id))}


def attempt_pk(attempt_id: Id) -> str:
    return _join("ATTEMPT", _id(attempt_id))


def attempt_pointer(attempt_id: Id) -> Key:
    return Key(attempt_pk(attempt_id), SK_POINTER)


def agent_thread(attempt_id: Id, thread_id: str) -> Key:
    return Key(attempt_pk(attempt_id), SK_THREAD + _last(thread_id))


def active_attempt_guard(request_id: Id, repository_id: Id) -> Key:
    return Key(request_pk(request_id), SK_ACTIVE + _id(repository_id))


def approval(request_id: Id, attempt_id: Id, decided_at: datetime, approval_id: Id) -> Key:
    sk = SK_APPROVAL + _join(_id(attempt_id), _ts(decided_at), _id(approval_id))
    return Key(request_pk(request_id), sk)


def approval_prefix(attempt_id: Id) -> str:
    return SK_APPROVAL + _id(attempt_id) + SEP


def approval_revocation_pk(attempt_id: Id) -> str:
    """Own partition. Worker DeleteItem is limited to REQ#* and CHILDATT#*, so this row is
    outside that allow list. See persistence/dynamodb/access_policy.py."""
    return _join("APRX", _id(attempt_id))


def approval_revocation(attempt_id: Id, approval_id: Id) -> Key:
    return Key(approval_revocation_pk(attempt_id), _id(approval_id))


def approval_use_pk(attempt_id: Id) -> str:
    """Consumption record. Same DeleteItem boundary as a revocation."""
    return _join("APRU", _id(attempt_id))


def approval_use(attempt_id: Id, approval_id: Id) -> Key:
    return Key(approval_use_pk(attempt_id), _id(approval_id))


def revision(request_id: Id, revision_id: Id) -> Key:
    return Key(request_pk(request_id), SK_REVISION + _id(revision_id))


def revision_slot(request_id: Id, number: int) -> Key:
    if isinstance(number, bool) or not 1 <= number <= 9999:
        raise ValueError("revision number must be 1..9999")
    return Key(request_pk(request_id), SK_REVISION_SLOT + f"{number:04d}")


def parent(request_id: Id) -> Key:
    return Key(request_pk(request_id), SK_PARENT)


def parent_pointer(parent_id: Id) -> Key:
    return Key(_join("PARENT", _id(parent_id)), SK_POINTER)


def child(request_id: Id, child_id: Id) -> Key:
    return Key(request_pk(request_id), SK_CHILD + _id(child_id))


def child_pointer(child_id: Id) -> Key:
    return Key(_join("CHILD", _id(child_id)), SK_POINTER)


def child_attempt_link(attempt_id: Id) -> Key:
    return Key(_join("CHILDATT", _id(attempt_id)), SK_POINTER)


# LLM usage ledger


def usage_attempt_pk(attempt_id: Id) -> str:
    return _join("USAGE", "ATT", _id(attempt_id))


def usage_session_pk(session_id: str) -> str:
    return _join("USAGE", "SES", _last(session_id))


def usage_attempt_copy(attempt_id: Id, created_at: datetime, call_id: str) -> Key:
    return Key(usage_attempt_pk(attempt_id), _join(_ts(created_at), _last(call_id)))


def usage_session_copy(session_id: str, created_at: datetime, call_id: str) -> Key:
    return Key(usage_session_pk(session_id), _join(_ts(created_at), _last(call_id)))


def llm_call_guard(call_id: str) -> Key:
    return Key(_join("LLMCALL", _last(call_id)), SK_GUARD)


def provider_message_guard(provider_message_id: str) -> Key:
    return Key(_join("LLMMSG", _last(provider_message_id)), SK_GUARD)


def campaign_pk(campaign_id: str) -> str:
    return _join("CAMP", _inner(campaign_id))


def campaign_spent(campaign_id: str) -> Key:
    return Key(campaign_pk(campaign_id), "SPENT")


def campaign_hold(campaign_id: str, call_id: str) -> Key:
    return Key(campaign_pk(campaign_id), "HOLD#" + _inner(call_id))


# Jobs and the outbox


def job(job_id: Id) -> Key:
    return Key(_join("JOB", _id(job_id)), "JOB")


def job_dispatch_gsi3(due_at: datetime, job_id: Id) -> dict[str, str]:
    return {"GSI3PK": GSI_DISPATCH, "GSI3SK": _join(_ts(due_at), _id(job_id))}


def job_dedupe_guard(dedupe_key: str) -> Key:
    return Key(_join("JOBKEY", _last(dedupe_key)), SK_GUARD)


def job_dead_gsi3(due_at: datetime, job_id: Id) -> dict[str, str]:
    return {"GSI3PK": GSI_DEAD, "GSI3SK": _join(_ts(due_at), _id(job_id))}


# Jira reports (one item per app-posted comment, docs/aws/DYNAMODB-DATA-MODEL.md)


def jira_report(report_id: str) -> Key:
    return Key(_join("JIRAREPORT", _last(report_id)), "REPORT")


def jira_report_text(report_id: str) -> Key:
    return Key(_join("JIRAREPORT", _last(report_id)), "TEXT")


def jira_report_gsi3(due_at: datetime, report_id: str) -> dict[str, str]:
    return {"GSI3PK": GSI_REPORT, "GSI3SK": _join(_ts(due_at), _last(report_id))}


def jira_report_gsi2(created_at: datetime, report_id: str) -> dict[str, str]:
    return {"GSI2PK": GSI_LIST_REPORT, "GSI2SK": _join(_ts(created_at), _last(report_id))}
