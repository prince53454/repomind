import type { Metadata } from "next";

import { RepositoriesView } from "@/app/repositories/repositories-view";

export const metadata: Metadata = {
  title: "Repositories",
};

export default function RepositoriesPage() {
  return <RepositoriesView />;
}
