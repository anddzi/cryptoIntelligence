"use client";

import { useMode } from "@/lib/mode";
import { useI18n } from "@/lib/i18n";
import { InfoTip } from "@/components/ui";

export function ModeToggle() {
  const { mode, setMode } = useMode();
  const { t } = useI18n();
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="inline-flex rounded-xl border border-line-strong bg-surface-2 p-1">
        {(["simple", "expert"] as const).map((m) => (
          <button
            key={m}
            onClick={() => setMode(m)}
            className={
              mode === m
                ? "rounded-lg bg-brand px-3 py-1.5 text-[14px] font-bold text-white shadow-card"
                : "rounded-lg px-3 py-1.5 text-[14px] font-semibold text-ink-muted hover:text-ink"
            }
          >
            {m === "simple" ? t.topbar.simple : t.topbar.expert}
          </button>
        ))}
      </span>
      <InfoTip text={t.topbar.modeHint} />
    </span>
  );
}
