"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { REGIME_EXPLAIN } from "@/lib/glossary";
import type { RegimeData } from "@/lib/types";
import { Card, SectionTitle } from "@/components/ui";

const TONE: Record<string, string> = {
  risk_on: "border-emerald-200 bg-emerald-50 text-emerald-800",
  euphoric: "border-teal-200 bg-teal-50 text-teal-800",
  neutral: "border-line-strong bg-surface-2 text-ink-muted",
  event_risk: "border-amber-200 bg-amber-50 text-amber-800",
  risk_off: "border-orange-200 bg-orange-50 text-orange-800",
  panic: "border-red-200 bg-red-50 text-red-700",
  unavailable: "border-line bg-surface-2 text-ink-soft",
};

export function RegimePill({ regime }: { regime: string }) {
  return (
    <span
      title={REGIME_EXPLAIN[regime]}
      className={`cursor-help rounded-lg border px-3 py-1 text-[14px] font-bold ${TONE[regime] ?? TONE.neutral}`}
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
            <Link href="/global" className="text-sm text-brand hover:text-brand-strong">
              Global →
            </Link>
          )
        }
      />
      <div className="flex items-center gap-3">
        <RegimePill regime={data.regime} />
        {data.confidence != null && (
          <span className="text-sm text-ink-muted">confidence {data.confidence}/100</span>
        )}
      </div>
      <p className="mt-2 text-sm leading-relaxed text-ink-muted">
        {REGIME_EXPLAIN[data.regime]}
      </p>
      {!compact && data.explanation.length > 0 && (
        <ul className="mt-3 space-y-1 text-sm text-ink-muted">
          {data.explanation.map((line) => (
            <li key={line} className="flex gap-2">
              <span className="text-ink-soft">•</span>
              {line}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
