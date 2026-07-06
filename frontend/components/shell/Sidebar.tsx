"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useI18n } from "@/lib/i18n";
import { ICONS, NAV_GROUPS, findActive } from "./nav-model";

/* Brand mark: concentric signal arcs — original glyph, not a borrowed logo. */
function BrandMark() {
  return (
    <svg viewBox="0 0 32 32" width="34" height="34" aria-hidden>
      <circle cx="16" cy="16" r="3.4" fill="rgb(var(--c-brand))" />
      <path d="M16 6.5a9.5 9.5 0 0 1 9.5 9.5" fill="none" stroke="rgb(var(--c-brand))" strokeWidth="2.6" strokeLinecap="round" />
      <path d="M16 1.8A14.2 14.2 0 0 1 30.2 16" fill="none" stroke="rgb(var(--c-rail-muted))" strokeWidth="2.2" strokeLinecap="round" opacity="0.55" />
    </svg>
  );
}

export function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const { t } = useI18n();
  const active = findActive(pathname);

  return (
    <nav className="flex h-full flex-col bg-rail text-rail-ink">
      <Link
        href="/"
        onClick={onNavigate}
        className="flex items-center gap-3 border-b border-rail-line px-5 py-5"
      >
        <BrandMark />
        <span>
          <span className="block font-display text-[17px] leading-tight text-white">
            {t.brand.name}
          </span>
          <span className="block text-[11.5px] font-medium uppercase tracking-[0.13em] text-rail-muted">
            {t.brand.tagline}
          </span>
        </span>
      </Link>

      <div className="flex-1 overflow-y-auto px-3 py-5">
        {NAV_GROUPS.map((group) => (
          <div key={group.labelKey} className="mb-6 last:mb-0">
            <div className="mb-2 px-3 text-[11.5px] font-bold uppercase tracking-[0.14em] text-rail-muted">
              {t.nav[group.labelKey]}
            </div>
            <ul className="flex flex-col gap-1">
              {group.items.map((item) => {
                const isActive = active?.href === item.href;
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      onClick={onNavigate}
                      title={t.navDesc[item.descKey]}
                      className={
                        isActive
                          ? "relative flex items-center gap-3 rounded-xl bg-white/10 px-3 py-2.5 text-[15.5px] font-semibold text-white before:absolute before:-left-3 before:top-1/2 before:h-6 before:w-1 before:-translate-y-1/2 before:rounded-r before:bg-brand"
                          : "flex items-center gap-3 rounded-xl px-3 py-2.5 text-[15.5px] font-medium text-rail-muted transition-colors hover:bg-white/5 hover:text-rail-ink"
                      }
                    >
                      <span className={isActive ? "text-brand" : "text-rail-muted"}>
                        {ICONS[item.icon]}
                      </span>
                      {t.nav[item.key]}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>

      <div className="border-t border-rail-line px-5 py-4 text-[12px] leading-relaxed text-rail-muted">
        Read-only intelligence.
        <br />
        No orders. No custody.
      </div>
    </nav>
  );
}
