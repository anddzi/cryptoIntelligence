import Link from "next/link";
import type { NewsEvent } from "@/lib/types";

const SENTIMENT: Record<string, string> = {
  bullish: "text-emerald-400",
  bearish: "text-red-400",
  mixed: "text-yellow-400",
  neutral: "text-gray-400",
};

export function NewsEventCard({ event }: { event: NewsEvent }) {
  return (
    <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
      <div className="mb-1 flex flex-wrap items-center gap-2 text-[10px] uppercase tracking-wide">
        <span className="rounded bg-gray-800 px-1.5 py-0.5 text-gray-300">
          {event.event_type?.replace(/_/g, " ") ?? "other"}
        </span>
        {event.is_confirmed ? (
          <span className="rounded bg-emerald-950 px-1.5 py-0.5 text-emerald-400">
            confirmed · {event.sources_count} sources
          </span>
        ) : event.is_rumor ? (
          <span className="rounded bg-orange-950 px-1.5 py-0.5 text-orange-400">rumor only</span>
        ) : (
          <span className="rounded bg-gray-900 px-1.5 py-0.5 text-gray-500">unconfirmed</span>
        )}
        <span className={SENTIMENT[event.sentiment ?? "neutral"]}>{event.sentiment}</span>
        <span className="ml-auto text-gray-500">
          impact {event.impact_score ?? "—"} · conf {event.confidence_score ?? "—"}
        </span>
      </div>
      <p className="text-sm">{event.title}</p>
      <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-gray-500">
        {event.primary_source && <span>{event.primary_source}</span>}
        {event.last_seen_at && (
          <span>{new Date(event.last_seen_at).toISOString().slice(0, 16).replace("T", " ")} UTC</span>
        )}
        <span className="ml-auto flex gap-1">
          {event.affected_assets.map((asset) => (
            <Link
              key={asset.symbol}
              href={`/assets/${asset.symbol}`}
              className="rounded border border-terminal-border px-1.5 py-0.5 text-terminal-accent hover:bg-terminal-bg"
            >
              {asset.symbol}
            </Link>
          ))}
        </span>
      </div>
    </div>
  );
}
