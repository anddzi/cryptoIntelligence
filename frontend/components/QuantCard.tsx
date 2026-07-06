"use client";

import { useQuery } from "@tanstack/react-query";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { QUANT_EXPLAIN } from "@/lib/glossary";
import type { QuantData } from "@/lib/types";
import { Card, InfoTip, Pill, SectionTitle } from "@/components/ui";

function Metric({ label, value, hint }: { label: string; value: React.ReactNode; hint: string }) {
  return (
    <div className="flex items-baseline justify-between gap-2 py-1.5">
      <span className="flex items-center gap-1.5 text-sm text-slate-400">
        {label}
        <InfoTip text={hint} />
      </span>
      <span className="text-[15px] font-medium text-slate-200 tabular">{value}</span>
    </div>
  );
}

export function QuantCard({ symbol }: { symbol: string }) {
  const { token } = useAuth();
  const { data, error } = useQuery({
    queryKey: ["quant", symbol],
    queryFn: () => apiFetch<QuantData>(`/api/quant/${symbol}`, token),
    enabled: Boolean(token),
    retry: (count, err) => !(err instanceof ApiError && err.status === 404) && count < 2,
  });

  if (error instanceof ApiError && error.status === 404) return null;
  if (!data) return null;

  return (
    <Card>
      <SectionTitle eyebrow="phase 11" title="Quant" hint={QUANT_EXPLAIN.quant_score} />
      <div className="mb-2 flex items-center gap-3">
        <span className="text-3xl font-bold tabular">{data.quant_score ?? "—"}</span>
        <span className="text-sm text-slate-500">/100</span>
        {data.anomaly_type && (
          <Pill tone="risk" title={QUANT_EXPLAIN.anomaly}>
            {data.anomaly_type.replace(/_/g, " ")}
          </Pill>
        )}
      </div>
      <div className="divide-y divide-terminal-border/60">
        <Metric
          label="Momentum rank"
          value={data.market_rank ? `#${data.market_rank}` : "—"}
          hint={QUANT_EXPLAIN.momentum}
        />
        <Metric
          label="RS vs BTC (7d)"
          value={
            data.relative_strength_btc != null
              ? `${data.relative_strength_btc >= 0 ? "+" : ""}${data.relative_strength_btc} pp`
              : "—"
          }
          hint={QUANT_EXPLAIN.relative_strength}
        />
        <Metric label="Beta vs BTC" value={data.beta_btc ?? "—"} hint={QUANT_EXPLAIN.beta} />
        <Metric
          label="Overextension"
          value={data.overextension_score ?? "—"}
          hint={QUANT_EXPLAIN.overextension}
        />
      </div>
      <p className="mt-3 text-[12px] text-slate-600">{data.validation_note}</p>
    </Card>
  );
}
