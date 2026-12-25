import type { Metadata } from "next";

import { RouteGuard } from "@/components/auth/route-guard";
import { AdminView } from "@/app/admin/admin-view";

export const metadata: Metadata = {
  title: "Admin",
};

export default function AdminPage() {
  return (
    <RouteGuard requiredRole="admin">
      <AdminView />
    </RouteGuard>
  );
}
