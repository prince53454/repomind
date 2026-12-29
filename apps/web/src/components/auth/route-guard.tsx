"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { LockKeyhole, ShieldAlert } from "lucide-react";

import { Page } from "@/components/layout/page";
import { useAuth } from "@/components/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type Organization } from "@/lib/api-client";
import { useAsync } from "@/lib/use-api";

interface RouteGuardProps {
  children: ReactNode;
  requiredRole?: "admin";
}

function RouteGuard({ children, requiredRole }: RouteGuardProps) {
  const { user, isLoading, isAuthenticated } = useAuth();
  const organizations = useAsync<Organization[]>(
    () => (isAuthenticated ? api.organizations() : Promise.resolve([])),
    [user?.id, isAuthenticated],
  );

  if (isLoading) {
    return <p className="p-6 text-sm text-muted-foreground">Checking your session…</p>;
  }

  if (!isAuthenticated) {
    return (
      <Page>
        <Card className="mx-auto mt-6 w-full max-w-lg">
          <CardHeader>
            <div className="mb-2 flex size-10 items-center justify-center rounded-xl border border-border bg-muted/40 text-muted-foreground">
              <LockKeyhole aria-hidden="true" className="size-4" strokeWidth={1.75} />
            </div>
            <CardTitle className="text-lg">Sign in required</CardTitle>
            <CardDescription>Sign in to access this part of your workspace.</CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild size="sm">
              <Link href="/auth/login">Sign in</Link>
            </Button>
          </CardContent>
        </Card>
      </Page>
    );
  }

  if (requiredRole === "admin") {
    if (organizations.status === "loading") {
      return <p className="p-6 text-sm text-muted-foreground">Checking permissions…</p>;
    }
    if (organizations.status === "error") {
      return <p className="p-6 text-sm text-destructive">{organizations.error}</p>;
    }
    const canAdmin =
      organizations.status === "success" &&
      organizations.data.some(
        (organization) => organization.role === "owner" || organization.role === "admin",
      );
    if (!canAdmin) {
      return (
        <Page>
          <Card className="mx-auto mt-6 w-full max-w-lg">
            <CardHeader>
              <div className="mb-2 flex size-10 items-center justify-center rounded-xl border border-warning-border bg-warning-subtle text-warning">
                <ShieldAlert aria-hidden="true" className="size-4" strokeWidth={1.75} />
              </div>
              <CardTitle className="text-lg">Admin access required</CardTitle>
              <CardDescription>
                Your account does not have an owner or admin role in any organization.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button asChild size="sm" variant="outline">
                <Link href="/dashboard">Back to dashboard</Link>
              </Button>
            </CardContent>
          </Card>
        </Page>
      );
    }
  }

  return <>{children}</>;
}

export { RouteGuard };
export type { RouteGuardProps };
