/** Plain-language explanations (Phase 9.5 block I).
 *  Single source of truth for tooltips and helper copy. */

export const STATUS_EXPLAIN: Record<string, string> = {
  Avoid:
    "Very high risk or too little quality data. The system found nothing that justifies attention right now.",
  "High Risk":
    "Something dangerous dominates the picture — thin liquidity, a pump on weak volume, or extreme risk flags. Interesting moves here often reverse.",
  Watch:
    "Mildly interesting, but no formed setup. Keep an eye on it; no confirmation exists yet.",
  "Needs Confirmation":
    "The overall picture is constructive, but one important piece is missing — for example volume follow-through or a confirmed news source.",
  "Potential Setup":
    "Multiple factors align with acceptable risk. Still experimental: nothing here is validated by backtesting yet, and this is never a trade instruction.",
};

export const EXPERIMENTAL_EXPLAIN =
  "No backtesting exists in this version, so every signal is unvalidated. \"Strong Setup\" is intentionally unreachable until historical validation ships.";

export const SCORE_EXPLAIN: Record<string, string> = {
  overall:
    "Weighted blend of technical, news, fundamental and liquidity components, minus a risk penalty. Weights re-balance over the data that actually exists — missing data is never invented.",
  technical:
    "Quality of price action: trend alignment, momentum, volume confirmation and structure on the 4h timeframe. 0–100, higher is stronger.",
  news:
    "Strength of the best recent news catalyst, weighted by source credibility and confirmation. Rumors are hard-capped.",
  fundamental:
    "Basic structural quality: market-cap rank, dilution ahead (FDV vs market cap) and circulating supply.",
  liquidity:
    "How safely the asset trades: volume, volume relative to market cap, and presence on a major exchange. Below 60, an asset can never be a Potential Setup.",
  risk:
    "Danger level — higher is WORSE. Built from liquidity problems, overextension, stale data and pump patterns.",
  confidence:
    "How much the system trusts its own output: data completeness, freshness and agreement between components.",
};

export const FLAG_LABELS: Record<string, { label: string; explain: string }> = {
  low_liquidity: {
    label: "Low liquidity",
    explain: "24h volume is below the safety minimum. Entering or exiting could move the price against you.",
  },
  low_volume_mcap_ratio: {
    label: "Thin volume/mcap",
    explain: "Volume is tiny relative to market cap — price can move on very little money.",
  },
  volume_data_stale: {
    label: "Stale data",
    explain: "Market data hasn't refreshed recently; readings may be outdated. Status is capped until data is fresh.",
  },
  no_major_exchange: {
    label: "No major exchange",
    explain: "Not listed on Binance, Coinbase or Kraken — weaker data quality and harder exits.",
  },
  high_risk_pump: {
    label: "High-risk pump",
    explain: "A sharp price rise on poor volume quality. This pattern is never labeled a setup, no matter how good the chart looks.",
  },
  price_extended: {
    label: "Extended",
    explain: "Price is far above its recent averages — chasing here is historically risky.",
  },
  rsi_overbought: {
    label: "Overbought",
    explain: "Momentum is stretched; short-term pullback risk is elevated.",
  },
  high_volatility: {
    label: "High volatility",
    explain: "Swings are unusually large in both directions right now.",
  },
  weak_volume: {
    label: "Weak volume",
    explain: "The current move is not backed by convincing volume.",
  },
  unconfirmed_news: {
    label: "Unconfirmed news",
    explain: "The main catalyst is still a rumor — no official or reputable confirmation yet.",
  },
};

export const ASSET_CLASS_EXPLAIN: Record<string, string> = {
  stablecoin:
    "Tracks a fixed value (usually $1). Excluded from setup scoring and candle analysis — a stablecoin can never be a Potential Setup.",
  wrapped: "A wrapper around another asset; it mirrors the underlying price.",
  liquid_staking: "A staking receipt token; it closely tracks the staked asset.",
  exchange_token: "Issued by an exchange; sensitive to that platform's health.",
  memecoin: "Narrative-driven asset. Expect extreme volatility and liquidity swings.",
};

export const WHY_IT_MATTERS: Record<string, string> = {
  listing: "Exchange listings widen access and often bring a liquidity and attention spike.",
  delisting: "Losing an exchange reduces liquidity and usually pressures the price.",
  hack: "Security incidents destroy trust and frequently trigger sharp selloffs.",
  stablecoin_depeg: "A depeg threatens everything priced against that stablecoin.",
  regulation: "Regulatory moves change what's legally possible for the asset or sector.",
  lawsuit: "Legal risk creates a long uncertainty overhang.",
  etf_institutional: "Institutional products can channel significant new demand.",
  partnership: "Partnerships can expand real usage — verify substance vs marketing.",
  funding: "New funding extends a project's runway and signals investor conviction.",
  protocol_upgrade: "Upgrades can change the asset's economics or capabilities.",
  mainnet: "Going live is where promises meet reality.",
  token_unlock: "Unlocks add sell-able supply — historically a price headwind.",
  token_burn: "Burns reduce supply; the effect depends on the size.",
  exchange_issue: "Withdrawal halts or outages often precede bigger problems.",
  governance: "Governance decisions can redirect the protocol's treasury or rules.",
  whale_movement: "Large holders moving funds can foreshadow big trades.",
  rumor: "Unconfirmed — treat as attention, not fact.",
  other: "General market context for the affected assets.",
};

export const REGIME_EXPLAIN: Record<string, string> = {
  risk_on: "Conditions favor taking crypto risk: leaders trend up, most liquid assets participate.",
  neutral: "No clear directional edge — mixed signals or not enough data for a call.",
  risk_off: "Conditions are hostile: weak trends and/or narrow participation. Setups fail more often here.",
  panic: "Extreme volatility with falling leaders. Historically the worst time to chase anything.",
  euphoric: "Almost everything is up strongly. Supportive but crowded — late-stage behavior.",
  event_risk: "A high-importance macro event is imminent. Markets often move sharply and erratically around it.",
  unavailable: "No regime snapshot computed yet — run the Market Regime job on the System page.",
};

export const QUANT_EXPLAIN: Record<string, string> = {
  quant_score: "Blend of cross-sectional momentum (45%), relative strength vs BTC (25%) and inverse overextension (30%). Experimental until validated.",
  momentum: "Where this asset's blended 7d/30d return ranks against every other tracked asset. 100 = strongest.",
  relative_strength: "7-day return minus BTC's 7-day return, in percentage points. Positive = leading the market.",
  correlation: "How closely daily returns move with BTC (−1…+1). High correlation means little diversification.",
  beta: "Sensitivity to BTC moves. Beta 2 ≈ moves twice as much as BTC, both directions.",
  overextension: "How stretched the price is: distance from EMA20, RSI extremes, 24h move. Higher = worse chase risk.",
  anomaly: "Rule-based oddity detector: price up without volume, volume without price, pumps without news, or moves against the market regime.",
};

export const VALIDATION_EXPLAIN =
  "Every status transition is recorded with the data known at that moment; forward returns are filled only after each window has fully elapsed, so look-ahead is impossible. Fewer than 20 samples = insufficient data, honestly labeled. Stats are descriptive, not a promise.";

export const REGIME_COMING_LATER =
  "Market Regime (risk-on / risk-off context from macro, Fed policy and cross-market data) ships with the Global Intelligence module. Until then the terminal deliberately shows nothing rather than guessing.";

export const JOB_DESCRIPTIONS: Record<string, string> = {
  market_sync: "Refreshes prices, market caps and volumes from CoinGecko.",
  candle_sync: "Downloads OHLCV candles from major exchanges.",
  technical: "Recalculates indicators and technical scores.",
  news_sync: "Fetches RSS feeds and clusters articles into events.",
  calculate_scores: "Recomputes combined scores and statuses.",
  evaluate_alerts: "Checks your alert rules against fresh data.",
  calculate_regime: "Recomputes the market regime from trend, breadth and volatility.",
  calculate_quant: "Recalculates momentum ranks, relative strength and anomalies.",
  update_signal_returns: "Fills in what happened after past signals (validation data).",
};
