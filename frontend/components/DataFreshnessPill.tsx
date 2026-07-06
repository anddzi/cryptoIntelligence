"use client";

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n, tpl } from "@/lib/i18n";
import type { DataStatusData } from "@/lib/types";

function relative(iso: string | null, t: ReturnType<typeof useI18n>["t"]): string {
  if (!iso) return t.freshness.never;
  const min = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (min < 1) return t.freshness.justNow;
  if (min < 60) return tpl(t.freshness.minAgo, { n: min });
  const h = Math.round(min / 60);
  if (h < 48) return tpl(t.freshness.hAgo, { n: h });
  return tpl(t.freshness.dAgo, { n: Math.round(h / 24) });
}

export function DataFreshnessPill() {
  const { token } = useAuth();
  const { t } = useI18n();
  const { data } = useQuery({
    queryKey: ["data-status"],
    queryFn: () => apiFetch<DataStatusData>("/api/system/data-status", token),
    enabled: Boolean(token),
    refetchInterval: 60_000,
  });
  if (!data) return null;
  const last = data.last_market_sync;
  const stale = !last || Date.now() - new Date(last).getTime() > 2 * 3600_000;
  return (
    <span
      title={t.freshness.label}
      className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-2.5 py-1 text-[13px] text-ink-muted"
    >
      <span className={`h-2 w-2 rounded-full ${stale ? "bg-signal-risk" : "bg-signal-good"}`} />
      {t.topbar.dataFresh} · {relative(last, t)}
    </span>
  );
}
