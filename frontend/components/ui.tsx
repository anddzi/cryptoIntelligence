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
      className={`rounded-2xl border border-line bg-surface p-6 shadow-card transition-shadow hover:shadow-raised ${className}`}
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
    <div className="mb-5 flex items-end justify-between gap-3">
      <div>
        {eyebrow && <div className="kicker mb-1.5">{eyebrow}</div>}
        <h2 className="flex items-center gap-2 text-[21px] font-bold tracking-tight text-ink">
          {title}
          {hint && <InfoTip text={hint} />}
        </h2>
      </div>
      {right}
    </div>
  );
}

export function InfoTip({ text, label }: { text: string; label?: ReactNode }) {
  return (
    <span className="group relative inline-flex align-middle">
      <button
        type="button"
        aria-label={typeof label === "string" ? label : "Explanation"}
        className="flex h-5 w-5 items-center justify-center rounded-full border border-line-strong bg-surface text-[12px] font-bold text-ink-muted transition-colors hover:border-brand hover:text-brand"
      >
        {label ?? "?"}
      </button>
      <span
        role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-40 mb-2 w-72 -translate-x-1/2 rounded-xl border border-line bg-elevated p-3.5 text-left text-[14px] font-normal leading-snug text-ink opacity-0 shadow-pop transition-opacity duration-150 group-focus-within:opacity-100 group-hover:opacity-100"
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
    <div className="rounded-2xl border border-dashed border-line-strong bg-surface px-6 py-14 text-center shadow-card">
      {icon && <div className="mx-auto mb-3 text-brand">{icon}</div>}
      <p className="text-[18px] font-bold text-ink">{title}</p>
      {children && (
        <p className="mx-auto mt-2 max-w-md text-[15px] leading-relaxed text-ink-muted">
          {children}
        </p>
      )}
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  );
}

/* ---------- Badge system ----------
   One consistent language: tinted chip, saturated dark text, real border.
   Readable at a glance — never decorative noise. */
export type Tone = "neutral" | "good" | "info" | "watch" | "risk" | "bad" | "brand";

export const TONE_CHIP: Record<Tone, string> = {
  neutral: "border-line-strong bg-surface-2 text-ink-muted",
  good: "border-emerald-200 bg-emerald-50 text-emerald-800",
  info: "border-blue-200 bg-blue-50 text-blue-800",
  watch: "border-amber-200 bg-amber-50 text-amber-800",
  risk: "border-orange-200 bg-orange-50 text-orange-800",
  bad: "border-red-200 bg-red-50 text-red-700",
  brand: "border-brand/25 bg-brand-soft text-brand-strong",
};

export const TONE_DOT: Record<Tone, string> = {
  neutral: "bg-ink-soft",
  good: "bg-emerald-500",
  info: "bg-blue-500",
  watch: "bg-amber-500",
  risk: "bg-orange-500",
  bad: "bg-red-500",
  brand: "bg-brand",
};

export function Pill({
  children,
  tone = "neutral",
  title,
  dot = false,
  size = "md",
}: {
  children: ReactNode;
  tone?: Tone;
  title?: string;
  dot?: boolean;
  size?: "md" | "lg";
}) {
  const sizing =
    size === "lg" ? "px-3 py-1 text-[14px]" : "px-2.5 py-0.5 text-[13px]";
  return (
    <span
      title={title}
      className={`inline-flex items-center gap-1.5 rounded-lg border font-semibold ${sizing} ${TONE_CHIP[tone]} ${title ? "cursor-help" : ""}`}
    >
      {dot && <span className={`h-1.5 w-1.5 rounded-full ${TONE_DOT[tone]}`} />}
      {children}
    </span>
  );
}

export function Button({
  children,
  variant = "primary",
  className = "",
  ...props
}: {
  children: ReactNode;
  variant?: "primary" | "secondary" | "ghost" | "danger";
} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  const variants = {
    primary:
      "bg-brand text-white shadow-card hover:bg-brand-strong disabled:opacity-40",
    secondary:
      "border border-line-strong bg-surface text-ink shadow-card hover:border-brand/60 hover:text-brand-strong disabled:opacity-40",
    ghost: "text-ink-muted hover:bg-surface-3 hover:text-ink disabled:opacity-40",
    danger:
      "border border-red-200 bg-red-50 text-red-700 hover:border-red-300 disabled:opacity-40",
  };
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-[15px] font-semibold transition ${variants[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function MetricCard({
  label,
  value,
  sub,
  tone = "neutral",
  hint,
}: {
  label: string;
  value: ReactNode;
  sub?: ReactNode;
  tone?: Tone;
  hint?: string;
}) {
  const accent: Record<Tone, string> = {
    neutral: "text-ink",
    good: "text-emerald-700",
    info: "text-blue-700",
    watch: "text-amber-700",
    risk: "text-orange-700",
    bad: "text-red-600",
    brand: "text-brand-strong",
  };
  return (
    <div className="rounded-2xl border border-line bg-surface p-5 shadow-card">
      <div className="flex items-center gap-1.5 text-[14px] font-semibold text-ink-muted">
        {label}
        {hint && <InfoTip text={hint} />}
      </div>
      <div className={`mt-1.5 text-[30px] font-extrabold leading-none tracking-tight tabular ${accent[tone]}`}>
        {value}
      </div>
      {sub && <div className="mt-2 text-[14px] font-medium text-ink-soft">{sub}</div>}
    </div>
  );
}

/* Shared table classes — one place defines the table voice. */
export const TABLE_WRAP =
  "overflow-x-auto rounded-2xl border border-line bg-surface shadow-card";
export const TH =
  "sticky top-0 z-10 border-b border-line bg-surface-2 px-5 py-3.5 text-left text-[13px] font-bold uppercase tracking-wide text-ink-muted";
export const TD = "border-b border-line/70 px-5 py-4 text-[15px] text-ink";
