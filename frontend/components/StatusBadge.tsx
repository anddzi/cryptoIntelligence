const STYLES: Record<string, string> = {
  "Potential Setup": "bg-emerald-950 text-emerald-400 border-emerald-800",
  "Needs Confirmation": "bg-sky-950 text-sky-400 border-sky-800",
  Watch: "bg-yellow-950 text-yellow-400 border-yellow-800",
  "High Risk": "bg-orange-950 text-orange-400 border-orange-800",
  Avoid: "bg-red-950 text-red-400 border-red-800",
};

export function StatusBadge({ status }: { status: string | null }) {
  if (!status) return <span className="text-gray-600">—</span>;
  return (
    <span className="inline-flex items-center gap-1">
      <span
        className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${STYLES[status] ?? "border-terminal-border text-gray-400"}`}
      >
        {status}
      </span>
      {status === "Potential Setup" && (
        <span
          className="rounded border border-gray-700 bg-gray-900 px-1 py-0.5 text-[9px] uppercase text-gray-400"
          title="No backtesting exists in MVP v1 — signals are experimental and need validation"
        >
          experimental
        </span>
      )}
    </span>
  );
}
