import Link from "next/link";
import { WHY_IT_MATTERS } from "@/lib/glossary";
import type { NewsEvent } from "@/lib/types";
import { Pill } from "@/components/ui";

const SENTIMENT_TONE: Record<string, "good" | "bad" | "watch" | "neutral"> = {
  bullish: "good",
  bearish: "bad",
  mixed: "watch",
  neutral: "neutral",
};

function stamp(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toISOString().slice(0, 16).replace("T", " ") + " UTC";
}

export function NewsEventCard({ event }: { event: NewsEvent }) {
  const why = WHY_IT_MATTERS[event.event_type ?? "other"];
  return (
    <article className="rounded-xl border border-line bg-surface p-5">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <Pill tone="neutral">{(event.event_type ?? "other").replace(/_/g, " ")}</Pill>
        {event.is_confirmed ? (
          <Pill tone="good" title={`${event.sources_count} independent source(s)`}>
            confirmed · {event.sources_count} src
          </Pill>
        ) : event.is_rumor ? (
          <Pill tone="risk" title="Rumor markers detected and no confirmation — treat as attention, not fact.">
            rumor only
          </Pill>
        ) : (
          <Pill tone="neutral">unconfirmed</Pill>
        )}
        {event.sentiment && (
          <Pill tone={SENTIMENT_TONE[event.sentiment] ?? "neutral"}>{event.sentiment}</Pill>
        )}
        <span className="ml-auto text-sm text-ink-muted tabular">
          impact <span className="font-semibold text-ink">{event.impact_score ?? "—"}</span>
          {" · "}conf <span className="font-semibold text-ink">{event.confidence_score ?? "—"}</span>
        </span>
      </div>

      <p className="text-[16px] font-medium leading-snug text-ink">{event.title}</p>

      {why && (
        <p className="mt-2 text-sm leading-relaxed text-ink-muted">
          <span className="font-semibold text-ink-muted">Why it matters: </span>
          {why}
        </p>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-sm text-ink-muted">
        {event.primary_source && <span>{event.primary_source}</span>}
        <span title={`First seen ${stamp(event.first_seen_at)}`}>
          updated {stamp(event.last_seen_at)}
        </span>
        <span className="ml-auto flex gap-1.5">
          {event.affected_assets.map((asset) => (
            <Link
              key={asset.symbol}
              href={`/assets/${asset.symbol}`}
              title={asset.reason ?? undefined}
              className="rounded-md border border-line px-2 py-0.5 font-medium text-brand-strong hover:bg-surface-2"
            >
              {asset.symbol}
            </Link>
          ))}
        </span>
      </div>
    </article>
  );
}
