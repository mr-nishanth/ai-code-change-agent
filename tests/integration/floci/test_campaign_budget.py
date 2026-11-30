"""Campaign counter on Floci: a second process sees the reservation after a crash."""

import asyncio
import uuid
from decimal import Decimal

import pytest

from ai_code_change_agent.application.costs.campaign import CampaignBudgetExceededError
from ai_code_change_agent.persistence.dynamodb.campaign_store import DynamoCampaignLedger
from ai_code_change_agent.persistence.dynamodb.table import Table


@pytest.mark.asyncio
async def test_a_reservation_survives_a_new_ledger_and_blocks_the_next_call(
    app_table: Table,
) -> None:
    campaign = f"s2131-{uuid.uuid4().hex[:8]}"
    first = DynamoCampaignLedger(app_table, campaign_id=campaign, ceiling_usd=Decimal("1"))
    call = uuid.uuid4()
    await first.authorize(call, Decimal("0.60"))
    restarted = DynamoCampaignLedger(app_table, campaign_id=campaign, ceiling_usd=Decimal("1"))
    with pytest.raises(CampaignBudgetExceededError):
        await restarted.authorize(uuid.uuid4(), Decimal("0.50"))
    await restarted.settle(call, Decimal("0.10"))
    await restarted.authorize(uuid.uuid4(), Decimal("0.50"))
    await restarted.authorize(call, Decimal("0.60"))


@pytest.mark.asyncio
async def test_two_ledgers_cannot_both_reserve_the_same_remainder(app_table: Table) -> None:
    campaign = f"s2131-{uuid.uuid4().hex[:8]}"
    left = DynamoCampaignLedger(app_table, campaign_id=campaign, ceiling_usd=Decimal("1"))
    right = DynamoCampaignLedger(app_table, campaign_id=campaign, ceiling_usd=Decimal("1"))
    results = await asyncio.gather(
        left.authorize(uuid.uuid4(), Decimal("0.80")),
        right.authorize(uuid.uuid4(), Decimal("0.80")),
        return_exceptions=True,
    )
    assert sum(not isinstance(item, Exception) for item in results) == 1
    assert sum(isinstance(item, CampaignBudgetExceededError) for item in results) == 1
