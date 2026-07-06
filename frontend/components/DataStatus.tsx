"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { DataStatusData } from "@/lib/types";
import { Card, SectionTitle } from "@/components/ui";

function ago(iso: string | null): string {
  if (!iso) return "never";
  const minutes = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 48) return `${hours} h ago`;
  return `${Math.round(hours / 24)} d ago`;
}

function Row({ label, value, warn }: { label: string; value: string; warn?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-3 py-1.5">
      <span className="text-sm text-slate-400">{label}</span>
      <span className={`text-sm font-medium ${warn ? "text-orange-300" : "text-slate-200"}`}>
        {value}
      </span>
    </div>
  );
}

export function DataStatus() {
  const { token } = useAuth();
  const { data } = useQuery({
    queryKey: ["data-status"],
    queryFn: () => apiFetch<DataStatusData>("/api/system/data-status", token),
    enabled: Boolean(token),
    refetchInterval: 60_000,
  });

  if (!data) return null;
  const stale = (iso: string | null) =>
    !iso || Date.now() - new Date(iso).getTime() > 2 * 3600_000;

  return (
    <Card>
      <SectionTitle
        eyebrow="freshness"
        title="Data Status"
        hint="When each background job last succeeded, and how much data the terminal is working with."
        right={
          <Link href="/system" className="text-sm text-sky-400 hover:text-sky-300">
            System →
          </Link>
        }
      />
      <div className="divide-y divide-terminal-border/60">
        <Row label="Market data" value={ago(data.last_market_sync)} warn={stale(data.last_market_sync)} />
        <Row label="Candles" value={ago(data.last_candle_sync)} warn={stale(data.last_candle_sync)} />
        <Row label="News" value={ago(data.last_news_sync)} warn={stale(data.last_news_sync)} />
        <Row label="Scores" value={ago(data.last_score_calculation)} warn={stale(data.last_score_calculation)} />
      </div>
      <div className="mt-4 grid grid-cols-3 gap-3 text-center">
        <div className="rounded-lg bg-ink-800 p-3">
          <div className="text-xl font-semibold text-slate-100 tabular">{data.tracked_assets}</div>
          <div className="text-[11px] uppercase tracking-wide text-slate-500">assets</div>
        </div>
        <div className="rounded-lg bg-ink-800 p-3">
          <div className="text-xl font-semibold text-slate-100 tabular">
            {data.candles_loaded.toLocaleString()}
          </div>
          <div className="text-[11px] uppercase tracking-wide text-slate-500">candles</div>
        </div>
        <div className="rounded-lg bg-ink-800 p-3">
          <div className="text-xl font-semibold text-slate-100 tabular">{data.skipped_pairs}</div>
          <div className="text-[11px] uppercase tracking-wide text-slate-500">skipped pairs</div>
        </div>
      </div>
      {data.provider_warnings.length > 0 && (
        <p className="mt-3 text-sm text-orange-300">
          ⚠ {data.provider_warnings.length} provider warning
          {data.provider_warnings.length > 1 ? "s" : ""} — see System page.
        </p>
      )}
    </Card>
  );
}
