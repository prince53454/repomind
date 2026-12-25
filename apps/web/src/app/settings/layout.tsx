import type { ReactNode } from "react";

import { RouteGuard } from "@/components/auth/route-guard";
import { Page, PageHeader } from "@/components/layout/page";
import { PreviewBanner } from "@/components/layout/preview-banner";
import { SettingsNav } from "@/app/settings/settings-nav";

export default function SettingsLayout({ children }: { children: ReactNode }) {
  return (
    <RouteGuard>
      <Page>
        <PageHeader
          eyebrow="Workspace"
          title="Settings"
          description="Workspace defaults, model routes and connected services. Every change here is local to the preview session."
        />
        <PreviewBanner>
          Settings values on these routes are sample preview data. Changes stay in this tab and are
          not sent to the backend.
        </PreviewBanner>
        <SettingsNav />
        {children}
      </Page>
    </RouteGuard>
  );
}
