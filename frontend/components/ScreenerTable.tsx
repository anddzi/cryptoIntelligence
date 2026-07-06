"use client";

import Link from "next/link";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtPct, fmtUsd } from "@/lib/format";
import { useMode } from "@/lib/mode";
import { FLAG_LABELS, SCORE_EXPLAIN } from "@/lib/glossary";
import type { ScreenerRow } from "@/lib/types";
import { CoinIcon } from "@/components/CoinIcon";
import { RiskFlags } from "@/components/RiskFlags";
import { StatusBadge } from "@/components/StatusBadge";
import { AssetClassBadge } from "@/components/AssetClassBadge";

type Header = { key: string; label: string; sortable?: boolean; expert?: boolean; align?: "right" };

const HEADERS: Header[] = [
  { key: "star", label: "" },
  { key: "symbol", label: "Asset", sortable: true },
  { key: "price", label: "Price", sortable: true, align: "right" },
  { key: "price_change_24h", label: "24h", sortable: true, align: "right" },
  { key: "price_change_7d", label: "7d", sortable: true, align: "right" },
  { key: "liquidity_score", label: "Liquidity", sortable: true },
  { key: "status", label: "Status" },
  { key: "reason", label: "Main reason" },
  { key: "volume_24h", label: "Volume 24h", sortable: true, expert: true, align: "right" },
  { key: "market_cap", label: "Market cap", sortable: true, expert: true, align: "right" },
  { key: "technical_score", label: "Tech", sortable: true, expert: true, align: "right" },
  { key: "overall_score", label: "Score", sortable: true, expert: true, align: "right" },
  { key: "risk_score", label: "Risk", sortable: true, expert: true, align: "right" },
  { key: "flags", label: "Warnings", expert: true },
];

/* Presentational tier from the existing liquidity_score — the real
   backend Liquidity Gate ships in Patch 2. */
function liqTier(score: number | null): { label: string; cls: string } {
  if (score == null) return { label: "—", cls: "text-ink-soft" };
  if (score >= 80)
    return { label: "High quality", cls: "border-emerald-200 bg-emerald-50 text-emerald-800" };
  if (score >= 60)
    return { label: "Tradable", cls: "border-blue-200 bg-blue-50 text-blue-800" };
  if (score >= 40)
    return { label: "Speculative", cls: "border-amber-200 bg-amber-50 text-amber-800" };
  return { label: "Low quality", cls: "border-orange-200 bg-orange-50 text-orange-800" };
}

/* Plain-language reason derived from data already in the row.
   Backend-provided main_reason arrives with Patch 2. */
function mainReason(row: ScreenerRow): string {
  if (row.risk_flags.length) {
    const first = FLAG_LABELS[row.risk_flags[0]]?.label ?? row.risk_flags[0].replace(/_/g, " ");
    return row.risk_flags.length > 1 ? `${first} +${row.risk_flags.length - 1}` : first;
  }
  if (row.has_recent_news) return "News catalyst in play";
  if ((row.technical_score ?? 0) >= 70) return "Strong technical picture";
  if ((row.overall_score ?? 0) >= 65) return "Broad factor alignment";
  return "Nothing notable";
}

function scoreCell(value: number | null, invert = false) {
  if (value == null) return <span className="text-ink-soft">—</span>;
  const strong = invert ? value > 70 : value >= 70;
  const mid = invert ? value > 40 : value >= 50;
  const cls = strong
    ? invert
      ? "text-red-600"
      : "text-emerald-700"
    : mid
      ? invert
        ? "text-orange-700"
        : "text-ink"
      : "text-ink-muted";
  return <span className={`font-bold tabular ${cls}`}>{value}</span>;
}

function changeChip(value: number | null) {
  if (value == null) return <span className="text-ink-soft">—</span>;
  return (
    <span
      className={`inline-block min-w-[76px] rounded-lg px-2 py-1 text-right text-[14.5px] font-bold tabular ${
        value >= 0 ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-600"
      }`}
    >
      {fmtPct(value)}
    </span>
  );
}

export function ScreenerTable({
  rows,
  sort,
  order,
  onSort,
}: {
  rows: ScreenerRow[];
  sort: string;
  order: "asc" | "desc";
  onSort: (key: string) => void;
}) {
  const { token } = useAuth();
  const { isExpert } = useMode();
  const queryClient = useQueryClient();

  const toggleWatch = useMutation({
    mutationFn: async (row: ScreenerRow) => {
      if (row.in_watchlist) {
        await apiFetch(`/api/watchlist/${row.asset_id}`, token, { method: "DELETE" });
      } else {
        await apiFetch("/api/watchlist", token, {
          method: "POST",
          body: JSON.stringify({ asset_id: row.asset_id }),
        });
      }
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["screener"] }),
  });

  const headers = HEADERS.filter((h) => !h.expert || isExpert);

  return (
    <div className="relative max-h-[72vh] overflow-auto rounded-2xl border border-line bg-surface shadow-card">
      <table className="min-w-full border-separate border-spacing-0">
        <thead>
          <tr>
            {headers.map((header, i) => (
              <th
                key={header.key}
                title={SCORE_EXPLAIN[header.key.replace("_score", "")] ?? undefined}
                onClick={() => header.sortable && onSort(header.key)}
                className={`sticky top-0 z-20 border-b border-line bg-surface-2 px-4 py-3.5 text-[12.5px] font-bold uppercase tracking-wide text-ink-muted ${
                  header.align === "right" ? "text-right" : "text-left"
                } ${header.sortable ? "cursor-pointer select-none hover:text-ink" : ""} ${
                  i === 1 ? "left-0 z-30 md:sticky" : ""
                }`}
              >
                {header.label}
                {sort === header.key && (
                  <span className="ml-1 text-brand">{order === "desc" ? "▾" : "▴"}</span>
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const tier = liqTier(row.liquidity_score);
            return (
              <tr key={row.asset_id} className="group">
                <td className="border-b border-line/70 px-3 py-3.5 group-hover:bg-surface-2">
                  <button
                    onClick={() => toggleWatch.mutate(row)}
                    aria-label={row.in_watchlist ? "Remove from watchlist" : "Add to watchlist"}
                    className={`text-[18px] leading-none ${
                      row.in_watchlist ? "text-amber-500" : "text-line-strong hover:text-amber-500"
                    }`}
                  >
                    ★
                  </button>
                </td>
                <td className="border-b border-line/70 bg-surface px-4 py-3.5 group-hover:bg-surface-2 md:sticky md:left-0 md:z-10">
                  <Link href={`/assets/${row.symbol}`} className="flex items-center gap-3">
                    <CoinIcon symbol={row.symbol} imageUrl={row.image_url} size="md" />
                    <span className="min-w-0">
                      <span className="flex items-center gap-2">
                        <span className="text-[16px] font-bold text-ink group-hover:text-brand-strong">
                          {row.symbol}
                        </span>
                        <AssetClassBadge assetClass={row.asset_class} />
                      </span>
                      <span className="block max-w-[160px] truncate text-[13px] text-ink-muted">
                        {row.name}
                      </span>
                    </span>
                  </Link>
                </td>
                <td className="border-b border-line/70 px-4 py-3.5 text-right text-[15px] font-semibold text-ink tabular group-hover:bg-surface-2">
                  {fmtUsd(row.price, false)}
                </td>
                <td className="border-b border-line/70 px-4 py-3.5 text-right group-hover:bg-surface-2">
                  {changeChip(row.price_change_24h)}
                </td>
                <td className="border-b border-line/70 px-4 py-3.5 text-right group-hover:bg-surface-2">
                  {changeChip(row.price_change_7d)}
                </td>
                <td className="border-b border-line/70 px-4 py-3.5 group-hover:bg-surface-2">
                  <span
                    title={SCORE_EXPLAIN.liquidity}
                    className={`inline-flex cursor-help rounded-lg border px-2 py-0.5 text-[13px] font-semibold ${tier.cls}`}
                  >
                    {tier.label}
                  </span>
                </td>
                <td className="border-b border-line/70 px-4 py-3.5 group-hover:bg-surface-2">
                  <StatusBadge status={row.status} />
                </td>
                <td className="max-w-[220px] border-b border-line/70 px-4 py-3.5 text-[14px] leading-snug text-ink-muted group-hover:bg-surface-2">
                  {mainReason(row)}
                </td>
                {isExpert && (
                  <>
                    <td className="border-b border-line/70 px-4 py-3.5 text-right text-[14.5px] text-ink-muted tabular group-hover:bg-surface-2">
                      {fmtUsd(row.volume_24h)}
                    </td>
                    <td className="border-b border-line/70 px-4 py-3.5 text-right text-[14.5px] text-ink-muted tabular group-hover:bg-surface-2">
                      {fmtUsd(row.market_cap)}
                    </td>
                    <td className="border-b border-line/70 px-4 py-3.5 text-right group-hover:bg-surface-2">
                      {scoreCell(row.technical_score)}
                    </td>
                    <td className="border-b border-line/70 px-4 py-3.5 text-right group-hover:bg-surface-2">
                      {scoreCell(row.overall_score)}
                    </td>
                    <td className="border-b border-line/70 px-4 py-3.5 text-right group-hover:bg-surface-2">
                      {scoreCell(row.risk_score, true)}
                    </td>
                    <td className="border-b border-line/70 px-4 py-3.5 group-hover:bg-surface-2">
                      <RiskFlags flags={row.risk_flags} compact />
                    </td>
                  </>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
