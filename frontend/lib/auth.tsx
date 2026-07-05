"use client";

/**
 * Auth token handling — memory only.
 * Per security rules the token is NEVER written to localStorage,
 * sessionStorage or cookies. The user pastes it once per browser session.
 */
import { createContext, useContext, useState, type ReactNode } from "react";

type AuthContextValue = {
  token: string | null;
  setToken: (token: string | null) => void;
};

const AuthContext = createContext<AuthContextValue>({ token: null, setToken: () => {} });

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  return <AuthContext.Provider value={{ token, setToken }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
