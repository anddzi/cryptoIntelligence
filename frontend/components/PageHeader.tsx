"use client";

import { ReactNode } from "react";
import { InfoTip } from "@/components/ui";

export function PageHeader({
  title,
  subtitle,
  hint,
  actions,
}: {
  title: string;
  subtitle?: string;
  hint?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="flex items-center gap-2.5 font-display text-[36px] leading-[1.08] text-ink md:text-[44px]">
          {title}
          {hint && <InfoTip text={hint} />}
        </h1>
        {subtitle && (
          <p className="mt-2 max-w-2xl text-[16px] leading-relaxed text-ink-muted">
            {subtitle}
          </p>
        )}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}
