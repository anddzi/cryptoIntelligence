from __future__ import annotations

from app.core.config import Settings
from app.services.scoring_engine import (
    EXPERIMENTAL_BADGE,
    ScoreInput,
    combine,
    fundamental_score,
    liquidity_score,
)


def make_input(**overrides) -> ScoreInput:
    base = dict(
        price_change_24h=2.0,
        volume_24h=50_000_000_000.0,
        market_cap=2_000_000_000_000.0,
        fdv=2_100_000_000_000.0,
        circulating_supply=19_700_000.0,
        total_supply=21_000_000.0,
        market_cap_rank=1,
        volume_data_stale=False,
        has_canonical_source=True,
        technical_score=80,
        technical_risk_flags=[],
        news=None,
    )
    base.update(overrides)
    return ScoreInput(**base)


def test_liquidity_score_tiers() -> None:
    settings = Settings()
    high, lines = liquidity_score(settings, make_input())
    assert high >= 85
    assert any("+40" in line for line in lines)

    low, _ = liquidity_score(
        settings,
        make_input(volume_24h=200_000.0, market_cap=50_000_000.0, has_canonical_source=False),
    )
    assert low < 60

    unknown, lines = liquidity_score(settings, make_input(volume_24h=None))
    assert unknown == 0
    assert "unknown" in lines[0]


def test_fundamental_score_components() -> None:
    score, lines = fundamental_score(make_input())
    assert score is not None and score >= 85
    none_score, lines = fundamental_score(make_input(market_cap=None))
    assert none_score is None
    assert "excluded" in lines[0]


def test_strong_asset_reaches_potential_setup_with_badge() -> None:
    result = combine(Settings(), make_input())
    assert result.status == "Potential Setup"
    assert EXPERIMENTAL_BADGE in result.main_reason
    assert result.required_confirmation  # never a naked green light
    assert set(result.components_included) == {"technical", "fundamental", "liquidity"}
    assert EXPERIMENTAL_BADGE in result.explanation["validation_note"]
    assert result.explanation["caps_applied"] == []


def test_rule1_liquidity_cap_at_watch() -> None:
    # Great technicals but mediocre liquidity score -> capped at Watch
    result = combine(
        Settings(),
        make_input(
            volume_24h=2_000_000.0,           # above hard $1M minimum (rule 2 passes)
            market_cap=1_000_000_000.0,        # ratio 0.002 -> thin
            has_canonical_source=False,
        ),
    )
    assert result.liquidity_score < 60
    assert result.status in {"Watch", "High Risk", "Avoid"}
    assert any("Rule 1" in c for c in result.explanation["caps_applied"])


def test_rule2_volume_cap_at_high_risk() -> None:
    result = combine(Settings(), make_input(volume_24h=500_000.0))
    assert any("Rule 2" in c for c in result.explanation["caps_applied"])
    ladder_pos = ["Avoid", "High Risk"].index(result.status) if result.status in {
        "Avoid", "High Risk"
    } else 99
    assert ladder_pos <= 1  # never above High Risk


def test_rule5_high_risk_pump() -> None:
    result = combine(
        Settings(),
        make_input(
            price_change_24h=45.0,
            volume_24h=300_000.0,
            market_cap=50_000_000.0,
            has_canonical_source=False,
            technical_score=90,  # even a perfect chart cannot lift the cap
        ),
    )
    assert "high_risk_pump" in result.risk_flags
    assert result.status in {"High Risk", "Avoid"}
    assert any("Rule 5" in c for c in result.explanation["caps_applied"])


def test_risk_85_cap() -> None:
    result = combine(
        Settings(),
        make_input(
            volume_24h=500_000.0,
            market_cap=200_000_000.0,
            volume_data_stale=True,
            has_canonical_source=False,
            technical_risk_flags=["price_extended", "rsi_overbought", "high_volatility"],
            price_change_24h=30.0,
        ),
    )
    assert result.risk_score >= 85
    assert result.status in {"High Risk", "Avoid"}


def test_renormalization_over_available_components() -> None:
    # No technical, no news -> weights renormalize over fundamental+liquidity
    result = combine(Settings(), make_input(technical_score=None))
    assert set(result.components_included) == {"fundamental", "liquidity"}
    weights = result.explanation["weights_used"]
    assert set(weights) == {"fundamental", "liquidity"}
    assert result.overall_score is not None


def test_bearish_news_lowers_news_component() -> None:
    bullish = combine(
        Settings(),
        make_input(news={
            "score": 70, "sentiment": "bullish", "title": "Big listing",
            "is_confirmed": True, "is_rumor": False, "impact": 75,
        }),
    )
    bearish = combine(
        Settings(),
        make_input(news={
            "score": 70, "sentiment": "bearish", "title": "Major hack",
            "is_confirmed": True, "is_rumor": False, "impact": 85,
        }),
    )
    assert bullish.news_score is not None and bearish.news_score is not None
    assert bearish.news_score < bullish.news_score
    assert "news" in bullish.components_included


def test_stale_data_caps_and_reduces_confidence() -> None:
    fresh = combine(Settings(), make_input())
    stale = combine(Settings(), make_input(volume_data_stale=True))
    assert stale.confidence_score < fresh.confidence_score
    assert any("Rule 6" in c for c in stale.explanation["caps_applied"])
    assert stale.status in {"Watch", "High Risk", "Avoid"}
