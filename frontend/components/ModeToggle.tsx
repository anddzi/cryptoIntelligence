"use client";

import { useMode } from "@/lib/mode";
import { useI18n } from "@/lib/i18n";
import { InfoTip } from "@/components/ui";

export function ModeToggle() {
  const { mode, setMode } = useMode();
  const { t } = useI18n();
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="inline-flex rounded-lg border border-line bg-surface p-0.5">
        {(["simple", "expert"] as const).map((m) => (
          <button
            key={m}
            onClick={() => setMode(m)}
            className={
              mode === m
                ? "rounded-md bg-brand px-2.5 py-1 text-[13px] font-semibold text-white"
                : "rounded-md px-2.5 py-1 text-[13px] font-medium text-ink-muted hover:text-ink"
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
