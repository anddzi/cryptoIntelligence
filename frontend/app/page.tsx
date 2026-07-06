"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtPct, fmtUsd } from "@/lib/format";
import { REGIME_EXPLAIN } from "@/lib/glossary";
import type {
  AttentionData,
  DataStatusData,
  MarketOverview,
  RegimeData,
} from "@/lib/types";
import { Card, EmptyState, MetricCard, Pill, SectionTitle } from "@/components/ui";
import { CoinIcon } from "@/components/CoinIcon";
import { StatusBadge } from "@/components/StatusBadge";
import { RegimePill } from "@/components/RegimeCard";

function freshFor(iso: string | null | undefined): { fresh: boolean; label: string } {
  if (!iso) return { fresh: false, label: "no sync yet" };
  const min = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  const fresh = min <= 120;
  const label =
    min < 1 ? "just now" : min < 60 ? `${min} min ago` : `${Math.round(min / 60)} h ago`;
  return { fresh, label };
}

/** Deterministic plain-language briefing composed on the client from data
 *  the terminal already has. No AI, no backend changes. */
function briefing(
  regime: RegimeData | undefined,
  status: DataStatusData | undefined,
  attention: AttentionData | undefined,
): string {
  if (!regime && !status && !attention) return "Preparing today's briefing…";
  const parts: string[] = [];
  if (regime) {
    parts.push(
      regime.regime === "unavailable"
        ? "Market regime is not computed yet."
        : `Market regime is ${regime.regime.replace(/_/g, " ")}${
            regime.confidence != null ? ` (${regime.confidence}% confidence)` : ""
          }.`,
    );
  }
  if (status) {
    parts.push(freshFor(status.last_market_sync).fresh ? "Data is fresh." : "Data needs a sync.");
  }
  if (attention) {
    const movers = attention.top_liquid_movers.length;
    const news = attention.high_impact_news.length;
    const pumps = attention.high_risk_pumps.length;
    parts.push(
      movers
        ? `${movers} liquid asset${movers === 1 ? " is" : "s are"} moving.`
        : "Liquid assets are quiet.",
    );
    if (news) parts.push(`${news} news event${news === 1 ? "" : "s"} may matter today.`);
    if (pumps) parts.push(`${pumps} pump${pumps === 1 ? "" : "s"} flagged as high risk.`);
  }
  return parts.join(" ");
}

export default function OverviewPage() {
  const { token } = useAuth();
  const attention = useQuery({
    queryKey: ["attention"],
    queryFn: () => apiFetch<AttentionData>("/api/dashboard/attention", token),
    enabled: Boolean(token),
    refetchInterval: 120_000,
  });
  const regime = useQuery({
    queryKey: ["regime"],
    queryFn: () => apiFetch<RegimeData>("/api/global/regime", token),
    enabled: Boolean(token),
    refetchInterval: 120_000,
  });
  const status = useQuery({
    queryKey: ["data-status"],
    queryFn: () => apiFetch<DataStatusData>("/api/system/data-status", token),
    enabled: Boolean(token),
    refetchInterval: 60_000,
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
  const fresh = freshFor(status.data?.last_market_sync);

  return (
    <div className="space-y-10">
      {/* ---------- Briefing hero: the one loud element ---------- */}
      <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-rail via-[#13294e] to-brand-strong p-8 text-white shadow-raised md:p-12">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 opacity-[0.14]"
          style={{
            backgroundImage: "radial-gradient(rgb(255 255 255) 1px, transparent 1px)",
            backgroundSize: "22px 22px",
          }}
        />
        <div className="relative">
          <div className="mb-3 inline-flex items-center gap-2 text-[12.5px] font-bold uppercase tracking-[0.16em] text-sky-300">
            <span className="h-0.5 w-6 rounded bg-sky-300" />
            Today's briefing · {today}
          </div>
          <h1 className="max-w-3xl font-display text-[38px] leading-[1.06] md:text-[52px]">
            {regime.data && regime.data.regime !== "unavailable"
              ? `Market is ${regime.data.regime.replace(/_/g, " ")}.`
              : "Your market intelligence, in one view."}
          </h1>
          <p className="mt-4 max-w-2xl text-[17px] leading-relaxed text-white/85 md:text-[18px]">
            {briefing(regime.data, status.data, a)}
          </p>
          {overview.data && (
            <div className="mt-7 flex flex-wrap gap-x-8 gap-y-2 text-[15px] text-white/75">
              <span>
                Total market cap{" "}
                <strong className="font-bold text-white tabular">
                  {fmtUsd(overview.data.total_market_cap)}
                </strong>
              </span>
              <span>
                24h volume{" "}
                <strong className="font-bold text-white tabular">
                  {fmtUsd(overview.data.total_volume_24h)}
                </strong>
              </span>
            </div>
          )}
        </div>
      </section>

      {/* ---------- Key metrics ---------- */}
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Market regime"
          value={
            regime.data && regime.data.regime !== "unavailable" ? (
              <RegimePill regime={regime.data.regime} />
            ) : (
              "—"
            )
          }
          sub={
            regime.data?.confidence != null
              ? `${regime.data.confidence}% confidence`
              : "run the regime job"
          }
          hint={regime.data ? REGIME_EXPLAIN[regime.data.regime] : undefined}
        />
        <MetricCard
          label="Data freshness"
          value={fresh.fresh ? "Fresh" : "Stale"}
          tone={fresh.fresh ? "good" : "risk"}
          sub={`market sync ${fresh.label}`}
        />
        <MetricCard
          label="Important news"
          value={a ? a.high_impact_news.length : "—"}
          tone={a && a.high_impact_news.length ? "info" : "neutral"}
          sub="impact ≥ 65 in the window"
        />
        <MetricCard
          label="High-risk pumps"
          value={a ? a.high_risk_pumps.length : "—"}
          tone={a && a.high_risk_pumps.length ? "risk" : "neutral"}
          sub="patterns to avoid chasing"
        />
      </section>

      {/* ---------- Two-column command center ---------- */}
      <div className="grid gap-8 xl:grid-cols-5">
        <div className="space-y-8 xl:col-span-3">
          <Card>
            <SectionTitle
              eyebrow="movers"
              title="Liquid movers"
              hint="Biggest 24h moves among assets with real trading volume. Stablecoins and illiquid assets are excluded."
              right={
                <Link href="/markets" className="text-[14px] font-semibold text-brand hover:text-brand-strong">
                  Open Markets →
                </Link>
              }
            />
            {a && a.top_liquid_movers.length ? (
              <ul className="divide-y divide-line/70">
                {a.top_liquid_movers.map((m) => (
                  <li key={m.symbol}>
                    <Link
                      href={`/assets/${m.symbol}`}
                      className="flex items-center gap-4 rounded-xl px-2 py-3.5 transition-colors hover:bg-surface-2"
                    >
                      <CoinIcon symbol={m.symbol} size="md" />
                      <span className="min-w-0 flex-1">
                        <span className="block text-[16px] font-bold text-ink">{m.symbol}</span>
                        <span className="block truncate text-[13.5px] text-ink-muted">{m.name}</span>
                      </span>
                      <span className="text-[15px] font-semibold text-ink tabular">
                        {m.price_usd != null ? fmtUsd(m.price_usd, false) : "—"}
                      </span>
                      <span
                        className={`w-24 rounded-lg px-2.5 py-1 text-right text-[15px] font-bold tabular ${
                          m.price_change_24h >= 0
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-red-50 text-red-600"
                        }`}
                      >
                        {fmtPct(m.price_change_24h)}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-[15px] text-ink-muted">
                No liquid assets moved meaningfully. Quiet markets are information too.
              </p>
            )}
          </Card>

          <Card>
            <SectionTitle
              eyebrow="intelligence"
              title="Market-moving news"
              hint="Event clusters with impact ≥ 65. Confirmed means a high-credibility source or two independent outlets."
              right={
                <Link href="/news" className="text-[14px] font-semibold text-brand hover:text-brand-strong">
                  All news →
                </Link>
              }
            />
            {a && a.high_impact_news.length ? (
              <ul className="space-y-4">
                {a.high_impact_news.map((e) => (
                  <li key={e.event_id} className="flex items-start justify-between gap-4">
                    <span className="text-[15.5px] font-medium leading-snug text-ink">
                      {e.title}
                    </span>
                    <span className="flex shrink-0 items-center gap-1.5">
                      <Pill tone={e.is_confirmed ? "good" : e.is_rumor ? "risk" : "neutral"}>
                        {e.is_confirmed ? "confirmed" : e.is_rumor ? "rumor" : "unconfirmed"}
                      </Pill>
                      <Pill tone="brand">impact {e.impact_score}</Pill>
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-[15px] text-ink-muted">
                No high-impact events in the current window.
              </p>
            )}
          </Card>
        </div>

        <div className="space-y-8 xl:col-span-2">
          <Card>
            <SectionTitle
              eyebrow="risk watch"
              title="Don't chase these"
              hint="Sharp rises on poor volume quality — warnings, not opportunities. The pattern usually reverses."
            />
            {a && a.high_risk_pumps.length ? (
              <ul className="space-y-3.5">
                {a.high_risk_pumps.map((p) => (
                  <li key={p.symbol} className="flex items-center justify-between gap-3">
                    <Link
                      href={`/assets/${p.symbol}`}
                      className="flex items-center gap-2.5 text-[15.5px] font-bold text-ink hover:text-brand-strong"
                    >
                      <CoinIcon symbol={p.symbol} size="sm" />
                      {p.symbol}
                    </Link>
                    <span className="flex items-center gap-1.5">
                      <Pill tone="risk">risk {p.risk_score}</Pill>
                      <StatusBadge status={p.status} />
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-[15px] text-ink-muted">No pump patterns detected right now.</p>
            )}
          </Card>

          <Card>
            <SectionTitle
              eyebrow="watchlist"
              title="Your assets"
              hint="Watchlist assets whose status changed between the last two score calculations."
            />
            {a && a.watchlist_changes.length ? (
              <ul className="space-y-2.5 text-[15px]">
                {a.watchlist_changes.map((w) => (
                  <li key={w.symbol}>
                    <Link href={`/assets/${w.symbol}`} className="font-bold text-ink hover:text-brand-strong">
                      {w.symbol}
                    </Link>{" "}
                    <span className="text-ink-muted">{w.from_status ?? "—"}</span>
                    <span className="text-ink-soft"> → </span>
                    <span className="font-semibold text-ink">{w.to_status ?? "—"}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-[15px] text-ink-muted">
                No status changes on your{" "}
                <Link href="/watchlist" className="font-semibold text-brand hover:text-brand-strong">
                  watchlist
                </Link>{" "}
                assets.
              </p>
            )}
          </Card>

          <Card>
            <SectionTitle
              eyebrow="system"
              title="System health"
              right={
                <Link href="/admin/data" className="text-[14px] font-semibold text-brand hover:text-brand-strong">
                  Data & Jobs →
                </Link>
              }
            />
            {status.data ? (
              <div className="space-y-2.5 text-[15px]">
                <div className="flex justify-between">
                  <span className="text-ink-muted">Tracked assets</span>
                  <span className="font-bold text-ink tabular">{status.data.tracked_assets}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-ink-muted">Candles loaded</span>
                  <span className="font-bold text-ink tabular">
                    {status.data.candles_loaded.toLocaleString()}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-ink-muted">Skipped pairs</span>
                  <span className="font-bold text-ink tabular">{status.data.skipped_pairs}</span>
                </div>
                {status.data.provider_warnings.length > 0 && (
                  <p className="pt-1 text-[14px] font-semibold text-orange-700">
                    ⚠ {status.data.provider_warnings.length} provider warning
                    {status.data.provider_warnings.length > 1 ? "s" : ""}
                  </p>
                )}
              </div>
            ) : (
              <p className="text-[15px] text-ink-muted">Loading…</p>
            )}
          </Card>

          {a && a.improving_technical.length > 0 && (
            <Card>
              <SectionTitle
                eyebrow="improving"
                title="Technicals strengthening"
                hint="Assets whose 4h technical score rose the most since the previous calculation."
              />
              <div className="flex flex-wrap gap-2">
                {a.improving_technical.map((t) => (
                  <Link
                    key={t.symbol}
                    href={`/assets/${t.symbol}`}
                    className="rounded-xl border border-line bg-surface-2 px-3 py-1.5 text-[14.5px] font-semibold text-ink hover:border-brand/50"
                  >
                    {t.symbol} <span className="text-emerald-700 tabular">+{t.delta}</span>
                  </Link>
                ))}
              </div>
            </Card>
          )}
        </div>
      </div>

      {overview.data && overview.data.assets_tracked === 0 && (
        <EmptyState title="No market data yet">
          Open <Link href="/admin/data" className="font-semibold text-brand">Data & Jobs</Link> and
          press "Run Market Sync" — the first data appears within a minute.
        </EmptyState>
      )}
    </div>
  );
}
