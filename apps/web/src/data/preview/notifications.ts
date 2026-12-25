export type PreviewNotificationTone = "success" | "info" | "warning" | "danger";

export interface PreviewNotification {
  id: string;
  title: string;
  description: string;
  time: string;
  read: boolean;
  href: string;
  tone: PreviewNotificationTone;
}

export const PREVIEW_NOTIFICATIONS: PreviewNotification[] = [
  {
    id: "note-1",
    title: "Repair verified in preview",
    description: "rep-204 passed reproduction and the full regression suite.",
    time: "12 minutes ago",
    read: false,
    href: "/repairs",
    tone: "success",
  },
  {
    id: "note-2",
    title: "Debugging run needs review",
    description: "dbg-4818 finished hypothesis work with medium confidence.",
    time: "38 minutes ago",
    read: false,
    href: "/debugging",
    tone: "warning",
  },
  {
    id: "note-3",
    title: "Index refresh finished",
    description: "payments-api is ready with 4,210 indexed chunks.",
    time: "2 hours ago",
    read: true,
    href: "/repositories/payments-api",
    tone: "info",
  },
  {
    id: "note-4",
    title: "Security finding assigned",
    description: "A high severity preview finding needs triage in payments-api.",
    time: "Yesterday",
    read: true,
    href: "/security",
    tone: "danger",
  },
];
