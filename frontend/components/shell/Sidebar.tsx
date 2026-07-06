"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useI18n } from "@/lib/i18n";
import { NAV_GROUPS, type NavItem } from "./nav-model";

function isActive(pathname: string, item: NavItem): boolean {
  if (item.href === "/") return pathname === "/";
  return pathname === item.href || pathname.startsWith(item.href + "/");
}

export function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const { t } = useI18n();
  return (
    <nav className="flex h-full flex-col gap-6 p-4">
      <Link href="/" onClick={onNavigate} className="px-2 py-1">
        <div className="font-display text-[19px] font-bold leading-tight text-ink">
          {t.brand.name}
        </div>
        <div className="text-[11px] uppercase tracking-[0.14em] text-ink-soft">
          {t.brand.tagline}
        </div>
      </Link>

      <div className="flex flex-col gap-5 overflow-y-auto">
        {NAV_GROUPS.map((group) => (
          <div key={group.labelKey}>
            <div className="mb-1.5 px-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-ink-soft">
              {t.nav[group.labelKey]}
            </div>
            <ul className="flex flex-col gap-0.5">
              {group.items.map((item) => {
                const active = isActive(pathname, item);
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      onClick={onNavigate}
                      title={t.navDesc[item.descKey]}
                      className={
                        active
                          ? "flex flex-col rounded-xl bg-brand-soft px-3 py-2 text-brand"
                          : "flex flex-col rounded-xl px-3 py-2 text-ink-muted transition-colors hover:bg-ink-800 hover:text-ink"
                      }
                    >
                      <span className="text-[15px] font-medium">{t.nav[item.key]}</span>
                      <span className={`text-[12px] ${active ? "text-brand/70" : "text-ink-soft"}`}>
                        {t.navDesc[item.descKey]}
                      </span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
    </nav>
  );
}
