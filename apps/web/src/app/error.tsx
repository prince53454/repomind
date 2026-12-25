"use client";

import { useEffect } from "react";
import Link from "next/link";
import { RotateCcw } from "lucide-react";

import { Page } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";

export default function RouteError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <Page>
      <Card className="mx-auto mt-6 w-full max-w-xl">
        <CardHeader>
          <CardTitle className="text-lg">Something went wrong</CardTitle>
          <CardDescription>
            This route hit an unexpected error. The sidebar and top bar still work, so you can move
            to another page.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <ErrorState
            title="This page could not render"
            description={error.message || "An unexpected client error occurred."}
            action={
              <Button variant="outline" size="sm" onClick={reset}>
                <RotateCcw aria-hidden="true" className="size-3.5" />
                Try again
              </Button>
            }
          />
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="outline" size="sm" asChild>
              <Link href="/dashboard">Back to dashboard</Link>
            </Button>
            {error.digest ? (
              <span className="font-mono text-[11px] text-muted-foreground">
                Digest {error.digest}
              </span>
            ) : null}
          </div>
        </CardContent>
      </Card>
    </Page>
  );
}
