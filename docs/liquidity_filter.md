# Liquidity & Volume Quality Filter — Hard Cap Contract

**Status:** Contract established in Phase 1. Metric computation lands in
Phase 2 (Market Data Engine); cap enforcement lands in Phase 7 (Scoring
Engine); the AI clamp lands in Phase 8 (AI Deep Analysis Layer).

This document is the single source of truth for the liquidity/volume rules.
The Phase 17 code-review prompt audits implementations against it.

## Purpose

The app must never present weakly traded assets as normal Potential Setups.
Liquidity and volume quality are a **hard filter**, not just a soft score.
Low-liquidity assets may still appear in the screener, but clearly marked as
High Risk / Low Liquidity / Experimental.

## Configuration thresholds

Defined in `LiquiditySettings` (`backend/app/core/config.py`), set via env
(`.env.example`), later editable through the Settings UI:

| Variable | Default | Meaning |
|---|---|---|
| `MIN_VOLUME_24H_USD` | `1000000` | Below this, status is capped at High Risk |
| `MIN_VOLUME_MARKET_CAP_RATIO` | `0.01` | Below this, confidence is reduced and status capped |
| `MIN_LIQUIDITY_SCORE_FOR_POTENTIAL_SETUP` | `60` | Below this, status cannot exceed Watch / High Risk |
| `MAX_SINGLE_EXCHANGE_VOLUME_SHARE` | `0.85` | Above this, `manipulation_risk` flag is added |
| `REQUIRE_MAJOR_EXCHANGE_FOR_POTENTIAL_SETUP` | `true` | Potential Setup requires a canonical major-exchange pair |

## Hard rules (deterministic, non-overridable)

1. If `liquidity_score < MIN_LIQUIDITY_SCORE_FOR_POTENTIAL_SETUP`, status
   cannot exceed **Watch / High Risk**.
2. If `volume_24h < MIN_VOLUME_24H_USD`, status cannot exceed **High Risk**.
3. If volume/market-cap ratio is below `MIN_VOLUME_MARKET_CAP_RATIO`,
   confidence is reduced and status is capped.
4. If single-exchange volume concentration exceeds
   `MAX_SINGLE_EXCHANGE_VOLUME_SHARE` (or the dominant venue is weak or
   suspicious), a `manipulation_risk` flag is added.
5. If price pumps while volume quality is poor, the asset is labeled
   **High Risk Pump** — never Potential Setup.
6. If volume data is stale or the source is unreliable
   (`volume_data_stale`), confidence is reduced.
7. **AI clamp:** status caps are applied *after* AI output. The `status`
   field of any Deep Analysis JSON is clamped server-side to the
   deterministic cap before storage and display. Claude/Fable must explain
   liquidity risks but can **never** lift a hard liquidity cap. This clamp
   is a required Phase 8 acceptance test.
8. **MVP v1 global ceiling:** maximum status is **Potential Setup**, always
   shown with an "Experimental / Needs Validation" badge, because no
   backtesting exists yet (approved decision #7). Implemented as one more
   cap in the same pipeline. `Strong Setup` requires backtest support
   (Phase 12).

## Required metrics (Phase 2 schema fields)

`market_tickers` / asset metrics must carry:

- `volume_24h_usd`
- `volume_7d_avg` (computed if the provider does not supply it)
- `volume_30d_avg` (computed later if unavailable)
- `volume_market_cap_ratio`
- `volume_fdv_ratio` (when FDV is available)
- `exchange_count`
- `canonical_exchange`, `canonical_pair`
- `single_exchange_volume_share` (when available)
- `volume_data_stale` flag

Missing metrics are stored as `null` and shown as missing — never invented.

## Canonical candle/pair source rule (approved decision #8)

1. Prefer the highest-liquidity **USDT pair on Binance** when available.
2. Fallback to the **Coinbase USD** pair.
3. Fallback to the **Kraken USD/USDT** pair.
4. Store the source exchange and pair with every candle series.

## UI requirements (Phases 3/5/7)

- Screener includes `liquidity_score`, 24h volume, volume/market-cap and
  low-liquidity flags.
- Coin detail page shows a **Liquidity & Volume Quality** section.
- AI Deep Analysis input includes the liquidity summary and low-liquidity
  warnings; AI output explains them but never overrides the caps (rule 7).
