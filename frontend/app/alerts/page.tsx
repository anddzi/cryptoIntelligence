"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { AlertEventItem, AlertRule } from "@/lib/types";

const TYPES = [
  { value: "potential_setup", label: "Potential Setup reached" },
  { value: "high_impact_news", label: "High impact news" },
  { value: "volume_spike", label: "Volume spike" },
  { value: "high_risk_pump", label: "High Risk Pump warning" },
];

export default function AlertsPage() {
  const { token } = useAuth();
  const queryClient = useQueryClient();
  const [alertType, setAlertType] = useState("potential_setup");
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
    mutationFn: () =>
      apiFetch("/api/alerts", token, {
        method: "POST",
        body: JSON.stringify({
          alert_type: alertType,
          asset_symbol: symbol.trim() || null,
        }),
      }),
    onSuccess: () => {
      setSymbol("");
      setFormError(null);
      invalidate();
    },
    onError: (error) => setFormError(String(error)),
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
    mutationFn: (id: string) => apiFetch(`/api/alerts/${id}`, token, { method: "DELETE" }),
    onSuccess: invalidate,
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="mb-1 text-lg font-semibold">Alerts</h1>
        <p className="text-xs text-gray-500">
          In-app alerts only in MVP v1 (Telegram/Discord/email arrive later). Evaluated every 5
          minutes with per-rule cooldowns. Messages are decision support — never trade
          instructions.
        </p>
      </div>

      <div className="flex flex-wrap items-end gap-3 rounded-lg border border-terminal-border bg-terminal-panel p-4">
        <label className="text-xs text-gray-400">
          Type
          <select
            value={alertType}
            onChange={(event) => setAlertType(event.target.value)}
            className="mt-1 block rounded border border-terminal-border bg-terminal-bg px-2 py-1.5 text-sm"
          >
            {TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
        </label>
        <label className="text-xs text-gray-400">
          Asset (optional — empty = any)
          <input
            value={symbol}
            onChange={(event) => setSymbol(event.target.value.toUpperCase())}
            placeholder="BTC"
            className="mt-1 block w-28 rounded border border-terminal-border bg-terminal-bg px-2 py-1.5 text-sm"
          />
        </label>
        <button
          onClick={() => create.mutate()}
          disabled={create.isPending}
          className="rounded bg-terminal-accent px-3 py-1.5 text-sm font-semibold text-black disabled:opacity-40"
        >
          Create rule
        </button>
        {formError && <span className="text-xs text-red-400">{formError}</span>}
      </div>

      <section className="space-y-2">
        <h2 className="text-sm font-semibold">Rules</h2>
        {!rules.data?.length ? (
          <p className="text-xs text-gray-500">No rules yet.</p>
        ) : (
          <ul className="divide-y divide-terminal-border rounded-lg border border-terminal-border">
            {rules.data.map((rule) => (
              <li key={rule.alert_id} className="flex items-center gap-3 px-4 py-2 text-sm">
                <span className="w-52">{TYPES.find((t) => t.value === rule.alert_type)?.label}</span>
                <span className="w-16 text-gray-400">{rule.asset_symbol ?? "any"}</span>
                <span className="text-xs text-gray-500">
                  cooldown {rule.cooldown_minutes}m
                  {rule.last_triggered_at &&
                    ` · last ${new Date(rule.last_triggered_at).toISOString().slice(5, 16).replace("T", " ")}`}
                </span>
                <span className="ml-auto flex gap-2">
                  <button
                    onClick={() => toggle.mutate(rule)}
                    className={`rounded border border-terminal-border px-2 py-0.5 text-xs ${rule.enabled ? "text-emerald-400" : "text-gray-500"}`}
                  >
                    {rule.enabled ? "enabled" : "disabled"}
                  </button>
                  <button
                    onClick={() => remove.mutate(rule.alert_id)}
                    className="rounded border border-terminal-border px-2 py-0.5 text-xs text-red-400"
                  >
                    delete
                  </button>
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="space-y-2">
        <h2 className="text-sm font-semibold">History</h2>
        {!events.data?.length ? (
          <p className="text-xs text-gray-500">No alert events yet.</p>
        ) : (
          <ul className="space-y-2">
            {events.data.map((event) => (
              <li
                key={event.event_id}
                className={`rounded-lg border p-3 text-sm ${
                  event.severity === "warning"
                    ? "border-orange-900 bg-orange-950/30"
                    : "border-terminal-border bg-terminal-panel"
                }`}
              >
                <div className="flex justify-between text-xs text-gray-500">
                  <span className="font-semibold text-gray-300">{event.title}</span>
                  <span>
                    {new Date(event.triggered_at).toISOString().slice(0, 16).replace("T", " ")} UTC
                  </span>
                </div>
                <p className="mt-1 text-xs text-gray-400">{event.message}</p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
