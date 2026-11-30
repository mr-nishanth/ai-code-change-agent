"""DynamoDB campaign ceiling. One counter item, one hold per model call.

`authorize` writes both in one transaction: the hold is create-only, and the
counter moves only when the new total still fits. A second `authorize` for the
same call id finds the hold and does not add again. `settle` replaces the
reserved amount with the priced cost. A crash after `authorize` leaves the
reservation in place, so a restart cannot spend it twice.
"""

import uuid
from decimal import ROUND_CEILING, Decimal

from ai_code_change_agent.application.costs.campaign import (
    CampaignAccountingError,
    CampaignBudgetExceededError,
    CampaignLedger,
)
from ai_code_change_agent.persistence.dynamodb import keys
from ai_code_change_agent.persistence.dynamodb.errors import PersistenceError
from ai_code_change_agent.persistence.dynamodb.table import Table

_UNIT = Decimal("1E-10")


class _HoldExists(Exception):  # noqa: N818 - transaction signal, not an error type
    pass


class _OverBudget(Exception):  # noqa: N818 - transaction signal, not an error type
    pass


class _AlreadySettled(Exception):  # noqa: N818 - transaction signal, not an error type
    pass


def _units(value: Decimal) -> int:
    if value < 0:
        raise CampaignAccountingError("campaign amount must not be negative")
    return int((value / _UNIT).to_integral_value(rounding=ROUND_CEILING))


def _stored_int(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int | Decimal):
        raise CampaignAccountingError("campaign counter is not a number")
    number = int(value)
    if Decimal(number) != Decimal(str(value)):
        raise CampaignAccountingError("campaign counter is not an integer")
    return number


class DynamoCampaignLedger(CampaignLedger):
    def __init__(self, table: Table, *, campaign_id: str, ceiling_usd: Decimal) -> None:
        if ceiling_usd <= 0:
            raise CampaignAccountingError("campaign ceiling must be positive")
        self._table = table
        self._campaign_id = campaign_id
        self._ceiling_units = _units(ceiling_usd)

    async def authorize(self, call_id: uuid.UUID, estimate_usd: Decimal) -> None:
        delta = _units(estimate_usd)
        if delta <= 0 or delta > self._ceiling_units:
            raise CampaignBudgetExceededError(
                f"campaign reservation {estimate_usd} USD does not fit the ceiling"
            )
        hold = keys.campaign_hold(self._campaign_id, str(call_id))
        spent = keys.campaign_spent(self._campaign_id)
        room = self._ceiling_units - delta
        tx = self._table.transaction()
        tx.put(
            {
                **hold.as_dict(),
                "entity": "campaign_hold",
                "call_id": str(call_id),
                "reserved_units": delta,
            },
            condition="attribute_not_exists(PK)",
            on_failed=_HoldExists(),
        )
        tx.update(
            spent,
            update=(
                "SET spent_units = if_not_exists(spent_units, :zero) + :delta, "
                "entity = if_not_exists(entity, :entity)"
            ),
            condition=(
                "(attribute_not_exists(spent_units) OR spent_units <= :room) AND :delta <= :ceiling"
            ),
            values={
                ":zero": 0,
                ":delta": delta,
                ":room": room,
                ":ceiling": self._ceiling_units,
                ":entity": "campaign_spent",
            },
            on_failed=_OverBudget(),
        )
        try:
            await tx.commit()
        except _HoldExists:
            if await self._table.get(hold) is None:
                raise CampaignAccountingError("campaign hold disappeared") from None
        except _OverBudget:
            raise CampaignBudgetExceededError("campaign ceiling reached") from None
        except PersistenceError as exc:
            raise CampaignAccountingError("campaign reserve failed") from exc

    async def settle(self, call_id: uuid.UUID, actual_usd: Decimal | None) -> None:
        hold = keys.campaign_hold(self._campaign_id, str(call_id))
        existing = await self._table.get(hold)
        if existing is None:
            raise CampaignAccountingError("campaign reservation is missing")
        if existing.get("settled") is True:
            return
        reserved = _stored_int(existing.get("reserved_units"))
        actual = reserved if actual_usd is None else _units(actual_usd)
        adjust = actual - reserved
        max_before = self._ceiling_units - actual + reserved
        spent = keys.campaign_spent(self._campaign_id)
        tx = self._table.transaction()
        tx.update(
            hold,
            update="SET settled = :yes, actual_units = :actual",
            condition="attribute_not_exists(settled) AND reserved_units = :reserved",
            values={":yes": True, ":actual": actual, ":reserved": reserved},
            on_failed=_AlreadySettled(),
        )
        tx.update(
            spent,
            update="SET spent_units = spent_units + :adjust",
            condition="spent_units >= :reserved AND spent_units <= :max_before",
            values={":adjust": adjust, ":reserved": reserved, ":max_before": max_before},
            on_failed=_OverBudget(),
        )
        try:
            await tx.commit()
        except _AlreadySettled:
            return
        except _OverBudget:
            raise CampaignBudgetExceededError("campaign ceiling reached") from None
        except PersistenceError as exc:
            raise CampaignAccountingError("campaign settle failed") from exc
