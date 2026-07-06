"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";

const LINKS = [
  { href: "/", label: "Today" },
  { href: "/screener", label: "Screener" },
  { href: "/watchlist", label: "Watchlist" },
  { href: "/news", label: "News" },
  { href: "/global", label: "Global" },
  { href: "/quant", label: "Quant" },
  { href: "/alerts", label: "Alerts" },
  { href: "/validation", label: "Validation" },
  { href: "/system", label: "System" },
  { href: "/settings/integrations", label: "Integrations" },
];

export function Nav() {
  const pathname = usePathname();
  const { token, setToken } = useAuth();
  return (
    <header className="border-b border-terminal-border bg-terminal-panel/90 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-8 gap-y-2 px-6 py-4">
        <div>
          <div className="text-[17px] font-bold tracking-tight text-slate-100">
            Crypto Intelligence <span className="text-terminal-accent">Terminal</span>
          </div>
          <div className="text-[11px] uppercase tracking-[0.18em] text-slate-500">
            read-only decision support
          </div>
        </div>
        <nav className="flex flex-wrap gap-1">
          {LINKS.map((link) => {
            const active =
              link.href === "/" ? pathname === "/" : pathname.startsWith(link.href);
            return (
              <Link
                key={link.href}
                href={link.href}
                className={
                  active
                    ? "rounded-lg bg-sky-500/15 px-3 py-1.5 text-[15px] font-medium text-sky-300"
                    : "rounded-lg px-3 py-1.5 text-[15px] text-slate-400 transition-colors hover:bg-slate-800/60 hover:text-slate-100"
                }
              >
                {link.label}
              </Link>
            );
          })}
        </nav>
        <div className="ml-auto">
          {token && (
            <button
              onClick={() => setToken(null)}
              className="text-sm text-slate-500 hover:text-slate-300"
            >
              Lock
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
