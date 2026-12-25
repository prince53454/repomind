import type { Metadata } from "next";

import { DebuggingView } from "@/app/debugging/debugging-view";

export const metadata: Metadata = {
  title: "Debugging",
};

export default function DebuggingPage() {
  return <DebuggingView />;
}
