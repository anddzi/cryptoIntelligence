"""Scoring Engine (Phase 7) — combines technical, news, fundamental and
liquidity components into decision-support scores and a status label.

Everything here is deterministic. The hard caps implement
docs/liquidity_filter.md rules 1-8 and are NON-OVERRIDABLE: when the AI
Deep Analysis layer arrives (Phase 8), its status output is clamped to the
cap computed here — never the other way around.

MVP v1 ceiling: "Potential Setup" with an Experimental / Needs Validation
badge. "Strong Setup" requires backtesting support (Phase 12) and cannot be
produced by this engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.core.config import Settings

# Ladder order: index = quality. Caps lower the maximum reachable index.
STATUS_LADDER = ["Avoid", "High Risk", "Watch", "Needs Confirmation", "Potential Setup"]
EXPERIMENTAL_BADGE = "Experimental / Needs Validation"

# 10_SCORING §3 weights. Renormalized over available components — a
# missing quant/macro module never punishes the asset, it just drops out.
WEIGHTS = {
    "technical": 0.30,
    "news": 0.20,
    "fundamental": 0.15,
    "quant": 0.15,
    "liquidity": 0.10,
    "macro": 0.10,
}
RISK_PENALTY_WEIGHT = 0.25


@dataclass
class ScoreInput:
    # Ticker
    price_change_24h: float | None
    volume_24h: float | None
    market_cap: float | None
    fdv: float | None
    circulating_supply: float | None
    total_supply: float | None
    market_cap_rank: int | None
    volume_data_stale: bool
    has_canonical_source: bool
    asset_class: str = "crypto"
    # Technical (Phase 4, may be absent)
    technical_score: int | None = None
    technical_risk_flags: list[str] = field(default_factory=list)
    # News (Phase 6, may be absent)
    news: dict[str, Any] | None = None  # {score, sentiment, title, is_confirmed, is_rumor}
    quant_score: int | None = None  # Phase 11
    macro_alignment: int | None = None  # Phase 10 regime alignment
    social_score: int | None = None  # informational only, not in overall


@dataclass
class ScoreResult:
    technical_score: int | None
    fundamental_score: int | None
    news_score: int | None
    quant_score: int | None
    macro_score: int | None
    social_score: int | None
    liquidity_score: int
    risk_score: int
    confidence_score: int
    overall_score: int
    status: str
    main_reason: str
    components_included: list[str]
    required_confirmation: list[str]
    risk_flags: list[str]
    explanation: dict[str, Any]


def liquidity_score(settings: Settings, data: ScoreInput) -> tuple[int, list[str]]:
    """0-100, deterministic. Explains every point block."""
    lines: list[str] = []
    score = 0
    volume = data.volume_24h
    if volume is None:
        lines.append("24h volume unknown — liquidity cannot be assessed.")
        return 0, lines
    if volume >= 100_000_000:
        score += 40
        lines.append("24h volume >= $100M (+40).")
    elif volume >= 10_000_000:
        score += 32
        lines.append("24h volume >= $10M (+32).")
    elif volume >= settings.liquidity.min_volume_24h_usd:
        score += 22
        lines.append("24h volume above the minimum threshold (+22).")
    elif volume >= 100_000:
        score += 10
        lines.append("24h volume below the $1M minimum (+10 only).")
    else:
        lines.append("24h volume is negligible (+0).")

    if data.market_cap and volume is not None:
        ratio = volume / data.market_cap
        if ratio >= 0.10:
            score += 25
            lines.append("Volume/market-cap ratio >= 0.10 (+25).")
        elif ratio >= 0.05:
            score += 20
            lines.append("Volume/market-cap ratio >= 0.05 (+20).")
        elif ratio >= settings.liquidity.min_volume_market_cap_ratio:
            score += 12
            lines.append("Volume/market-cap ratio above minimum (+12).")
        elif ratio >= 0.005:
            score += 6
            lines.append("Volume/market-cap ratio thin (+6).")
        else:
            lines.append("Volume/market-cap ratio is very thin (+0).")

    if data.has_canonical_source:
        score += 25
        lines.append("Listed on a major exchange (canonical pair resolved) (+25).")
    else:
        lines.append("No major-exchange canonical pair (+0).")

    if not data.volume_data_stale:
        score += 10
        lines.append("Volume data is fresh (+10).")
    else:
        lines.append("Volume data is stale (+0).")
    return min(score, 100), lines


def fundamental_score(data: ScoreInput) -> tuple[int | None, list[str]]:
    """Basic MVP placeholder per Phase 7 scope: structure, not deep quality."""
    if data.market_cap is None:
        return None, ["Market cap unknown — fundamental component excluded."]
    lines: list[str] = []
    score = 0
    if data.fdv and data.market_cap:
        fdv_ratio = data.fdv / data.market_cap
        if fdv_ratio <= 1.2:
            score += 30
            lines.append("FDV/MC <= 1.2: low future dilution (+30).")
        elif fdv_ratio <= 2.0:
            score += 20
            lines.append("FDV/MC <= 2.0: moderate dilution ahead (+20).")
        elif fdv_ratio <= 4.0:
            score += 10
            lines.append("FDV/MC <= 4.0: significant dilution ahead (+10).")
        else:
            lines.append("FDV/MC > 4.0: heavy future dilution (+0).")
    else:
        lines.append("FDV unavailable — dilution not assessed.")

    if data.circulating_supply and data.total_supply:
        circ = data.circulating_supply / data.total_supply
        if circ >= 0.8:
            score += 25
            lines.append("Circulating supply >= 80% of total (+25).")
        elif circ >= 0.5:
            score += 15
            lines.append("Circulating supply >= 50% of total (+15).")
        elif circ >= 0.25:
            score += 8
            lines.append("Circulating supply >= 25% of total (+8).")
        else:
            lines.append("Under 25% of supply circulating (+0).")

    rank = data.market_cap_rank
    if rank is not None:
        if rank <= 50:
            score += 25
            lines.append("Top-50 by market cap (+25).")
        elif rank <= 100:
            score += 20
            lines.append("Top-100 by market cap (+20).")
        elif rank <= 300:
            score += 12
            lines.append("Top-300 by market cap (+12).")
        else:
            score += 6
            lines.append("Top-500 by market cap (+6).")

    if data.has_canonical_source:
        score += 10
        lines.append("Major-exchange availability (+10).")
    return min(score, 100), lines


def news_component(data: ScoreInput) -> tuple[int | None, list[str]]:
    if data.news is None:
        return None, ["No recent news events — news component excluded."]
    lines: list[str] = []
    entry = data.news
    score = int(entry["score"])
    sentiment = entry.get("sentiment")
    if sentiment == "bearish":
        score = max(0, 50 - score // 2)
        lines.append(
            f"Best recent event is bearish: '{entry['title'][:80]}' — news score reduced."
        )
    else:
        lines.append(f"Best recent event: '{entry['title'][:80]}'.")
    if entry.get("is_rumor") and not entry.get("is_confirmed"):
        lines.append("Event is rumor-only — news score capped at 55 (spec rule).")
    if entry.get("is_confirmed"):
        lines.append("Event is confirmed by source credibility / multiple sources.")
    return min(score, 100), lines


def risk_score_calc(
    settings: Settings, data: ScoreInput, liq_score: int
) -> tuple[int, list[str], list[str]]:
    """Higher = more dangerous. Returns (score, flags, lines)."""
    score = 20  # crypto baseline
    flags: list[str] = []
    lines: list[str] = ["Baseline crypto risk (+20)."]
    volume = data.volume_24h

    if volume is None or volume < settings.liquidity.min_volume_24h_usd:
        score += 25
        flags.append("low_liquidity")
        lines.append("24h volume below the hard minimum (+25).")
    if (
        volume is not None
        and data.market_cap
        and volume / data.market_cap < settings.liquidity.min_volume_market_cap_ratio
    ):
        score += 15
        flags.append("low_volume_mcap_ratio")
        lines.append("Volume/market-cap ratio below minimum (+15).")
    if data.volume_data_stale:
        score += 15
        flags.append("volume_data_stale")
        lines.append("Volume data is stale (+15).")
    if not data.has_canonical_source:
        score += 10
        flags.append("no_major_exchange")
        lines.append("No major-exchange listing (+10).")

    for flag in data.technical_risk_flags:
        if flag == "price_extended":
            score += 15
            flags.append(flag)
            lines.append("Price is technically extended (+15).")
        elif flag == "rsi_overbought":
            score += 10
            flags.append(flag)
            lines.append("RSI overbought (+10).")
        elif flag == "high_volatility":
            score += 10
            flags.append(flag)
            lines.append("High volatility regime (+10).")
        elif flag == "weak_volume":
            score += 8
            flags.append(flag)
            lines.append("Weak volume in trend (+8).")

    pump = data.price_change_24h is not None and data.price_change_24h > 20
    poor_volume_quality = liq_score < settings.liquidity.min_liquidity_score_for_potential_setup
    if pump and poor_volume_quality:
        score += 20
        flags.append("high_risk_pump")
        lines.append("+20% in 24h on poor volume quality — High Risk Pump (+20).")

    if data.news and data.news.get("is_rumor") and not data.news.get("is_confirmed"):
        if (data.news.get("impact") or 0) >= 60:
            score += 10
            flags.append("unconfirmed_news")
            lines.append("High-impact news is unconfirmed rumor (+10).")

    return min(score, 100), flags, lines


def combine(settings: Settings, data: ScoreInput) -> ScoreResult:
    liq, liq_lines = liquidity_score(settings, data)
    fund, fund_lines = fundamental_score(data)
    news, news_lines = news_component(data)
    risk, risk_flags, risk_lines = risk_score_calc(settings, data, liq)

    components: dict[str, int] = {"liquidity": liq}
    if data.technical_score is not None:
        components["technical"] = data.technical_score
    if fund is not None:
        components["fundamental"] = fund
    if news is not None:
        components["news"] = news
    if data.quant_score is not None:
        components["quant"] = data.quant_score
    if data.macro_alignment is not None:
        components["macro"] = data.macro_alignment

    # Renormalize over available components (approved decision #7)
    weight_sum = sum(WEIGHTS[name] for name in components)
    weighted = sum(WEIGHTS[name] * value for name, value in components.items())
    base = weighted / weight_sum if weight_sum else 0.0
    overall = max(0, min(100, round(base - RISK_PENALTY_WEIGHT * risk)))

    # Confidence
    confidence = 30 + 10 * len(components)
    if not data.volume_data_stale:
        confidence += 10
    else:
        confidence -= 15
    if data.news and data.news.get("is_confirmed"):
        confidence += 10
    if data.technical_score is None:
        confidence -= 10
    confidence = max(5, min(95, confidence))

    # ---- Base status ladder --------------------------------------------
    if overall >= 70 and confidence >= 55:
        status_index = 4  # Potential Setup
    elif overall >= 60:
        status_index = 3  # Needs Confirmation
    elif overall >= 45:
        status_index = 2  # Watch
    elif overall >= 30:
        status_index = 1  # High Risk
    else:
        status_index = 0  # Avoid

    # ---- HARD CAPS (docs/liquidity_filter.md — non-overridable) ---------
    caps_applied: list[str] = []
    liq_settings = settings.liquidity

    def cap(max_index: int, reason: str) -> None:
        """Registers a triggered cap and lowers the status if needed.
        Every triggered rule is recorded — caps define the CEILING that the
        Phase 8 AI clamp enforces, regardless of the current base status."""
        nonlocal status_index
        caps_applied.append(reason)
        if status_index > max_index:
            status_index = max_index

    if data.asset_class == "stablecoin":
        cap(2, "Asset-class rule: stablecoins track a fixed value and are "
               "excluded from setup scoring — capped at Watch.")
    if liq < liq_settings.min_liquidity_score_for_potential_setup:
        cap(2, f"Rule 1: liquidity score {liq} < "
               f"{liq_settings.min_liquidity_score_for_potential_setup} — capped at Watch.")
    if data.volume_24h is None or data.volume_24h < liq_settings.min_volume_24h_usd:
        cap(1, "Rule 2: 24h volume below MIN_VOLUME_24H_USD — capped at High Risk.")
    if (
        data.volume_24h is not None
        and data.market_cap
        and data.volume_24h / data.market_cap < liq_settings.min_volume_market_cap_ratio
    ):
        confidence = max(5, confidence - 15)
        cap(2, "Rule 3: volume/market-cap ratio below minimum — confidence reduced, "
               "capped at Watch.")
    if (
        liq_settings.require_major_exchange_for_potential_setup
        and not data.has_canonical_source
    ):
        cap(2, "Major-exchange requirement: no canonical pair — capped at Watch.")
    if "high_risk_pump" in risk_flags:
        cap(1, "Rule 5: pump on poor volume quality — High Risk Pump, never a setup.")
    if data.volume_data_stale:
        confidence = max(5, confidence - 10)
        cap(2, "Rule 6: stale volume data — confidence reduced, capped at Watch.")
    if risk >= 85:
        cap(1, "Score cap: risk score >= 85 — capped at High Risk.")

    status = STATUS_LADDER[status_index]

    # ---- Main reason & confirmations ------------------------------------
    required_confirmation: list[str] = []
    if status == "Potential Setup":
        main_reason = "Multi-factor alignment with acceptable risk. " + EXPERIMENTAL_BADGE + "."
        required_confirmation = [
            "Volume remains above average",
            "Price holds above nearest support",
        ]
    elif status == "Needs Confirmation":
        main_reason = "Score is constructive but confirmation is missing."
        required_confirmation = ["Await volume/level confirmation before interest."]
    elif status == "Watch":
        main_reason = (
            caps_applied[0]
            if caps_applied
            else "Moderately interesting; setup not formed yet."
        )
    elif status == "High Risk":
        main_reason = (
            caps_applied[0] if caps_applied else "Risk factors dominate the picture."
        )
    else:
        main_reason = "Very high risk or insufficient quality — avoid."

    explanation: dict[str, Any] = {
        "liquidity": liq_lines,
        "fundamental": fund_lines,
        "news": news_lines,
        "risk": risk_lines,
        "caps_applied": caps_applied,
        "weights_used": {name: WEIGHTS[name] for name in components},
        "validation_note": (
            f"{EXPERIMENTAL_BADGE}: no backtesting exists in MVP v1; "
            "'Strong Setup' is unreachable by design."
        ),
    }

    return ScoreResult(
        technical_score=data.technical_score,
        fundamental_score=fund,
        news_score=news,
        quant_score=data.quant_score,
        macro_score=data.macro_alignment,
        social_score=data.social_score,
        liquidity_score=liq,
        risk_score=risk,
        confidence_score=confidence,
        overall_score=overall,
        status=status,
        main_reason=main_reason,
        components_included=sorted(components),
        required_confirmation=required_confirmation,
        risk_flags=risk_flags,
        explanation=explanation,
    )
