"use client";

import { useEffect, useRef, useState } from "react";
import { Blocks, Inbox, RefreshCw } from "lucide-react";

import { Section, SectionHeader } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Skeleton } from "@/components/ui/skeleton";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { useToast, type ToastVariant } from "@/components/ui/toast";

const TOAST_DEMOS: {
  label: string;
  variant: ToastVariant;
  title: string;
  description: string;
}[] = [
  {
    label: "Success toast",
    variant: "success",
    title: "Changes applied",
    description: "Success toasts confirm completed work.",
  },
  {
    label: "Info toast",
    variant: "info",
    title: "Preview updated",
    description: "Info toasts share neutral updates.",
  },
  {
    label: "Warning toast",
    variant: "warning",
    title: "Review needed",
    description: "Warning toasts highlight attention without blocking.",
  },
  {
    label: "Error toast",
    variant: "error",
    title: "Request failed",
    description: "Error toasts explain what failed.",
  },
];

function FeedbackPanel() {
  const { toast } = useToast();
  const [loading, setLoading] = useState(false);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) {
        clearTimeout(timerRef.current);
      }
    };
  }, []);

  function previewLoading() {
    setLoading(true);
    if (timerRef.current) {
      clearTimeout(timerRef.current);
    }
    timerRef.current = setTimeout(() => setLoading(false), 1600);
  }

  return (
    <div className="space-y-8">
      <Section>
        <SectionHeader
          title="Status indicators"
          description="Each indicator pairs a dot with a text label, so color is never the only signal. The pulse marks a live state."
        />
        <Card className="py-5">
          <CardContent className="space-y-4 px-5">
            <div className="flex flex-wrap items-center gap-2.5">
              <StatusIndicator variant="success" label="Operational" pulse />
              <StatusIndicator variant="info" label="Syncing" />
              <StatusIndicator variant="warning" label="Degraded" />
              <StatusIndicator variant="danger" label="Unavailable" />
              <StatusIndicator variant="neutral" label="Inactive" />
            </div>
            <p className="text-xs leading-5 text-muted-foreground">
              The health card on the overview page maps each readiness check to the success or
              danger tone.
            </p>
          </CardContent>
        </Card>
      </Section>

      <Section>
        <SectionHeader
          title="Toast notifications"
          description="Toasts stack up to three at a time in the corner. Each one has a close button and an optional action."
        />
        <Card className="py-5">
          <CardContent className="space-y-4 px-5">
            <div className="flex flex-wrap gap-2">
              {TOAST_DEMOS.map((demo) => (
                <Button
                  key={demo.label}
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    toast({
                      variant: demo.variant,
                      title: demo.title,
                      description: demo.description,
                    })
                  }
                >
                  {demo.label}
                </Button>
              ))}
              <Button
                variant="ghost"
                size="sm"
                onClick={() =>
                  toast({
                    variant: "success",
                    title: "Preview copied",
                    description: "Action toasts can expose one follow-up.",
                    action: {
                      label: "Show info",
                      onClick: () => {
                        toast({
                          variant: "info",
                          title: "Action used",
                          description: "The toast action ran.",
                        });
                      },
                    },
                  })
                }
              >
                Toast with action
              </Button>
            </div>
            <p className="text-xs leading-5 text-muted-foreground">
              Toasts are announced to assistive technology and stay in the viewport on small
              screens.
            </p>
          </CardContent>
        </Card>
      </Section>

      <Section>
        <SectionHeader
          title="Loading skeletons"
          description="Skeletons keep layout stable while content loads. The shimmer stops when reduced motion is enabled."
        />
        <Card className="py-5">
          <CardContent className="space-y-4 px-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-sm leading-6 text-muted-foreground">
                Trigger the loading state to compare the skeleton with the loaded content.
              </p>
              <Button
                variant="outline"
                size="sm"
                onClick={previewLoading}
                disabled={loading}
                loading={loading}
              >
                Preview loading
              </Button>
            </div>

            <div
              role="status"
              aria-live="polite"
              aria-busy={loading}
              className="rounded-lg border border-border bg-muted/20 p-4"
            >
              {loading ? (
                <>
                  <span className="sr-only">Loading preview</span>
                  <div aria-hidden="true" className="space-y-4">
                    <div className="flex items-center justify-between gap-4">
                      <div className="flex items-center gap-3">
                        <Skeleton className="size-9 rounded-lg" />
                        <div className="space-y-2">
                          <Skeleton className="h-3.5 w-32" />
                          <Skeleton className="h-3 w-24" />
                        </div>
                      </div>
                      <Skeleton className="h-5 w-20 rounded-full" />
                    </div>
                    <div className="grid gap-2 sm:grid-cols-3">
                      {[0, 1, 2].map((item) => (
                        <div
                          key={item}
                          className="space-y-2 rounded-md border border-border bg-card/40 p-3"
                        >
                          <Skeleton className="h-3 w-16" />
                          <Skeleton className="h-4 w-24" />
                        </div>
                      ))}
                    </div>
                  </div>
                </>
              ) : (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <div className="flex size-9 items-center justify-center rounded-lg border border-border bg-card text-muted-foreground">
                        <Blocks aria-hidden="true" className="size-4" strokeWidth={1.75} />
                      </div>
                      <div>
                        <p className="text-sm font-medium text-foreground">Component preview</p>
                        <p className="text-xs text-muted-foreground">
                          Loaded state after the skeleton finishes.
                        </p>
                      </div>
                    </div>
                    <StatusIndicator variant="success" label="Ready" />
                  </div>
                  <dl className="grid gap-2 sm:grid-cols-3">
                    {[
                      ["Tokens", "12 core colors"],
                      ["Radius", "8 / 10 / 14 / 18px"],
                      ["Motion", "100–220ms"],
                    ].map(([term, value]) => (
                      <div key={term} className="rounded-md border border-border bg-card/40 p-3">
                        <dt className="text-[11px] tracking-wide text-muted-foreground uppercase">
                          {term}
                        </dt>
                        <dd className="mt-1 text-sm font-medium text-foreground">{value}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </Section>

      <Section>
        <SectionHeader
          title="Empty and error states"
          description="Both states explain what happened and keep one clear next step. The overview health card uses the error state in production."
        />
        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="py-5">
            <CardContent className="space-y-4 px-5">
              <p className="text-[11px] font-medium tracking-[0.12em] text-muted-foreground uppercase">
                Empty state
              </p>
              <EmptyState
                compact
                icon={Inbox}
                title="No results found"
                description="Empty states explain what is missing and offer one clear next step."
                action={
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      toast({
                        variant: "info",
                        title: "Empty state action",
                        description: "The action slot runs your view handler.",
                      })
                    }
                  >
                    Clear filters
                  </Button>
                }
              />
            </CardContent>
          </Card>

          <Card className="py-5">
            <CardContent className="space-y-4 px-5">
              <p className="text-[11px] font-medium tracking-[0.12em] text-muted-foreground uppercase">
                Error state
              </p>
              <ErrorState
                title="Could not load preview"
                description="Something went wrong while loading this preview. Your data is unchanged."
                action={
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      toast({
                        variant: "info",
                        title: "Retry requested",
                        description: "The error state action runs your retry handler.",
                      })
                    }
                  >
                    <RefreshCw aria-hidden="true" className="size-3.5" />
                    Retry
                  </Button>
                }
              />
              <p className="text-xs leading-5 text-muted-foreground">
                The table above uses the empty state when a filter has no matches.
              </p>
            </CardContent>
          </Card>
        </div>
      </Section>
    </div>
  );
}

export { FeedbackPanel };
