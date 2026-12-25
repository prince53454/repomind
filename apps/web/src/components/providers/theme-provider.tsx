"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useSyncExternalStore,
} from "react";
import type { ReactNode } from "react";

import {
  DEFAULT_THEME,
  isTheme,
  resolveTheme,
  THEME_STORAGE_KEY,
  type ResolvedTheme,
  type Theme,
} from "@/lib/theme";

interface ThemeContextValue {
  theme: Theme;
  resolvedTheme: ResolvedTheme;
  setTheme: (theme: Theme) => void;
}

interface ThemeSnapshot {
  theme: Theme;
  resolvedTheme: ResolvedTheme;
}

const SERVER_SNAPSHOT: ThemeSnapshot = {
  theme: DEFAULT_THEME,
  resolvedTheme: "dark",
};

const listeners = new Set<() => void>();
let initialized = false;
let systemTheme: ResolvedTheme = "dark";
let snapshot: ThemeSnapshot = SERVER_SNAPSHOT;

function readSystemTheme(): ResolvedTheme {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return "dark";
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function updateSnapshot(theme: Theme): void {
  snapshot = { theme, resolvedTheme: resolveTheme(theme, systemTheme) };
}

function emit(): void {
  for (const listener of listeners) {
    listener();
  }
}

function ensureClientState(): void {
  if (typeof window === "undefined" || initialized) {
    return;
  }
  initialized = true;
  systemTheme = readSystemTheme();
  let stored: string | null = null;
  try {
    stored = window.localStorage.getItem(THEME_STORAGE_KEY);
  } catch {
    stored = null;
  }
  updateSnapshot(isTheme(stored) ? stored : DEFAULT_THEME);
}

function subscribe(listener: () => void): () => void {
  ensureClientState();
  listeners.add(listener);

  const cleanups: (() => void)[] = [];

  if (typeof window !== "undefined") {
    if (typeof window.matchMedia === "function") {
      const mediaQuery = window.matchMedia("(prefers-color-scheme: dark)");
      const handleSystemChange = () => {
        systemTheme = mediaQuery.matches ? "dark" : "light";
        updateSnapshot(snapshot.theme);
        emit();
      };
      mediaQuery.addEventListener("change", handleSystemChange);
      cleanups.push(() => {
        mediaQuery.removeEventListener("change", handleSystemChange);
      });
    }

    const handleStorage = (event: StorageEvent) => {
      if (event.key !== THEME_STORAGE_KEY) {
        return;
      }
      const nextTheme = isTheme(event.newValue) ? event.newValue : DEFAULT_THEME;
      updateSnapshot(nextTheme);
      emit();
    };
    window.addEventListener("storage", handleStorage);
    cleanups.push(() => {
      window.removeEventListener("storage", handleStorage);
    });
  }

  return () => {
    listeners.delete(listener);
    for (const cleanup of cleanups) {
      cleanup();
    }
  };
}

function getSnapshot(): ThemeSnapshot {
  ensureClientState();
  return snapshot;
}

function getServerSnapshot(): ThemeSnapshot {
  return SERVER_SNAPSHOT;
}

function setStoredTheme(theme: Theme): void {
  ensureClientState();
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // Storage can be blocked in private or embedded contexts. State still updates.
  }
  updateSnapshot(theme);
  emit();
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const current = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);

  useEffect(() => {
    const root = document.documentElement;
    const isDark = current.resolvedTheme === "dark";
    root.classList.toggle("dark", isDark);
    root.dataset.theme = current.resolvedTheme;
    root.style.colorScheme = current.resolvedTheme;
  }, [current.resolvedTheme]);

  const setTheme = useCallback((theme: Theme) => {
    setStoredTheme(theme);
  }, []);

  const value = useMemo<ThemeContextValue>(
    () => ({
      theme: current.theme,
      resolvedTheme: current.resolvedTheme,
      setTheme,
    }),
    [current.theme, current.resolvedTheme, setTheme],
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeContextValue {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used within a ThemeProvider");
  }
  return context;
}
