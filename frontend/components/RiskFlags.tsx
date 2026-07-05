const LABELS: Record<string, string> = {
  low_liquidity: "Low Liquidity",
  low_volume_mcap_ratio: "Thin Volume/MCap",
  volume_data_stale: "Stale Data",
  volume_unknown: "Volume Unknown",
  price_extended: "Extended",
  rsi_overbought: "RSI Overbought",
  weak_volume: "Weak Volume",
  high_volatility: "High Volatility",
  insufficient_data: "Insufficient Data",
};

export function RiskFlags({ flags }: { flags: string[] }) {
  if (!flags.length) return null;
  return (
    <span className="flex flex-wrap gap-1">
      {flags.map((flag) => (
        <span
          key={flag}
          className="rounded bg-red-950 px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-red-400"
          title="Informational liquidity flag — hard status caps arrive with the Scoring Engine"
        >
          {LABELS[flag] ?? flag}
        </span>
      ))}
    </span>
  );
}
