import { Badge } from "@/components/ui/badge";

type BadgeVariant = "success" | "danger" | "warning" | "info" | "outline" | "brand";

export function statusVariant(status: string): BadgeVariant {
  const normalized = status.toLowerCase();
  if (["succeeded", "completed", "passed", "resolved", "approved", "ready"].includes(normalized)) {
    return "success";
  }
  if (["failed", "critical", "high", "rejected", "rolled_back"].includes(normalized)) {
    return "danger";
  }
  if (
    ["running", "queued", "investigating", "investigated", "in_progress", "medium"].includes(
      normalized,
    )
  ) {
    return "warning";
  }
  if (["open", "proposed", "low"].includes(normalized)) {
    return "info";
  }
  return "outline";
}

export function StatusBadge({ status }: { status: string }) {
  return (
    <Badge variant={statusVariant(status)} className="capitalize">
      {status.replace(/_/g, " ")}
    </Badge>
  );
}
