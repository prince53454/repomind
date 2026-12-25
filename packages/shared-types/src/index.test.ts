import { describe, expect, it } from "vitest";

import {
  API_ROUTES,
  isComponentHealth,
  isLivenessResponse,
  isReadinessResponse,
  type ReadinessResponse,
} from "./index";

function readyPayload(): ReadinessResponse {
  return {
    status: "ready",
    service: "api",
    version: "0.1.0",
    checks: {
      database: { status: "up", latency_ms: 1.2, detail: null },
      redis: { status: "up", latency_ms: 0.4, detail: null },
    },
  };
}

describe("health contract guards", () => {
  it("exports the API health routes", () => {
    expect(API_ROUTES.health.live).toBe("/api/v1/health/live");
    expect(API_ROUTES.health.ready).toBe("/api/v1/health/ready");
  });

  it("accepts a valid readiness payload", () => {
    expect(isReadinessResponse(readyPayload())).toBe(true);
  });

  it("accepts a not-ready payload with failure detail", () => {
    const payload = readyPayload();
    payload.status = "not_ready";
    payload.checks.database = { status: "down", latency_ms: 2.1, detail: "timed out" };

    expect(isReadinessResponse(payload)).toBe(true);
  });

  it("rejects unknown status, missing checks and negative latency", () => {
    const payload = readyPayload();
    payload.status = "not_ready";
    payload.checks.database = { status: "down", latency_ms: null, detail: null };

    expect(isReadinessResponse({ ...payload, status: "broken" })).toBe(false);
    expect(isReadinessResponse({ ...payload, checks: null })).toBe(false);
    expect(isComponentHealth({ status: "up", latency_ms: -1, detail: null })).toBe(false);
  });

  it("keeps liveness and readiness shapes separate", () => {
    const liveness = { status: "ok", service: "api", version: "0.1.0" };

    expect(isLivenessResponse(liveness)).toBe(true);
    expect(isLivenessResponse(readyPayload())).toBe(false);
    expect(isReadinessResponse(liveness)).toBe(false);
  });
});
