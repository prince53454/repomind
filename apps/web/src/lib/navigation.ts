import {
  BarChart3,
  Bot,
  Bug,
  Code2,
  FlaskConical,
  FolderGit2,
  GitBranch,
  LayoutDashboard,
  Settings,
  ShieldCheck,
  UserCog,
  BookOpen,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  description: string;
  keywords?: string[];
}

export interface NavGroup {
  label: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    label: "Command",
    items: [
      {
        label: "Command Centre",
        href: "/dashboard",
        icon: LayoutDashboard,
        description: "Live system overview and AI core",
        keywords: ["home", "overview", "status", "command"],
      },
      {
        label: "AI Assistant",
        href: "/agents",
        icon: Bot,
        description: "Conversational intelligence and agent runs",
        keywords: ["ai", "assistant", "chat", "agent"],
      },
    ],
  },
  {
    label: "Code",
    items: [
      {
        label: "Repositories",
        href: "/repositories",
        icon: FolderGit2,
        description: "Indexed repositories and snapshots",
        keywords: ["repos", "code", "index", "snapshots"],
      },
      {
        label: "Code Intelligence",
        href: "/workspace",
        icon: Code2,
        description: "Browse files and symbols",
        keywords: ["workspace", "files", "symbols", "code"],
      },
      {
        label: "Dependency Graph",
        href: "/repositories",
        icon: GitBranch,
        description: "Dependency and symbol graph",
        keywords: ["graph", "dependencies", "symbols"],
      },
    ],
  },
  {
    label: "Investigate",
    items: [
      {
        label: "Investigations",
        href: "/debugging",
        icon: Bug,
        description: "Debug reports and evidence",
        keywords: ["debug", "investigate", "bug", "evidence"],
      },
      {
        label: "Investigation Room",
        href: "/investigation-room",
        icon: Bug,
        description: "Advanced investigation workspace",
        keywords: ["investigation", "room", "evidence", "root cause"],
      },
      {
        label: "Agent Missions",
        href: "/agents",
        icon: Bot,
        description: "Active and past agent missions",
        keywords: ["missions", "agents", "runs"],
      },
      {
        label: "Test Lab",
        href: "/test-lab",
        icon: FlaskConical,
        description: "Static verification and results",
        keywords: ["tests", "lab", "verify"],
      },
    ],
  },
  {
    label: "Insights",
    items: [
      {
        label: "Reports",
        href: "/analytics",
        icon: BarChart3,
        description: "Analytics and trends",
        keywords: ["reports", "analytics", "metrics"],
      },
      {
        label: "Security",
        href: "/security",
        icon: ShieldCheck,
        description: "Findings and policy",
        keywords: ["security", "findings", "policy"],
      },
      {
        label: "Knowledge",
        href: "/knowledge",
        icon: BookOpen,
        description: "Symbols, docs and retrieval memory",
        keywords: ["knowledge", "docs", "memory"],
      },
    ],
  },
  {
    label: "System",
    items: [
      {
        label: "Settings",
        href: "/settings",
        icon: Settings,
        description: "Workspace, models and integrations",
        keywords: ["settings", "config"],
      },
      {
        label: "Admin",
        href: "/admin",
        icon: UserCog,
        description: "Members, roles and audit",
        keywords: ["admin", "users", "roles"],
      },
    ],
  },
];

export const FLAT_NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((group) => group.items);

export function getNavItemForPath(pathname: string): NavItem | undefined {
  const matches = FLAT_NAV_ITEMS.filter(
    (item) => pathname === item.href || pathname.startsWith(`${item.href}/`),
  ).sort((a, b) => b.href.length - a.href.length);
  return matches[0];
}
