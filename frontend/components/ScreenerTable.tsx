"use client";

import Link from "next/link";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtPct, fmtUsd, pctClass } from "@/lib/format";
import type { ScreenerRow } from "@/lib/types";
import { RiskFlags } from "@/components/RiskFlags";
import { StatusBadge } from "@/components/StatusBadge";

const HEADERS: { key: string; label: string; sortable?: boolean }[] = [
  { key: "star", label: "" },
  { key: "symbol", label: "Asset", sortable: true },
  { key: "price", label: "Price", sortable: true },
  { key: "price_change_1h", label: "1h %", sortable: true },
  { key: "price_change_24h", label: "24h %", sortable: true },
  { key: "price_change_7d", label: "7d %", sortable: true },
  { key: "volume_24h", label: "Volume 24h", sortable: true },
  { key: "market_cap", label: "Market Cap", sortable: true },
  { key: "tech", label: "Tech" },
  { key: "overall", label: "Score" },
  { key: "flags", label: "Risk" },
  { key: "status", label: "Status" },
];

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
  const queryClient = useQueryClient();

  const toggleWatch = useMutation({
    mutationFn: async (row: ScreenerRow) => {
      if (row.in_watchlist) {
        await apiFetch(`/api/watchlist/${row.asset_id}`, token, { method: "DELETE" });
      } else {
        await apiFetch("/api/watchlist", token, {
          method: "POST",
          body: JSON.stringify({ symbol: row.symbol }),
        });
      }
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["screener"] });
      void queryClient.invalidateQueries({ queryKey: ["watchlist"] });
    },
  });

  return (
    <div className="overflow-x-auto rounded-lg border border-terminal-border">
      <table className="min-w-full text-sm">
        <thead className="bg-terminal-panel text-left text-xs uppercase tracking-wide text-gray-500">
          <tr>
            {HEADERS.map((header) => (
              <th
                key={header.key}
                className={`px-3 py-2 ${header.sortable ? "cursor-pointer select-none hover:text-white" : ""}`}
                onClick={header.sortable ? () => onSort(header.key) : undefined}
              >
                {header.label}
                {sort === header.key && (order === "desc" ? " ↓" : " ↑")}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-terminal-border">
          {rows.map((row) => (
            <tr key={row.asset_id} className="hover:bg-terminal-panel/60">
              <td className="px-3 py-2">
                <button
                  onClick={() => toggleWatch.mutate(row)}
                  title={row.in_watchlist ? "Remove from watchlist" : "Add to watchlist"}
                  className={row.in_watchlist ? "text-yellow-400" : "text-gray-600 hover:text-yellow-400"}
                >
                  ★
                </button>
              </td>
              <td className="px-3 py-2">
                <Link href={`/assets/${row.symbol}`} className="font-medium hover:text-terminal-accent">
                  {row.symbol}
                </Link>{" "}
                <span className="text-gray-500">{row.name}</span>
              </td>
              <td className="px-3 py-2">{fmtUsd(row.price, false)}</td>
              <td className={`px-3 py-2 ${pctClass(row.price_change_1h)}`}>{fmtPct(row.price_change_1h)}</td>
              <td className={`px-3 py-2 ${pctClass(row.price_change_24h)}`}>{fmtPct(row.price_change_24h)}</td>
              <td className={`px-3 py-2 ${pctClass(row.price_change_7d)}`}>{fmtPct(row.price_change_7d)}</td>
              <td className="px-3 py-2">{fmtUsd(row.volume_24h)}</td>
              <td className="px-3 py-2">{fmtUsd(row.market_cap)}</td>
              <td className="px-3 py-2">
                {row.technical_score != null ? (
                  <span
                    className={
                      row.technical_score >= 70
                        ? "text-emerald-400"
                        : row.technical_score >= 45
                          ? "text-yellow-400"
                          : "text-red-400"
                    }
                  >
                    {row.technical_score}
                  </span>
                ) : (
                  <span className="text-gray-600">—</span>
                )}
              </td>
              <td className="px-3 py-2 font-semibold">
                {row.overall_score ?? <span className="font-normal text-gray-600">—</span>}
              </td>
              <td className="px-3 py-2"><RiskFlags flags={row.risk_flags} /></td>
              <td className="px-3 py-2"><StatusBadge status={row.status} /></td>
            </tr>
          ))}
          {rows.length === 0 && (
            <tr>
              <td colSpan={HEADERS.length} className="px-3 py-8 text-center text-gray-500">
                No assets match. If the database is empty, run the market sync job first.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
