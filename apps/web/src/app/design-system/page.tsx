import type { Metadata } from "next";

import { DesignSystemView } from "@/components/design-system/design-system-view";

export const metadata: Metadata = {
  title: "Design system",
  description:
    "Tokens, reusable components and interaction states for the RepoMind developer intelligence platform.",
};

export default function DesignSystemPage() {
  return <DesignSystemView />;
}
