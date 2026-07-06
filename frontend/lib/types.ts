export type ScreenerRow = {
  asset_class: string;
  asset_id: string;
  symbol: string;
  name: string;
  image_url: string | null;
  price: number | null;
  price_change_1h: number | null;
  price_change_24h: number | null;
  price_change_7d: number | null;
  volume_24h: number | null;
  market_cap: number | null;
  fdv: number | null;
  volume_market_cap_ratio: number | null;
  technical_score: number | null;
  overall_score: number | null;
  liquidity_score: number | null;
  risk_score: number | null;
  trend_state: string | null;
  momentum_state: string | null;
  volume_state: string | null;
  has_recent_news: boolean;
  risk_flags: string[];
  status: string | null;
  in_watchlist: boolean;
};

export type ScreenerResponse = { rows: ScreenerRow[]; total: number };

export type MarketOverview = {
  total_market_cap: number | null;
  total_volume_24h: number | null;
  btc_dominance: number | null;
  assets_tracked: number;
  market_regime: string;
  top_gainers: { symbol: string; name: string; price: number | null; price_change_24h: number | null }[];
  top_losers: { symbol: string; name: string; price: number | null; price_change_24h: number | null }[];
  last_sync: string | null;
};

export type WatchlistItem = {
  asset_id: string;
  symbol: string;
  name: string;
  image_url: string | null;
  price: number | null;
  price_change_24h: number | null;
  note: string | null;
  added_at: string | null;
};

export type AssetDetail = {
  asset_class: string;
  asset: {
    id: string;
    symbol: string;
    name: string;
    category: string | null;
    market_cap_rank: number | null;
    market_cap: number | null;
    fdv: number | null;
    circulating_supply: number | null;
    max_supply: number | null;
    image_url: string | null;
    homepage_url: string | null;
  };
  ticker: {
    price_usd: number | null;
    market_cap: number | null;
    fdv: number | null;
    volume_24h: number | null;
    price_change_1h: number | null;
    price_change_24h: number | null;
    price_change_7d: number | null;
    volume_market_cap_ratio: number | null;
    volume_data_stale: boolean;
    created_at: string | null;
  } | null;
  canonical_source: { exchange: string; pair: string } | null;
  in_watchlist: boolean;
  risk_flags: string[];
  market_regime: string;
  status: string | null;
  main_reason: string | null;
};

export type Integration = {
  provider: string;
  display_name: string;
  why_needed: string;
  required_for_mvp: boolean;
  deferred: boolean;
  tier: string;
  secret_fields: string[];
  enabled: boolean;
  status: string;
  has_key: boolean;
  masked_key: string | null;
  last_successful_sync: string | null;
  last_error: string | null;
};

export type TechnicalData = {
  symbol: string;
  timeframe: string;
  timestamp: string | null;
  technical_score: number;
  trend: string;
  momentum: string;
  volatility: string;
  volume_state: string;
  indicators: Record<string, number | null>;
  support_levels: number[];
  resistance_levels: number[];
  risk_flags: string[];
  explanation: string[];
  penalties: string[];
};

export type CandleSeries = {
  symbol: string;
  exchange: string | null;
  pair: string | null;
  timeframe: string;
  candles: { timestamp: string; open: number; high: number; low: number; close: number; volume: number | null }[];
};

export type NewsEvent = {
  event_id: string;
  title: string;
  event_type: string | null;
  sentiment: string | null;
  impact_score: number | null;
  confidence_score: number | null;
  is_confirmed: boolean;
  is_rumor: boolean;
  primary_source: string | null;
  sources_count: number;
  first_seen_at: string | null;
  last_seen_at: string | null;
  affected_assets: { symbol: string; relevance: number | null; reason: string | null }[];
};

export type ScoreData = {
  symbol: string;
  timestamp: string;
  technical_score: number | null;
  fundamental_score: number | null;
  news_score: number | null;
  quant_score?: number | null;
  macro_score?: number | null;
  liquidity_score: number | null;
  risk_score: number | null;
  confidence_score: number | null;
  overall_score: number | null;
  status: string | null;
  main_reason: string | null;
  components_included: string[];
  required_confirmation: string[];
  risk_flags: string[];
  explanation: Record<string, unknown> & { caps_applied?: string[]; validation_note?: string };
  summary: {
    what?: string;
    why?: string;
    hard_limits?: string[];
    working_for?: string[];
    working_against?: string[];
    needs_confirmation?: string[];
    missing?: string[];
  };
};

export type TopScoreRow = {
  symbol: string;
  name: string;
  overall_score: number | null;
  status: string | null;
  confidence_score: number | null;
  risk_score: number | null;
  main_reason: string | null;
};

export type DeepAnalysisOutput = {
  asset: string;
  status: string;
  confidence: number;
  summary: string;
  bullish_factors: string[];
  bearish_factors: string[];
  risk_factors: string[];
  missing_data: string[];
  what_to_watch: string[];
  invalidation_conditions: string[];
  time_horizon: string;
  market_regime_context: string;
  decision_support_note: string;
  _meta?: {
    status_clamped: boolean;
    ai_proposed_status: string | null;
    deterministic_status: string | null;
    forbidden_language_sanitized: boolean;
    model: string;
  };
};

export type DeepAnalysisResponse = {
  analysis_id: string;
  cached: boolean;
  output: DeepAnalysisOutput;
  token_usage: { input_tokens?: number; output_tokens?: number; estimated_cost_usd?: number };
};

export type AiUsage = {
  calls_today: number;
  estimated_cost_today_usd: number;
  daily_budget_usd: number;
  remaining_budget_usd: number;
  calls_this_hour: number;
  hourly_cap: number;
  model: string;
  deep_analysis_enabled: boolean;
};

export type AlertRule = {
  alert_id: string;
  asset_symbol: string | null;
  alert_type: string;
  condition: Record<string, unknown>;
  enabled: boolean;
  cooldown_minutes: number;
  last_triggered_at: string | null;
  created_at: string | null;
};

export type AlertEventItem = {
  event_id: string;
  asset_symbol: string | null;
  triggered_at: string;
  title: string;
  message: string;
  severity: string;
};

export type AttentionMover = {
  symbol: string;
  name: string;
  price_usd: number | null;
  price_change_24h: number;
  volume_24h: number;
};

export type AttentionData = {
  top_liquid_movers: AttentionMover[];
  high_risk_pumps: { symbol: string; risk_score: number | null; status: string | null; main_reason: string | null }[];
  improving_technical: { symbol: string; technical_score: number; delta: number }[];
  high_impact_news: NewsEvent[];
  watchlist_changes: { symbol: string; from_status: string | null; to_status: string | null }[];
  recent_alerts: AlertEventItem[];
};

export type DataStatusData = {
  last_market_sync: string | null;
  last_candle_sync: string | null;
  last_news_sync: string | null;
  last_score_calculation: string | null;
  last_technical_calculation: string | null;
  last_alert_evaluation: string | null;
  tracked_assets: number;
  stablecoins_excluded_from_setups: number;
  candles_loaded: number;
  skipped_pairs: number;
  skip_reasons: Record<string, number>;
  provider_warnings: { provider: string; error: string }[];
};

export type JobRunItem = {
  job_name: string;
  label: string;
  status: string;
  started_at: string | null;
  finished_at: string | null;
  duration_ms: number | null;
  provider: string | null;
  records_processed: number | null;
  error_message: string | null;
};

export type RegimeData = {
  regime: string;
  confidence: number | null;
  crypto_trend_score?: number | null;
  breadth_score?: number | null;
  volatility_score?: number | null;
  macro_risk_score?: number | null;
  computed_at?: string;
  explanation: string[];
  missing_inputs?: string[];
};

export type QuantData = {
  symbol: string;
  quant_score: number | null;
  momentum_score: number | null;
  market_rank: number | null;
  relative_strength_btc: number | null;
  relative_strength_eth: number | null;
  correlation_btc: number | null;
  beta_btc: number | null;
  overextension_score: number | null;
  anomaly_score: number | null;
  anomaly_type: string | null;
  explanation: string[];
  validation_note: string;
};

export type QuantOverview = {
  relative_strength_leaders: QuantData[];
  most_overextended: QuantData[];
  anomalies: QuantData[];
};

export type Narrative = {
  topic: string;
  posts_count: number;
  social_attention_score: number;
  authority_score: number;
  is_confirmed: boolean;
  is_rumor_only: boolean;
  affected_assets: string[];
  top_source: string | null;
};

export type ValidationEntry = {
  signal_type: string;
  samples: number;
  verdict: string;
  false_positive_rate: number | null;
  by_regime_24h: Record<string, { samples: number; avg_return: number }>;
} & Record<"4h" | "24h" | "7d", { samples: number; win_rate: number; avg_return: number; median_return: number } | null>;

export type BacktestRunData = {
  run_id: string;
  name: string;
  strategy: Record<string, unknown>;
  period_start: string | null;
  period_end: string | null;
  metrics: Record<string, unknown> & { signals_matched?: number; signals_considered?: number };
  created_at: string;
};
