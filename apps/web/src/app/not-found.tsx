import type { Metadata } from "next";
import Link from "next/link";
import { Compass } from "lucide-react";

import { Page } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";

export const metadata: Metadata = {
  title: "Page not found",
};

export default function NotFound() {
  return (
    <Page>
      <Card className="mx-auto mt-6 w-full max-w-xl">
        <CardContent>
          <EmptyState
            icon={Compass}
            title="Page not found"
            description="This route does not exist in the RepoMind shell. Check the address or return to the dashboard."
            action={
              <Button asChild size="sm">
                <Link href="/dashboard">Back to dashboard</Link>
              </Button>
            }
          />
        </CardContent>
      </Card>
    </Page>
  );
}
