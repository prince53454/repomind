"use client";

import { Page, PageHeader } from "@/components/layout/page";
import { EmptyState } from "@/components/ui/empty-state";
import { useAsync } from "@/lib/use-api";
import { api, type Organization } from "@/lib/api-client";

export function AdminView() {
  const orgs = useAsync<Organization[]>(() => api.organizations(), []);
  return (
    <Page>
      <PageHeader
        eyebrow="Admin"
        title="Admin panel"
        description="Organizations from the backend."
      />
      {orgs.status === "loading" && <p>Loading…</p>}
      {orgs.status === "error" && <p className="text-destructive">{orgs.error}</p>}
      {orgs.status === "empty" && <EmptyState title="No organizations" description="None yet." />}
      {orgs.status === "success" && (
        <ul className="space-y-2">
          {orgs.data.map((o) => (
            <li key={o.id} className="rounded border p-3">
              <span className="font-medium">{o.name}</span>{" "}
              <span className="text-muted-foreground">({o.slug})</span> — {o.role}
            </li>
          ))}
        </ul>
      )}
    </Page>
  );
}
