from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal

import fakeredis.aioredis
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import APIError
from app.core.redactor import redactor
from app.services import ai_service
from app.services.usage_service import record_usage
from tests.test_scores_api import _seed_full

VALID_OUTPUT = {
    "asset": "BTC",
    "status": "Potential Setup",
    "confidence": 70,
    "summary": "Constructive multi-factor picture.",
    "bullish_factors": ["Trend aligned"],
    "bearish_factors": [],
    "risk_factors": ["No backtest history"],
    "missing_data": ["Funding data unavailable"],
    "what_to_watch": ["Volume follow-through"],
    "invalidation_conditions": ["Loss of nearest support"],
    "time_horizon": "short-term",
    "market_regime_context": "Regime data unavailable.",
    "decision_support_note": "Decision support only, not financial advice.",
}


class FakeAdapter:
    """Scripted Anthropic adapter — records prompts, returns queued texts."""

    def __init__(self, responses: list[str]):
        self.responses = list(responses)
        self.calls: list[tuple[str, str]] = []

    async def analyze(self, system: str, prompt: str, max_tokens: int):
        self.calls.append((system, prompt))
        return self.responses.pop(0), {"input_tokens": 1000, "output_tokens": 400}


@pytest.fixture
def redis_client() -> fakeredis.aioredis.FakeRedis:
    return fakeredis.aioredis.FakeRedis()


async def _save_key(session: AsyncSession, settings: Settings) -> None:
    from app.services import integration_service

    await integration_service.save_key(
        session, settings, "anthropic", key="sk-ant-test-key-000111222333", values=None
    )


def _patch_adapter(monkeypatch: pytest.MonkeyPatch, fake: FakeAdapter) -> None:
    monkeypatch.setattr(ai_service, "build_adapter", lambda settings, key: fake)


async def test_gate_disabled(
    session: AsyncSession, redis_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AI_DEEP_ANALYSIS_ENABLED", "false")
    get_settings.cache_clear()
    settings = Settings()
    with pytest.raises(APIError) as excinfo:
        await ai_service.deep_analysis(
            session, redis_client, settings, symbol="btc"
        )
    assert excinfo.value.code == "ai_disabled"


async def test_gate_missing_key(session: AsyncSession, redis_client) -> None:
    with pytest.raises(APIError) as excinfo:
        await ai_service.deep_analysis(
            session, redis_client, Settings(), symbol="btc"
        )
    assert excinfo.value.code == "ai_missing_key"


async def test_gate_requires_scores(
    session: AsyncSession, redis_client
) -> None:
    from tests.test_market_api import _seed

    settings = Settings()
    await _seed(session)  # tickers exist, no scoring run
    await _save_key(session, settings)
    with pytest.raises(APIError) as excinfo:
        await ai_service.deep_analysis(session, redis_client, settings, symbol="btc")
    assert excinfo.value.code == "deep_analysis_requires_scores"


async def test_gate_budget_exhausted(
    session: AsyncSession, redis_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings()
    await _seed_full(session)
    await _save_key(session, settings)
    await record_usage(
        session, "anthropic", requests=1,
        cost_usd=Decimal(str(settings.ai.ai_daily_budget_usd)),
        moment=datetime.now(UTC),
    )
    fake = FakeAdapter([json.dumps(VALID_OUTPUT)])
    _patch_adapter(monkeypatch, fake)
    with pytest.raises(APIError) as excinfo:
        await ai_service.deep_analysis(session, redis_client, settings, symbol="btc")
    assert excinfo.value.code == "ai_budget_exhausted"
    assert fake.calls == []  # never reached the API


async def test_gate_hourly_cap(
    session: AsyncSession, redis_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AI_MAX_CALLS_PER_HOUR", "1")
    get_settings.cache_clear()
    settings = Settings()
    await _seed_full(session)
    await _save_key(session, settings)
    fake = FakeAdapter([json.dumps(VALID_OUTPUT), json.dumps(VALID_OUTPUT)])
    _patch_adapter(monkeypatch, fake)

    await ai_service.deep_analysis(session, redis_client, settings, symbol="btc")
    with pytest.raises(APIError) as excinfo:
        await ai_service.deep_analysis(
            session, redis_client, settings, symbol="btc", force_refresh=True
        )
    assert excinfo.value.code == "ai_rate_limited"
    assert len(fake.calls) == 1


async def test_cache_hit_and_force_refresh(
    session: AsyncSession, redis_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings()
    await _seed_full(session)
    await _save_key(session, settings)
    fake = FakeAdapter([json.dumps(VALID_OUTPUT), json.dumps(VALID_OUTPUT)])
    _patch_adapter(monkeypatch, fake)

    first = await ai_service.deep_analysis(session, redis_client, settings, symbol="btc")
    assert first["cached"] is False
    second = await ai_service.deep_analysis(session, redis_client, settings, symbol="btc")
    assert second["cached"] is True
    assert second["analysis_id"] == first["analysis_id"]
    assert len(fake.calls) == 1  # cache hit spent nothing

    third = await ai_service.deep_analysis(
        session, redis_client, settings, symbol="btc", force_refresh=True
    )
    assert third["cached"] is False
    assert len(fake.calls) == 2


async def test_redactor_blocks_prompt(
    session: AsyncSession, redis_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings()
    await _seed_full(session)
    await _save_key(session, settings)
    fake = FakeAdapter([json.dumps(VALID_OUTPUT)])
    _patch_adapter(monkeypatch, fake)
    # Simulate a leak: a stored-secret value ends up inside the summary
    redactor.register_secret("leaked-super-secret-value")
    original = ai_service.build_input_summary

    async def leaky(session_, settings_, symbol, horizon):
        summary, asset_id = await original(session_, settings_, symbol, horizon)
        summary["oops"] = "leaked-super-secret-value"
        return summary, asset_id

    monkeypatch.setattr(ai_service, "build_input_summary", leaky)
    with pytest.raises(APIError) as excinfo:
        await ai_service.deep_analysis(session, redis_client, settings, symbol="btc")
    assert excinfo.value.code == "ai_prompt_blocked"
    assert fake.calls == []  # BLOCKED before any API call


async def test_json_repair_then_success(
    session: AsyncSession, redis_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings()
    await _seed_full(session)
    await _save_key(session, settings)
    fake = FakeAdapter(["this is not json at all", json.dumps(VALID_OUTPUT)])
    _patch_adapter(monkeypatch, fake)

    result = await ai_service.deep_analysis(session, redis_client, settings, symbol="btc")
    assert len(fake.calls) == 2
    assert "not valid JSON" in fake.calls[1][1]  # repair instruction appended
    assert result["output"]["summary"]
    assert result["token_usage"]["input_tokens"] == 2000  # both calls counted


async def test_json_invalid_twice_fails_stored(
    session: AsyncSession, redis_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings()
    await _seed_full(session)
    await _save_key(session, settings)
    fake = FakeAdapter(["garbage one", "garbage two"])
    _patch_adapter(monkeypatch, fake)

    with pytest.raises(APIError) as excinfo:
        await ai_service.deep_analysis(session, redis_client, settings, symbol="btc")
    assert excinfo.value.code == "ai_invalid_output"

    from sqlalchemy import select

    from app.models.ai_analysis import AIAnalysis

    row = (await session.execute(select(AIAnalysis))).scalar_one()
    assert row.status == "failed"
    assert row.raw_output is not None


async def test_status_clamped_to_deterministic_cap(
    session: AsyncSession, redis_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    """docs/liquidity_filter.md rule 7: the AI proposed Potential Setup for a
    pumped illiquid asset — the server clamps it to the deterministic cap."""
    settings = Settings()
    await _seed_full(session)
    await _save_key(session, settings)
    ai_says = dict(VALID_OUTPUT, asset="LLQ", status="Potential Setup")
    fake = FakeAdapter([json.dumps(ai_says)])
    _patch_adapter(monkeypatch, fake)

    result = await ai_service.deep_analysis(session, redis_client, settings, symbol="llq")
    output = result["output"]
    assert output["status"] in {"High Risk", "Avoid"}  # never the AI's wish
    assert output["_meta"]["status_clamped"] is True
    assert output["_meta"]["ai_proposed_status"] == "Potential Setup"
    # The prompt told the AI about the caps
    assert "hard_caps_applied" in fake.calls[0][1]


async def test_forbidden_vocabulary_sanitized(
    session: AsyncSession, redis_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings()
    await _seed_full(session)
    await _save_key(session, settings)
    bad = dict(VALID_OUTPUT, summary="Strong chart — BUY NOW before it moons, guaranteed.")
    fake = FakeAdapter([json.dumps(bad)])
    _patch_adapter(monkeypatch, fake)

    result = await ai_service.deep_analysis(session, redis_client, settings, symbol="btc")
    summary = result["output"]["summary"].lower()
    assert "buy now" not in summary
    assert "guaranteed" not in summary
    assert "[removed: prohibited advice language]" in result["output"]["summary"]
    assert result["output"]["_meta"]["forbidden_language_sanitized"] is True


async def test_usage_recorded_and_endpoint(
    client, auth_headers, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings()
    await _seed_full(session)
    await _save_key(session, settings)
    fake = FakeAdapter([json.dumps(VALID_OUTPUT)])
    _patch_adapter(monkeypatch, fake)

    response = await client.post(
        "/api/ai/deep-analysis", headers=auth_headers, json={"symbol": "btc"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["cached"] is False
    assert body["output"]["_meta"]["deterministic_status"] is not None

    detail = await client.get(
        f"/api/ai/analyses/{body['analysis_id']}", headers=auth_headers
    )
    assert detail.json()["status"] == "success"

    usage = (await client.get("/api/ai/usage", headers=auth_headers)).json()
    assert usage["calls_today"] == 1
    assert usage["tokens_input_today"] == 1000
    assert usage["estimated_cost_today_usd"] > 0
    assert usage["remaining_budget_usd"] < usage["daily_budget_usd"]
    assert usage["calls_this_hour"] == 1
