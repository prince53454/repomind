"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Cpu, Plug, SlidersHorizontal } from "lucide-react";

import { cn } from "@/lib/utils";

const SETTINGS_ITEMS = [
  {
    href: "/settings",
    label: "General",
    description: "Workspace defaults and verification policy",
    icon: SlidersHorizontal,
  },
  {
    href: "/settings/models",
    label: "Models",
    description: "Local routes and hosted model access",
    icon: Cpu,
  },
  {
    href: "/settings/integrations",
    label: "Integrations",
    description: "Source control, runtime and notifications",
    icon: Plug,
  },
];

function SettingsNav() {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Settings sections"
      className="flex flex-col gap-1 rounded-xl border border-border bg-card p-2 shadow-card sm:flex-row sm:items-stretch"
    >
      {SETTINGS_ITEMS.map((item) => {
        const active = pathname === item.href;
        const Icon = item.icon;
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex min-w-0 flex-1 items-center gap-2.5 rounded-lg px-3 py-2.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              active
                ? "bg-accent text-foreground shadow-[inset_0_0_0_1px_var(--border)]"
                : "text-muted-foreground hover:bg-accent/60 hover:text-foreground",
            )}
          >
            <Icon
              aria-hidden="true"
              className={cn("size-4 shrink-0", active ? "text-brand" : "text-muted-foreground")}
            />
            <span className="min-w-0">
              <span className="block text-sm font-medium">{item.label}</span>
              <span className="hidden truncate text-xs text-muted-foreground lg:block">
                {item.description}
              </span>
            </span>
          </Link>
        );
      })}
    </nav>
  );
}

export { SettingsNav };
