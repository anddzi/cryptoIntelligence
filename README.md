# Crypto Intelligence Terminal

A **read-only** crypto, macro, news, social, technical, quantitative and risk
intelligence terminal. It helps a human decide whether an asset deserves
attention. It never trades, never places orders, never touches wallet keys,
and never gives buy/sell commands — only decision-support statuses
(*Avoid, High Risk, Watch, Needs Confirmation, Potential Setup, Strong Setup*).

## Current state — FULL ROADMAP COMPLETE: Phases 1-12 ✅

**Phase 10 — Global Intelligence (Macro + Regime + Social)**

- Market Regime engine: deterministic regime (risk_on / neutral / risk_off / panic / euphoric / event_risk) from BTC/ETH trend, liquid-market breadth and volatility, plus macro events when a calendar provider exists; missing inputs are NAMED and reduce confidence — never guessed
- Regime feeds the Scoring Engine as the macro component (weight 0.10, renormalized) and replaces "unavailable" across the UI
- macro_events table + optional provider slot; empty state is a valid, honestly-labeled state
- X/Twitter module (fully optional): curated accounts only, authority by group (regulator/official/exchange > founder > journalist > analyst > influencer), rule-based post classification, rumor detection, narrative clustering — "confirmed" requires an official-group account
- Global page: regime with reasons, macro events, narratives

**Phase 11 — Quant Intelligence**

- Cross-sectional momentum ranks (blended 7d/30d returns), relative strength vs BTC/ETH, correlation & beta, overextension score, rule-based anomaly detection (price-up-without-volume, volume-without-price, pump-without-news, against-regime)
- Blended quant score joins the combined score (weight 0.15, renormalized); stablecoins excluded from the universe
- Quant page (RS leaders / most overextended / anomalies) + Quant card on every coin page

**Phase 12 — Backtesting & Validation**

- Every status TRANSITION is recorded to signal_history with the features known at that moment; forward returns (4h/24h/7d) are filled only after each window elapses — look-ahead is structurally impossible (covered by test)
- Validation stats per signal type: win rates per window, false-positive rate, per-regime breakdown; < 20 samples = "insufficient_data", honestly labeled
- Backtest runner over recorded signals (status + score thresholds + period) with descriptive metrics; runs stored and listed
- Validation page; "Strong Setup" deliberately remains locked until validated stats are wired into the status engine in a future release

**Phase 9.5 highlights**

- Asset classification (stablecoin / wrapped / liquid-staking / exchange-token / memecoin); stablecoins are hard-capped at Watch, excluded from setup rankings and candle analysis, and clearly badged
- Dashboard rebuilt around "Needs Attention Today" (liquid movers, high-risk pumps, improving technicals, high-impact news, watchlist changes, recent alerts) + a Data Status panel; Market Regime demoted to a small "coming later" card
- Screener: 16 filters (status, risk level, score ranges, trend/momentum/volume states, volume & ratio minimums, major-exchange-only, hide stale/stablecoins, watchlist, news) and score-based sorting, all server-side
- Coin page opens with a deterministic plain-language summary (what / why / hard limits / for / against / needs confirmation / missing); tooltips on every score
- News page is a filterable intelligence view (asset, category, sentiment, confirmation, impact, source, time window) with "why it matters" on each event
- Alerts: 7 guided templates incl. new rule types status_change / technical_threshold / liquidity_risk
- System page: run any sync job from the UI (guarded, whitelisted), job history, coverage and skip reasons
- Candle sync: markets preloaded once, cache-only pair validation, stablecoins skipped, delisted pairs invalidated with a recorded skip reason, aggregated instead of noisy warnings

**Phase 1 — Backend Foundation**

Implemented:

- FastAPI backend with typed configuration, structured JSON logging (with
  secret redaction), consistent error envelopes and request IDs
- Single-token authentication (everything except `GET /api/health`)
- Integration provider framework (12 providers registered) with status
  derivation, Phase 1 connection-test stubs and graceful degradation
- Encrypted API-key storage (Fernet), masked keys, hard delete,
  `SecretRedactor` defense-in-depth
- Provider usage tracking (hourly buckets) and a Redis rate-limit primitive
- Celery worker + beat with a heartbeat task and `job_runs` observability
- Alembic migration `0001` (TimescaleDB extension check, 4 tables, provider
  seed rows)
- Docker Compose stack (pinned images: `timescale/timescaledb:2.17.2-pg16`,
  `redis:7.4.2-alpine`, `python:3.12.8-slim`)
- Test suite (SQLite + fakeredis; no external services needed)

**Phase 2 — Market Data Engine**

- CoinGecko adapter (works keyless on the free tier; demo key optional) — assets + ticker snapshots with liquidity metric slots
- CCXT public-data adapter with the deterministic canonical source rule (Binance USDT → Coinbase USD → Kraken USD/USDT), stored per asset
- Tiered candle ingestion: watchlist + top-100 → 15m/1h/4h/1d; rest of top-500 → 1h/4h/1d (no 5m by design); dialect-aware idempotent upserts
- `candles` as a TimescaleDB hypertable (migration 0002)
- Scheduled jobs `sync_markets` / `sync_candles` with job_runs + provider_usage instrumentation
- API: `/api/assets`, `/api/assets/{symbol}`, `/api/market/overview`, `/api/market/screener`, `/api/candles/{symbol}`, `/api/watchlist`
- Informational liquidity risk flags from the hard-filter thresholds (status caps land with the Scoring Engine)

**Phase 3 — Screener MVP (frontend)**

- Next.js 15 + React 19 + TypeScript + Tailwind + TanStack Query/Table
- Dashboard (overview, regime = "unavailable" honestly, movers), Screener (filters, sorting, pagination, risk flags, watchlist stars), Watchlist, Coin detail placeholder (stats + candle table + timeframe selector), Integrations settings (masked keys, test/enable/delete)
- API token entered in the UI and held in memory only — never in browser storage

**Phase 4 — Technical Analysis Engine**

- Deterministic pandas indicators: EMA 20/50/200, SMA, RSI 14 (Wilder), MACD, ATR 14, Bollinger 20/2, volume MA + spike ratio — pure code, zero AI
- Technical score 0–100 with component points, penalties (overextension, RSI>75, weak-volume uptrend) and a full explanation array — every score explains itself
- States: trend/momentum/volatility/volume; risk flags; MVP support/resistance levels
- Tables `technical_indicators` / `technical_scores` (migration 0003), upserted per run
- `GET /api/technical/{symbol}?timeframe=` (computes on demand if the worker hasn't run); `calculate_technical` beat job; screener now shows the latest 4h technical score
- Honest degradation: <30 candles → `insufficient_data`, no EMA200 history → points not awarded and the explanation says why

**Phase 5 — Coin Detail & Charts**

- TradingView Lightweight Charts: candlesticks + volume histogram + EMA 20/50/200 overlays + support/resistance price lines from the backend engine
- Timeframe selector drives chart + technical card together
- Technical breakdown card: score, four states, indicator values, "Why this score" + penalties
- Deep Analysis button placeholder (Phase 8) and Related News placeholder (Phase 6)

**Phase 6 — News Intelligence**

- RSS adapter (feedparser + httpx) with configurable feeds and per-source credibility; one broken feed never blocks the rest
- Pipeline: URL + content-hash dedup → rule-based event classification (17 types) → sentiment → rumor detection → title-token Jaccard clustering into events → confirmation (high-credibility source or 2+ independent sources) → deterministic impact/confidence scoring
- Entity matching with disambiguation: ambiguous/short symbols (OP, ARB, ONE…) match only as $SYM or by full project name — "op-ed" never links Optimism
- Rumor-only events are confidence-capped and their news score is capped at 55 (spec rule)
- APIs: `/api/news/articles`, `/api/news/events` (+filters), `/api/news/events/{id}`, `/api/news/assets/{symbol}`; `sync_news` beat job every 30 min
- Zero AI: rules first — Claude is reserved for Deep Analysis (Phase 8)

**Phase 7 — Scoring Engine**

- Components: technical (Phase 4) + news + basic fundamental + liquidity, weights renormalized over available components with `components_included` recorded
- Risk score (higher = worse) from liquidity, staleness, technical flags, pumps, unconfirmed news; overall = weighted − 0.25 × risk
- Deterministic status ladder: Avoid → High Risk → Watch → Needs Confirmation → Potential Setup (MVP ceiling, always with the Experimental / Needs Validation badge; Strong Setup is unreachable without backtesting)
- **Hard caps from docs/liquidity_filter.md enforced and audited**: every triggered rule is recorded in `explanation.caps_applied` — this is the ceiling the Phase 8 AI clamp will enforce; a +45% pump on $300k volume is High Risk Pump no matter how perfect the chart
- APIs: `/api/scores/{symbol}` (full breakdown), `/api/scores/top`; screener shows overall score + status; coin page gets the combined Score card, related-news timeline, dashboard gets Top Setups + High Impact News widgets

**Phase 8 — AI Deep Analysis Layer**

- Anthropic adapter (the ONLY code path that talks to the AI API); connectivity test via /v1/models
- Gate chain before every call: enabled → key stored → prepared summaries exist → daily budget ($5 default) → hourly cap (20) → 30-min cache → **SecretRedactor scan of the full outbound prompt (blocks on any match)**
- Compressed input: score/technical/news/risk summaries + explicit `missing_data` (funding, unlocks, macro, backtests) — never raw candles, never config, never secrets
- Strict JSON schema with one repair attempt; failures stored with redacted raw output
- Forbidden buy/sell vocabulary sanitized and flagged
- **Rule-7 clamp enforced and tested**: the AI proposed "Potential Setup" for a pumped illiquid asset — the server clamped it to the deterministic cap, recorded `status_clamped` + the AI's original proposal
- Exact token accounting into provider_usage with cost estimates; `GET /api/ai/usage`

**Phase 9 — Alerts (in-app, MVP v1)**

- Rule types: potential_setup, high_impact_news, volume_spike, high_risk_pump; per-rule conditions, cooldowns, enable/disable, optional asset scope
- `evaluate_alerts` beat job every 5 minutes; message templates are decision-support only (verified by test — no buy/sell language)
- APIs: CRUD `/api/alerts`, history `/api/alerts/events`; Alerts page + dashboard Recent Alerts widget
- Telegram/Discord/email delivery intentionally deferred (approved decision #1)

Post-MVP (v2/v3): macro & economic calendar, X/Twitter intelligence,
quant engine, backtesting & validation (unlocks "Strong Setup").

## Quick start

```bash
cp .env.example .env
# Fill AUTH_TOKEN and SECRET_ENCRYPTION_KEY — see LOCAL_SETUP.md
docker compose up -d postgres redis
docker compose --profile tools run --rm migrate
docker compose up -d backend worker beat
curl http://localhost:8000/api/health
```

Full instructions, key generation commands and troubleshooting:
**[LOCAL_SETUP.md](LOCAL_SETUP.md)**.

## Repository layout

```text
backend/     FastAPI app, workers, migrations, tests
frontend/    placeholder (Phase 3)
docs/        contracts, incl. docs/liquidity_filter.md (hard liquidity caps)
```

## Security model (summary)

- No trading, withdrawal or wallet permissions — ever.
- All API keys are server-side, Fernet-encrypted at rest, masked in every
  response (`••••••••abcd`), never logged, never sent to AI.
- `.env` is gitignored; only `.env.example` is committed.
- Auth cannot be disabled outside `APP_ENV=development`.

See `docs/liquidity_filter.md` for the hard liquidity/volume caps that AI
output can never override.
