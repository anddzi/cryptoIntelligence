"use client";

import type { ScoreData } from "@/lib/types";
import { StatusBadge } from "@/components/StatusBadge";

function Bar({ label, value, danger }: { label: string; value: number | null; danger?: boolean }) {
  return (
    <div>
      <div className="flex justify-between text-[11px] text-gray-400">
        <span>{label}</span>
        <span className={danger ? "text-orange-400" : ""}>{value ?? "—"}</span>
      </div>
      <div className="mt-0.5 h-1.5 rounded bg-terminal-bg">
        {value != null && (
          <div
            className={`h-1.5 rounded ${danger ? "bg-orange-500" : "bg-terminal-accent"}`}
            style={{ width: `${value}%` }}
          />
        )}
      </div>
    </div>
  );
}

export function ScoreCard({ data }: { data: ScoreData }) {
  const caps = data.explanation.caps_applied ?? [];
  return (
    <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-sm font-semibold">Combined Score</h3>
        <StatusBadge status={data.status} />
      </div>
      <div className="mb-3 flex items-baseline gap-2">
        <span className="text-3xl font-bold">{data.overall_score ?? "—"}</span>
        <span className="text-sm text-gray-500">/100 · confidence {data.confidence_score}</span>
      </div>
      {data.main_reason && <p className="mb-3 text-xs text-gray-400">{data.main_reason}</p>}

      <div className="mb-3 space-y-2">
        <Bar label="Technical" value={data.technical_score} />
        <Bar label="News" value={data.news_score} />
        <Bar label="Fundamental" value={data.fundamental_score} />
        <Bar label="Liquidity" value={data.liquidity_score} />
        <Bar label="Risk (higher = worse)" value={data.risk_score} danger />
      </div>

      <p className="mb-2 text-[10px] text-gray-500">
        Components used: {data.components_included.join(", ")} — weights renormalize over what
        is available; missing data is never invented.
      </p>

      {data.required_confirmation.length > 0 && (
        <div className="mb-2">
          <h4 className="text-[10px] uppercase tracking-wide text-gray-500">
            Required confirmation
          </h4>
          <ul className="list-inside list-disc text-xs text-gray-300">
            {data.required_confirmation.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}

      {caps.length > 0 && (
        <div className="mb-2">
          <h4 className="text-[10px] uppercase tracking-wide text-orange-400">
            Hard caps applied (non-overridable)
          </h4>
          <ul className="list-inside list-disc text-xs text-orange-300">
            {caps.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}

      {data.explanation.validation_note && (
        <p className="text-[10px] text-gray-600">{String(data.explanation.validation_note)}</p>
      )}
    </div>
  );
}
