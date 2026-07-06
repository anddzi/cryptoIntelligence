"use client";

import { FLAG_LABELS } from "@/lib/glossary";
import { InfoTip } from "@/components/ui";

export function RiskFlags({ flags, compact = false }: { flags: string[]; compact?: boolean }) {
  if (!flags.length) return <span className="text-ink-soft">—</span>;
  if (compact && flags.length > 1) {
    const text = flags
      .map((f) => FLAG_LABELS[f]?.label ?? f.replace(/_/g, " "))
      .join(" · ");
    return (
      <span className="inline-flex items-center gap-1.5 rounded-lg border border-orange-200 bg-orange-50 px-2.5 py-0.5 text-[13px] font-semibold text-orange-800">
        {flags.length} warnings
        <InfoTip text={text} />
      </span>
    );
  }
  return (
    <span className="flex flex-wrap gap-1.5">
      {flags.map((flag) => {
        const info = FLAG_LABELS[flag];
        return (
          <span
            key={flag}
            title={info?.explain ?? flag}
            className="cursor-help rounded-lg border border-orange-200 bg-orange-50 px-2 py-0.5 text-[13px] font-semibold text-orange-800"
          >
            {info?.label ?? flag.replace(/_/g, " ")}
          </span>
        );
      })}
    </span>
  );
}
