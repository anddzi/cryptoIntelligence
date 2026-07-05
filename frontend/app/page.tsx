"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtPct, fmtUsd, pctClass } from "@/lib/format";
import type { AlertEventItem, MarketOverview, NewsEvent, TopScoreRow } from "@/lib/types";
import { StatusBadge } from "@/components/StatusBadge";

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
      <div className="text-xs uppercase tracking-wide text-gray-500">{label}</div>
      <div className="mt-1 text-xl font-semibold">{value}</div>
    </div>
  );
}

function Movers({ title, items }: { title: string; items: MarketOverview["top_gainers"] }) {
  return (
    <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
      <h3 className="mb-3 text-sm font-semibold text-gray-300">{title}</h3>
      {items.length === 0 ? (
        <p className="text-sm text-gray-500">No data yet — run a market sync.</p>
      ) : (
        <ul className="space-y-2 text-sm">
          {items.map((item) => (
            <li key={item.symbol} className="flex justify-between">
              <Link href={`/assets/${item.symbol}`} className="hover:text-terminal-accent">
                {item.symbol} <span className="text-gray-500">{item.name}</span>
              </Link>
              <span className={pctClass(item.price_change_24h)}>
                {fmtPct(item.price_change_24h)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function DashboardPage() {
  const { token } = useAuth();
  const { data, isLoading, error } = useQuery({
    queryKey: ["overview"],
    queryFn: () => apiFetch<MarketOverview>("/api/market/overview", token),
    enabled: Boolean(token),
  });
  const top = useQuery({
    queryKey: ["top-scores"],
    queryFn: () => apiFetch<TopScoreRow[]>("/api/scores/top?limit=5", token),
    enabled: Boolean(token),
  });
  const highImpact = useQuery({
    queryKey: ["high-impact-news"],
    queryFn: () => apiFetch<NewsEvent[]>("/api/news/events?min_impact=65&limit=5", token),
    enabled: Boolean(token),
  });
  const recentAlerts = useQuery({
    queryKey: ["dash-alerts"],
    queryFn: () => apiFetch<AlertEventItem[]>("/api/alerts/events?limit=5", token),
    enabled: Boolean(token),
    refetchInterval: 60_000,
  });

  if (isLoading) return <p className="text-gray-400">Loading market overview…</p>;
  if (error) return <p className="text-red-400">{String(error)}</p>;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <StatCard label="Total Market Cap" value={fmtUsd(data.total_market_cap)} />
        <StatCard label="24h Volume" value={fmtUsd(data.total_volume_24h)} />
        <StatCard
          label="BTC Dominance"
          value={data.btc_dominance ? `${data.btc_dominance.toFixed(1)}%` : "—"}
        />
        <StatCard label="Assets Tracked" value={String(data.assets_tracked)} />
      </div>

      <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
        <div className="flex items-center justify-between">
          <div>
            <div className="text-xs uppercase tracking-wide text-gray-500">Market Regime</div>
            <div className="mt-1 text-lg font-semibold capitalize">{data.market_regime}</div>
          </div>
          <p className="max-w-md text-right text-xs text-gray-500">
            The proper macro/regime module arrives in a later phase. A shallow BTC-trend proxy
            would be misleading, so the terminal reports “unavailable” instead of guessing.
          </p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Movers title="Top Gainers (24h)" items={data.top_gainers} />
        <Movers title="Top Losers (24h)" items={data.top_losers} />
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
          <h3 className="mb-3 text-sm font-semibold text-gray-300">Top by Combined Score</h3>
          {!top.data?.length ? (
            <p className="text-sm text-gray-500">No scores yet — run calculate_scores.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {top.data.map((row) => (
                <li key={row.symbol} className="flex items-center justify-between gap-2">
                  <Link href={`/assets/${row.symbol}`} className="hover:text-terminal-accent">
                    {row.symbol} <span className="text-gray-500">{row.overall_score}</span>
                  </Link>
                  <StatusBadge status={row.status} />
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
          <h3 className="mb-3 text-sm font-semibold text-gray-300">High Impact News</h3>
          {!highImpact.data?.length ? (
            <p className="text-sm text-gray-500">No high-impact events in the window.</p>
          ) : (
            <ul className="space-y-2 text-xs">
              {highImpact.data.map((event) => (
                <li key={event.event_id} className="flex items-start justify-between gap-2">
                  <span className="text-gray-300">{event.title}</span>
                  <span className="whitespace-nowrap text-gray-500">
                    {event.impact_score} {event.is_confirmed ? "✓" : event.is_rumor ? "rumor" : ""}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
        <h3 className="mb-3 text-sm font-semibold text-gray-300">Recent Alerts</h3>
        {!recentAlerts.data?.length ? (
          <p className="text-sm text-gray-500">
            No alerts triggered. Create rules on the <Link href="/alerts" className="text-terminal-accent">Alerts</Link> page.
          </p>
        ) : (
          <ul className="space-y-1 text-xs">
            {recentAlerts.data.map((event) => (
              <li key={event.event_id} className="flex justify-between gap-2">
                <span className={event.severity === "warning" ? "text-orange-300" : "text-gray-300"}>
                  {event.title}
                </span>
                <span className="whitespace-nowrap text-gray-500">
                  {new Date(event.triggered_at).toISOString().slice(11, 16)} UTC
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>

      {data.assets_tracked === 0 && (
        <p className="text-sm text-gray-500">
          No market data yet. The <code>sync_markets</code> worker job populates assets every
          15 minutes, or trigger it manually — see LOCAL_SETUP.md.
        </p>
      )}
      {data.last_sync && (
        <p className="text-xs text-gray-600">Last ticker sync: {data.last_sync}</p>
      )}
    </div>
  );
}
