"use client";

import { EXPERIMENTAL_EXPLAIN, STATUS_EXPLAIN } from "@/lib/glossary";

const STYLES: Record<string, string> = {
  "Potential Setup": "border-emerald-700 bg-emerald-950/80 text-emerald-300",
  "Needs Confirmation": "border-sky-700 bg-sky-950/80 text-sky-300",
  Watch: "border-yellow-700 bg-yellow-950/80 text-yellow-300",
  "High Risk": "border-orange-700 bg-orange-950/80 text-orange-300",
  Avoid: "border-red-700 bg-red-950/80 text-red-300",
};

export function StatusBadge({
  status,
  size = "sm",
}: {
  status: string | null;
  size?: "sm" | "lg";
}) {
  if (!status) return <span className="text-slate-600">—</span>;
  const sizing =
    size === "lg" ? "px-3 py-1 text-sm" : "px-2 py-0.5 text-xs";
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        title={STATUS_EXPLAIN[status]}
        className={`cursor-help rounded-md border font-semibold ${sizing} ${STYLES[status] ?? "border-terminal-border text-slate-400"}`}
      >
        {status}
      </span>
      {status === "Potential Setup" && (
        <span
          className="cursor-help rounded border border-slate-600 bg-slate-800/70 px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-slate-400"
          title={EXPERIMENTAL_EXPLAIN}
        >
          experimental
        </span>
      )}
    </span>
  );
}
