"""Shared campaign spend ceiling.

The phase cap (`LLM_MAX_COST_PER_PHASE_USD`) still stops one phase. This ceiling
stops the campaign. A call is reserved at its worst-case price before it starts.
The reservation is replaced by the priced cost when usage arrives. Missing usage
keeps the reservation. A failed store call refuses the model call.
"""

import asyncio
import uuid
from decimal import Decimal
from typing import Protocol

from ai_code_change_agent.application.costs.pricing import (
    US_GEO_MULTIPLIER,
    PriceTable,
    TokenUsage,
)


class CampaignBudgetExceededError(RuntimeError):
    code = "campaign_budget_exceeded"


class CampaignAccountingError(RuntimeError):
    """The ceiling cannot be checked. The model call must not start."""

    code = "campaign_accounting_unavailable"


class CampaignLedger(Protocol):
    async def authorize(self, call_id: uuid.UUID, estimate_usd: Decimal) -> None:
        """Reserve `estimate_usd`. The same call id reserves once."""

    async def settle(self, call_id: uuid.UUID, actual_usd: Decimal | None) -> None:
        """Replace the reservation with `actual_usd`. None keeps the reservation."""


def maximum_call_usd(
    prices: PriceTable, model: str, *, input_tokens: int, output_tokens: int
) -> Decimal:
    """Upper bound for one call: the whole window as a 1-hour cache write, US geo.

    Cache-write rates in the built-in table are at least the input rates, so this
    is above a plain prompt of the same size. An unknown model uses the highest
    configured rate and is never treated as free.
    """
    usage = TokenUsage(0, output_tokens, 0, input_tokens, 0)
    priced = prices.estimate(model, usage, inference_geo="us")
    if priced is not None:
        return priced.total
    worst = prices.conservative(usage)
    if worst is None:
        raise CampaignAccountingError("no price is configured for a campaign reservation")
    return worst.total * US_GEO_MULTIPLIER


class MemoryCampaignLedger:
    """In-process ledger. Tests and a single process. Dynamo is the shared one."""

    def __init__(self, ceiling_usd: Decimal) -> None:
        if ceiling_usd <= 0:
            raise CampaignAccountingError("campaign ceiling must be positive")
        self.ceiling = ceiling_usd
        self.spent = Decimal(0)
        self._holds: dict[uuid.UUID, tuple[Decimal, Decimal | None]] = {}
        self._lock = asyncio.Lock()

    async def authorize(self, call_id: uuid.UUID, estimate_usd: Decimal) -> None:
        if estimate_usd <= 0:
            raise CampaignAccountingError("campaign reservation must be positive")
        async with self._lock:
            if call_id in self._holds:
                return
            if self.spent + estimate_usd > self.ceiling:
                raise CampaignBudgetExceededError(
                    f"campaign cost {self.spent + estimate_usd:.4f} USD > {self.ceiling} USD"
                )
            self._holds[call_id] = (estimate_usd, None)
            self.spent += estimate_usd

    async def settle(self, call_id: uuid.UUID, actual_usd: Decimal | None) -> None:
        async with self._lock:
            hold = self._holds.get(call_id)
            if hold is None:
                raise CampaignAccountingError("campaign reservation is missing")
            reserved, settled = hold
            if settled is not None:
                return
            charge = reserved if actual_usd is None else actual_usd
            if charge < 0:
                raise CampaignAccountingError("campaign charge must not be negative")
            updated = self.spent - reserved + charge
            if updated > self.ceiling:
                self._holds[call_id] = (reserved, reserved)
                raise CampaignBudgetExceededError(
                    f"campaign cost {updated:.4f} USD > {self.ceiling} USD"
                )
            self.spent = updated
            self._holds[call_id] = (reserved, charge)
