"use client";

import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { LanguageSwitcher } from "@/components/LanguageSwitcher";
import { ModeToggle } from "@/components/ModeToggle";
import { ThemeToggle } from "@/components/ThemeToggle";
import { DataFreshnessPill } from "@/components/DataFreshnessPill";

export function TopBar({ onMenu }: { onMenu: () => void }) {
  const { token, setToken } = useAuth();
  const { t } = useI18n();
  return (
    <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-line bg-canvas/85 px-4 py-3 backdrop-blur md:px-6">
      <button
        onClick={onMenu}
        aria-label="Menu"
        className="flex h-9 w-9 items-center justify-center rounded-lg border border-line bg-surface text-ink-muted lg:hidden"
      >
        ☰
      </button>
      <div className="ml-auto flex items-center gap-2">
        <span className="hidden sm:inline-flex">
          <DataFreshnessPill />
        </span>
        <ModeToggle />
        <LanguageSwitcher />
        <ThemeToggle />
        {token && (
          <button
            onClick={() => setToken(null)}
            className="rounded-lg border border-line bg-surface px-3 py-1.5 text-[13px] font-medium text-ink-muted hover:border-signal-bad/40 hover:text-signal-bad"
          >
            {t.topbar.lock}
          </button>
        )}
      </div>
    </header>
  );
}
