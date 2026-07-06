"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { REGIME_EXPLAIN } from "@/lib/glossary";
import type { RegimeData } from "@/lib/types";
import { Card, SectionTitle } from "@/components/ui";

const TONE: Record<string, string> = {
  risk_on: "border-emerald-700 bg-emerald-950/70 text-emerald-300",
  euphoric: "border-teal-700 bg-teal-950/70 text-teal-300",
  neutral: "border-slate-600 bg-slate-800/70 text-slate-300",
  event_risk: "border-yellow-700 bg-yellow-950/70 text-yellow-300",
  risk_off: "border-orange-700 bg-orange-950/70 text-orange-300",
  panic: "border-red-700 bg-red-950/70 text-red-300",
  unavailable: "border-slate-700 bg-slate-900 text-slate-500",
};

export function RegimePill({ regime }: { regime: string }) {
  return (
    <span
      title={REGIME_EXPLAIN[regime]}
      className={`cursor-help rounded-md border px-2.5 py-1 text-sm font-semibold ${TONE[regime] ?? TONE.neutral}`}
    >
      {regime.replace(/_/g, " ")}
    </span>
  );
}

export function RegimeCard({ compact = false }: { compact?: boolean }) {
  const { token } = useAuth();
  const { data } = useQuery({
    queryKey: ["regime"],
    queryFn: () => apiFetch<RegimeData>("/api/global/regime", token),
    enabled: Boolean(token),
    refetchInterval: 120_000,
  });
  if (!data) return null;

  return (
    <Card>
      <SectionTitle
        eyebrow="context"
        title="Market Regime"
        hint="Computed from BTC/ETH trend, market breadth and volatility — plus macro events when a provider is configured. Missing inputs lower confidence and are named, never guessed."
        right={
          !compact ? null : (
            <Link href="/global" className="text-sm text-sky-400 hover:text-sky-300">
              Global →
            </Link>
          )
        }
      />
      <div className="flex items-center gap-3">
        <RegimePill regime={data.regime} />
        {data.confidence != null && (
          <span className="text-sm text-slate-500">confidence {data.confidence}/100</span>
        )}
      </div>
      <p className="mt-2 text-sm leading-relaxed text-slate-400">
        {REGIME_EXPLAIN[data.regime]}
      </p>
      {!compact && data.explanation.length > 0 && (
        <ul className="mt-3 space-y-1 text-sm text-slate-400">
          {data.explanation.map((line) => (
            <li key={line} className="flex gap-2">
              <span className="text-slate-600">•</span>
              {line}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
