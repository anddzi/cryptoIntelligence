"use client";

import { ReactNode } from "react";
import { CoinIcon } from "@/components/CoinIcon";
import { StatusBadge } from "@/components/StatusBadge";

export function TimeframeTabs({
  value,
  options,
  onChange,
}: {
  value: string;
  options: string[];
  onChange: (v: string) => void;
}) {
  return (
    <span className="inline-flex rounded-xl border border-line-strong bg-surface-2 p-1">
      {options.map((tf) => (
        <button
          key={tf}
          onClick={() => onChange(tf)}
          className={
            value === tf
              ? "rounded-lg bg-brand px-3 py-1.5 text-[13.5px] font-bold text-white"
              : "rounded-lg px-3 py-1.5 text-[13.5px] font-semibold text-ink-muted hover:text-ink"
          }
        >
          {tf}
        </button>
      ))}
    </span>
  );
}

/** Chart card shell: identity header + timeframe controls + body slot.
 *  Charts live inside product cards, never as raw embeds. */
export function ChartFrame({
  symbol,
  name,
  imageUrl,
  status,
  right,
  children,
  footer,
}: {
  symbol: string;
  name?: string | null;
  imageUrl?: string | null;
  status?: string | null;
  right?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <section className="rounded-2xl border border-line bg-surface shadow-card">
      <header className="flex flex-wrap items-center gap-3 border-b border-line px-5 py-4">
        <CoinIcon symbol={symbol} imageUrl={imageUrl} size="lg" />
        <span className="min-w-0">
          <span className="flex items-center gap-2.5">
            <span className="text-[19px] font-bold text-ink">{symbol}</span>
            {status !== undefined && <StatusBadge status={status ?? null} />}
          </span>
          {name && <span className="block truncate text-[13.5px] text-ink-muted">{name}</span>}
        </span>
        <span className="ml-auto flex items-center gap-2">{right}</span>
      </header>
      <div className="p-4 md:p-5">{children}</div>
      {footer && (
        <footer className="border-t border-line px-5 py-3 text-[13.5px] text-ink-muted">
          {footer}
        </footer>
      )}
    </section>
  );
}
