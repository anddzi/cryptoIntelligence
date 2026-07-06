"use client";

import { FLAG_LABELS } from "@/lib/glossary";

export function RiskFlags({ flags }: { flags: string[] }) {
  if (!flags.length) return <span className="text-slate-600">—</span>;
  return (
    <span className="flex flex-wrap gap-1">
      {flags.map((flag) => {
        const info = FLAG_LABELS[flag];
        return (
          <span
            key={flag}
            title={info?.explain ?? flag}
            className="cursor-help rounded border border-orange-800 bg-orange-950/60 px-1.5 py-0.5 text-[11px] font-medium text-orange-300"
          >
            {info?.label ?? flag.replace(/_/g, " ")}
          </span>
        );
      })}
    </span>
  );
}
