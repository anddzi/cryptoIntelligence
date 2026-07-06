"use client";

import type { TechnicalData } from "@/lib/types";
import { RiskFlags } from "@/components/RiskFlags";

const STATE_COLOR: Record<string, string> = {
  bullish: "text-emerald-400",
  bearish: "text-red-600",
  sideways: "text-ink-muted",
  strong: "text-emerald-400",
  overbought: "text-orange-700",
  oversold: "text-brand",
  weak: "text-red-600",
  neutral: "text-ink-muted",
  spike: "text-emerald-400",
  above_average: "text-emerald-400",
  below_average: "text-red-600",
  normal: "text-gray-300",
  low: "text-brand",
  high: "text-orange-700",
  extreme: "text-red-600",
  unknown: "text-ink-muted",
};

function State({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="text-[10px] uppercase tracking-wide text-ink-muted">{label}</div>
      <div className={`text-sm font-semibold capitalize ${STATE_COLOR[value] ?? ""}`}>
        {value.replace("_", " ")}
      </div>
    </div>
  );
}

export function TechnicalCard({ data }: { data: TechnicalData }) {
  const scoreColor =
    data.technical_score >= 70
      ? "text-emerald-400"
      : data.technical_score >= 45
        ? "text-yellow-400"
        : "text-red-600";

  return (
    <div className="rounded-lg border border-line bg-surface p-4">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-sm font-semibold">Technical Analysis · {data.timeframe}</h2>
        <div className="text-right">
          <span className={`text-2xl font-bold ${scoreColor}`}>{data.technical_score}</span>
          <span className="text-sm text-ink-muted">/100</span>
        </div>
      </div>

      <div className="mb-4 grid grid-cols-4 gap-3">
        <State label="Trend" value={data.trend} />
        <State label="Momentum" value={data.momentum} />
        <State label="Volatility" value={data.volatility} />
        <State label="Volume" value={data.volume_state} />
      </div>

      <RiskFlagsBlock flags={data.risk_flags} />

      <div className="mb-3 grid grid-cols-3 gap-x-4 gap-y-1 text-xs text-ink-muted">
        <Ind label="RSI 14" value={data.indicators.rsi_14} digits={0} />
        <Ind label="MACD hist" value={data.indicators.macd_histogram} digits={4} />
        <Ind label="ATR %" value={data.indicators.atr_pct} digits={2} />
        <Ind label="EMA 20" value={data.indicators.ema_20} digits={2} />
        <Ind label="EMA 50" value={data.indicators.ema_50} digits={2} />
        <Ind label="EMA 200" value={data.indicators.ema_200} digits={2} />
        <Ind label="Vol/MA20" value={data.indicators.volume_spike_ratio} digits={2} />
      </div>

      <div className="space-y-1">
        <h3 className="text-[10px] uppercase tracking-wide text-ink-muted">Why this score</h3>
        <ul className="list-inside list-disc text-xs text-gray-300">
          {data.explanation.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
        {data.penalties.length > 0 && (
          <>
            <h3 className="pt-2 text-[10px] uppercase tracking-wide text-ink-muted">Penalties</h3>
            <ul className="list-inside list-disc text-xs text-red-600">
              {data.penalties.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </>
        )}
      </div>
    </div>
  );
}

function RiskFlagsBlock({ flags }: { flags: string[] }) {
  if (!flags.length) return null;
  return (
    <div className="mb-3">
      <RiskFlags flags={flags} />
    </div>
  );
}

function Ind({
  label,
  value,
  digits,
}: {
  label: string;
  value: number | null | undefined;
  digits: number;
}) {
  return (
    <span>
      {label}: <span className="text-gray-200">{value != null ? value.toFixed(digits) : "—"}</span>
    </span>
  );
}
