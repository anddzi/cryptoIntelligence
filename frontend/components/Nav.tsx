"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";

const LINKS = [
  { href: "/", label: "Dashboard" },
  { href: "/screener", label: "Screener" },
  { href: "/watchlist", label: "Watchlist" },
  { href: "/news", label: "News" },
  { href: "/alerts", label: "Alerts" },
  { href: "/settings/integrations", label: "Integrations" },
];

export function Nav() {
  const pathname = usePathname();
  const { token, setToken } = useAuth();
  return (
    <header className="border-b border-terminal-border bg-terminal-panel">
      <div className="mx-auto flex max-w-7xl items-center gap-6 px-4 py-3">
        <span className="font-bold tracking-tight text-terminal-accent">
          Crypto Intelligence Terminal
        </span>
        <nav className="flex gap-4 text-sm">
          {LINKS.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className={
                pathname === link.href
                  ? "text-white"
                  : "text-gray-400 transition-colors hover:text-white"
              }
            >
              {link.label}
            </Link>
          ))}
        </nav>
        <div className="ml-auto text-xs text-gray-500">
          read-only decision support — no trading
          {token && (
            <button
              onClick={() => setToken(null)}
              className="ml-3 rounded border border-terminal-border px-2 py-1 text-gray-400 hover:text-white"
            >
              Disconnect
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
