"""Shared campaign spend ceiling.

The phase cap (`LLM_MAX_COST_PER_PHASE_USD`) still stops one phase. This ceiling
stops the campaign. A call is reserved at its worst-case price before it starts.
The reservation is replaced by the priced cost when usage arrives. Missing usage
keeps the reservation. A failed store call refuses the model call.
"""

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
