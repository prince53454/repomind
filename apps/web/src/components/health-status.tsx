"use client";

import { useCallback, useEffect, useState } from "react";
import { Activity, RefreshCw } from "lucide-react";
import type { ReadinessResponse } from "@repomind/shared-types";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { Skeleton } from "@/components/ui/skeleton";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { fetchReadiness } from "@/lib/api";

type LoadState =
  | { phase: "loading" }
  | { phase: "loaded"; data: ReadinessResponse }
  | { phase: "error"; message: string };

const COMPONENT_LABELS: Record<string, string> = {
  database: "PostgreSQL + pgvector",
  redis: "Redis",
};

function componentLabel(name: string): string {
  return COMPONENT_LABELS[name] ?? name;
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Health check failed";
}

function HealthSkeleton() {
  return (
    <div aria-hidden="true" className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Skeleton className="h-5 w-20 rounded-full" />
          <Skeleton className="h-3.5 w-16" />
        </div>
        <Skeleton className="h-3.5 w-24" />
      </div>
      <div className="grid gap-2">
        {["database", "redis"].map((key) => (
          <div
            key={key}
            className="flex items-center justify-between gap-4 rounded-lg border border-border bg-muted/20 px-3 py-2.5"
          >
            <div className="flex items-center gap-2.5">
              <Skeleton className="size-2 rounded-full" />
              <Skeleton className="h-4 w-28" />
            </div>
            <div className="flex items-center gap-2">
              <Skeleton className="h-3.5 w-14" />
              <Skeleton className="h-5 w-20 rounded-full" />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function HealthStatus() {
  const [state, setState] = useState<LoadState>({ phase: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    const run = async () => {
      try {
        const data = await fetchReadiness({ signal: controller.signal });
        if (!controller.signal.aborted) {
          setState({ phase: "loaded", data });
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          setState({ phase: "error", message: errorMessage(error) });
        }
      }
    };
    void run();
    return () => {
      controller.abort();
    };
  }, []);

  const recheck = useCallback(async () => {
    setState({ phase: "loading" });
    try {
      const data = await fetchReadiness();
      setState({ phase: "loaded", data });
    } catch (error) {
      setState({ phase: "error", message: errorMessage(error) });
    }
  }, []);

  const loaded = state.phase === "loaded" ? state.data : null;
  const isReady = loaded?.status === "ready";
  const isLoading = state.phase === "loading";

  return (
    <Card className="overflow-hidden" aria-labelledby="service-health-title">
      <CardHeader className="flex flex-row items-start justify-between gap-4 space-y-0">
        <div className="space-y-1.5">
          <CardTitle id="service-health-title" className="flex items-center gap-2 text-base">
            <Activity
              aria-hidden="true"
              className="size-4 text-muted-foreground"
              strokeWidth={1.75}
            />
            Service health
          </CardTitle>
          <CardDescription>Live readiness probe from the FastAPI service.</CardDescription>
        </div>
        <Button
          variant="outline"
          size="sm"
          disabled={isLoading}
          loading={isLoading}
          onClick={() => {
            void recheck();
          }}
        >
          {!isLoading && <RefreshCw aria-hidden="true" className="size-3.5" />}
          Recheck
        </Button>
      </CardHeader>

      <CardContent aria-busy={isLoading} aria-live="polite" className="space-y-4">
        {isLoading && <HealthSkeleton />}

        {state.phase === "error" && (
          <ErrorState
            title="API unreachable"
            description={`${state.message}. Start the stack with Docker Compose, or run the API on port 8000.`}
            action={
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  void recheck();
                }}
              >
                <RefreshCw aria-hidden="true" className="size-3.5" />
                Retry
              </Button>
            }
          />
        )}

        {loaded && (
          <>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <StatusIndicator
                  variant={isReady ? "success" : "warning"}
                  label={isReady ? "Ready" : "Degraded"}
                />
                <span className="font-mono text-xs text-muted-foreground">
                  {loaded.service} v{loaded.version}
                </span>
              </div>
              <span className="text-xs text-muted-foreground">Readiness probe</span>
            </div>

            <dl className="grid gap-2">
              {Object.entries(loaded.checks).map(([name, check]) => (
                <div
                  key={name}
                  className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5 rounded-lg border border-border bg-muted/20 px-3 py-2.5 transition-colors hover:border-border-strong"
                >
                  <dt className="text-sm font-medium text-foreground">{componentLabel(name)}</dt>
                  <dd className="flex flex-wrap items-center justify-end gap-2 text-xs text-muted-foreground">
                    {check.detail && <span className="text-danger">{check.detail}</span>}
                    {check.latency_ms !== null && (
                      <span className="font-mono tabular-nums">
                        {check.latency_ms.toFixed(1)} ms
                      </span>
                    )}
                    <StatusIndicator
                      variant={check.status === "up" ? "success" : "danger"}
                      label={check.status === "up" ? "Operational" : "Unavailable"}
                    />
                  </dd>
                </div>
              ))}
            </dl>
          </>
        )}
      </CardContent>
    </Card>
  );
}
