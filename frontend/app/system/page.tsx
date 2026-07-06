"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { JOB_DESCRIPTIONS } from "@/lib/glossary";
import type { DataStatusData, JobRunItem } from "@/lib/types";
import { Card, EmptyState, Pill, SectionTitle } from "@/components/ui";

const ACTIONS: { job: string; label: string }[] = [
  { job: "market_sync", label: "Run Market Sync" },
  { job: "candle_sync", label: "Run Candle Sync" },
  { job: "technical", label: "Run Technical Analysis" },
  { job: "news_sync", label: "Run News Sync" },
  { job: "calculate_scores", label: "Recalculate Scores" },
  { job: "evaluate_alerts", label: "Evaluate Alerts" },
  { job: "calculate_regime", label: "Update Market Regime" },
  { job: "calculate_quant", label: "Run Quant Metrics" },
  { job: "update_signal_returns", label: "Update Signal Returns" },
];

function ago(iso: string | null): string {
  if (!iso) return "never";
  const minutes = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 48) return `${hours} h ago`;
  return `${Math.round(hours / 24)} d ago`;
}

function duration(ms: number | null): string {
  if (ms == null) return "—";
  if (ms < 1000) return `${ms} ms`;
  const s = Math.round(ms / 1000);
  if (s < 90) return `${s} s`;
  return `${Math.round(s / 60)} min`;
}

const SKIP_REASON_LABELS: Record<string, string> = {
  not_listed_on_priority_exchanges: "Not listed on Binance / Coinbase / Kraken",
  pair_no_longer_listed: "Pair was delisted since first resolution",
  unknown: "Older entries without a recorded reason",
};

export default function SystemPage() {
  const { token } = useAuth();
  const queryClient = useQueryClient();
  const [notice, setNotice] = useState<{ tone: "ok" | "warn"; text: string } | null>(null);

  const status = useQuery({
    queryKey: ["data-status"],
    queryFn: () => apiFetch<DataStatusData>("/api/system/data-status", token),
    enabled: Boolean(token),
    refetchInterval: 30_000,
  });
  const jobs = useQuery({
    queryKey: ["system-jobs"],
    queryFn: () => apiFetch<JobRunItem[]>("/api/system/jobs?limit=30", token),
    enabled: Boolean(token),
    refetchInterval: 15_000,
  });

  const run = useMutation({
    mutationFn: (job: string) =>
      apiFetch<{ queued: boolean; job: string }>(`/api/system/jobs/${job}/run`, token, {
        method: "POST",
      }),
    onSuccess: (data) => {
      setNotice({
        tone: "ok",
        text: `Queued "${ACTIONS.find((a) => a.job === data.job)?.label}". Progress appears in the list below within seconds.`,
      });
      setTimeout(() => {
        void queryClient.invalidateQueries({ queryKey: ["system-jobs"] });
        void queryClient.invalidateQueries({ queryKey: ["data-status"] });
      }, 3000);
    },
    onError: (error) =>
      setNotice({
        tone: "warn",
        text: error instanceof ApiError ? error.message : String(error),
      }),
  });

  const d = status.data;

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-100">System</h1>
        <p className="mt-1 max-w-2xl text-[15px] text-slate-500">
          Background jobs keep the terminal fresh on a schedule. You can also run any of
          them right now — no terminal commands needed.
        </p>
      </div>

      <section>
        <SectionTitle
          eyebrow="actions"
          title="Run a job now"
          hint="Each button queues the same task the scheduler runs. A short guard prevents accidental double-clicks."
        />
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {ACTIONS.map((action) => (
            <button
              key={action.job}
              onClick={() => run.mutate(action.job)}
              disabled={run.isPending}
              className="rounded-xl border border-terminal-border bg-terminal-panel p-4 text-left transition-colors hover:border-sky-600 disabled:opacity-50"
            >
              <div className="text-[15px] font-semibold text-slate-100">{action.label}</div>
              <div className="mt-1 text-sm text-slate-500">{JOB_DESCRIPTIONS[action.job]}</div>
            </button>
          ))}
        </div>
        {notice && (
          <p
            className={`mt-3 text-[15px] ${notice.tone === "ok" ? "text-emerald-300" : "text-orange-300"}`}
          >
            {notice.text}
          </p>
        )}
      </section>

      {d && (
        <section className="grid gap-6 lg:grid-cols-2">
          <Card>
            <SectionTitle eyebrow="freshness" title="Last successful runs" />
            <div className="divide-y divide-terminal-border/60 text-[15px]">
              {(
                [
                  ["Market data", d.last_market_sync],
                  ["Candles", d.last_candle_sync],
                  ["Technical analysis", d.last_technical_calculation],
                  ["News", d.last_news_sync],
                  ["Scores", d.last_score_calculation],
                  ["Alerts", d.last_alert_evaluation],
                ] as const
              ).map(([label, iso]) => (
                <div key={label} className="flex justify-between py-2">
                  <span className="text-slate-400">{label}</span>
                  <span className="font-medium text-slate-200">{ago(iso)}</span>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <SectionTitle
              eyebrow="coverage"
              title="Data coverage"
              hint="Skipped pairs are assets that can't get candles from a major exchange — they still receive market data and news, but no technical score."
            />
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-lg bg-ink-800 p-4">
                <div className="text-2xl font-semibold text-slate-100 tabular">{d.tracked_assets}</div>
                <div className="text-sm text-slate-500">tracked assets</div>
              </div>
              <div className="rounded-lg bg-ink-800 p-4">
                <div className="text-2xl font-semibold text-slate-100 tabular">
                  {d.candles_loaded.toLocaleString()}
                </div>
                <div className="text-sm text-slate-500">candles loaded</div>
              </div>
              <div className="rounded-lg bg-ink-800 p-4">
                <div className="text-2xl font-semibold text-slate-100 tabular">{d.skipped_pairs}</div>
                <div className="text-sm text-slate-500">skipped pairs</div>
              </div>
              <div className="rounded-lg bg-ink-800 p-4">
                <div className="text-2xl font-semibold text-slate-100 tabular">
                  {d.stablecoins_excluded_from_setups}
                </div>
                <div className="text-sm text-slate-500">stablecoins (excluded)</div>
              </div>
            </div>
            {Object.keys(d.skip_reasons).length > 0 && (
              <div className="mt-4 space-y-1.5 text-sm text-slate-500">
                {Object.entries(d.skip_reasons).map(([reason, count]) => (
                  <div key={reason} className="flex justify-between gap-3">
                    <span>{SKIP_REASON_LABELS[reason] ?? reason.replace(/_/g, " ")}</span>
                    <span className="tabular">{count}</span>
                  </div>
                ))}
              </div>
            )}
            {d.provider_warnings.length > 0 && (
              <div className="mt-4 space-y-2">
                {d.provider_warnings.map((warning) => (
                  <p key={warning.provider} className="text-sm text-orange-300">
                    ⚠ <span className="font-semibold">{warning.provider}</span>: {warning.error}
                  </p>
                ))}
              </div>
            )}
          </Card>
        </section>
      )}

      <section>
        <SectionTitle eyebrow="history" title="Recent job runs" />
        {!jobs.data?.length ? (
          <EmptyState title="No job history yet">
            Run any job above, or wait for the scheduler — runs are recorded here automatically.
          </EmptyState>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-terminal-border">
            <table className="min-w-full text-[15px]">
              <thead className="bg-ink-800 text-left text-sm text-slate-400">
                <tr>
                  <th className="px-4 py-3 font-medium">Job</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">When</th>
                  <th className="px-4 py-3 font-medium">Duration</th>
                  <th className="px-4 py-3 font-medium">Records</th>
                  <th className="px-4 py-3 font-medium">Provider</th>
                  <th className="px-4 py-3 font-medium">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-terminal-border">
                {jobs.data.map((job, index) => (
                  <tr key={`${job.job_name}-${job.started_at}-${index}`}>
                    <td className="px-4 py-2.5 font-medium text-slate-200">{job.label}</td>
                    <td className="px-4 py-2.5">
                      <Pill tone={job.status === "success" ? "good" : "bad"}>{job.status}</Pill>
                    </td>
                    <td className="px-4 py-2.5 text-slate-400">{ago(job.started_at)}</td>
                    <td className="px-4 py-2.5 text-slate-400 tabular">{duration(job.duration_ms)}</td>
                    <td className="px-4 py-2.5 text-slate-400 tabular">
                      {job.records_processed ?? "—"}
                    </td>
                    <td className="px-4 py-2.5 text-slate-500">{job.provider ?? "—"}</td>
                    <td className="max-w-xs truncate px-4 py-2.5 text-sm text-orange-300/90">
                      {job.error_message ?? ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
