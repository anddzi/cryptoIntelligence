"use client";

import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { ScreenerResponse } from "@/lib/types";
import { ScreenerTable } from "@/components/ScreenerTable";

const PAGE_SIZE = 50;

export default function ScreenerPage() {
  const { token } = useAuth();
  const [search, setSearch] = useState("");
  const [minVolume, setMinVolume] = useState("");
  const [minMcap, setMinMcap] = useState("");
  const [excludeLowLiq, setExcludeLowLiq] = useState(false);
  const [sort, setSort] = useState("market_cap");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(0);

  const params = new URLSearchParams({
    limit: String(PAGE_SIZE),
    offset: String(page * PAGE_SIZE),
    sort,
    order,
  });
  if (search) params.set("search", search);
  if (minVolume) params.set("min_volume", minVolume);
  if (minMcap) params.set("min_market_cap", minMcap);
  if (excludeLowLiq) params.set("exclude_low_liquidity", "true");

  const { data, isFetching, error } = useQuery({
    queryKey: ["screener", params.toString()],
    queryFn: () => apiFetch<ScreenerResponse>(`/api/market/screener?${params}`, token),
    enabled: Boolean(token),
    placeholderData: keepPreviousData,
  });

  const onSort = (key: string) => {
    if (key === sort) setOrder(order === "desc" ? "asc" : "desc");
    else {
      setSort(key);
      setOrder("desc");
    }
    setPage(0);
  };

  const total = data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <input
          value={search}
          onChange={(event) => { setSearch(event.target.value); setPage(0); }}
          placeholder="Search symbol / name"
          className="rounded border border-terminal-border bg-terminal-panel px-3 py-1.5 text-sm outline-none focus:border-terminal-accent"
        />
        <input
          value={minVolume}
          onChange={(event) => { setMinVolume(event.target.value.replace(/\D/g, "")); setPage(0); }}
          placeholder="Min volume 24h (USD)"
          className="w-44 rounded border border-terminal-border bg-terminal-panel px-3 py-1.5 text-sm outline-none focus:border-terminal-accent"
        />
        <input
          value={minMcap}
          onChange={(event) => { setMinMcap(event.target.value.replace(/\D/g, "")); setPage(0); }}
          placeholder="Min market cap (USD)"
          className="w-44 rounded border border-terminal-border bg-terminal-panel px-3 py-1.5 text-sm outline-none focus:border-terminal-accent"
        />
        <label className="flex items-center gap-2 text-sm text-gray-400">
          <input
            type="checkbox"
            checked={excludeLowLiq}
            onChange={(event) => { setExcludeLowLiq(event.target.checked); setPage(0); }}
          />
          Exclude low liquidity
        </label>
        {isFetching && <span className="text-xs text-gray-500">updating…</span>}
      </div>

      {error ? (
        <p className="text-red-400">{String(error)}</p>
      ) : (
        <ScreenerTable rows={data?.rows ?? []} sort={sort} order={order} onSort={onSort} />
      )}

      <div className="flex items-center gap-3 text-sm text-gray-400">
        <button
          disabled={page === 0}
          onClick={() => setPage((value) => value - 1)}
          className="rounded border border-terminal-border px-3 py-1 disabled:opacity-40"
        >
          Prev
        </button>
        <span>
          Page {page + 1} / {pages} · {total} assets
        </span>
        <button
          disabled={page + 1 >= pages}
          onClick={() => setPage((value) => value + 1)}
          className="rounded border border-terminal-border px-3 py-1 disabled:opacity-40"
        >
          Next
        </button>
      </div>
    </div>
  );
}
