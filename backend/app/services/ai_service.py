"""AI Deep Analysis service (Phase 8).

Gate chain, in order — a request must pass EVERY gate before the API call:

  1. AI + Deep Analysis enabled in settings
  2. Anthropic key stored
  3. Prepared summaries exist (combined score required)
  4. Daily budget not exhausted (provider_usage sums)
  5. Hourly call cap (Redis fixed window)
  6. Cache miss (unless force_refresh)
  7. SecretRedactor scan of the FULL prompt is clean — otherwise BLOCKED

Output handling:
  * strict JSON schema validation, one repair attempt on failure;
  * forbidden buy/sell vocabulary is sanitized and flagged;
  * the AI's `status` is CLAMPED server-side to the deterministic status
    from the Scoring Engine — docs/liquidity_filter.md rule 7. Claude
    explains liquidity risk; it can never lift a hard cap.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import APIError
from app.core.redactor import redactor
from app.integrations.anthropic_adapter import AnthropicAdapter
from app.models.ai_analysis import AIAnalysis
from app.models.asset_score import AssetScore
from app.models.candle import Candle
from app.models.provider_usage import ProviderUsage
from app.schemas.ai import DeepAnalysisOut
from app.services import integration_service, news_service
from app.services.market_service import get_asset_by_symbol
from app.services.rate_limit import increment_and_check
from app.services.scoring_engine import STATUS_LADDER
from app.services.technical_service import TIMEFRAMES
from app.services.usage_service import record_usage

logger = logging.getLogger(__name__)


def _ensure_aware(dt: datetime | None) -> datetime | None:
    """SQLite (tests) returns naive datetimes; treat them as UTC."""
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt

PROMPT_VERSION = "deep-v1"
ANALYSIS_TYPE = "deep_analysis"

SYSTEM_PROMPT = (
    "You are the analysis layer of a read-only crypto decision-support "
    "terminal. You must never give buy/sell instructions or financial advice. "
    "Use ONLY the data provided in the prompt. If data is missing, say so in "
    "missing_data. Statuses are limited to: Avoid, High Risk, Watch, Needs "
    "Confirmation, Potential Setup. The deterministic status and its hard "
    "caps are FINAL — you may explain them but never argue they should be "
    "lifted. Return ONLY a valid JSON object matching the requested schema, "
    "with no markdown fences and no prose outside the JSON."
)

FORBIDDEN_PHRASES = [
    "buy now", "sell now", "must enter", "all in", "go all in",
    "guaranteed", "risk-free", "risk free", "sure profit",
    "long now", "short now", "safe entry",
]
_FORBIDDEN_RE = re.compile(
    "|".join(re.escape(p) for p in FORBIDDEN_PHRASES), re.IGNORECASE
)

_SCHEMA_HINT = {
    "asset": "SYMBOL",
    "status": "one of: Avoid | High Risk | Watch | Needs Confirmation | Potential Setup",
    "confidence": "integer 0-100",
    "summary": "2-4 sentences",
    "bullish_factors": ["..."],
    "bearish_factors": ["..."],
    "risk_factors": ["..."],
    "missing_data": ["..."],
    "what_to_watch": ["..."],
    "invalidation_conditions": ["..."],
    "time_horizon": "short-term | medium-term | long-term",
    "market_regime_context": "...",
    "decision_support_note": "...",
}


def build_adapter(settings: Settings, api_key: str) -> AnthropicAdapter:
    """Split out so tests can monkeypatch it."""
    return AnthropicAdapter(api_key=api_key, model=settings.ai.ai_model)


async def build_input_summary(
    session: AsyncSession, settings: Settings, symbol: str, time_horizon: str
) -> tuple[dict[str, Any], uuid.UUID]:
    """Compressed, prepared summaries only — never raw candles/articles,
    never config, never secrets."""
    asset = await get_asset_by_symbol(session, symbol)

    score_row = (
        await session.execute(
            select(AssetScore)
            .where(AssetScore.asset_id == asset.id)
            .order_by(AssetScore.timestamp.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if score_row is None:
        raise APIError(
            "deep_analysis_requires_scores",
            f"No combined score exists for {asset.symbol}. Run market sync and "
            "the scoring job first — Deep Analysis reasons over prepared "
            "summaries only.",
            409,
        )

    tf_rows = (
        await session.execute(
            select(Candle.timeframe, func.count())
            .where(Candle.asset_id == asset.id)
            .group_by(Candle.timeframe)
        )
    ).all()
    tf_counts = {tf: count for tf, count in tf_rows}
    missing_data = [
        f"No {tf} candles stored" for tf in TIMEFRAMES if not tf_counts.get(tf)
    ]

    events = await news_service.list_events(session, asset_symbol=symbol, limit=3)
    news_summary = [
        {
            "title": e.title[:120],
            "type": e.event_type,
            "impact": e.impact_score,
            "confirmed": e.is_confirmed,
            "rumor": e.is_rumor,
            "sentiment": e.sentiment,
        }
        for e in events
    ]
    if not news_summary:
        missing_data.append("No recent news events linked to this asset")

    missing_data += [
        "Funding/open-interest data unavailable (derivatives module is post-MVP)",
        "Token unlock schedule unavailable",
        "Macro/market-regime module unavailable (post-MVP)",
        "No backtest history exists (MVP v1)",
    ]

    summary: dict[str, Any] = {
        "asset": asset.symbol,
        "generated_at_hour": datetime.now(UTC).strftime("%Y-%m-%dT%H:00Z"),
        "time_horizon": time_horizon,
        "market_regime": "unavailable",
        "scores": {
            "overall": score_row.overall_score,
            "technical": score_row.technical_score,
            "news": score_row.news_score,
            "fundamental": score_row.fundamental_score,
            "liquidity": score_row.liquidity_score,
            "risk": score_row.risk_score,
            "confidence": score_row.confidence_score,
            "components_included": list(score_row.components_included),
        },
        "deterministic_status": score_row.status,
        "hard_caps_applied": list(
            (score_row.explanation or {}).get("caps_applied", [])
        ),
        "risk_flags": list(score_row.risk_flags),
        "required_confirmation": list(score_row.required_confirmation),
        "news_summary": news_summary,
        "missing_data": missing_data,
    }
    return summary, asset.id


def _input_hash(summary: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(summary, sort_keys=True, default=str).encode()
    ).hexdigest()


def _build_prompt(summary: dict[str, Any]) -> str:
    return (
        "Analyze this crypto asset for decision support only.\n"
        "Do not provide buy/sell instructions. Use only the data below.\n"
        "The deterministic_status and hard_caps_applied are final constraints.\n\n"
        f"DATA:\n{json.dumps(summary, indent=1, default=str)}\n\n"
        f"Return ONLY JSON matching this schema:\n{json.dumps(_SCHEMA_HINT, indent=1)}"
    )


def _parse_output(text: str) -> DeepAnalysisOut:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned)
    return DeepAnalysisOut.model_validate_json(cleaned)


def _sanitize_forbidden(output: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    serialized = json.dumps(output)
    if not _FORBIDDEN_RE.search(serialized):
        return output, False
    sanitized = _FORBIDDEN_RE.sub("[removed: prohibited advice language]", serialized)
    return json.loads(sanitized), True


def _clamp_status(
    ai_status: str | None, deterministic_status: str | None
) -> tuple[str, bool]:
    """docs/liquidity_filter.md rule 7 — the AI can never exceed the
    deterministic ceiling."""
    det_index = (
        STATUS_LADDER.index(deterministic_status)
        if deterministic_status in STATUS_LADDER
        else 0
    )
    ai_index = (
        STATUS_LADDER.index(ai_status) if ai_status in STATUS_LADDER else det_index
    )
    final_index = min(ai_index, det_index)
    return STATUS_LADDER[final_index], final_index != ai_index


async def _spent_today(session: AsyncSession) -> float:
    day_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    total = (
        await session.execute(
            select(func.coalesce(func.sum(ProviderUsage.estimated_cost_usd), 0)).where(
                ProviderUsage.provider == "anthropic",
                ProviderUsage.window_start >= day_start,
            )
        )
    ).scalar_one()
    return float(total)


async def deep_analysis(
    session: AsyncSession,
    redis_client: Redis,
    settings: Settings,
    *,
    symbol: str,
    time_horizon: str = "short-term",
    force_refresh: bool = False,
) -> dict[str, Any]:
    ai = settings.ai
    if not ai.ai_deep_analysis_enabled:
        raise APIError(
            "ai_disabled", "Deep Analysis is disabled. Enable it in AI settings.", 403
        )

    secrets = await integration_service.get_decrypted_secret(
        session, settings, "anthropic"
    )
    api_key = (secrets or {}).get("api_key")
    if not api_key:
        raise APIError(
            "ai_missing_key",
            "Deep Analysis is unavailable: add an Anthropic API key in "
            "Settings → Integrations.",
            409,
        )

    summary, asset_id = await build_input_summary(
        session, settings, symbol, time_horizon
    )
    digest = _input_hash(summary)
    now = datetime.now(UTC)

    cached_row = (
        await session.execute(
            select(AIAnalysis).where(
                AIAnalysis.analysis_type == ANALYSIS_TYPE,
                AIAnalysis.model == ai.ai_model,
                AIAnalysis.input_hash == digest,
                AIAnalysis.status == "success",
            )
        )
    ).scalar_one_or_none()
    if (
        cached_row is not None
        and not force_refresh
        and (
            cached_row.expires_at is None
            or _ensure_aware(cached_row.expires_at) > now  # type: ignore[operator]
        )
    ):
        return {
            "analysis_id": str(cached_row.id),
            "cached": True,
            "output": cached_row.output_json,
            "token_usage": cached_row.token_usage,
        }

    spent = await _spent_today(session)
    if spent >= ai.ai_daily_budget_usd:
        raise APIError(
            "ai_budget_exhausted",
            f"Daily AI budget (${ai.ai_daily_budget_usd:.2f}) is exhausted "
            f"(spent ~${spent:.2f}). Resets at 00:00 UTC.",
            429,
        )
    rate = await increment_and_check(
        redis_client,
        "anthropic:deep_analysis",
        limit=ai.ai_max_calls_per_hour,
        window_seconds=3600,
    )
    if rate.limited:
        raise APIError(
            "ai_rate_limited",
            f"Hourly Deep Analysis cap ({ai.ai_max_calls_per_hour}) reached. "
            "Try again later.",
            429,
        )

    prompt = _build_prompt(summary)
    categories = redactor.scan(prompt) + redactor.scan(SYSTEM_PROMPT)
    if categories:
        logger.error(
            "AI prompt BLOCKED by SecretRedactor (categories: %s)", categories
        )
        raise APIError(
            "ai_prompt_blocked",
            "The prepared prompt was blocked by the secret redactor. "
            "This is a server-side safeguard; check logs by request_id.",
            500,
        )

    adapter = build_adapter(settings, api_key)
    usage_total = {"input_tokens": 0, "output_tokens": 0}

    async def call(extra: str = "") -> str:
        text, usage = await adapter.analyze(
            SYSTEM_PROMPT, prompt + extra, ai.ai_max_tokens_per_call
        )
        usage_total["input_tokens"] += usage["input_tokens"]
        usage_total["output_tokens"] += usage["output_tokens"]
        return text

    raw = await call()
    parsed: DeepAnalysisOut | None = None
    parse_error: str | None = None
    try:
        parsed = _parse_output(raw)
    except Exception as exc:  # one repair attempt (07_AI_USAGE §7)
        parse_error = str(exc)[:300]
        logger.warning("AI output invalid, attempting one repair: %s", parse_error)
        raw = await call(
            "\n\nYour previous output was not valid JSON for the schema "
            f"({parse_error}). Return ONLY the corrected JSON object."
        )
        try:
            parsed = _parse_output(raw)
            parse_error = None
        except Exception as exc2:
            parse_error = str(exc2)[:300]

    cost = (
        usage_total["input_tokens"] / 1_000_000 * ai.ai_input_cost_per_mtok
        + usage_total["output_tokens"] / 1_000_000 * ai.ai_output_cost_per_mtok
    )
    await record_usage(
        session,
        "anthropic",
        requests=1,
        errors=0 if parsed else 1,
        tokens_input=usage_total["input_tokens"],
        tokens_output=usage_total["output_tokens"],
        cost_usd=round(cost, 6),
    )

    row = (
        await session.execute(
            select(AIAnalysis).where(
                AIAnalysis.analysis_type == ANALYSIS_TYPE,
                AIAnalysis.model == ai.ai_model,
                AIAnalysis.input_hash == digest,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = AIAnalysis(
            asset_id=asset_id,
            analysis_type=ANALYSIS_TYPE,
            model=ai.ai_model,
            prompt_version=PROMPT_VERSION,
            input_hash=digest,
            input_summary=summary,
        )
        session.add(row)
    row.token_usage = {**usage_total, "estimated_cost_usd": round(cost, 6)}

    if parsed is None:
        row.status = "failed"
        row.raw_output = redactor.redact(raw)[:4000]
        row.error_message = f"Invalid JSON after repair attempt: {parse_error}"
        row.output_json = None
        row.expires_at = None
        await session.commit()
        raise APIError(
            "ai_invalid_output",
            "The AI returned output that failed schema validation twice. "
            "The raw response was stored for inspection.",
            502,
        )

    output = parsed.model_dump()
    output, sanitized = _sanitize_forbidden(output)
    final_status, clamped = _clamp_status(
        output.get("status"), summary["deterministic_status"]
    )
    original_status = output.get("status")
    output["status"] = final_status
    output["asset"] = summary["asset"]
    output["_meta"] = {
        "status_clamped": clamped,
        "ai_proposed_status": original_status,
        "deterministic_status": summary["deterministic_status"],
        "forbidden_language_sanitized": sanitized,
        "prompt_version": PROMPT_VERSION,
        "model": ai.ai_model,
    }

    row.status = "success"
    row.output_json = output
    row.raw_output = None
    row.error_message = None
    row.expires_at = now + timedelta(minutes=ai.ai_cache_ttl_minutes)
    await session.commit()

    return {
        "analysis_id": str(row.id),
        "cached": False,
        "output": output,
        "token_usage": row.token_usage,
    }


async def get_analysis(session: AsyncSession, analysis_id: str) -> AIAnalysis:
    try:
        parsed = uuid.UUID(analysis_id)
    except ValueError as exc:
        raise APIError(
            "invalid_analysis_id", "analysis_id must be a UUID.", 400
        ) from exc
    row = (
        await session.execute(select(AIAnalysis).where(AIAnalysis.id == parsed))
    ).scalar_one_or_none()
    if row is None:
        raise APIError("analysis_not_found", "Unknown analysis.", 404)
    return row


async def usage_stats(
    session: AsyncSession, redis_client: Redis, settings: Settings
) -> dict[str, Any]:
    day_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = (
        (
            await session.execute(
                select(ProviderUsage).where(
                    ProviderUsage.provider == "anthropic",
                    ProviderUsage.window_start >= day_start,
                )
            )
        )
        .scalars()
        .all()
    )
    calls = sum(r.request_count for r in rows)
    tokens_in = sum(r.tokens_input or 0 for r in rows)
    tokens_out = sum(r.tokens_output or 0 for r in rows)
    spent = sum(float(r.estimated_cost_usd or 0) for r in rows)
    current_hour = int(
        await redis_client.get("ratelimit:anthropic:deep_analysis") or 0
    )
    budget = settings.ai.ai_daily_budget_usd
    return {
        "calls_today": calls,
        "tokens_input_today": tokens_in,
        "tokens_output_today": tokens_out,
        "estimated_cost_today_usd": round(spent, 4),
        "daily_budget_usd": budget,
        "remaining_budget_usd": round(max(budget - spent, 0), 4),
        "calls_this_hour": current_hour,
        "hourly_cap": settings.ai.ai_max_calls_per_hour,
        "model": settings.ai.ai_model,
        "deep_analysis_enabled": settings.ai.ai_deep_analysis_enabled,
        "smart_mode_enabled": settings.ai.ai_smart_mode_enabled,
    }
