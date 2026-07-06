"use client";

import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { findActive } from "./nav-model";
import { LanguageSwitcher } from "@/components/LanguageSwitcher";
import { ModeToggle } from "@/components/ModeToggle";
import { ThemeToggle } from "@/components/ThemeToggle";
import { DataFreshnessPill } from "@/components/DataFreshnessPill";

export function TopBar({ onMenu }: { onMenu: () => void }) {
  const { token, setToken } = useAuth();
  const { t } = useI18n();
  const pathname = usePathname();
  const active = findActive(pathname);

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-line bg-surface/90 px-4 backdrop-blur md:px-8">
      <button
        onClick={onMenu}
        aria-label="Menu"
        className="flex h-10 w-10 items-center justify-center rounded-xl border border-line-strong bg-surface text-ink lg:hidden"
      >
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M4 7h16M4 12h16M4 17h16" /></svg>
      </button>

      {active && (
        <div className="hidden min-w-0 md:block">
          <div className="truncate text-[16px] font-bold text-ink">{t.nav[active.key]}</div>
          <div className="truncate text-[13px] text-ink-muted">{t.navDesc[active.descKey]}</div>
        </div>
      )}

      <div className="ml-auto flex items-center gap-2.5">
        <span className="hidden sm:inline-flex">
          <DataFreshnessPill />
        </span>
        <ModeToggle />
        <LanguageSwitcher />
        <ThemeToggle />
        {token && (
          <button
            onClick={() => setToken(null)}
            className="rounded-xl border border-line-strong bg-surface px-3.5 py-2 text-[14px] font-semibold text-ink-muted transition-colors hover:border-red-300 hover:text-red-600"
          >
            {t.topbar.lock}
          </button>
        )}
      </div>
    </header>
  );
}
