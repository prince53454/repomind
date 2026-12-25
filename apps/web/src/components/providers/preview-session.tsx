"use client";

import { createContext, useCallback, useContext, useMemo, useState } from "react";
import type { ReactNode } from "react";

export type PreviewRole = "admin" | "member";
export type PreviewAccess = PreviewRole | "signed-out";
export type PreviewAuthStatus = "authenticated" | "anonymous";

interface PreviewSessionValue {
  access: PreviewAccess;
  status: PreviewAuthStatus;
  role: PreviewRole;
  displayName: string;
  email: string;
  setAccess: (access: PreviewAccess) => void;
}

const PreviewSessionContext = createContext<PreviewSessionValue | null>(null);

export function PreviewSessionProvider({ children }: { children: ReactNode }) {
  // Local preview only. Real authentication and sessions are a later milestone.
  const [access, setAccessState] = useState<PreviewAccess>("admin");
  const setAccess = useCallback((next: PreviewAccess) => {
    setAccessState(next);
  }, []);

  const status: PreviewAuthStatus = access === "signed-out" ? "anonymous" : "authenticated";
  const role: PreviewRole = access === "member" ? "member" : "admin";

  const value = useMemo<PreviewSessionValue>(
    () => ({
      access,
      status,
      role,
      displayName: "Preview operator",
      email: "operator@preview.local",
      setAccess,
    }),
    [access, status, role, setAccess],
  );

  return <PreviewSessionContext.Provider value={value}>{children}</PreviewSessionContext.Provider>;
}

export function usePreviewSession(): PreviewSessionValue {
  const context = useContext(PreviewSessionContext);
  if (!context) {
    throw new Error("usePreviewSession must be used within PreviewSessionProvider");
  }
  return context;
}
