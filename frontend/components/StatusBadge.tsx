"use client";

import { EXPERIMENTAL_EXPLAIN, STATUS_EXPLAIN } from "@/lib/glossary";
import { Pill, type Tone } from "@/components/ui";

const STATUS_TONE: Record<string, Tone> = {
  "Potential Setup": "good",
  "Needs Confirmation": "info",
  Watch: "watch",
  "High Risk": "risk",
  Avoid: "bad",
};

export function StatusBadge({
  status,
  size = "md",
}: {
  status: string | null;
  size?: "md" | "lg";
}) {
  if (!status) return <span className="text-ink-soft">—</span>;
  return (
    <span className="inline-flex items-center gap-1.5">
      <Pill tone={STATUS_TONE[status] ?? "neutral"} title={STATUS_EXPLAIN[status]} dot size={size}>
        {status}
      </Pill>
      {status === "Potential Setup" && (
        <span
          className="cursor-help rounded-md border border-line-strong bg-surface-2 px-1.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-ink-muted"
          title={EXPERIMENTAL_EXPLAIN}
        >
          exp
        </span>
      )}
    </span>
  );
}
