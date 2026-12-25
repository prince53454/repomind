import type { Metadata } from "next";

import { RepairsView } from "@/app/repairs/repairs-view";

export const metadata: Metadata = {
  title: "Repairs",
};

export default function RepairsPage() {
  return <RepairsView />;
}
