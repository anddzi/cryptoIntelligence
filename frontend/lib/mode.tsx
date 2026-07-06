"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type Mode = "simple" | "expert";
const STORAGE_KEY = "cit.mode";

type Ctx = { mode: Mode; setMode: (m: Mode) => void; isExpert: boolean };
const ModeContext = createContext<Ctx>({ mode: "simple", setMode: () => {}, isExpert: false });

export function ModeProvider({ children }: { children: ReactNode }) {
  const [mode, setModeState] = useState<Mode>("simple");
  useEffect(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY) as Mode | null;
      if (saved === "simple" || saved === "expert") setModeState(saved);
    } catch {
      /* ignore */
    }
  }, []);
  const setMode = (next: Mode) => {
    setModeState(next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      /* ignore */
    }
  };
  return (
    <ModeContext.Provider value={{ mode, setMode, isExpert: mode === "expert" }}>
      {children}
    </ModeContext.Provider>
  );
}

export function useMode() {
  return useContext(ModeContext);
}

/** Render children only in Expert mode (advanced/raw detail). */
export function ExpertOnly({ children }: { children: ReactNode }) {
  const { isExpert } = useMode();
  return isExpert ? <>{children}</> : null;
}
