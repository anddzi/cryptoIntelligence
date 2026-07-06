"use client";

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Narrative } from "@/lib/types";
import { Card, EmptyState, Pill, SectionTitle } from "@/components/ui";
import { RegimeCard } from "@/components/RegimeCard";

type MacroEventRow = {
  event_name: string;
  country: string | null;
  event_type: string | null;
  scheduled_time: string | null;
  importance: number | null;
  forecast: number | null;
  actual: number | null;
  sentiment: string | null;
};

export default function GlobalPage() {
  const { token } = useAuth();
  const events = useQuery({
    queryKey: ["macro-events"],
    queryFn: () => apiFetch<MacroEventRow[]>("/api/global/events?limit=30", token),
    enabled: Boolean(token),
  });
  const narratives = useQuery({
    queryKey: ["narratives"],
    queryFn: () => apiFetch<Narrative[]>("/api/social/narratives", token),
    enabled: Boolean(token),
    refetchInterval: 300_000,
  });

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-100">
          Global Intelligence
        </h1>
        <p className="mt-1 max-w-2xl text-[15px] text-slate-500">
          The context layer: market regime, macro events and curated social narratives.
          Everything degrades gracefully — missing providers mean reduced confidence,
          never invented data.
        </p>
      </div>

      <RegimeCard />

      <section>
        <SectionTitle
          eyebrow="macro"
          title="Economic & policy events"
          hint="Populated by an optional macro-calendar provider. Without one, the regime is computed from crypto-internal signals only."
        />
        {!events.data?.length ? (
          <EmptyState title="No macro events yet">
            No economic-calendar provider is configured — this is a valid state. The
            regime engine works from crypto-internal signals meanwhile; adding a
            provider later fills this section and raises regime confidence.
          </EmptyState>
        ) : (
          <div className="overflow-hidden rounded-xl border border-terminal-border">
            <table className="min-w-full text-[15px]">
              <thead className="bg-ink-800 text-left text-sm text-slate-400">
                <tr>
                  <th className="px-4 py-3 font-medium">Event</th>
                  <th className="px-4 py-3 font-medium">When</th>
                  <th className="px-4 py-3 font-medium">Importance</th>
                  <th className="px-4 py-3 font-medium">Forecast</th>
                  <th className="px-4 py-3 font-medium">Actual</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-terminal-border">
                {events.data.map((event, index) => (
                  <tr key={`${event.event_name}-${index}`}>
                    <td className="px-4 py-2.5 text-slate-200">{event.event_name}</td>
                    <td className="px-4 py-2.5 text-slate-400 tabular">
                      {event.scheduled_time
                        ? new Date(event.scheduled_time).toISOString().slice(0, 16).replace("T", " ")
                        : "—"}
                    </td>
                    <td className="px-4 py-2.5">
                      {event.importance ? "★".repeat(event.importance) : "—"}
                    </td>
                    <td className="px-4 py-2.5 text-slate-400 tabular">{event.forecast ?? "—"}</td>
                    <td className="px-4 py-2.5 text-slate-200 tabular">{event.actual ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section>
        <SectionTitle
          eyebrow="social"
          title="Narratives (curated X accounts)"
          hint="Optional module: curated official/founder/journalist accounts only, never firehose. Confirmed requires an official-group account — influencer posts are narrative attention, not fact."
        />
        {!narratives.data?.length ? (
          <EmptyState title="Social module is idle">
            The X/Twitter module is optional. To enable it, add a bearer token under
            Integrations → X — the terminal then tracks a small curated account list.
            Everything else works fine without it.
          </EmptyState>
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            {narratives.data.map((narrative, index) => (
              <Card key={index}>
                <div className="mb-2 flex flex-wrap items-center gap-2">
                  <Pill tone="info">attention {narrative.social_attention_score}</Pill>
                  {narrative.is_confirmed ? (
                    <Pill tone="good">official source</Pill>
                  ) : narrative.is_rumor_only ? (
                    <Pill tone="risk">rumor only</Pill>
                  ) : (
                    <Pill tone="neutral">unconfirmed</Pill>
                  )}
                  <span className="ml-auto text-sm text-slate-500">
                    {narrative.posts_count} post{narrative.posts_count === 1 ? "" : "s"}
                    {narrative.top_source ? ` · @${narrative.top_source}` : ""}
                  </span>
                </div>
                <p className="text-[15px] leading-snug text-slate-200">{narrative.topic}…</p>
                {narrative.affected_assets.length > 0 && (
                  <p className="mt-2 text-sm text-sky-300">
                    {narrative.affected_assets.join(" · ")}
                  </p>
                )}
              </Card>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
