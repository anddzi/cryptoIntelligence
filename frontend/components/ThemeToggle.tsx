"use client";

import { useTheme } from "@/lib/theme";

export function ThemeToggle() {
  const { theme, toggle } = useTheme();
  return (
    <button
      onClick={toggle}
      aria-label="Toggle theme"
      title={theme === "light" ? "Switch to dark" : "Switch to light"}
      className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-surface text-ink-muted hover:border-brand/50 hover:text-ink"
    >
      {theme === "light" ? "◐" : "◑"}
    </button>
  );
}
