"use client";

import { Page, PageHeader } from "@/components/layout/page";
import { EmptyState } from "@/components/ui/empty-state";
import { useAsync } from "@/lib/use-api";
import { api } from "@/lib/api-client";

export function SettingsView() {
  const me = useAsync(() => api.me(), []);
  return (
    <Page>
      <PageHeader eyebrow="Settings" title="Settings" description="Account preferences." />
      {me.status === "loading" && <p>Loading…</p>}
      {me.status === "error" && <p className="text-destructive">{me.error}</p>}
      {me.status === "success" && (
        <div className="space-y-2">
          <p>
            <strong>Email:</strong> {me.data.user.email}
          </p>
          <p>
            <strong>Name:</strong> {me.data.user.full_name ?? "—"}
          </p>
          <p>
            <strong>Verified:</strong> {String(me.data.user.is_verified)}
          </p>
        </div>
      )}
      {me.status === "empty" && <EmptyState title="No data" description="—" />}
    </Page>
  );
}
