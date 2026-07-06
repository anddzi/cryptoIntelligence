"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { QUANT_EXPLAIN } from "@/lib/glossary";
import type { QuantData, QuantOverview } from "@/lib/types";
import { Card, EmptyState, Pill, SectionTitle } from "@/components/ui";

function Table({
  rows,
  columns,
}: {
  rows: QuantData[];
  columns: { key: string; label: string; render: (r: QuantData) => React.ReactNode }[];
}) {
  return (
    <div className="overflow-hidden rounded-xl border border-terminal-border">
      <table className="min-w-full text-[15px]">
        <thead className="bg-ink-800 text-left text-sm text-slate-400">
          <tr>
            <th className="px-4 py-3 font-medium">Asset</th>
            {columns.map((c) => (
              <th key={c.key} className="px-4 py-3 font-medium">{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-terminal-border">
          {rows.map((row) => (
            <tr key={row.symbol}>
              <td className="px-4 py-2.5">
                <Link href={`/assets/${row.symbol}`} className="font-semibold text-slate-100 hover:text-sky-300">
                  {row.symbol}
                </Link>
              </td>
              {columns.map((c) => (
                <td key={c.key} className="px-4 py-2.5 tabular">{c.render(row)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function QuantPage() {
  const { token } = useAuth();
  const { data, isLoading } = useQuery({
    queryKey: ["quant-overview"],
    queryFn: () => apiFetch<QuantOverview>("/api/quant/overview", token),
    enabled: Boolean(token),
    refetchInterval: 300_000,
  });

  const empty =
    !isLoading &&
    (!data ||
      (!data.relative_strength_leaders.length &&
        !data.most_overextended.length &&
        !data.anomalies.length));

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-100">Quant</h1>
        <p className="mt-1 max-w-2xl text-[15px] text-slate-500">
          Cross-sectional statistics over daily candles: momentum ranks, relative
          strength, correlation and anomalies. Descriptive and experimental —
          validation lives on the Validation page.
        </p>
      </div>

      {empty ? (
        <EmptyState title="No quant metrics yet">
          Quant needs daily candles and a job run. On the System page run Candle Sync,
          then Quant Metrics — this section fills in within a couple of minutes.
        </EmptyState>
      ) : (
        data && (
          <>
            <section>
              <SectionTitle
                eyebrow="leaders"
                title="Relative strength vs BTC"
                hint={QUANT_EXPLAIN.relative_strength}
              />
              <Table
                rows={data.relative_strength_leaders}
                columns={[
                  {
                    key: "rs",
                    label: "RS vs BTC (7d)",
                    render: (r) => (
                      <span className={r.relative_strength_btc! >= 0 ? "text-emerald-300" : "text-red-300"}>
                        {r.relative_strength_btc! >= 0 ? "+" : ""}
                        {r.relative_strength_btc} pp
                      </span>
                    ),
                  },
                  { key: "rank", label: "Momentum rank", render: (r) => `#${r.market_rank ?? "—"}` },
                  { key: "beta", label: "Beta vs BTC", render: (r) => r.beta_btc ?? "—" },
                  { key: "q", label: "Quant score", render: (r) => r.quant_score ?? "—" },
                ]}
              />
            </section>

            <section>
              <SectionTitle
                eyebrow="caution"
                title="Most overextended"
                hint={QUANT_EXPLAIN.overextension}
              />
              <Table
                rows={data.most_overextended}
                columns={[
                  {
                    key: "over",
                    label: "Overextension",
                    render: (r) => (
                      <span className={(r.overextension_score ?? 0) >= 70 ? "text-orange-300" : "text-slate-300"}>
                        {r.overextension_score ?? "—"}
                      </span>
                    ),
                  },
                  { key: "rank", label: "Momentum rank", render: (r) => `#${r.market_rank ?? "—"}` },
                  { key: "q", label: "Quant score", render: (r) => r.quant_score ?? "—" },
                ]}
              />
            </section>

            <section>
              <SectionTitle eyebrow="oddities" title="Anomalies" hint={QUANT_EXPLAIN.anomaly} />
              {!data.anomalies.length ? (
                <EmptyState title="No anomalies detected">
                  Quiet is a valid answer — the rules only fire on genuinely odd combinations.
                </EmptyState>
              ) : (
                <div className="grid gap-3 md:grid-cols-2">
                  {data.anomalies.map((a) => (
                    <Card key={a.symbol}>
                      <div className="flex items-center justify-between">
                        <Link href={`/assets/${a.symbol}`} className="text-[16px] font-semibold text-slate-100 hover:text-sky-300">
                          {a.symbol}
                        </Link>
                        <Pill tone="risk">score {a.anomaly_score}</Pill>
                      </div>
                      <p className="mt-1 text-sm text-slate-400">
                        {(a.anomaly_type ?? "").replace(/_/g, " ")}
                      </p>
                    </Card>
                  ))}
                </div>
              )}
            </section>
          </>
        )
      )}
    </div>
  );
}
