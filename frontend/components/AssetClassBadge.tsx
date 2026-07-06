"use client";

import { ASSET_CLASS_EXPLAIN } from "@/lib/glossary";

const LABELS: Record<string, string> = {
  stablecoin: "Stablecoin",
  wrapped: "Wrapped",
  liquid_staking: "Liquid staking",
  exchange_token: "Exchange token",
  memecoin: "Memecoin",
};

export function AssetClassBadge({ assetClass }: { assetClass: string }) {
  if (assetClass === "crypto" || assetClass === "unknown") return null;
  const tone =
    assetClass === "stablecoin"
      ? "border-violet-200 bg-violet-50 text-violet-800"
      : "border-line-strong bg-surface-2 text-ink-muted";
  return (
    <span
      title={ASSET_CLASS_EXPLAIN[assetClass]}
      className={`cursor-help rounded-lg border px-2 py-0.5 text-[12.5px] font-semibold ${tone}`}
    >
      {LABELS[assetClass] ?? assetClass}
    </span>
  );
}
