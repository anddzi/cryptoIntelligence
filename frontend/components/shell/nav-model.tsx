import type { Dict } from "@/lib/i18n/en";

/* Minimal 18px stroke icon set — hand-rolled, part of the product identity. */
const I = (d: string) => (
  <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
    <path d={d} />
  </svg>
);

export const ICONS = {
  overview: I("M3 13h8V3H3zM13 21h8V11h-8zM13 3v4h8V3zM3 17v4h8v-4z"),
  markets: I("M3 21h18M6 17V9m5 8V5m5 12v-6m4 6V8"),
  news: I("M4 5h13v14H6a2 2 0 0 1-2-2zM17 8h3v9a2 2 0 0 1-2 2M8 9h5M8 13h5"),
  watchlist: I("M12 3l2.7 5.6 6.1.8-4.5 4.2 1.1 6L12 16.8 6.6 19.6l1.1-6L3.2 9.4l6.1-.8z"),
  alerts: I("M6 9a6 6 0 1 1 12 0c0 5 2 6 2 6H4s2-1 2-6M10 20a2 2 0 0 0 4 0"),
  regime: I("M4 16a8 8 0 0 1 16 0M12 16l4-5M12 16h.01"),
  macro: I("M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18"),
  social: I("M21 12a8 8 0 0 1-11.6 7.1L4 21l1.9-5.4A8 8 0 1 1 21 12M8.5 12h.01M12 12h.01M15.5 12h.01"),
  quant: I("M18 5H8l5 7-5 7h10"),
  validation: I("M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6zM9 12l2 2 4-4"),
  data: I("M12 3c4.4 0 8 1.3 8 3s-3.6 3-8 3-8-1.3-8-3 3.6-3 8-3M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"),
  integrations: I("M9 7V4m6 3V4M8 7h8a2 2 0 0 1 2 2v3a6 6 0 0 1-12 0V9a2 2 0 0 1 2-2M12 18v3"),
  settings: I("M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6M19 12a7 7 0 0 0-.1-1.2l2-1.6-2-3.4-2.4 1a7 7 0 0 0-2-1.2L14 3h-4l-.5 2.6a7 7 0 0 0-2 1.2l-2.4-1-2 3.4 2 1.6A7 7 0 0 0 5 12c0 .4 0 .8.1 1.2l-2 1.6 2 3.4 2.4-1a7 7 0 0 0 2 1.2L10 21h4l.5-2.6a7 7 0 0 0 2-1.2l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2"),
} as const;

export type NavItem = {
  href: string;
  key: keyof Dict["nav"];
  descKey: keyof Dict["navDesc"];
  icon: keyof typeof ICONS;
  /** extra paths that should highlight this item (redirect targets) */
  aliases?: string[];
};

export type NavGroup = { labelKey: keyof Dict["nav"]; items: NavItem[] };

export const NAV_GROUPS: NavGroup[] = [
  {
    labelKey: "groupMain",
    items: [
      { href: "/", key: "overview", descKey: "overview", icon: "overview" },
      { href: "/markets", key: "markets", descKey: "markets", icon: "markets", aliases: ["/screener", "/assets"] },
      { href: "/news", key: "news", descKey: "news", icon: "news" },
      { href: "/watchlist", key: "watchlist", descKey: "watchlist", icon: "watchlist" },
      { href: "/alerts", key: "alerts", descKey: "alerts", icon: "alerts" },
    ],
  },
  {
    labelKey: "groupIntelligence",
    items: [
      { href: "/regime", key: "regime", descKey: "regime", icon: "regime", aliases: ["/global"] },
      { href: "/macro", key: "macro", descKey: "macro", icon: "macro" },
      { href: "/social", key: "social", descKey: "social", icon: "social" },
      { href: "/quant", key: "quant", descKey: "quant", icon: "quant" },
      { href: "/validation", key: "validation", descKey: "validation", icon: "validation" },
    ],
  },
  {
    labelKey: "groupAdmin",
    items: [
      { href: "/admin/data", key: "data", descKey: "data", icon: "data", aliases: ["/system"] },
      { href: "/admin/integrations", key: "integrations", descKey: "integrations", icon: "integrations", aliases: ["/settings/integrations"] },
      { href: "/admin/settings", key: "settings", descKey: "settings", icon: "settings" },
    ],
  },
];

export function findActive(pathname: string): NavItem | null {
  for (const group of NAV_GROUPS) {
    for (const item of group.items) {
      if (item.href === "/" ? pathname === "/" : pathname === item.href || pathname.startsWith(item.href + "/")) return item;
      if (item.aliases?.some((a) => pathname === a || pathname.startsWith(a + "/"))) return item;
    }
  }
  return null;
}
