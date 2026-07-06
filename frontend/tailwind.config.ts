import type { Config } from "tailwindcss";

/**
 * Phase 12.5 — light-first premium design system.
 * All colors resolve to CSS variables (see globals.css) so a single
 * [data-theme] switch repaints the whole app. Legacy `terminal.*` and
 * `ink.*` names are preserved but now point at the new variables, so
 * existing pages become light automatically without per-file edits.
 */
const withVar = (name: string) => `rgb(var(${name}) / <alpha-value>)`;

const config: Config = {
  darkMode: ["class", '[data-theme="dark"]'],
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // New semantic palette
        canvas: withVar("--c-canvas"),
        surface: withVar("--c-surface"),
        elevated: withVar("--c-elevated"),
        line: {
          DEFAULT: withVar("--c-line"),
          strong: withVar("--c-line-strong"),
        },
        ink: {
          DEFAULT: withVar("--c-ink"),
          muted: withVar("--c-ink-muted"),
          soft: withVar("--c-ink-soft"),
          // legacy numeric shades remap to surfaces (used as bg in old code)
          900: withVar("--c-canvas"),
          800: withVar("--c-surface-2"),
          700: withVar("--c-surface-3"),
        },
        brand: {
          DEFAULT: withVar("--c-brand"),
          strong: withVar("--c-brand-strong"),
          soft: withVar("--c-brand-soft"),
          ink: withVar("--c-brand-ink"),
        },
        rail: {
          DEFAULT: withVar("--c-rail"),
          2: withVar("--c-rail-2"),
          line: withVar("--c-rail-line"),
          ink: withVar("--c-rail-ink"),
          muted: withVar("--c-rail-muted"),
        },
        signal: {
          good: withVar("--c-good"),
          info: withVar("--c-info"),
          watch: withVar("--c-watch"),
          risk: withVar("--c-risk"),
          bad: withVar("--c-bad"),
        },
        // Legacy aliases — keep old class names working, now themed
        terminal: {
          bg: withVar("--c-canvas"),
          panel: withVar("--c-surface"),
          raise: withVar("--c-elevated"),
          border: withVar("--c-line"),
          accent: withVar("--c-brand"),
        },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "ui-sans-serif", "system-ui", "sans-serif"],
        display: ["var(--font-display)", "Georgia", "serif"],
      },
      fontSize: {
        base: ["16px", "1.6"],
      },
      borderRadius: {
        lg: "0.625rem",
        xl: "0.875rem",
        "2xl": "1.125rem",
      },
      boxShadow: {
        card: "0 1px 2px rgb(15 27 51 / 0.05), 0 6px 20px rgb(15 27 51 / 0.07)",
        raised: "0 2px 6px rgb(15 27 51 / 0.06), 0 16px 40px rgb(15 27 51 / 0.12)",
        pop: "0 12px 48px rgb(15 27 51 / 0.18)",
        rail: "inset -1px 0 0 rgb(var(--c-rail-line))",
      },
    },
  },
  plugins: [],
};
export default config;
