"use client";

import { useState, type ReactNode } from "react";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { Button } from "@/components/ui";

/** Blocks the app until the API token is provided. Memory only — never persisted. */
export function TokenGate({ children }: { children: ReactNode }) {
  const { token, setToken } = useAuth();
  const { t } = useI18n();
  const [draft, setDraft] = useState("");

  if (token) return <>{children}</>;

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <div className="w-full max-w-md rounded-2xl border border-line bg-surface p-8 shadow-raised">
        <h2 className="font-display text-[24px] font-bold text-ink">{t.token.title}</h2>
        <p className="mb-5 mt-2 text-[15px] leading-relaxed text-ink-muted">{t.token.body}</p>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (draft.trim().length >= 32) setToken(draft.trim());
          }}
          className="space-y-3"
        >
          <input
            type="password"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder={t.token.placeholder}
            className="w-full rounded-xl border border-line bg-canvas px-3.5 py-2.5 text-[15px] text-ink outline-none placeholder:text-ink-soft focus:border-brand"
          />
          <Button type="submit" disabled={draft.trim().length < 32} className="w-full">
            {t.token.connect}
          </Button>
        </form>
      </div>
    </div>
  );
}
