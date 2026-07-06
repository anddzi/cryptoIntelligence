"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { ReactNode } from "react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtPct, fmtUsd, pctClass } from "@/lib/format";
import { REGIME_COMING_LATER } from "@/lib/glossary";
import type { AttentionData, MarketOverview } from "@/lib/types";
import { Card, EmptyState, InfoTip, Pill, SectionTitle } from "@/components/ui";
import { DataStatus } from "@/components/DataStatus";
import { StatusBadge } from "@/components/StatusBadge";

/** Briefing row with a severity-coded left rail — the dashboard's signature. */
function Brief({
  rail,
  title,
  hint,
  children,
}: {
  rail: string;
  title: string;
  hint: string;
  children: ReactNode;
}) {
  return (
    <div className={`border-l-2 ${rail} py-1 pl-4`}>
      <div className="mb-1.5 flex items-center gap-2 text-[13px] font-semibold uppercase tracking-wide text-slate-400">
        {title}
        <InfoTip text={hint} />
      </div>
      {children}
    </div>
  );
}

export default function TodayPage() {
  const { token } = useAuth();
  const attention = useQuery({
    queryKey: ["attention"],
    queryFn: () => apiFetch<AttentionData>("/api/dashboard/attention", token),
    enabled: Boolean(token),
    refetchInterval: 120_000,
  });
  const overview = useQuery({
    queryKey: ["overview"],
    queryFn: () => apiFetch<MarketOverview>("/api/market/overview", token),
    enabled: Boolean(token),
  });

  const a = attention.data;
  const today = new Date().toLocaleDateString("en-GB", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-100">
            Needs Attention Today
          </h1>
          <p className="mt-1 text-[15px] text-slate-500">
            {today} · what changed, what's risky, and what's worth a closer look.
          </p>
        </div>
        {overview.data && (
          <div className="text-right text-sm text-slate-500">
            <div>
              Total market cap{" "}
              <span className="font-medium text-slate-300 tabular">
                {fmtUsd(overview.data.total_market_cap)}
              </span>
            </div>
            <div>
              24h volume{" "}
              <span className="font-medium text-slate-300 tabular">
                {fmtUsd(overview.data.total_volume_24h)}
              </span>
            </div>
          </div>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* ---- Signature briefing panel ---- */}
        <Card className="space-y-6 lg:col-span-2">
          {attention.isLoading && (
            <p className="text-slate-400">Preparing today's briefing…</p>
          )}
          {a && (
            <>
              <Brief
                rail="border-sky-400"
                title="Top liquid movers"
                hint="Biggest 24h moves among assets with real trading volume. Stablecoins and illiquid assets are excluded."
              >
                {a.top_liquid_movers.length ? (
                  <div className="grid gap-2 sm:grid-cols-2">
                    {a.top_liquid_movers.map((m) => (
                      <Link
                        key={m.symbol}
                        href={`/assets/${m.symbol}`}
                        className="flex items-baseline justify-between rounded-lg bg-ink-800 px-3 py-2 hover:bg-ink-700"
                      >
                        <span className="font-semibold text-slate-100">{m.symbol}</span>
                        <span className={`text-[15px] font-medium tabular ${pctClass(m.price_change_24h)}`}>
                          {fmtPct(m.price_change_24h)}
                        </span>
                      </Link>
                    ))}
                  </div>
                ) : (
                  <p className="text-sm text-slate-500">
                    No liquid assets moved meaningfully. Quiet markets are information too.
                  </p>
                )}
              </Brief>

              <Brief
                rail="border-orange-400"
                title="High-risk pumps"
                hint="Sharp rises on poor volume quality. These are warnings, not opportunities — the pattern usually reverses."
              >
                {a.high_risk_pumps.length ? (
                  <ul className="space-y-2">
                    {a.high_risk_pumps.map((p) => (
                      <li key={p.symbol} className="flex items-center justify-between gap-3">
                        <Link
                          href={`/assets/${p.symbol}`}
                          className="font-semibold text-slate-100 hover:text-sky-300"
                        >
                          {p.symbol}
                        </Link>
                        <span className="flex items-center gap-2">
                          <Pill tone="risk">risk {p.risk_score}</Pill>
                          <StatusBadge status={p.status} />
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-500">No pump-and-risk patterns detected right now.</p>
                )}
              </Brief>

              <Brief
                rail="border-emerald-400"
                title="Improving technicals"
                hint="Assets whose 4h technical score rose the most since the previous calculation."
              >
                {a.improving_technical.length ? (
                  <div className="flex flex-wrap gap-2">
                    {a.improving_technical.map((t) => (
                      <Link
                        key={t.symbol}
                        href={`/assets/${t.symbol}`}
                        className="rounded-lg bg-ink-800 px-3 py-1.5 hover:bg-ink-700"
                      >
                        <span className="font-semibold text-slate-100">{t.symbol}</span>{" "}
                        <span className="text-emerald-300 tabular">+{t.delta}</span>
                        <span className="text-slate-500 tabular"> → {t.technical_score}</span>
                      </Link>
                    ))}
                  </div>
                ) : (
                  <p className="text-sm text-slate-500">
                    No notable technical improvements since the last calculation.
                  </p>
                )}
              </Brief>

              <Brief
                rail="border-red-400"
                title="High-impact news"
                hint="Event clusters with impact ≥ 65. Confirmed means a high-credibility source or 2+ independent outlets."
              >
                {a.high_impact_news.length ? (
                  <ul className="space-y-2">
                    {a.high_impact_news.map((e) => (
                      <li key={e.event_id} className="flex items-start justify-between gap-3">
                        <span className="text-[15px] text-slate-200">{e.title}</span>
                        <span className="flex shrink-0 items-center gap-1.5">
                          <Pill tone={e.is_confirmed ? "good" : e.is_rumor ? "risk" : "neutral"}>
                            {e.is_confirmed ? "confirmed" : e.is_rumor ? "rumor" : "unconfirmed"}
                          </Pill>
                          <Pill tone="neutral">impact {e.impact_score}</Pill>
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-500">No high-impact events in the current window.</p>
                )}
              </Brief>

              <Brief
                rail="border-yellow-400"
                title="Watchlist changes"
                hint="Watchlist assets whose status changed between the last two score calculations."
              >
                {a.watchlist_changes.length ? (
                  <ul className="space-y-1.5">
                    {a.watchlist_changes.map((w) => (
                      <li key={w.symbol} className="text-[15px]">
                        <Link href={`/assets/${w.symbol}`} className="font-semibold text-slate-100 hover:text-sky-300">
                          {w.symbol}
                        </Link>{" "}
                        <span className="text-slate-500">{w.from_status ?? "—"}</span>
                        <span className="text-slate-600"> → </span>
                        <span className="text-slate-200">{w.to_status ?? "—"}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-500">
                    No status changes on your{" "}
                    <Link href="/watchlist" className="text-sky-400 hover:text-sky-300">
                      watchlist
                    </Link>{" "}
                    assets.
                  </p>
                )}
              </Brief>

              <Brief
                rail="border-slate-500"
                title="Recent alerts"
                hint="The latest events from your alert rules. Manage rules on the Alerts page."
              >
                {a.recent_alerts.length ? (
                  <ul className="space-y-1.5 text-[15px]">
                    {a.recent_alerts.map((e) => (
                      <li key={e.event_id} className="flex justify-between gap-3">
                        <span className={e.severity === "warning" ? "text-orange-300" : "text-slate-300"}>
                          {e.title}
                        </span>
                        <span className="shrink-0 text-sm text-slate-500 tabular">
                          {new Date(e.triggered_at).toISOString().slice(11, 16)} UTC
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-500">
                    Nothing triggered yet.{" "}
                    <Link href="/alerts" className="text-sky-400 hover:text-sky-300">
                      Set up an alert
                    </Link>{" "}
                    to get notified about setups, pumps and big news.
                  </p>
                )}
              </Brief>
            </>
          )}
          {attention.error && (
            <EmptyState title="Couldn't load the briefing">
              {String(attention.error)}
            </EmptyState>
          )}
        </Card>

        {/* ---- Right column: freshness + system health ---- */}
        <div className="space-y-6">
          <DataStatus />
          <Card>
            <SectionTitle
              eyebrow="context"
              title="Market Regime"
              hint={REGIME_COMING_LATER}
            />
            <p className="text-sm leading-relaxed text-slate-500">
              Coming later with the Global Intelligence module. The terminal shows
              nothing here rather than guessing risk-on/risk-off from incomplete data.
            </p>
          </Card>
        </div>
      </div>

      {overview.data && overview.data.assets_tracked === 0 && (
        <EmptyState title="No market data yet">
          Open the <Link href="/system" className="text-sky-400">System page</Link> and press
          “Run Market Sync” — the first data appears within a minute.
        </EmptyState>
      )}
    </div>
  );
}
