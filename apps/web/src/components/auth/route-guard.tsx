"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { LockKeyhole, ShieldAlert } from "lucide-react";

import { PreviewBanner } from "@/components/layout/preview-banner";
import { Page } from "@/components/layout/page";
import { usePreviewSession, type PreviewRole } from "@/components/providers/preview-session";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface RouteGuardProps {
  children: ReactNode;
  requiredRole?: PreviewRole;
}

function RouteGuard({ children, requiredRole }: RouteGuardProps) {
  const { status, role, setAccess } = usePreviewSession();

  if (status === "anonymous") {
    return (
      <Page>
        <Card className="mx-auto mt-6 w-full max-w-lg">
          <CardHeader>
            <div className="mb-2 flex size-10 items-center justify-center rounded-xl border border-border bg-muted/40 text-muted-foreground">
              <LockKeyhole aria-hidden="true" className="size-4" strokeWidth={1.75} />
            </div>
            <CardTitle className="text-lg">Sign in required</CardTitle>
            <CardDescription>
              This route is protected. The preview session is signed out, so the page is blocked
              before its content renders.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <PreviewBanner>
              Route protection placeholder. Real authentication and permissions connect in a later
              milestone. Use the user menu to change the preview access state.
            </PreviewBanner>
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                onClick={() => {
                  setAccess("admin");
                }}
              >
                Restore preview session
              </Button>
              <Button variant="outline" size="sm" asChild>
                <Link href="/dashboard">Back to dashboard</Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      </Page>
    );
  }

  if (requiredRole === "admin" && role !== "admin") {
    return (
      <Page>
        <Card className="mx-auto mt-6 w-full max-w-lg">
          <CardHeader>
            <div className="mb-2 flex size-10 items-center justify-center rounded-xl border border-warning-border bg-warning-subtle text-warning">
              <ShieldAlert aria-hidden="true" className="size-4" strokeWidth={1.75} />
            </div>
            <CardTitle className="text-lg">Admin access required</CardTitle>
            <CardDescription>
              This route needs the admin preview role. You are currently using the member preview
              role.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <PreviewBanner>
              Route protection placeholder. A real role check will use signed session claims from
              the identity service.
            </PreviewBanner>
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                onClick={() => {
                  setAccess("admin");
                }}
              >
                Switch to admin preview
              </Button>
              <Button variant="outline" size="sm" asChild>
                <Link href="/dashboard">Back to dashboard</Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      </Page>
    );
  }

  return <>{children}</>;
}

export { RouteGuard };
export type { RouteGuardProps };
