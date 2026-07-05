"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { NewsEvent } from "@/lib/types";
import { NewsEventCard } from "@/components/NewsEventCard";

export default function NewsPage() {
  const { token } = useAuth();
  const [highImpactOnly, setHighImpactOnly] = useState(false);
  const [confirmedOnly, setConfirmedOnly] = useState(false);

  const params = new URLSearchParams({ limit: "50" });
  if (highImpactOnly) params.set("min_impact", "65");
  if (confirmedOnly) params.set("confirmed", "true");

  const { data, isLoading, error } = useQuery({
    queryKey: ["news-events", params.toString()],
    queryFn: () => apiFetch<NewsEvent[]>(`/api/news/events?${params}`, token),
    enabled: Boolean(token),
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-4">
        <h1 className="text-lg font-semibold">News Events</h1>
        <label className="flex items-center gap-2 text-sm text-gray-400">
          <input
            type="checkbox"
            checked={highImpactOnly}
            onChange={(event) => setHighImpactOnly(event.target.checked)}
          />
          High impact only (≥65)
        </label>
        <label className="flex items-center gap-2 text-sm text-gray-400">
          <input
            type="checkbox"
            checked={confirmedOnly}
            onChange={(event) => setConfirmedOnly(event.target.checked)}
          />
          Confirmed only
        </label>
      </div>
      <p className="text-xs text-gray-500">
        Events are clustered from multiple articles. Confirmed = high-credibility source or 2+
        independent sources. Rumors are never presented as facts.
      </p>
      {isLoading ? (
        <p className="text-gray-400">Loading events…</p>
      ) : error ? (
        <p className="text-red-400">{String(error)}</p>
      ) : !data?.length ? (
        <p className="text-sm text-gray-500">
          No events yet — the sync_news job runs every 30 minutes (see LOCAL_SETUP.md to trigger
          it manually).
        </p>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {data.map((event) => (
            <NewsEventCard key={event.event_id} event={event} />
          ))}
        </div>
      )}
    </div>
  );
}
