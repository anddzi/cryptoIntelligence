"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { AiUsage, DeepAnalysisResponse } from "@/lib/types";
import { StatusBadge } from "@/components/StatusBadge";

function List({ title, items, color }: { title: string; items: string[]; color?: string }) {
  if (!items.length) return null;
  return (
    <div>
      <h4 className="text-[10px] uppercase tracking-wide text-gray-500">{title}</h4>
      <ul className={`list-inside list-disc text-xs ${color ?? "text-gray-300"}`}>
        {items.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
    </div>
  );
}

export function DeepAnalysisCard({ symbol }: { symbol: string }) {
  const { token } = useAuth();
  const [result, setResult] = useState<DeepAnalysisResponse | null>(null);

  const usage = useQuery({
    queryKey: ["ai-usage"],
    queryFn: () => apiFetch<AiUsage>("/api/ai/usage", token),
    enabled: Boolean(token),
  });

  const run = useMutation({
    mutationFn: (forceRefresh: boolean) =>
      apiFetch<DeepAnalysisResponse>("/api/ai/deep-analysis", token, {
        method: "POST",
        body: JSON.stringify({ symbol, force_refresh: forceRefresh }),
      }),
    onSuccess: (data) => {
      setResult(data);
      void usage.refetch();
    },
  });

  const errorMessage =
    run.error instanceof ApiError ? run.error.message : run.error ? String(run.error) : null;
  const output = result?.output;

  return (
    <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
      <div className="mb-2 flex items-center justify-between">
        <h3 className="text-sm font-semibold">Deep Analysis (AI)</h3>
        {usage.data && (
          <span className="text-[10px] text-gray-500">
            {usage.data.calls_this_hour}/{usage.data.hourly_cap} this hour · $
            {usage.data.remaining_budget_usd.toFixed(2)} budget left
          </span>
        )}
      </div>
      <p className="mb-3 text-xs text-gray-500">
        Manual, budget-capped analysis over prepared summaries. It explains risk — it can
        never override deterministic liquidity caps. Not financial advice.
      </p>

      <div className="mb-3 flex gap-2">
        <button
          onClick={() => run.mutate(false)}
          disabled={run.isPending || !usage.data?.deep_analysis_enabled}
          className="rounded bg-terminal-accent px-3 py-1.5 text-xs font-semibold text-black disabled:opacity-40"
        >
          {run.isPending ? "Analyzing…" : "Run Deep Analysis"}
        </button>
        {result && (
          <button
            onClick={() => run.mutate(true)}
            disabled={run.isPending}
            className="rounded border border-terminal-border px-3 py-1.5 text-xs text-gray-300 disabled:opacity-40"
          >
            Force refresh
          </button>
        )}
      </div>

      {errorMessage && <p className="mb-2 text-xs text-red-400">{errorMessage}</p>}

      {output && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={output.status} />
            <span className="text-xs text-gray-400">confidence {output.confidence}</span>
            {result?.cached && (
              <span className="rounded bg-gray-800 px-1.5 py-0.5 text-[10px] text-gray-400">
                cached
              </span>
            )}
            {output._meta?.status_clamped && (
              <span
                className="rounded bg-orange-950 px-1.5 py-0.5 text-[10px] text-orange-400"
                title={`AI proposed "${output._meta.ai_proposed_status}" — clamped to the deterministic cap "${output._meta.deterministic_status}"`}
              >
                status clamped by hard caps
              </span>
            )}
          </div>
          <p className="text-xs text-gray-200">{output.summary}</p>
          <div className="grid gap-3 md:grid-cols-2">
            <List title="Bullish factors" items={output.bullish_factors} color="text-emerald-300" />
            <List title="Bearish factors" items={output.bearish_factors} color="text-red-300" />
            <List title="Risk factors" items={output.risk_factors} color="text-orange-300" />
            <List title="What to watch" items={output.what_to_watch} />
            <List title="Invalidation conditions" items={output.invalidation_conditions} />
            <List title="Missing data" items={output.missing_data} color="text-gray-500" />
          </div>
          <p className="text-[10px] text-gray-600">
            {output.decision_support_note} · model {output._meta?.model} ·{" "}
            {result?.token_usage.input_tokens ?? 0}/{result?.token_usage.output_tokens ?? 0} tokens
          </p>
        </div>
      )}
    </div>
  );
}
