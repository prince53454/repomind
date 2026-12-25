export type ComponentStatus = "up" | "down";
export type ReadinessStatus = "ready" | "not_ready";

export interface ComponentHealth {
  status: ComponentStatus;
  latency_ms: number | null;
  detail: string | null;
}

export interface LivenessResponse {
  status: "ok";
  service: string;
  version: string;
}

export interface ReadinessResponse {
  status: ReadinessStatus;
  service: string;
  version: string;
  checks: Record<string, ComponentHealth>;
}

export const API_ROUTES = {
  health: {
    live: "/api/v1/health/live",
    ready: "/api/v1/health/ready",
  },
} as const;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isNonEmptyString(value: unknown): value is string {
  return typeof value === "string" && value.length > 0;
}

function isNullableLatency(value: unknown): value is number | null {
  return value === null || (typeof value === "number" && Number.isFinite(value) && value >= 0);
}

function isNullableString(value: unknown): value is string | null {
  return value === null || typeof value === "string";
}

export function isComponentHealth(value: unknown): value is ComponentHealth {
  if (!isRecord(value)) {
    return false;
  }
  return (
    (value.status === "up" || value.status === "down") &&
    isNullableLatency(value.latency_ms) &&
    isNullableString(value.detail)
  );
}

export function isLivenessResponse(value: unknown): value is LivenessResponse {
  return (
    isRecord(value) &&
    value.status === "ok" &&
    isNonEmptyString(value.service) &&
    isNonEmptyString(value.version)
  );
}

export function isReadinessResponse(value: unknown): value is ReadinessResponse {
  if (!isRecord(value)) {
    return false;
  }
  if (value.status !== "ready" && value.status !== "not_ready") {
    return false;
  }
  if (!isNonEmptyString(value.service) || !isNonEmptyString(value.version)) {
    return false;
  }
  if (!isRecord(value.checks)) {
    return false;
  }
  return Object.values(value.checks).every(isComponentHealth);
}
