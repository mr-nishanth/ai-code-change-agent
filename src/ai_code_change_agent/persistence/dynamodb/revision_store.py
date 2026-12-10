"""DynamoDB adapter for revision records (ADR-022, docs/architecture/LLD.md).

Items, in the Story's change aggregate (`PK = REQ#<rid>`):

- `REQ#<rid>/REV#<revision_id>`: one per authorised `/acca revise` comment, created by the webhook
  (REVIEW_FEEDBACK_RECEIVED). Every status write is one conditional `UpdateItem` whose condition is
  the set of statuses the target may start from (domain/changes/revisions.py), or the target itself
  (an idempotent repeat); a lost race is `RevisionConflictError` with the status found.
- `REQ#<rid>/REVSLOT#<nnnn>`: revision number `nnnn` of the request, claimed once
  (`attribute_not_exists`) by the revision that runs as that number, with `state` "reserved".
  A slot is consumed only when the revision's agent actually starts: `start_slot` marks it
  "started" and sets the record's `agent_started_at` (clearing a `slot_released_at` left by an
  earlier release of a reservation this revision re-claimed) in one transaction. Until then the
  reservation is releasable: `release_slot` deletes it (still "reserved", still this revision's)
  and sets the record's `slot_released_at` in one transaction, conditional on the record having
  no `agent_started_at`, so a release and a start of the same slot never both succeed. A slot
  written before slot states existed (no `state`) counts as consumed and is never released. The
  slots are the durable revision count (AGENT_MAX_REVIEW_REVISIONS): no comment wording resets
  them."""

import uuid
from typing import Any

from ai_code_change_agent.application.revisions.ports import RevisionConflictError
from ai_code_change_agent.domain.changes.revisions import (
    REVISION_TERMINAL,
    Revision,
    RevisionStatus,
    predecessors,
)
from ai_code_change_agent.persistence.dynamodb import keys
from ai_code_change_agent.persistence.dynamodb.clock import Clock, SystemClock
from ai_code_change_agent.persistence.dynamodb.codec import (
    decode_enum,
    decode_int,
    decode_uuid,
    encode_timestamp,
)
from ai_code_change_agent.persistence.dynamodb.errors import CorruptItemError, Item
from ai_code_change_agent.persistence.dynamodb.table import Table

_FIELDS = frozenset({"number", "feedback", "attempt_id", "parent_attempt_id", "reason"})
MAX_STORED_FEEDBACK_CHARS = 8000
SLOT_RESERVED = "reserved"
SLOT_STARTED = "started"
_TERMINAL = sorted(s.value for s in REVISION_TERMINAL)


class _SlotRefused(Exception):  # noqa: N818 - internal signal
    pass


class _SlotTaken(Exception):  # noqa: N818 - internal signal
    def __init__(self, owner: str | None) -> None:
        super().__init__("slot_taken")
        self.owner = owner


def _slot_taken(old: Item | None) -> BaseException:
    owner = old.get("revision_id") if old is not None else None
    return _SlotTaken(owner if isinstance(owner, str) else None)


class _Refused(Exception):  # noqa: N818 - internal signal
    def __init__(self, status: str | None) -> None:
        super().__init__("revision_refused")
        self.status = status


def _refused(old: Item | None) -> BaseException:
    status = old.get("status") if old is not None else None
    return _Refused(status if isinstance(status, str) else None)


def _opt_str(item: Item, name: str) -> str | None:
    value = item.get(name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise CorruptItemError(name)
    return value


def _str(item: Item, name: str) -> str:
    value = _opt_str(item, name)
    if value is None:
        raise CorruptItemError(name)
    return value


def revision_from_item(item: Item) -> Revision:
    return Revision(
        id=decode_uuid(item.get("id"), "id"),
        request_id=decode_uuid(item.get("request_id"), "request_id"),
        jira_issue_key=_str(item, "jira_issue_key"),
        comment_id=_str(item, "jira_comment_id"),
        author_account_id=_str(item, "author_account_id"),
        payload_sha256=_str(item, "payload_sha256"),
        status=decode_enum(RevisionStatus, item.get("status"), "status"),
        number=decode_int(item["number"], "number") if "number" in item else None,
        feedback=_opt_str(item, "feedback"),
        attempt_id=decode_uuid(item["attempt_id"], "attempt_id") if "attempt_id" in item else None,
        parent_attempt_id=(
            decode_uuid(item["parent_attempt_id"], "parent_attempt_id")
            if "parent_attempt_id" in item
            else None
        ),
        reason=_opt_str(item, "reason"),
        agent_started_at=_opt_str(item, "agent_started_at"),
        slot_released_at=_opt_str(item, "slot_released_at"),
    )


class DynamoRevisionStore:
    def __init__(self, table: Table, *, clock: Clock | None = None) -> None:
        self._table = table
        self._clock: Clock = clock or SystemClock()

    async def get(self, request_id: uuid.UUID, revision_id: uuid.UUID) -> Revision | None:
        item = await self._table.get(keys.revision(request_id, revision_id), consistent=True)
        return revision_from_item(item) if item is not None else None

    async def list(self, request_id: uuid.UUID) -> list[Revision]:
        rows = await self._table.query(
            key_condition="PK = :pk AND begins_with(SK, :sk)",
            values={":pk": keys.request_pk(request_id), ":sk": keys.SK_REVISION},
        )
        return [revision_from_item(row) for row in rows]

    async def transition(
        self,
        request_id: uuid.UUID,
        revision_id: uuid.UUID,
        target: RevisionStatus,
        **fields: Any,
    ) -> Revision:
        unknown = set(fields) - _FIELDS
        if unknown:
            raise ValueError(f"unknown revision fields: {sorted(unknown)}")
        allowed = sorted({s.value for s in predecessors(target)} | {target.value})
        values: dict[str, Any] = {f":s{i}": v for i, v in enumerate(allowed)}
        values[":target"] = target.value
        values[":now"] = encode_timestamp(self._clock.now())
        names = {"#status": "status"}
        sets = ["#status = :target", "updated_at = :now"]
        for name, value in sorted(fields.items()):
            if value is None:
                continue
            if name == "feedback":
                value = str(value)[:MAX_STORED_FEEDBACK_CHARS]
            elif isinstance(value, uuid.UUID):
                value = str(value)
            values[f":{name}"] = value
            names[f"#{name}"] = name  # "number" is a DynamoDB reserved word
            sets.append(f"#{name} = :{name}")
        statuses = ", ".join(f":s{i}" for i in range(len(allowed)))
        try:
            item = await self._table.update(
                keys.revision(request_id, revision_id),
                update="SET " + ", ".join(sets),
                condition=f"attribute_exists(PK) AND #status IN ({statuses})",
                names=names,
                values=values,
                on_failed=_refused,
            )
        except _Refused as refused:
            current = None
            if refused.status is not None and refused.status in RevisionStatus.__members__:
                current = RevisionStatus(refused.status)
            raise RevisionConflictError(current) from None
        return revision_from_item(item)

    async def claim_slot(
        self, request_id: uuid.UUID, number: int, revision_id: uuid.UUID
    ) -> uuid.UUID:
        try:
            await self._table.put(
                {
                    **keys.revision_slot(request_id, number).as_dict(),
                    "entity": "revision_slot",
                    "revision_id": str(revision_id),
                    "number": number,
                    "state": SLOT_RESERVED,
                    "created_at": encode_timestamp(self._clock.now()),
                },
                condition="attribute_not_exists(PK)",
                on_failed=_slot_taken,
            )
        except _SlotTaken as taken:
            if taken.owner is None:
                item = await self._table.get(keys.revision_slot(request_id, number))
                owner = item.get("revision_id") if item is not None else None
                if not isinstance(owner, str):
                    raise CorruptItemError("revision_id") from None
                return uuid.UUID(owner)
            return uuid.UUID(taken.owner)
        return revision_id

    async def slot_owners(self, request_id: uuid.UUID) -> dict[int, uuid.UUID]:
        rows = await self._table.query(
            key_condition="PK = :pk AND begins_with(SK, :sk)",
            values={":pk": keys.request_pk(request_id), ":sk": keys.SK_REVISION_SLOT},
            consistent=True,
        )
        owners: dict[int, uuid.UUID] = {}
        for row in rows:
            owners[decode_int(row.get("number"), "number")] = decode_uuid(
                row.get("revision_id"), "revision_id"
            )
        return owners

    async def _own(self, request_id: uuid.UUID, revision_id: uuid.UUID) -> tuple[int, ...]:
        owners = await self.slot_owners(request_id)
        return tuple(sorted(n for n, owner in owners.items() if owner == revision_id))

    async def start_slot(self, request_id: uuid.UUID, revision_id: uuid.UUID) -> bool:
        own = await self._own(request_id, revision_id)
        if not own:
            return False
        terminal = ", ".join(f":t{i}" for i in range(len(_TERMINAL)))
        # the record first: it carries the decision (started xor released) both writes check
        tx = self._table.transaction()
        tx.update(
            keys.revision(request_id, revision_id),
            # a reservation released and then re-claimed by this revision starts normally
            update=(
                "SET agent_started_at = if_not_exists(agent_started_at, :now)"
                " REMOVE slot_released_at"
            ),
            condition=f"attribute_exists(PK) AND NOT (#status IN ({terminal}))",
            names={"#status": "status"},
            values={
                ":now": encode_timestamp(self._clock.now()),
                **{f":t{i}": v for i, v in enumerate(_TERMINAL)},
            },
            on_failed=_SlotRefused(),
        )
        tx.update(
            keys.revision_slot(request_id, own[0]),
            update="SET #state = :started",
            condition="attribute_exists(PK) AND revision_id = :me",
            names={"#state": "state"},
            values={":started": SLOT_STARTED, ":me": str(revision_id)},
            on_failed=_SlotRefused(),
        )
        try:
            await tx.commit()
        except _SlotRefused:
            return False
        return True

    async def release_slot(
        self, request_id: uuid.UUID, revision_id: uuid.UUID, reason: str | None
    ) -> bool:
        released = False
        for number in await self._own(request_id, revision_id):
            sets = ["slot_released_at = :now"]
            values: dict[str, Any] = {":now": encode_timestamp(self._clock.now())}
            if reason:
                sets.append("reason = :reason")
                values[":reason"] = reason[:64]
            tx = self._table.transaction()
            tx.update(
                keys.revision(request_id, revision_id),
                update="SET " + ", ".join(sets),
                condition="attribute_exists(PK) AND attribute_not_exists(agent_started_at)",
                values=values,
                on_failed=_SlotRefused(),
            )
            tx.delete(
                keys.revision_slot(request_id, number),
                condition="revision_id = :me AND #state = :reserved",
                names={"#state": "state"},
                values={":me": str(revision_id), ":reserved": SLOT_RESERVED},
                on_failed=_SlotRefused(),
            )
            try:
                await tx.commit()
            except _SlotRefused:
                continue
            released = True
        return released


__all__ = ["DynamoRevisionStore", "revision_from_item"]
