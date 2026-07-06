"use client";

import { useTheme } from "@/lib/theme";

export function ThemeToggle() {
  const { theme, toggle } = useTheme();
  return (
    <button
      onClick={toggle}
      aria-label="Toggle theme"
      title={theme === "light" ? "Switch to dark" : "Switch to light"}
      className="flex h-10 w-10 items-center justify-center rounded-xl border border-line-strong bg-surface text-[17px] text-ink-muted hover:border-brand/60 hover:text-ink"
    >
      {theme === "light" ? "◐" : "◑"}
    </button>
  );
}
