import type { Metadata } from "next";

import { WorkspaceView } from "@/app/workspace/workspace-view";

export const metadata: Metadata = {
  title: "Code workspace",
};

interface WorkspacePageProps {
  searchParams: Promise<{ repo?: string | string[] }>;
}

export default async function WorkspacePage({ searchParams }: WorkspacePageProps) {
  const { repo } = await searchParams;
  const initialRepoId = typeof repo === "string" ? repo : undefined;
  return <WorkspaceView initialRepoId={initialRepoId} />;
}
