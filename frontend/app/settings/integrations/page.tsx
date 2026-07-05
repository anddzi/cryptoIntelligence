"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Integration } from "@/lib/types";

const STATUS_COLOR: Record<string, string> = {
  connected: "text-emerald-400",
  missing_key: "text-yellow-400",
  disabled: "text-gray-500",
  error: "text-red-400",
  rate_limited: "text-orange-400",
  degraded: "text-orange-400",
  not_configured: "text-gray-400",
};

function IntegrationCard({ integration }: { integration: Integration }) {
  const { token } = useAuth();
  const queryClient = useQueryClient();
  const [values, setValues] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);
  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ["integrations"] });

  const saveKey = useMutation({
    mutationFn: () => {
      const body =
        integration.secret_fields.length === 1
          ? { key: values[integration.secret_fields[0]] ?? "" }
          : { values };
      return apiFetch(`/api/integrations/${integration.provider}/key`, token, {
        method: "POST",
        body: JSON.stringify(body),
      });
    },
    onSuccess: () => { setValues({}); setMessage("Key saved."); invalidate(); },
    onError: (err) => setMessage(String(err)),
  });

  const deleteKey = useMutation({
    mutationFn: () =>
      apiFetch(`/api/integrations/${integration.provider}/key`, token, { method: "DELETE" }),
    onSuccess: () => { setMessage("Key deleted."); invalidate(); },
  });

  const toggle = useMutation({
    mutationFn: () =>
      apiFetch(`/api/integrations/${integration.provider}`, token, {
        method: "PATCH",
        body: JSON.stringify({ enabled: !integration.enabled }),
      }),
    onSuccess: invalidate,
  });

  const test = useMutation({
    mutationFn: () =>
      apiFetch<{ ok: boolean; message: string }>(
        `/api/integrations/${integration.provider}/test`, token, { method: "POST" },
      ),
    onSuccess: (result) => { setMessage(result.message); invalidate(); },
    onError: (err) => setMessage(String(err)),
  });

  return (
    <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
      <div className="flex items-center justify-between">
        <div>
          <span className="font-semibold">{integration.display_name}</span>
          {integration.required_for_mvp && (
            <span className="ml-2 rounded bg-sky-950 px-1.5 py-0.5 text-[10px] uppercase text-sky-400">
              required
            </span>
          )}
          {integration.deferred && (
            <span className="ml-2 rounded bg-gray-800 px-1.5 py-0.5 text-[10px] uppercase text-gray-400">
              later phase
            </span>
          )}
        </div>
        <span className={`text-xs font-medium ${STATUS_COLOR[integration.status] ?? ""}`}>
          {integration.status}
        </span>
      </div>
      <p className="mt-1 text-xs text-gray-500">{integration.why_needed}</p>

      {integration.has_key && (
        <p className="mt-2 text-xs text-gray-400">
          Stored key: <code>{integration.masked_key}</code> (full key is never shown again)
        </p>
      )}
      {integration.last_error && (
        <p className="mt-1 text-xs text-red-400">Last error: {integration.last_error}</p>
      )}
      {integration.last_successful_sync && (
        <p className="mt-1 text-xs text-gray-500">
          Last sync: {integration.last_successful_sync}
        </p>
      )}

      {integration.secret_fields.length > 0 && (
        <div className="mt-3 space-y-2">
          {integration.secret_fields.map((field) => (
            <input
              key={field}
              type="password"
              placeholder={field}
              value={values[field] ?? ""}
              onChange={(event) =>
                setValues((current) => ({ ...current, [field]: event.target.value }))
              }
              className="w-full rounded border border-terminal-border bg-terminal-bg px-2 py-1.5 text-xs outline-none focus:border-terminal-accent"
            />
          ))}
        </div>
      )}

      <div className="mt-3 flex flex-wrap gap-2 text-xs">
        {integration.secret_fields.length > 0 && (
          <button
            onClick={() => saveKey.mutate()}
            disabled={integration.secret_fields.some((field) => !(values[field] ?? "").trim())}
            className="rounded bg-terminal-accent px-2 py-1 font-semibold text-black disabled:opacity-40"
          >
            {integration.has_key ? "Replace key" : "Save key"}
          </button>
        )}
        {integration.has_key && (
          <button
            onClick={() => deleteKey.mutate()}
            className="rounded border border-terminal-border px-2 py-1 text-red-400"
          >
            Delete key
          </button>
        )}
        <button
          onClick={() => test.mutate()}
          className="rounded border border-terminal-border px-2 py-1 text-gray-300"
        >
          {test.isPending ? "Testing…" : "Test"}
        </button>
        <button
          onClick={() => toggle.mutate()}
          className="rounded border border-terminal-border px-2 py-1 text-gray-300"
        >
          {integration.enabled ? "Disable" : "Enable"}
        </button>
      </div>
      {message && <p className="mt-2 text-xs text-gray-400">{message}</p>}
    </div>
  );
}

export default function IntegrationsPage() {
  const { token } = useAuth();
  const { data, isLoading, error } = useQuery({
    queryKey: ["integrations"],
    queryFn: () => apiFetch<Integration[]>("/api/integrations", token),
    enabled: Boolean(token),
  });

  if (isLoading) return <p className="text-gray-400">Loading integrations…</p>;
  if (error) return <p className="text-red-400">{String(error)}</p>;

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold">Integrations</h1>
      <p className="text-sm text-gray-500">
        Keys are encrypted server-side and shown only as a masked suffix after saving.
        Optional providers degrade gracefully when missing.
      </p>
      <div className="grid gap-4 md:grid-cols-2">
        {data?.map((integration) => (
          <IntegrationCard key={integration.provider} integration={integration} />
        ))}
      </div>
    </div>
  );
}
