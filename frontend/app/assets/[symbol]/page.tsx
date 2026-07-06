"use client";

import { useQuery } from "@tanstack/react-query";
import { use, useState } from "react";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtPct, fmtUsd, pctClass } from "@/lib/format";
import type { AssetDetail, CandleSeries, TechnicalData } from "@/lib/types";
import { RiskFlags } from "@/components/RiskFlags";
import { CandleChart } from "@/components/CandleChart";
import { ChartFrame, TimeframeTabs } from "@/components/chart/ChartFrame";
import { TechnicalCard } from "@/components/TechnicalCard";
import { ScoreCard } from "@/components/ScoreCard";
import { NewsEventCard } from "@/components/NewsEventCard";
import { DeepAnalysisCard } from "@/components/DeepAnalysisCard";
import { CoinSummary } from "@/components/CoinSummary";
import { QuantCard } from "@/components/QuantCard";
import { AssetClassBadge } from "@/components/AssetClassBadge";
import type { NewsEvent, ScoreData } from "@/lib/types";

const TIMEFRAMES = ["15m", "1h", "4h", "1d"] as const;

function Stat({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-line bg-surface p-3">
      <div className="text-xs uppercase tracking-wide text-ink-muted">{label}</div>
      <div className="mt-1 text-sm font-semibold">{children}</div>
    </div>
  );
}

export default function AssetPage({ params }: { params: Promise<{ symbol: string }> }) {
  const { symbol } = use(params);
  const { token } = useAuth();
  const [timeframe, setTimeframe] = useState<(typeof TIMEFRAMES)[number]>("4h");

  const detail = useQuery({
    queryKey: ["asset", symbol],
    queryFn: () => apiFetch<AssetDetail>(`/api/assets/${symbol}`, token),
    enabled: Boolean(token),
  });
  const candles = useQuery({
    queryKey: ["candles", symbol, timeframe],
    queryFn: () =>
      apiFetch<CandleSeries>(`/api/candles/${symbol}?timeframe=${timeframe}&limit=300`, token),
    enabled: Boolean(token),
  });
  const technical = useQuery({
    queryKey: ["technical", symbol, timeframe],
    queryFn: () =>
      apiFetch<TechnicalData>(`/api/technical/${symbol}?timeframe=${timeframe}`, token),
    enabled: Boolean(token),
    retry: (count, error) =>
      !(error instanceof ApiError && error.status === 404) && count < 2,
  });

  const score = useQuery({
    queryKey: ["score", symbol],
    queryFn: () => apiFetch<ScoreData>(`/api/scores/${symbol}`, token),
    enabled: Boolean(token),
    retry: (count, error) =>
      !(error instanceof ApiError && error.status === 404) && count < 2,
  });
  const news = useQuery({
    queryKey: ["asset-news", symbol],
    queryFn: () => apiFetch<NewsEvent[]>(`/api/news/assets/${symbol}?limit=10`, token),
    enabled: Boolean(token),
  });

  if (detail.isLoading) return <p className="text-ink-muted">Loading {symbol}…</p>;
  if (detail.error) return <p className="text-red-600">{String(detail.error)}</p>;
  const data = detail.data;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-baseline gap-3">
        <h1 className="font-display text-[32px] leading-[1.1] text-ink">{data.asset.symbol}</h1>
        <span className="text-ink-muted">{data.asset.name}</span>
        {data.asset.market_cap_rank && (
          <span className="rounded bg-surface px-2 py-0.5 text-xs text-ink-muted">
            Rank #{data.asset.market_cap_rank}
          </span>
        )}
        <RiskFlags flags={data.risk_flags} />
        <span className="ml-auto text-xl font-semibold">
          {fmtUsd(data.ticker?.price_usd ?? null, false)}{" "}
          <span className={`text-sm ${pctClass(data.ticker?.price_change_24h ?? null)}`}>
            {fmtPct(data.ticker?.price_change_24h ?? null)} 24h
          </span>
        </span>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
        <Stat label="Volume 24h">{fmtUsd(data.ticker?.volume_24h ?? null)}</Stat>
        <Stat label="Market Cap">{fmtUsd(data.ticker?.market_cap ?? null)}</Stat>
        <Stat label="FDV">{fmtUsd(data.ticker?.fdv ?? null)}</Stat>
        <Stat label="Vol / MCap">
          {data.ticker?.volume_market_cap_ratio != null
            ? data.ticker.volume_market_cap_ratio.toFixed(4)
            : "—"}
        </Stat>
        <Stat label="7d Change">
          <span className={pctClass(data.ticker?.price_change_7d ?? null)}>
            {fmtPct(data.ticker?.price_change_7d ?? null)}
          </span>
        </Stat>
        <Stat label="Canonical Source">
          {data.canonical_source
            ? `${data.canonical_source.exchange} · ${data.canonical_source.pair}`
            : "not resolved"}
        </Stat>
      </div>

      <ChartFrame
        symbol={data.asset.symbol}
        name={data.asset.name}
        imageUrl={data.asset.image_url}
        status={score.data?.status ?? null}
        right={
          <TimeframeTabs
            value={timeframe}
            options={[...TIMEFRAMES]}
            onChange={(tf) => setTimeframe(tf as (typeof TIMEFRAMES)[number])}
          />
        }
        footer={
          candles.data
            ? `${candles.data.pair} · ${candles.data.exchange}`
            : undefined
        }
      >
        {candles.isLoading ? (
          <p className="py-14 text-center text-[15px] text-ink-muted">Loading candles…</p>
        ) : candles.data ? (
          <CandleChart
            data={candles.data}
            supports={technical.data?.support_levels}
            resistances={technical.data?.resistance_levels}
          />
        ) : (
          <p className="py-14 text-center text-[15px] text-ink-muted">No candle data.</p>
        )}
      </ChartFrame>

      {score.data && <CoinSummary data={score.data} />}

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          {technical.isLoading ? (
            <p className="text-sm text-ink-muted">Computing technical analysis…</p>
          ) : technical.data ? (
            <TechnicalCard data={technical.data} />
          ) : (
            <div className="rounded-lg border border-line bg-surface p-4 text-sm text-ink-muted">
              Technical analysis unavailable for this timeframe — no candles stored
              (tier-2 assets skip 15m by design).
            </div>
          )}
        </div>

        <div className="space-y-4">
          <QuantCard symbol={symbol} />

          <DeepAnalysisCard symbol={symbol} />

          {score.data ? (
            <ScoreCard data={score.data} />
          ) : (
            <div className="rounded-lg border border-line bg-surface p-4 text-xs text-ink-muted">
              Combined score not computed yet — run the calculate_scores job.
            </div>
          )}

          <div className="rounded-lg border border-line bg-surface p-4 text-xs text-ink-muted">
            <div className="mb-1 font-semibold text-ink-muted">Market regime</div>
            {data.market_regime} (proper macro module arrives post-MVP)
          </div>
        </div>
      </div>
      <section className="space-y-3">
        <h2 className="text-sm font-semibold">Related News</h2>
        {news.data && news.data.length > 0 ? (
          <div className="grid gap-3 md:grid-cols-2">
            {news.data.map((event) => (
              <NewsEventCard key={event.event_id} event={event} />
            ))}
          </div>
        ) : (
          <p className="text-xs text-ink-muted">
            No news events linked to this asset in the current window.
          </p>
        )}
      </section>
    </div>
  );
}
