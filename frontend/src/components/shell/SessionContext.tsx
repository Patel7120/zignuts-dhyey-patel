"use client";

import { createContext, useContext, type ReactNode } from "react";
import type { MeOut } from "@/lib/types";

interface Session {
  me: MeOut;
  openAssistant: () => void;
}

const SessionContext = createContext<Session | null>(null);

export function SessionProvider({ value, children }: { value: Session; children: ReactNode }) {
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession must be used inside the app shell");
  return ctx;
}
