export interface PreviewAdminUser {
  id: string;
  name: string;
  email: string;
  role: "Owner" | "Admin" | "Member" | "Viewer";
  status: "Active" | "Invited" | "Suspended";
  lastActive: string;
}

export const PREVIEW_ADMIN_USERS: PreviewAdminUser[] = [
  {
    id: "usr-1",
    name: "Preview operator",
    email: "operator@preview.local",
    role: "Owner",
    status: "Active",
    lastActive: "Now · preview session",
  },
  {
    id: "usr-2",
    name: "Maya Chen",
    email: "maya.chen@acme.example",
    role: "Admin",
    status: "Active",
    lastActive: "2 hours ago",
  },
  {
    id: "usr-3",
    name: "Jon Bell",
    email: "jon.bell@acme.example",
    role: "Member",
    status: "Active",
    lastActive: "Yesterday",
  },
  {
    id: "usr-4",
    name: "Priya Nair",
    email: "priya.nair@acme.example",
    role: "Member",
    status: "Invited",
    lastActive: "Invite sent",
  },
  {
    id: "usr-5",
    name: "Contract reviewer",
    email: "reviewer@partner.example",
    role: "Viewer",
    status: "Suspended",
    lastActive: "12 days ago",
  },
];

export interface PreviewAuditEvent {
  id: string;
  action: string;
  actor: string;
  target: string;
  time: string;
  category: "Access" | "Repository" | "Policy" | "Settings";
}

export const PREVIEW_AUDIT_EVENTS: PreviewAuditEvent[] = [
  {
    id: "evt-1",
    action: "Preview session opened",
    actor: "Preview operator",
    target: "Local workstation",
    time: "Just now",
    category: "Access",
  },
  {
    id: "evt-2",
    action: "Read-only connection checked",
    actor: "System",
    target: "acme/payments-api",
    time: "12 minutes ago",
    category: "Repository",
  },
  {
    id: "evt-3",
    action: "Verification policy reviewed",
    actor: "Maya Chen",
    target: "Verified label policy",
    time: "2 hours ago",
    category: "Policy",
  },
  {
    id: "evt-4",
    action: "Hosted model access kept off",
    actor: "Preview operator",
    target: "Model gateway",
    time: "Yesterday",
    category: "Settings",
  },
  {
    id: "evt-5",
    action: "Audit export preview opened",
    actor: "Maya Chen",
    target: "Audit log",
    time: "Yesterday",
    category: "Access",
  },
];
