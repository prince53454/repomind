"use client";

import { CheckCircle2, Loader2, XCircle, Circle } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export type ActivityStep = {
  id: string;
  label: string;
  status: "pending" | "running" | "done" | "error";
  detail?: string;
};

function StepIcon({ status }: { status: ActivityStep["status"] }) {
  if (status === "running") {
    return <Loader2 className="size-4 animate-spin text-primary" aria-hidden="true" />;
  }
  if (status === "done") {
    return <CheckCircle2 className="size-4 text-success" aria-hidden="true" />;
  }
  if (status === "error") {
    return <XCircle className="size-4 text-destructive" aria-hidden="true" />;
  }
  return <Circle className="size-4 text-muted-foreground" aria-hidden="true" />;
}

export function ActivityFeed({
  title = "Live activity",
  steps,
}: {
  title?: string;
  steps: ActivityStep[];
}) {
  if (steps.length === 0) return null;
  return (
    <Card className="border-primary/20 bg-card/80">
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2 text-sm font-medium">
          <span className="size-2 animate-pulse rounded-full bg-primary" />
          {title}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <ol className="space-y-2">
          {steps.map((step) => (
            <li key={step.id} className="flex items-start gap-2 text-sm">
              <StepIcon status={step.status} />
              <div className="min-w-0 flex-1">
                <p className="font-medium text-foreground">{step.label}</p>
                {step.detail && <p className="text-xs text-muted-foreground">{step.detail}</p>}
              </div>
            </li>
          ))}
        </ol>
      </CardContent>
    </Card>
  );
}
