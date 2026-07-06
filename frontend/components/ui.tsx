"use client";

import { ReactNode } from "react";

export function Card({
  children,
  className = "",
  as: Tag = "section",
}: {
  children: ReactNode;
  className?: string;
  as?: "section" | "div" | "article";
}) {
  return (
    <Tag
      className={`rounded-2xl border border-line bg-surface p-6 shadow-card ${className}`}
    >
      {children}
    </Tag>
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
          <div className="mb-0.5 text-[12px] font-semibold uppercase tracking-[0.12em] text-ink-soft">
            {eyebrow}
          </div>
        )}
        <h2 className="flex items-center gap-2 text-[20px] font-semibold text-ink">
          {title}
          {hint && <InfoTip text={hint} />}
        </h2>
      </div>
      {right}
    </div>
  );
}

/** Accessible tooltip trigger (hover or keyboard focus). */
export function InfoTip({ text, label }: { text: string; label?: ReactNode }) {
  return (
    <span className="group relative inline-flex align-middle">
      <button
        type="button"
        aria-label={typeof label === "string" ? label : "Explanation"}
        className="flex h-[18px] w-[18px] items-center justify-center rounded-full border border-line text-[11px] font-semibold text-ink-soft transition-colors hover:border-brand hover:text-brand"
      >
        {label ?? "?"}
      </button>
      <span
        role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-40 mb-2 w-72 -translate-x-1/2 rounded-xl border border-line bg-elevated p-3 text-left text-[13px] font-normal leading-snug text-ink-muted opacity-0 shadow-pop transition-opacity duration-150 group-focus-within:opacity-100 group-hover:opacity-100"
      >
        {text}
      </span>
    </span>
  );
}

export function EmptyState({
  title,
  children,
  icon,
  action,
}: {
  title: string;
  children?: ReactNode;
  icon?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="rounded-2xl border border-dashed border-line bg-surface/60 px-6 py-12 text-center">
      {icon && <div className="mx-auto mb-3 text-brand">{icon}</div>}
      <p className="text-[17px] font-semibold text-ink">{title}</p>
      {children && (
        <p className="mx-auto mt-1.5 max-w-md text-[15px] leading-relaxed text-ink-muted">
          {children}
        </p>
      )}
      {action && <div className="mt-4 flex justify-center">{action}</div>}
    </div>
  );
}

type Tone = "neutral" | "good" | "info" | "watch" | "risk" | "bad" | "brand";
const TONES: Record<Tone, string> = {
  neutral: "border-line bg-ink-800 text-ink-muted",
  good: "border-signal-good/30 bg-signal-good/10 text-signal-good",
  info: "border-signal-info/30 bg-signal-info/10 text-signal-info",
  watch: "border-signal-watch/30 bg-signal-watch/10 text-signal-watch",
  risk: "border-signal-risk/30 bg-signal-risk/10 text-signal-risk",
  bad: "border-signal-bad/30 bg-signal-bad/10 text-signal-bad",
  brand: "border-brand/30 bg-brand-soft text-brand",
};

export function Pill({
  children,
  tone = "neutral",
  title,
}: {
  children: ReactNode;
  tone?: Tone;
  title?: string;
}) {
  return (
    <span
      title={title}
      className={`inline-flex items-center rounded-lg border px-2 py-0.5 text-xs font-medium ${TONES[tone]}`}
    >
      {children}
    </span>
  );
}

/** Primary / secondary / ghost buttons with a consistent premium feel. */
export function Button({
  children,
  variant = "primary",
  className = "",
  ...props
}: {
  children: ReactNode;
  variant?: "primary" | "secondary" | "ghost";
} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  const variants = {
    primary:
      "bg-brand text-white shadow-card hover:brightness-110 disabled:opacity-40",
    secondary:
      "border border-line bg-surface text-ink hover:border-brand/50 disabled:opacity-40",
    ghost: "text-ink-muted hover:bg-ink-800 hover:text-ink disabled:opacity-40",
  };
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2 text-[15px] font-semibold transition ${variants[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

/** Compact metric tile for dashboards. */
export function MetricCard({
  label,
  value,
  sub,
  tone = "neutral",
}: {
  label: string;
  value: ReactNode;
  sub?: ReactNode;
  tone?: Tone;
}) {
  const accent: Record<string, string> = {
    neutral: "text-ink",
    good: "text-signal-good",
    info: "text-signal-info",
    watch: "text-signal-watch",
    risk: "text-signal-risk",
    bad: "text-signal-bad",
    brand: "text-brand",
  };
  return (
    <div className="rounded-xl border border-line bg-surface p-4 shadow-card">
      <div className="text-[13px] font-medium text-ink-muted">{label}</div>
      <div className={`mt-1 text-[26px] font-bold leading-tight tabular ${accent[tone]}`}>
        {value}
      </div>
      {sub && <div className="mt-0.5 text-[13px] text-ink-soft">{sub}</div>}
    </div>
  );
}
