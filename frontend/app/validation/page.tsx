"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { VALIDATION_EXPLAIN } from "@/lib/glossary";
import type { BacktestRunData, ValidationEntry } from "@/lib/types";
import { Card, EmptyState, InfoTip, Pill, SectionTitle } from "@/components/ui";

const VERDICT_TONE: Record<string, "good" | "risk" | "neutral"> = {
  supportive: "good",
  not_supportive: "risk",
  insufficient_data: "neutral",
};

function Window({ stats }: { stats: ValidationEntry["4h"] }) {
  if (!stats) return <span className="text-slate-600">—</span>;
  return (
    <span>
      <span className={stats.win_rate >= 55 ? "text-emerald-300" : "text-slate-300"}>
        {stats.win_rate}%
      </span>{" "}
      <span className="text-slate-500">
        ({stats.avg_return >= 0 ? "+" : ""}
        {stats.avg_return}% avg · n={stats.samples})
      </span>
    </span>
  );
}

export default function ValidationPage() {
  const { token } = useAuth();
  const queryClient = useQueryClient();
  const [status, setStatus] = useState("Potential Setup");
  const [minOverall, setMinOverall] = useState("");
  const [periodDays, setPeriodDays] = useState("90");
  const [formError, setFormError] = useState<string | null>(null);

  const validation = useQuery({
    queryKey: ["validation"],
    queryFn: () => apiFetch<ValidationEntry[]>("/api/backtests/validation", token),
    enabled: Boolean(token),
  });
  const runs = useQuery({
    queryKey: ["backtest-runs"],
    queryFn: () => apiFetch<BacktestRunData[]>("/api/backtests/runs", token),
    enabled: Boolean(token),
  });

  const create = useMutation({
    mutationFn: () => {
      const strategy: Record<string, unknown> = { status };
      if (minOverall) strategy.min_overall_score = Number(minOverall);
      return apiFetch<BacktestRunData>("/api/backtests/runs", token, {
        method: "POST",
        body: JSON.stringify({
          name: `${status}${minOverall ? ` · score ≥ ${minOverall}` : ""} · last ${periodDays}d`,
          strategy,
          period_days: Number(periodDays),
        }),
      });
    },
    onSuccess: () => {
      setFormError(null);
      void queryClient.invalidateQueries({ queryKey: ["backtest-runs"] });
    },
    onError: (error) =>
      setFormError(error instanceof ApiError ? error.message : String(error)),
  });

  const inputCls =
    "mt-1 w-full rounded-lg border border-terminal-border bg-terminal-bg px-2.5 py-2 text-[15px] text-slate-200";

  return (
    <div className="space-y-8">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-100">
          Validation <InfoTip text={VALIDATION_EXPLAIN} />
        </h1>
        <p className="mt-1 max-w-2xl text-[15px] text-slate-500">
          What actually happened after each signal. This is the honesty layer: until a
          signal type has enough validated history, everything stays labeled
          Experimental — and "Strong Setup" stays locked.
        </p>
      </div>

      <section>
        <SectionTitle eyebrow="signal quality" title="Validation by signal type" />
        {!validation.data?.length ? (
          <EmptyState title="No signals recorded yet">
            Signal history starts accumulating automatically as statuses change over
            time. Forward returns fill in as their windows elapse — check back after
            the terminal has run for a while.
          </EmptyState>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-terminal-border">
            <table className="min-w-full text-[15px]">
              <thead className="bg-ink-800 text-left text-sm text-slate-400">
                <tr>
                  <th className="px-4 py-3 font-medium">Signal</th>
                  <th className="px-4 py-3 font-medium">Samples</th>
                  <th className="px-4 py-3 font-medium">Win 4h</th>
                  <th className="px-4 py-3 font-medium">Win 24h</th>
                  <th className="px-4 py-3 font-medium">Win 7d</th>
                  <th className="px-4 py-3 font-medium">FP rate</th>
                  <th className="px-4 py-3 font-medium">Verdict</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-terminal-border">
                {validation.data.map((entry) => (
                  <tr key={entry.signal_type}>
                    <td className="px-4 py-2.5 font-medium text-slate-200">
                      {entry.signal_type.replace("status:", "")}
                    </td>
                    <td className="px-4 py-2.5 tabular">{entry.samples}</td>
                    <td className="px-4 py-2.5"><Window stats={entry["4h"]} /></td>
                    <td className="px-4 py-2.5"><Window stats={entry["24h"]} /></td>
                    <td className="px-4 py-2.5"><Window stats={entry["7d"]} /></td>
                    <td className="px-4 py-2.5 tabular">
                      {entry.false_positive_rate != null ? `${entry.false_positive_rate}%` : "—"}
                    </td>
                    <td className="px-4 py-2.5">
                      <Pill tone={VERDICT_TONE[entry.verdict] ?? "neutral"}>
                        {entry.verdict.replace(/_/g, " ")}
                      </Pill>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section>
        <SectionTitle
          eyebrow="experiment"
          title="Run a backtest"
          hint="Descriptive stats over recorded signals matching your conditions. Windows that haven't elapsed are excluded."
        />
        <Card>
          <div className="grid gap-4 sm:grid-cols-3">
            <label className="block text-sm text-slate-400">
              Status to test
              <select value={status} onChange={(e) => setStatus(e.target.value)} className={inputCls}>
                {["Potential Setup", "Needs Confirmation", "Watch", "High Risk", "Avoid"].map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </label>
            <label className="block text-sm text-slate-400">
              Min combined score (optional)
              <input
                type="number"
                value={minOverall}
                onChange={(e) => setMinOverall(e.target.value)}
                placeholder="e.g. 70"
                className={inputCls}
              />
            </label>
            <label className="block text-sm text-slate-400">
              Period (days)
              <input
                type="number"
                value={periodDays}
                onChange={(e) => setPeriodDays(e.target.value)}
                className={inputCls}
              />
            </label>
          </div>
          <div className="mt-4 flex items-center gap-3">
            <button
              onClick={() => create.mutate()}
              disabled={create.isPending}
              className="rounded-lg bg-sky-500 px-4 py-2 text-[15px] font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-40"
            >
              {create.isPending ? "Running…" : "Run backtest"}
            </button>
            {formError && <span className="text-sm text-red-400">{formError}</span>}
          </div>
        </Card>
      </section>

      <section>
        <SectionTitle eyebrow="history" title="Backtest runs" />
        {!runs.data?.length ? (
          <EmptyState title="No runs yet">Configure and run one above.</EmptyState>
        ) : (
          <ul className="space-y-3">
            {runs.data.map((run) => {
              const day = run.metrics["24h"] as { win_rate: number; avg_return: number; samples: number } | null;
              return (
                <li key={run.run_id} className="rounded-xl border border-terminal-border bg-terminal-panel p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[15px] font-semibold text-slate-200">{run.name}</span>
                    <span className="text-sm text-slate-500 tabular">
                      {new Date(run.created_at).toISOString().slice(0, 16).replace("T", " ")} UTC
                    </span>
                  </div>
                  <p className="mt-1.5 text-sm text-slate-400">
                    {String(run.metrics.signals_matched ?? 0)} of{" "}
                    {String(run.metrics.signals_considered ?? 0)} signals matched
                    {day
                      ? ` · 24h win rate ${day.win_rate}% (avg ${day.avg_return >= 0 ? "+" : ""}${day.avg_return}%, n=${day.samples})`
                      : " · no elapsed 24h windows yet"}
                  </p>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}
