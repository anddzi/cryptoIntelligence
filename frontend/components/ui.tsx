"use client";

import { ReactNode } from "react";

export function Card({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`rounded-xl border border-terminal-border bg-terminal-panel p-5 ${className}`}
    >
      {children}
    </section>
  );
}

export function SectionTitle({
  eyebrow,
  title,
  hint,
  right,
}: {
  eyebrow?: string;
  title: string;
  hint?: string;
  right?: ReactNode;
}) {
  return (
    <div className="mb-4 flex items-end justify-between gap-3">
      <div>
        {eyebrow && (
          <div className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
            {eyebrow}
          </div>
        )}
        <h2 className="flex items-center gap-2 text-lg font-semibold text-slate-100">
          {title}
          {hint && <InfoTip text={hint} />}
        </h2>
      </div>
      {right}
    </div>
  );
}

/** Accessible tooltip: hover or keyboard focus. */
export function InfoTip({ text }: { text: string }) {
  return (
    <span className="group relative inline-flex">
      <button
        type="button"
        aria-label="Explanation"
        className="flex h-[18px] w-[18px] items-center justify-center rounded-full border border-slate-600 text-[11px] font-semibold text-slate-400 hover:border-sky-400 hover:text-sky-300"
      >
        ?
      </button>
      <span
        role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-30 mb-2 w-72 -translate-x-1/2 rounded-lg border border-terminal-border bg-ink-800 p-3 text-left text-[13px] font-normal leading-snug text-slate-300 opacity-0 shadow-xl transition-opacity group-focus-within:opacity-100 group-hover:opacity-100"
      >
        {text}
      </span>
    </span>
  );
}

export function EmptyState({
  title,
  children,
}: {
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="rounded-lg border border-dashed border-terminal-border px-5 py-8 text-center">
      <p className="text-[15px] font-medium text-slate-300">{title}</p>
      {children && <p className="mx-auto mt-1 max-w-md text-sm text-slate-500">{children}</p>}
    </div>
  );
}

export function Pill({
  children,
  tone = "neutral",
  title,
}: {
  children: ReactNode;
  tone?: "neutral" | "good" | "info" | "watch" | "risk" | "bad";
  title?: string;
}) {
  const tones: Record<string, string> = {
    neutral: "border-slate-600 bg-slate-800/60 text-slate-300",
    good: "border-emerald-700 bg-emerald-950/70 text-emerald-300",
    info: "border-sky-700 bg-sky-950/70 text-sky-300",
    watch: "border-yellow-700 bg-yellow-950/70 text-yellow-300",
    risk: "border-orange-700 bg-orange-950/70 text-orange-300",
    bad: "border-red-700 bg-red-950/70 text-red-300",
  };
  return (
    <span
      title={title}
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${tones[tone]}`}
    >
      {children}
    </span>
  );
}
