"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtPct, fmtUsd, pctClass } from "@/lib/format";
import type { WatchlistItem } from "@/lib/types";

export default function WatchlistPage() {
  const { token } = useAuth();
  const queryClient = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["watchlist"],
    queryFn: () => apiFetch<WatchlistItem[]>("/api/watchlist", token),
    enabled: Boolean(token),
  });

  const remove = useMutation({
    mutationFn: (assetId: string) =>
      apiFetch(`/api/watchlist/${assetId}`, token, { method: "DELETE" }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["watchlist"] });
      void queryClient.invalidateQueries({ queryKey: ["screener"] });
    },
  });

  if (isLoading) return <p className="text-gray-400">Loading watchlist…</p>;
  if (error) return <p className="text-red-400">{String(error)}</p>;

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold">Watchlist</h1>
      {!data?.length ? (
        <p className="text-sm text-gray-500">
          Empty. Star assets in the <Link href="/screener" className="text-terminal-accent">Screener</Link>.
          Watchlist assets get tier-1 candle coverage (15m/1h/4h/1d).
        </p>
      ) : (
        <ul className="divide-y divide-terminal-border rounded-lg border border-terminal-border">
          {data.map((item) => (
            <li key={item.asset_id} className="flex items-center gap-4 px-4 py-3 text-sm">
              <Link href={`/assets/${item.symbol}`} className="w-40 font-medium hover:text-terminal-accent">
                {item.symbol} <span className="text-gray-500">{item.name}</span>
              </Link>
              <span className="w-28">{fmtUsd(item.price, false)}</span>
              <span className={`w-20 ${pctClass(item.price_change_24h)}`}>
                {fmtPct(item.price_change_24h)}
              </span>
              <span className="flex-1 truncate text-gray-500">{item.note}</span>
              <button
                onClick={() => remove.mutate(item.asset_id)}
                className="text-gray-500 hover:text-red-400"
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
