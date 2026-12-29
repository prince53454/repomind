import type { ReadinessResponse } from "@repomind/shared-types";

import { isReadinessResponse } from "@repomind/shared-types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ?? "http://127.0.0.1:8000";

export type FetchLike = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

export function normalizeApiBaseUrl(value?: string): string {
  return (value ?? "").trim().replace(/\/+$/, "");
}

export function apiUrl(path: string, baseUrl?: string): string {
  const base = normalizeApiBaseUrl(baseUrl ?? API_BASE_URL);
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  if (!base) {
    return normalizedPath;
  }
  return `${base}${normalizedPath}`;
}

export function getCsrfToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.sessionStorage.getItem("repomind_csrf_token");
  } catch {
    return null;
  }
}

export function setCsrfToken(token: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (token) window.sessionStorage.setItem("repomind_csrf_token", token);
    else window.sessionStorage.removeItem("repomind_csrf_token");
  } catch {
    // Session storage may be unavailable in restricted browser contexts.
  }
}

export interface FetchReadinessOptions {
  fetcher?: FetchLike;
  baseUrl?: string;
  signal?: AbortSignal;
}

export async function fetchReadiness(
  options: FetchReadinessOptions = {},
): Promise<ReadinessResponse> {
  const fetcher = options.fetcher ?? fetch;
  const url = apiUrl("/api/v1/health/ready", options.baseUrl);
  const response = await fetcher(url, {
    method: "GET",
    cache: "no-store",
    signal: options.signal,
  });

  if (!response.ok && response.status !== 503) {
    throw new Error(`HTTP ${response.status}`);
  }

  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    throw new Error("unexpected response shape");
  }

  if (!isReadinessResponse(payload)) {
    throw new Error("unexpected response shape");
  }

  return payload;
}
