"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { SCORE_EXPLAIN, STATUS_EXPLAIN } from "@/lib/glossary";
import type { ScreenerResponse } from "@/lib/types";
import { Button, Card, EmptyState, InfoTip } from "@/components/ui";
import { PageHeader } from "@/components/PageHeader";
import { ScreenerTable } from "@/components/ScreenerTable";

type Filters = {
  status: string;
  risk: "" | "low" | "medium" | "high";
  minOverall: string;
  minTechnical: string;
  minLiquidity: string;
  trend: string;
  momentum: string;
  volumeState: string;
  minVolume: string;
  minRatio: string;
  majorExchangeOnly: boolean;
  hideStale: boolean;
  hideStablecoins: boolean;
  watchlistOnly: boolean;
  hasRecentNews: boolean;
  highImpactOnly: boolean;
};

const DEFAULTS: Filters = {
  status: "",
  risk: "",
  minOverall: "",
  minTechnical: "",
  minLiquidity: "",
  trend: "",
  momentum: "",
  volumeState: "",
  minVolume: "",
  minRatio: "",
  majorExchangeOnly: false,
  hideStale: false,
  hideStablecoins: true, // stable-value assets are noise for setups (block C)
  watchlistOnly: false,
  hasRecentNews: false,
  highImpactOnly: false,
};

const PRESETS: { label: string; hint: string; apply: Partial<Filters> }[] = [
  {
    label: "Liquid & clean",
    hint: "Major exchange, $1M+ volume, fresh data, no stablecoins.",
    apply: { majorExchangeOnly: true, minVolume: "1000000", hideStale: true, hideStablecoins: true },
  },
  {
    label: "Potential setups",
    hint: "Assets currently rated Potential Setup (experimental).",
    apply: { status: "Potential Setup" },
  },
  {
    label: "News-driven",
    hint: "Only assets with a high-impact news event in the last 7 days.",
    apply: { highImpactOnly: true },
  },
  {
    label: "Danger zone",
    hint: "High risk score — pumps and liquidity traps to stay away from.",
    apply: { risk: "high" },
  },
];

function Select({
  label,
  value,
  onChange,
  options,
  hint,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: { value: string; label: string }[];
  hint?: string;
}) {
  return (
    <label className="block text-sm text-ink-muted">
      <span className="flex items-center gap-1.5">
        {label}
        {hint && <InfoTip text={hint} />}
      </span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1 w-full rounded-lg border border-line bg-canvas px-2.5 py-2 text-[15px] text-ink"
      >
        <option value="">Any</option>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );
}

function NumberInput({
  label,
  value,
  onChange,
  placeholder,
  hint,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  placeholder: string;
  hint?: string;
}) {
  return (
    <label className="block text-sm text-ink-muted">
      <span className="flex items-center gap-1.5">
        {label}
        {hint && <InfoTip text={hint} />}
      </span>
      <input
        type="number"
        value={value}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1 w-full rounded-lg border border-line bg-canvas px-2.5 py-2 text-[15px] text-ink placeholder:text-ink-soft"
      />
    </label>
  );
}

function Toggle({
  label,
  checked,
  onChange,
  hint,
}: {
  label: string;
  checked: boolean;
  onChange: (v: boolean) => void;
  hint?: string;
}) {
  return (
    <label className="flex cursor-pointer items-center gap-2 text-[15px] text-ink">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="h-4 w-4 accent-brand"
      />
      {label}
      {hint && <InfoTip text={hint} />}
    </label>
  );
}

export default function ScreenerPage() {
  const { token } = useAuth();
  const [filters, setFilters] = useState<Filters>(DEFAULTS);
  const [showFilters, setShowFilters] = useState(false);
  const [sort, setSort] = useState("market_cap");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(0);
  const limit = 50;

  const set = (patch: Partial<Filters>) => {
    setFilters((f) => ({ ...f, ...patch }));
    setPage(0);
  };

  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(page * limit),
    sort,
    order,
  });
  if (filters.status) params.set("status", filters.status);
  if (filters.risk === "low") params.set("max_risk_score", "40");
  if (filters.risk === "medium") {
    params.set("min_risk_score", "41");
    params.set("max_risk_score", "70");
  }
  if (filters.risk === "high") params.set("min_risk_score", "71");
  if (filters.minOverall) params.set("min_overall_score", filters.minOverall);
  if (filters.minTechnical) params.set("min_technical_score", filters.minTechnical);
  if (filters.minLiquidity) params.set("min_liquidity_score", filters.minLiquidity);
  if (filters.trend) params.set("trend", filters.trend);
  if (filters.momentum) params.set("momentum", filters.momentum);
  if (filters.volumeState) params.set("volume_state", filters.volumeState);
  if (filters.minVolume) params.set("min_volume", filters.minVolume);
  if (filters.minRatio) params.set("min_volume_mcap_ratio", filters.minRatio);
  if (filters.majorExchangeOnly) params.set("major_exchange_only", "true");
  if (filters.hideStale) params.set("hide_stale", "true");
  if (filters.hideStablecoins) params.set("hide_stablecoins", "true");
  if (filters.watchlistOnly) params.set("watchlist_only", "true");
  if (filters.hasRecentNews) params.set("has_recent_news", "true");
  if (filters.highImpactOnly) params.set("high_impact_news_only", "true");

  const { data, isLoading, error } = useQuery({
    queryKey: ["screener", params.toString()],
    queryFn: () => apiFetch<ScreenerResponse>(`/api/market/screener?${params}`, token),
    enabled: Boolean(token),
  });

  const activeCount = Object.entries(filters).filter(
    ([key, value]) => value !== DEFAULTS[key as keyof Filters]
  ).length;

  const onSort = (key: string) => {
    if (key === sort) setOrder(order === "desc" ? "asc" : "desc");
    else {
      setSort(key);
      setOrder("desc");
    }
    setPage(0);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Markets"
        subtitle="Every tracked asset, ranked and filtered. Click a column header to sort; switch to Expert mode for the full score breakdown."
        actions={
          <Button variant="secondary" onClick={() => setShowFilters((v) => !v)}>
            Filters{activeCount ? ` · ${activeCount}` : ""} {showFilters ? "▴" : "▾"}
          </Button>
        }
      />

      <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-line bg-surface p-1.5 shadow-card">
        {PRESETS.map((preset) => {
          const isCurrent = JSON.stringify({ ...DEFAULTS, ...preset.apply }) === JSON.stringify(filters);
          return (
            <button
              key={preset.label}
              title={preset.hint}
              onClick={() => set({ ...DEFAULTS, ...preset.apply })}
              className={
                isCurrent
                  ? "rounded-xl bg-brand px-4 py-2 text-[14.5px] font-bold text-white shadow-card"
                  : "rounded-xl px-4 py-2 text-[14.5px] font-semibold text-ink-muted hover:bg-surface-2 hover:text-ink"
              }
            >
              {preset.label}
            </button>
          );
        })}
        {activeCount > 0 && (
          <button
            onClick={() => set(DEFAULTS)}
            className="ml-auto rounded-xl px-4 py-2 text-[14px] font-semibold text-ink-soft hover:text-ink"
          >
            Reset
          </button>
        )}
      </div>

      {showFilters && (
        <Card>
          <div className="grid gap-x-6 gap-y-4 md:grid-cols-3 lg:grid-cols-4">
            <Select
              label="Status"
              hint={STATUS_EXPLAIN["Potential Setup"]}
              value={filters.status}
              onChange={(v) => set({ status: v })}
              options={["Avoid", "High Risk", "Watch", "Needs Confirmation", "Potential Setup"].map(
                (s) => ({ value: s, label: s })
              )}
            />
            <Select
              label="Risk level"
              hint={SCORE_EXPLAIN.risk}
              value={filters.risk}
              onChange={(v) => set({ risk: v as Filters["risk"] })}
              options={[
                { value: "low", label: "Low (≤ 40)" },
                { value: "medium", label: "Medium (41–70)" },
                { value: "high", label: "High (> 70)" },
              ]}
            />
            <NumberInput
              label="Min combined score"
              hint={SCORE_EXPLAIN.overall}
              value={filters.minOverall}
              onChange={(v) => set({ minOverall: v })}
              placeholder="e.g. 60"
            />
            <NumberInput
              label="Min technical score"
              hint={SCORE_EXPLAIN.technical}
              value={filters.minTechnical}
              onChange={(v) => set({ minTechnical: v })}
              placeholder="e.g. 70"
            />
            <NumberInput
              label="Min liquidity score"
              hint={SCORE_EXPLAIN.liquidity}
              value={filters.minLiquidity}
              onChange={(v) => set({ minLiquidity: v })}
              placeholder="e.g. 60"
            />
            <Select
              label="Trend (4h)"
              value={filters.trend}
              onChange={(v) => set({ trend: v })}
              options={[
                { value: "bullish", label: "Bullish" },
                { value: "bearish", label: "Bearish" },
                { value: "sideways", label: "Sideways" },
              ]}
            />
            <Select
              label="Momentum (4h)"
              value={filters.momentum}
              onChange={(v) => set({ momentum: v })}
              options={[
                { value: "strong", label: "Strong" },
                { value: "neutral", label: "Neutral" },
                { value: "weak", label: "Weak" },
                { value: "overbought", label: "Overbought" },
                { value: "oversold", label: "Oversold" },
              ]}
            />
            <Select
              label="Volume state (4h)"
              value={filters.volumeState}
              onChange={(v) => set({ volumeState: v })}
              options={[
                { value: "spike", label: "Spike" },
                { value: "above_average", label: "Above average" },
                { value: "normal", label: "Normal" },
                { value: "below_average", label: "Below average" },
              ]}
            />
            <NumberInput
              label="Min 24h volume ($)"
              value={filters.minVolume}
              onChange={(v) => set({ minVolume: v })}
              placeholder="e.g. 1000000"
            />
            <NumberInput
              label="Min volume / mcap"
              hint="0.01 means daily volume is at least 1% of market cap."
              value={filters.minRatio}
              onChange={(v) => set({ minRatio: v })}
              placeholder="e.g. 0.01"
            />
          </div>
          <div className="mt-5 flex flex-wrap gap-x-6 gap-y-3 border-t border-line/70 pt-4">
            <Toggle
              label="Major exchange only"
              hint="Only assets with a resolved Binance / Coinbase / Kraken pair."
              checked={filters.majorExchangeOnly}
              onChange={(v) => set({ majorExchangeOnly: v })}
            />
            <Toggle
              label="Hide stablecoins"
              hint="Stable-value assets can't be setups and mostly add noise here."
              checked={filters.hideStablecoins}
              onChange={(v) => set({ hideStablecoins: v })}
            />
            <Toggle
              label="Hide stale data"
              checked={filters.hideStale}
              onChange={(v) => set({ hideStale: v })}
            />
            <Toggle
              label="Watchlist only"
              checked={filters.watchlistOnly}
              onChange={(v) => set({ watchlistOnly: v })}
            />
            <Toggle
              label="Has recent news"
              checked={filters.hasRecentNews}
              onChange={(v) => set({ hasRecentNews: v })}
            />
            <Toggle
              label="High-impact news only"
              checked={filters.highImpactOnly}
              onChange={(v) => set({ highImpactOnly: v })}
            />
          </div>
        </Card>
      )}

      {isLoading ? (
        <p className="text-ink-muted">Loading assets…</p>
      ) : error ? (
        <EmptyState title="Couldn't load the screener">{String(error)}</EmptyState>
      ) : !data?.rows.length ? (
        <EmptyState title="Nothing matches these filters">
          Try loosening a filter, or press Reset to start over.
        </EmptyState>
      ) : (
        <>
          <ScreenerTable rows={data.rows} sort={sort} order={order} onSort={onSort} />
          <div className="flex items-center justify-between text-[15px] text-ink-muted">
            <span>
              {data.total} asset{data.total === 1 ? "" : "s"} match
            </span>
            <span className="flex gap-2">
              <button
                disabled={page === 0}
                onClick={() => setPage((p) => p - 1)}
                className="rounded-lg border border-line px-3.5 py-1.5 disabled:opacity-40"
              >
                ← Prev
              </button>
              <button
                disabled={(page + 1) * limit >= data.total}
                onClick={() => setPage((p) => p + 1)}
                className="rounded-lg border border-line px-3.5 py-1.5 disabled:opacity-40"
              >
                Next →
              </button>
            </span>
          </div>
        </>
      )}
    </div>
  );
}
