"""An in-process campaign ledger for tests. The application uses the DynamoDB one."""

import asyncio
import uuid
from decimal import Decimal

from ai_code_change_agent.application.costs.campaign import (
    CampaignAccountingError,
    CampaignBudgetExceededError,
)


class MemoryCampaignLedger:
    """The CampaignLedger contract in memory."""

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
