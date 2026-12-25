import type { Metadata } from "next";

import { RepositoryDetailView } from "@/app/repositories/[id]/repository-detail-view";

interface RepositoryPageProps {
  params: Promise<{ id: string }>;
}

export const metadata: Metadata = {
  title: "Repository",
};

export default async function RepositoryDetailPage({ params }: RepositoryPageProps) {
  const { id } = await params;
  return <RepositoryDetailView repositoryId={id} />;
}
