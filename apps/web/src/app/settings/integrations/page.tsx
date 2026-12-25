import type { Metadata } from "next";

import { IntegrationsView } from "@/app/settings/integrations/integrations-view";

export const metadata: Metadata = {
  title: "Integrations",
};

export default function IntegrationsPage() {
  return <IntegrationsView />;
}
