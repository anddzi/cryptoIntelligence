import type { Dict } from "@/lib/i18n/en";

export type NavItem = {
  href: string;
  key: keyof Dict["nav"];
  descKey: keyof Dict["navDesc"];
  /** match by prefix for active state (except exact "/") */
  match?: string;
};

export type NavGroup = { labelKey: keyof Dict["nav"]; items: NavItem[] };

/** New grouped IA (approved). Old flat routes are redirected to these. */
export const NAV_GROUPS: NavGroup[] = [
  {
    labelKey: "groupMain",
    items: [
      { href: "/", key: "overview", descKey: "overview", match: "/" },
      { href: "/markets", key: "markets", descKey: "markets" },
      { href: "/news", key: "news", descKey: "news" },
      { href: "/watchlist", key: "watchlist", descKey: "watchlist" },
      { href: "/alerts", key: "alerts", descKey: "alerts" },
    ],
  },
  {
    labelKey: "groupIntelligence",
    items: [
      { href: "/regime", key: "regime", descKey: "regime" },
      { href: "/macro", key: "macro", descKey: "macro" },
      { href: "/social", key: "social", descKey: "social" },
      { href: "/quant", key: "quant", descKey: "quant" },
      { href: "/validation", key: "validation", descKey: "validation" },
    ],
  },
  {
    labelKey: "groupAdmin",
    items: [
      { href: "/admin/data", key: "data", descKey: "data" },
      { href: "/admin/integrations", key: "integrations", descKey: "integrations" },
      { href: "/admin/settings", key: "settings", descKey: "settings" },
    ],
  },
];
