"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { AlertEventItem, AlertRule } from "@/lib/types";
import { Card, EmptyState, SectionTitle } from "@/components/ui";

type Template = {
  id: string;
  title: string;
  description: string;
  needsAsset: "required" | "optional" | "none";
  build: (symbol: string | null) => {
    alert_type: string;
    asset_symbol: string | null;
    condition: Record<string, unknown> | null;
  };
};

const TEMPLATES: Template[] = [
  {
    id: "reaches_setup",
    title: "Asset reaches Potential Setup",
    description:
      "Tell me when an asset (or any asset) is rated Potential Setup — multiple factors aligned, risk acceptable. Experimental until backtesting exists.",
    needsAsset: "optional",
    build: (symbol) => ({
      alert_type: "potential_setup",
      asset_symbol: symbol,
      condition: null,
    }),
  },
  {
    id: "becomes_high_risk",
    title: "Asset becomes High Risk",
    description:
      "Tell me when an asset's status changes to High Risk — useful for things you hold or watch closely.",
    needsAsset: "optional",
    build: (symbol) => ({
      alert_type: "status_change",
      asset_symbol: symbol,
      condition: { statuses: ["High Risk", "Avoid"], watchlist_only: false },
    }),
  },
  {
    id: "liquidity_risk",
    title: "Liquidity risk appears",
    description:
      "Tell me when liquidity warnings show up — thin volume, stale data, or volume too small for the market cap.",
    needsAsset: "optional",
    build: (symbol) => ({
      alert_type: "liquidity_risk",
      asset_symbol: symbol,
      condition: null,
    }),
  },
  {
    id: "tech_threshold",
    title: "Technical score crosses 75",
    description:
      "Tell me when the 4h technical score reaches 75 or higher. A strong chart is a starting point, never a conclusion.",
    needsAsset: "optional",
    build: (symbol) => ({
      alert_type: "technical_threshold",
      asset_symbol: symbol,
      condition: { min_technical_score: 75, timeframe: "4h" },
    }),
  },
  {
    id: "volume_spike",
    title: "Volume spike detected",
    description:
      "Tell me when 4h volume runs at least 2× its recent average — something is happening, go find out what.",
    needsAsset: "optional",
    build: (symbol) => ({
      alert_type: "volume_spike",
      asset_symbol: symbol,
      condition: { min_spike_ratio: 2.0, timeframe: "4h" },
    }),
  },
  {
    id: "high_impact_news",
    title: "High-impact news",
    description:
      "Tell me about news events with impact 70+ — hacks, listings, regulation, ETF moves. Optionally scoped to one asset.",
    needsAsset: "optional",
    build: (symbol) => ({
      alert_type: "high_impact_news",
      asset_symbol: symbol,
      condition: { min_impact: 70, confirmed_only: false },
    }),
  },
  {
    id: "watchlist_changes",
    title: "Watchlist status changes",
    description:
      "Tell me whenever any asset on my watchlist changes status — in either direction.",
    needsAsset: "none",
    build: () => ({
      alert_type: "status_change",
      asset_symbol: null,
      condition: { statuses: [], watchlist_only: true },
    }),
  },
];

const TYPE_LABELS: Record<string, string> = {
  potential_setup: "Potential Setup reached",
  status_change: "Status change",
  liquidity_risk: "Liquidity risk",
  technical_threshold: "Technical threshold",
  volume_spike: "Volume spike",
  high_impact_news: "High-impact news",
  high_risk_pump: "High-risk pump",
};

function describeCondition(rule: AlertRule): string {
  const c = rule.condition as Record<string, unknown>;
  const parts: string[] = [];
  if (Array.isArray(c.statuses) && c.statuses.length)
    parts.push(`→ ${(c.statuses as string[]).join(" / ")}`);
  if (c.watchlist_only) parts.push("watchlist only");
  if (c.min_technical_score) parts.push(`tech ≥ ${c.min_technical_score}`);
  if (c.min_spike_ratio) parts.push(`volume ≥ ${c.min_spike_ratio}×`);
  if (c.min_impact) parts.push(`impact ≥ ${c.min_impact}`);
  if (c.min_overall_score) parts.push(`score ≥ ${c.min_overall_score}`);
  return parts.join(" · ") || "default conditions";
}

export default function AlertsPage() {
  const { token } = useAuth();
  const queryClient = useQueryClient();
  const [openTemplate, setOpenTemplate] = useState<string | null>(null);
  const [symbol, setSymbol] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const rules = useQuery({
    queryKey: ["alerts"],
    queryFn: () => apiFetch<AlertRule[]>("/api/alerts", token),
    enabled: Boolean(token),
  });
  const events = useQuery({
    queryKey: ["alert-events"],
    queryFn: () => apiFetch<AlertEventItem[]>("/api/alerts/events?limit=50", token),
    enabled: Boolean(token),
    refetchInterval: 60_000,
  });
  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["alerts"] });
    void queryClient.invalidateQueries({ queryKey: ["alert-events"] });
  };

  const create = useMutation({
    mutationFn: (payload: ReturnType<Template["build"]>) =>
      apiFetch("/api/alerts", token, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setOpenTemplate(null);
      setSymbol("");
      setFormError(null);
      invalidate();
    },
    onError: (error) =>
      setFormError(error instanceof ApiError ? error.message : String(error)),
  });

  const toggle = useMutation({
    mutationFn: (rule: AlertRule) =>
      apiFetch(`/api/alerts/${rule.alert_id}`, token, {
        method: "PATCH",
        body: JSON.stringify({ enabled: !rule.enabled }),
      }),
    onSuccess: invalidate,
  });
  const remove = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/api/alerts/${id}`, token, { method: "DELETE" }),
    onSuccess: invalidate,
  });

  const submit = (template: Template) => {
    const trimmed = symbol.trim().toUpperCase();
    create.mutate(template.build(trimmed || null));
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-100">Alerts</h1>
        <p className="mt-1 max-w-2xl text-[15px] text-slate-500">
          Pick a template, optionally scope it to one asset, done. Rules are checked
          every 5 minutes with a cooldown so you're informed, not spammed. Alerts are
          decision support — never trade instructions.
        </p>
      </div>

      <section>
        <SectionTitle eyebrow="create" title="Alert templates" />
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {TEMPLATES.map((template) => {
            const open = openTemplate === template.id;
            return (
              <Card
                key={template.id}
                className={open ? "border-sky-600" : "transition-colors hover:border-slate-600"}
              >
                <h3 className="text-[16px] font-semibold text-slate-100">{template.title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-400">
                  {template.description}
                </p>
                {open ? (
                  <div className="mt-4 space-y-3">
                    {template.needsAsset !== "none" && (
                      <input
                        value={symbol}
                        onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                        placeholder="Asset symbol (empty = any asset)"
                        className="w-full rounded-lg border border-terminal-border bg-terminal-bg px-3 py-2 text-[15px] text-slate-200 placeholder:text-slate-600"
                      />
                    )}
                    {formError && <p className="text-sm text-red-400">{formError}</p>}
                    <div className="flex gap-2">
                      <button
                        onClick={() => submit(template)}
                        disabled={create.isPending}
                        className="rounded-lg bg-sky-500 px-4 py-2 text-[15px] font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-40"
                      >
                        {create.isPending ? "Creating…" : "Create alert"}
                      </button>
                      <button
                        onClick={() => {
                          setOpenTemplate(null);
                          setFormError(null);
                        }}
                        className="rounded-lg px-3 py-2 text-[15px] text-slate-400 hover:text-slate-200"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <button
                    onClick={() => {
                      setOpenTemplate(template.id);
                      setSymbol("");
                      setFormError(null);
                    }}
                    className="mt-4 rounded-lg border border-terminal-border px-4 py-2 text-[15px] font-medium text-sky-300 hover:border-sky-600"
                  >
                    Use template
                  </button>
                )}
              </Card>
            );
          })}
        </div>
      </section>

      <section>
        <SectionTitle eyebrow="active" title="Your rules" />
        {!rules.data?.length ? (
          <EmptyState title="No alert rules yet">
            Pick any template above — the first one takes ten seconds.
          </EmptyState>
        ) : (
          <div className="overflow-hidden rounded-xl border border-terminal-border">
            <table className="min-w-full text-[15px]">
              <thead className="bg-ink-800 text-left text-sm text-slate-400">
                <tr>
                  <th className="px-4 py-3 font-medium">Alert</th>
                  <th className="px-4 py-3 font-medium">Asset</th>
                  <th className="px-4 py-3 font-medium">Condition</th>
                  <th className="px-4 py-3 font-medium">Cooldown</th>
                  <th className="px-4 py-3 font-medium">Last triggered</th>
                  <th className="px-4 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-terminal-border">
                {rules.data.map((rule) => (
                  <tr key={rule.alert_id}>
                    <td className="px-4 py-3 font-medium text-slate-200">
                      {TYPE_LABELS[rule.alert_type] ?? rule.alert_type}
                    </td>
                    <td className="px-4 py-3 text-slate-400">
                      {rule.asset_symbol ?? "any"}
                    </td>
                    <td className="px-4 py-3 text-sm text-slate-500">
                      {describeCondition(rule)}
                    </td>
                    <td className="px-4 py-3 text-slate-400 tabular">
                      {rule.cooldown_minutes} min
                    </td>
                    <td className="px-4 py-3 text-sm text-slate-500 tabular">
                      {rule.last_triggered_at
                        ? new Date(rule.last_triggered_at)
                            .toISOString()
                            .slice(5, 16)
                            .replace("T", " ")
                        : "never"}
                    </td>
                    <td className="px-4 py-3">
                      <span className="flex justify-end gap-2">
                        <button
                          onClick={() => toggle.mutate(rule)}
                          className={`rounded-lg border px-3 py-1 text-sm ${
                            rule.enabled
                              ? "border-emerald-800 text-emerald-300"
                              : "border-terminal-border text-slate-500"
                          }`}
                        >
                          {rule.enabled ? "On" : "Off"}
                        </button>
                        <button
                          onClick={() => remove.mutate(rule.alert_id)}
                          className="rounded-lg border border-terminal-border px-3 py-1 text-sm text-red-400 hover:border-red-800"
                        >
                          Delete
                        </button>
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section>
        <SectionTitle eyebrow="history" title="Triggered alerts" />
        {!events.data?.length ? (
          <EmptyState title="Nothing triggered yet">
            Once a rule fires, its full message appears here and on the dashboard.
          </EmptyState>
        ) : (
          <ul className="space-y-3">
            {events.data.map((event) => (
              <li
                key={event.event_id}
                className={`rounded-xl border p-4 ${
                  event.severity === "warning"
                    ? "border-orange-900/70 bg-orange-950/25"
                    : "border-terminal-border bg-terminal-panel"
                }`}
              >
                <div className="flex justify-between gap-3">
                  <span className="text-[15px] font-semibold text-slate-200">
                    {event.title}
                  </span>
                  <span className="shrink-0 text-sm text-slate-500 tabular">
                    {new Date(event.triggered_at).toISOString().slice(0, 16).replace("T", " ")} UTC
                  </span>
                </div>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-400">{event.message}</p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
