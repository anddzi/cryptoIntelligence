"use client";

import { useState, type ReactNode } from "react";
import { useAuth } from "@/lib/auth";

/** Blocks the app until the API token is provided. Memory only — never persisted. */
export function TokenGate({ children }: { children: ReactNode }) {
  const { token, setToken } = useAuth();
  const [draft, setDraft] = useState("");

  if (token) return <>{children}</>;

  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <div className="w-full max-w-md rounded-lg border border-terminal-border bg-terminal-panel p-6">
        <h2 className="mb-2 text-lg font-semibold">API token required</h2>
        <p className="mb-4 text-sm text-gray-400">
          Paste the <code className="text-terminal-accent">AUTH_TOKEN</code> from your backend{" "}
          <code>.env</code>. It is kept in memory only and never written to browser storage —
          you will re-enter it after a page refresh.
        </p>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (draft.trim().length >= 32) setToken(draft.trim());
          }}
        >
          <input
            type="password"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder="Bearer token (min 32 chars)"
            className="mb-3 w-full rounded border border-terminal-border bg-terminal-bg px-3 py-2 text-sm outline-none focus:border-terminal-accent"
          />
          <button
            type="submit"
            disabled={draft.trim().length < 32}
            className="w-full rounded bg-terminal-accent px-3 py-2 text-sm font-semibold text-black disabled:opacity-40"
          >
            Connect
          </button>
        </form>
      </div>
    </div>
  );
}
