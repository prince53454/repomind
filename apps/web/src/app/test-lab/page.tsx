import type { Metadata } from "next";

import { TestLabView } from "@/app/test-lab/test-lab-view";

export const metadata: Metadata = {
  title: "Test lab",
};

export default function TestLabPage() {
  return <TestLabView />;
}
