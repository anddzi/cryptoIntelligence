"use client";

import { ASSET_CLASS_EXPLAIN } from "@/lib/glossary";

const LABELS: Record<string, string> = {
  stablecoin: "Stablecoin · excluded from setup scoring",
  wrapped: "Wrapped asset",
  liquid_staking: "Liquid staking token",
  exchange_token: "Exchange token",
  memecoin: "Memecoin",
};

export function AssetClassBadge({ assetClass }: { assetClass: string }) {
  if (assetClass === "crypto" || assetClass === "unknown") return null;
  const tone =
    assetClass === "stablecoin"
      ? "border-violet-700 bg-violet-950/70 text-violet-300"
      : "border-slate-600 bg-slate-800/70 text-slate-300";
  return (
    <span
      title={ASSET_CLASS_EXPLAIN[assetClass]}
      className={`cursor-help rounded-md border px-2 py-0.5 text-xs font-medium ${tone}`}
    >
      {LABELS[assetClass] ?? assetClass}
    </span>
  );
}
