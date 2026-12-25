import { describe, expect, it, vi } from "vitest";

import { apiUrl, fetchReadiness, normalizeApiBaseUrl, type FetchLike } from "./api";

function readinessResponse(status: 200 | 503, readiness: "ready" | "not_ready"): Response {
  return new Response(
    JSON.stringify({
      status: readiness,
      service: "api",
      version: "0.1.0",
      checks: {
        database: {
          status: readiness === "ready" ? "up" : "down",
          latency_ms: 1.2,
          detail: readiness === "ready" ? null : "check failed: TimeoutError",
        },
        redis: { status: "up", latency_ms: 0.4, detail: null },
      },
    }),
    { status, headers: { "Content-Type": "application/json" } },
  );
}

describe("apiUrl", () => {
  it("strips trailing slashes from base URLs", () => {
    expect(normalizeApiBaseUrl(" http://localhost:8000/ ")).toBe("http://localhost:8000");
    expect(normalizeApiBaseUrl(undefined)).toBe("");
  });

  it("joins base URL and path", () => {
    expect(apiUrl("api/v1/health/live", "http://localhost:8000/")).toBe(
      "http://localhost:8000/api/v1/health/live",
    );
    expect(apiUrl("/api/v1/health/ready", "")).toBe("/api/v1/health/ready");
  });
});

describe("fetchReadiness", () => {
  it("parses a ready response and calls the readiness route", async () => {
    const fetcher = vi.fn<FetchLike>(async () => readinessResponse(200, "ready"));

    const result = await fetchReadiness({ fetcher, baseUrl: "http://api.test/" });

    expect(result.status).toBe("ready");
    expect(fetcher).toHaveBeenCalledWith(
      "http://api.test/api/v1/health/ready",
      expect.objectContaining({ method: "GET", cache: "no-store" }),
    );
  });

  it("accepts a 503 response with the not-ready payload", async () => {
    const fetcher = vi.fn<FetchLike>(async () => readinessResponse(503, "not_ready"));

    const result = await fetchReadiness({ fetcher, baseUrl: "" });

    expect(result.status).toBe("not_ready");
    expect(result.checks["database"]).toMatchObject({ status: "down" });
  });

  it("rejects malformed payloads", async () => {
    const fetcher = vi.fn<FetchLike>(
      async () => new Response(JSON.stringify({ status: "ready" }), { status: 200 }),
    );

    await expect(fetchReadiness({ fetcher, baseUrl: "" })).rejects.toThrow(
      "unexpected response shape",
    );
  });

  it("rejects unexpected server errors", async () => {
    const fetcher = vi.fn<FetchLike>(async () => new Response("oops", { status: 500 }));

    await expect(fetchReadiness({ fetcher, baseUrl: "" })).rejects.toThrow("HTTP 500");
  });
});
