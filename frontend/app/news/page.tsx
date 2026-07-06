"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { NewsEvent } from "@/lib/types";
import { Card, EmptyState } from "@/components/ui";
import { NewsEventCard } from "@/components/NewsEventCard";

const EVENT_TYPES = [
  "listing", "delisting", "hack", "regulation", "lawsuit", "etf_institutional",
  "partnership", "funding", "protocol_upgrade", "mainnet", "token_unlock",
  "token_burn", "stablecoin_depeg", "exchange_issue", "governance",
  "whale_movement", "other",
];

const WINDOWS = [
  { value: "24", label: "Last 24h" },
  { value: "168", label: "Last 7 days" },
  { value: "720", label: "Last 30 days" },
  { value: "", label: "All time" },
];

export default function NewsPage() {
  const { token } = useAuth();
  const [asset, setAsset] = useState("");
  const [eventType, setEventType] = useState("");
  const [sentiment, setSentiment] = useState("");
  const [confirmation, setConfirmation] = useState<"" | "confirmed" | "unconfirmed">("");
  const [minImpact, setMinImpact] = useState("");
  const [source, setSource] = useState("");
  const [windowHours, setWindowHours] = useState("168");

  const params = new URLSearchParams({ limit: "60" });
  if (asset.trim()) params.set("asset", asset.trim());
  if (eventType) params.set("event_type", eventType);
  if (sentiment) params.set("sentiment", sentiment);
  if (confirmation) params.set("confirmed", confirmation === "confirmed" ? "true" : "false");
  if (minImpact) params.set("min_impact", minImpact);
  if (source.trim()) params.set("source", source.trim());
  if (windowHours) params.set("window_hours", windowHours);

  const { data, isLoading, error } = useQuery({
    queryKey: ["news-events", params.toString()],
    queryFn: () => apiFetch<NewsEvent[]>(`/api/news/events?${params}`, token),
    enabled: Boolean(token),
  });

  const inputCls =
    "mt-1 w-full rounded-lg border border-line bg-canvas px-2.5 py-2 text-[15px] text-ink placeholder:text-ink-soft";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-[34px] leading-[1.1] text-ink md:text-[40px]">News Intelligence</h1>
        <p className="mt-2 max-w-2xl text-[16px] leading-relaxed text-ink-muted">
          Articles from multiple sources are clustered into events, classified, and scored
          for impact. Confirmed means a high-credibility source or two independent outlets —
          rumors are never dressed up as facts.
        </p>
      </div>

      <Card>
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2 lg:grid-cols-4">
          <label className="block text-sm text-ink-muted">
            Asset
            <input
              value={asset}
              onChange={(e) => setAsset(e.target.value.toUpperCase())}
              placeholder="e.g. BTC"
              className={inputCls}
            />
          </label>
          <label className="block text-sm text-ink-muted">
            Category
            <select value={eventType} onChange={(e) => setEventType(e.target.value)} className={inputCls}>
              <option value="">All categories</option>
              {EVENT_TYPES.map((t) => (
                <option key={t} value={t}>{t.replace(/_/g, " ")}</option>
              ))}
            </select>
          </label>
          <label className="block text-sm text-ink-muted">
            Sentiment
            <select value={sentiment} onChange={(e) => setSentiment(e.target.value)} className={inputCls}>
              <option value="">Any</option>
              <option value="bullish">Bullish</option>
              <option value="bearish">Bearish</option>
              <option value="neutral">Neutral</option>
              <option value="mixed">Mixed</option>
            </select>
          </label>
          <label className="block text-sm text-ink-muted">
            Confirmation
            <select
              value={confirmation}
              onChange={(e) => setConfirmation(e.target.value as typeof confirmation)}
              className={inputCls}
            >
              <option value="">Any</option>
              <option value="confirmed">Confirmed only</option>
              <option value="unconfirmed">Unconfirmed / rumors</option>
            </select>
          </label>
          <label className="block text-sm text-ink-muted">
            Min impact
            <input
              type="number"
              min={0}
              max={100}
              value={minImpact}
              onChange={(e) => setMinImpact(e.target.value)}
              placeholder="e.g. 65"
              className={inputCls}
            />
          </label>
          <label className="block text-sm text-ink-muted">
            Source
            <input
              value={source}
              onChange={(e) => setSource(e.target.value)}
              placeholder="e.g. CoinDesk"
              className={inputCls}
            />
          </label>
          <label className="block text-sm text-ink-muted">
            Time window
            <select value={windowHours} onChange={(e) => setWindowHours(e.target.value)} className={inputCls}>
              {WINDOWS.map((w) => (
                <option key={w.value} value={w.value}>{w.label}</option>
              ))}
            </select>
          </label>
        </div>
      </Card>

      {isLoading ? (
        <p className="text-ink-muted">Loading events…</p>
      ) : error ? (
        <EmptyState title="Couldn't load news">{String(error)}</EmptyState>
      ) : !data?.length ? (
        <EmptyState title="No events match">
          Widen the time window or clear a filter. If the terminal is new, run
          the News Sync job from the System page — the first events appear within a minute.
        </EmptyState>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {data.map((event) => (
            <NewsEventCard key={event.event_id} event={event} />
          ))}
        </div>
      )}
    </div>
  );
}
