"use client";

import type { ReactNode } from "react";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { apiUrl, getCsrfToken, setCsrfToken } from "@/lib/api";
import { refreshSession, setAccessToken as syncApiAccessToken } from "@/lib/api-client";

export interface AuthUser {
  id: string;
  email: string;
  full_name: string | null;
  is_verified: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  accessToken: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName?: string) => Promise<void>;
  verifyEmail: (token: string) => Promise<void>;
  requestPasswordReset: (email: string) => Promise<{ resetToken: string | null }>;
  resetPassword: (token: string, newPassword: string) => Promise<void>;
  updateProfile: (fullName: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<boolean>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
  accessToken?: string | null,
): Promise<T> {
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }
  const csrf = getCsrfToken();
  if (csrf && init.method && init.method !== "GET") {
    headers.set("X-CSRF-Token", csrf);
  }

  const response = await fetch(apiUrl(path), {
    ...init,
    headers,
    credentials: "include",
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed with status ${response.status}`);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refresh = useCallback(async (): Promise<boolean> => {
    try {
      const token = await refreshSession();
      if (!token) {
        setAccessToken(null);
        syncApiAccessToken(null);
        setCsrfToken(null);
        setUser(null);
        return false;
      }
      setAccessToken(token);
      const me = await apiFetch<{ user: AuthUser }>("/api/v1/auth/me", {}, token);
      setUser(me.user);
      return true;
    } catch {
      setAccessToken(null);
      syncApiAccessToken(null);
      setCsrfToken(null);
      setUser(null);
      return false;
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh().finally(() => setIsLoading(false));
  }, [refresh]);

  const login = useCallback(async (email: string, password: string) => {
    const result = await apiFetch<{
      access_token: string;
      csrf_token: string;
      user: AuthUser;
    }>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setAccessToken(result.access_token);
    syncApiAccessToken(result.access_token);
    setCsrfToken(result.csrf_token);
    setUser(result.user);
  }, []);

  const register = useCallback(
    async (email: string, password: string, fullName?: string) => {
      await apiFetch("/api/v1/auth/register", {
        method: "POST",
        body: JSON.stringify({ email, password, full_name: fullName || null }),
      });
      await login(email, password);
    },
    [login],
  );

  const verifyEmail = useCallback(async (token: string) => {
    await apiFetch("/api/v1/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token }),
    });
  }, []);

  const requestPasswordReset = useCallback(async (email: string) => {
    const result = await apiFetch<{ reset_token: string | null }>(
      "/api/v1/auth/request-password-reset",
      {
        method: "POST",
        body: JSON.stringify({ email }),
      },
    );
    return { resetToken: result.reset_token };
  }, []);

  const resetPassword = useCallback(async (token: string, newPassword: string) => {
    await apiFetch("/api/v1/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token, new_password: newPassword }),
    });
  }, []);

  const updateProfile = useCallback(
    async (fullName: string) => {
      const result = await apiFetch<{ user: AuthUser }>(
        "/api/v1/auth/me",
        {
          method: "PATCH",
          body: JSON.stringify({ full_name: fullName }),
        },
        accessToken,
      );
      setUser(result.user);
    },
    [accessToken],
  );

  const logout = useCallback(async () => {
    try {
      await apiFetch("/api/v1/auth/logout", { method: "POST" }, accessToken);
    } finally {
      setAccessToken(null);
      syncApiAccessToken(null);
      setCsrfToken(null);
      setUser(null);
    }
  }, [accessToken]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      accessToken,
      isLoading,
      isAuthenticated: Boolean(user && accessToken),
      login,
      register,
      verifyEmail,
      requestPasswordReset,
      resetPassword,
      updateProfile,
      logout,
      refresh,
    }),
    [
      accessToken,
      isLoading,
      login,
      logout,
      refresh,
      register,
      resetPassword,
      updateProfile,
      user,
      verifyEmail,
      requestPasswordReset,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}
