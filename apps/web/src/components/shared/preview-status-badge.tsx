import { Badge, type BadgeProps } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

type BadgeVariant = NonNullable<BadgeProps["variant"]>;

const STATUS_TONE: Record<string, BadgeVariant> = {
  Ready: "success",
  Indexing: "info",
  Review: "warning",
  Completed: "success",
  "In progress": "info",
  "Needs review": "warning",
  Failed: "danger",
  Verified: "success",
  Passed: "success",
  Flaky: "warning",
  Active: "success",
  Paused: "warning",
  Draft: "outline",
  Open: "danger",
  "In review": "warning",
  Resolved: "success",
  High: "danger",
  Medium: "warning",
  Low: "info",
  Local: "success",
  "Hosted · off": "outline",
  Invited: "info",
  Suspended: "danger",
  Owner: "brand",
  Admin: "info",
  Member: "outline",
  Viewer: "outline",
};

function PreviewStatusBadge({ status, className }: { status: string; className?: string }) {
  return (
    <Badge
      variant={STATUS_TONE[status] ?? "outline"}
      className={cn("whitespace-nowrap", className)}
    >
      {status}
    </Badge>
  );
}

export { PreviewStatusBadge };
