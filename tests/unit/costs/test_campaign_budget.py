"""Campaign ceiling: reserve before the call, settle after, fail closed."""

import asyncio
import uuid
from decimal import Decimal

import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult

from ai_code_change_agent.application.costs.campaign import (
    CampaignAccountingError,
    CampaignBudgetExceededError,
    maximum_call_usd,
)
from ai_code_change_agent.application.costs.pricing import PriceTable
from ai_code_change_agent.application.costs.usage import CampaignGuard
from ai_code_change_agent.core.config import Settings
from tests.support.campaign import MemoryCampaignLedger

HAIKU = "claude-haiku-5-5"


def ledger(ceiling: str = "1") -> MemoryCampaignLedger:
    return MemoryCampaignLedger(Decimal(ceiling))


@pytest.mark.asyncio
async def test_a_call_that_does_not_fit_is_refused_and_spends_nothing() -> None:
    book = ledger("1")
    with pytest.raises(CampaignBudgetExceededError):
        await book.authorize(uuid.uuid4(), Decimal("1.01"))
    assert book.spent == 0


@pytest.mark.asyncio
async def test_the_boundary_allows_one_call_and_blocks_the_next() -> None:
    book = ledger("1")
    call = uuid.uuid4()
    await book.authorize(call, Decimal("1"))
    assert book.spent == Decimal("1")
    with pytest.raises(CampaignBudgetExceededError):
        await book.authorize(uuid.uuid4(), Decimal("0.01"))
    await book.authorize(call, Decimal("1"))
    assert book.spent == Decimal("1")


@pytest.mark.asyncio
async def test_retries_of_one_call_reserve_once_and_missing_usage_keeps_it() -> None:
    book = ledger("1")
    call = uuid.uuid4()
    await book.authorize(call, Decimal("0.40"))
    await book.authorize(call, Decimal("0.40"))
    await book.settle(call, None)
    await book.settle(call, Decimal("0.01"))
    assert book.spent == Decimal("0.40")
    with pytest.raises(CampaignBudgetExceededError):
        await book.authorize(uuid.uuid4(), Decimal("0.70"))


@pytest.mark.asyncio
async def test_a_priced_call_refunds_the_unused_reservation() -> None:
    book = ledger("1")
    call = uuid.uuid4()
    await book.authorize(call, Decimal("0.80"))
    await book.settle(call, Decimal("0.10"))
    assert book.spent == Decimal("0.10")
    await book.authorize(uuid.uuid4(), Decimal("0.80"))
    assert book.spent == Decimal("0.90")


@pytest.mark.asyncio
async def test_concurrent_reservations_stop_at_the_ceiling() -> None:
    book = ledger("1")
    results = await asyncio.gather(
        *[book.authorize(uuid.uuid4(), Decimal("0.40")) for _ in range(5)],
        return_exceptions=True,
    )
    assert sum(isinstance(item, CampaignBudgetExceededError) for item in results) == 3
    assert book.spent == Decimal("0.80")


@pytest.mark.asyncio
async def test_the_guard_refuses_a_call_the_ceiling_cannot_cover() -> None:
    prices = PriceTable()
    estimate = maximum_call_usd(prices, HAIKU, input_tokens=128_000, output_tokens=8192)
    assert estimate < Decimal("1")
    guard = CampaignGuard(
        ledger("0.01"),
        prices,
        model=HAIKU,
        max_input_tokens=128_000,
        max_output_tokens=8192,
    )
    with pytest.raises(CampaignBudgetExceededError):
        await guard.on_chat_model_start({}, [], run_id=uuid.uuid4())


@pytest.mark.asyncio
async def test_a_store_failure_refuses_the_call() -> None:
    class Down:
        async def authorize(self, call_id: uuid.UUID, estimate_usd: Decimal) -> None:
            raise CampaignAccountingError("down")

        async def settle(self, call_id: uuid.UUID, actual_usd: Decimal | None) -> None:
            raise CampaignAccountingError("down")

    guard = CampaignGuard(
        Down(),
        PriceTable(),
        model=HAIKU,
        max_input_tokens=1000,
        max_output_tokens=100,
    )
    with pytest.raises(CampaignAccountingError):
        await guard.on_chat_model_start({}, [], run_id=uuid.uuid4())


@pytest.mark.asyncio
async def test_settlement_uses_reported_usage() -> None:
    book = ledger("1")
    guard = CampaignGuard(
        book, PriceTable(), model=HAIKU, max_input_tokens=1000, max_output_tokens=100
    )
    call = uuid.uuid4()
    await guard.on_chat_model_start({}, [], run_id=call)
    reserved = book.spent
    message = AIMessage(content="ok")
    message.response_metadata = {
        "model": HAIKU,
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }
    await guard.on_llm_end(
        LLMResult(generations=[[ChatGeneration(message=message)]]),
        run_id=call,
    )
    assert book.spent < reserved
    assert book.spent > 0


def test_the_phase_call_cap_and_campaign_default_stay() -> None:
    settings = Settings(
        _env_file=None,
        app_env="test",
        ACCA_AWS_ENDPOINT_URL="http://127.0.0.1:4566",
    )
    assert settings.deep_agent_max_model_calls == 80
    assert settings.llm_max_cost_per_phase_usd == 2.0
    assert settings.llm_campaign_budget_usd == Decimal("1.00")
    assert settings.llm_campaign_id == "s2131"


@pytest.mark.asyncio
async def test_zero_remaining_budget_blocks_the_next_call() -> None:
    book = ledger("1")
    call = uuid.uuid4()
    await book.authorize(call, Decimal("0.25"))
    await book.settle(call, Decimal("1"))
    assert book.spent == Decimal("1")
    with pytest.raises(CampaignBudgetExceededError):
        await book.authorize(uuid.uuid4(), Decimal("0.01"))
