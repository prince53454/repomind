"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Blocks, BookOpen, ExternalLink, GitBranch } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { apiUrl } from "@/lib/api";
import { NAV_GROUPS } from "@/lib/navigation";
import { cn } from "@/lib/utils";

function navItemClass(active: boolean): string {
  return cn(
    "group relative flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
    active
      ? "bg-accent text-foreground shadow-[inset_0_0_0_1px_var(--border)]"
      : "text-muted-foreground hover:bg-accent/60 hover:text-foreground",
  );
}

const groupLabelClass =
  "px-2 pb-1.5 text-[11px] font-medium tracking-[0.14em] text-muted-foreground/80 uppercase";

interface SidebarProps {
  onNavigate?: () => void;
  className?: string;
}

function Sidebar({ onNavigate, className }: SidebarProps) {
  const pathname = usePathname();
  const docsUrl = apiUrl("/api/v1/docs");

  const isActive = (href: string) => pathname === href || pathname.startsWith(`${href}/`);

  return (
    <div data-slot="sidebar" className={cn("flex h-full flex-col", className)}>
      <div className="flex h-[var(--topbar-height)] shrink-0 items-center border-b border-border px-4">
        <Link
          href="/dashboard"
          onClick={onNavigate}
          className="group flex min-w-0 items-center gap-2.5 rounded-md pr-8 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <span className="flex size-8 shrink-0 items-center justify-center rounded-lg border border-border-strong bg-card text-foreground shadow-card transition-colors group-hover:border-brand/40">
            <GitBranch aria-hidden="true" className="size-4" strokeWidth={1.9} />
          </span>
          <span className="min-w-0">
            <span className="block truncate text-sm font-semibold tracking-tight text-foreground">
              RepoMind
            </span>
            <span className="block text-[11px] leading-4 text-muted-foreground">
              Developer intelligence
            </span>
          </span>
        </Link>
      </div>

      <nav aria-label="Primary navigation" className="flex-1 overflow-y-auto px-3 py-4">
        <div className="space-y-5">
          {NAV_GROUPS.map((group) => (
            <div key={group.label} className="space-y-1">
              <p className={groupLabelClass}>{group.label}</p>
              {group.items.map(({ label, href, icon: Icon }) => {
                const active = isActive(href);
                return (
                  <Link
                    key={`${group.label}-${label}-${href}`}
                    href={href}
                    onClick={onNavigate}
                    aria-current={active ? "page" : undefined}
                    className={navItemClass(active)}
                  >
                    <Icon
                      aria-hidden="true"
                      className={cn(
                        "size-4 shrink-0 transition-colors",
                        active ? "text-brand" : "text-muted-foreground group-hover:text-foreground",
                      )}
                    />
                    {label}
                  </Link>
                );
              })}
            </div>
          ))}

          <div className="space-y-1">
            <p className={groupLabelClass}>Resources</p>
            <Link
              href="/design-system"
              onClick={onNavigate}
              aria-current={isActive("/design-system") ? "page" : undefined}
              className={navItemClass(isActive("/design-system"))}
            >
              <Blocks
                aria-hidden="true"
                className={cn(
                  "size-4 shrink-0 transition-colors",
                  isActive("/design-system")
                    ? "text-brand"
                    : "text-muted-foreground group-hover:text-foreground",
                )}
              />
              Design system
            </Link>
            <a
              href={docsUrl}
              target="_blank"
              rel="noreferrer"
              onClick={onNavigate}
              className={navItemClass(false)}
            >
              <BookOpen
                aria-hidden="true"
                className="size-4 shrink-0 text-muted-foreground transition-colors group-hover:text-foreground"
              />
              <span className="flex-1">API reference</span>
              <ExternalLink
                aria-hidden="true"
                className="size-3.5 shrink-0 text-muted-foreground/70"
              />
            </a>
          </div>
        </div>
      </nav>

      <div className="shrink-0 border-t border-border p-3">
        <div className="rounded-lg border border-border bg-card/60 p-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-medium text-foreground">Connected workspace</span>
            <Badge variant="outline" className="px-1.5 py-0 font-mono text-[10px]">
              v0.1.0
            </Badge>
          </div>
          <p className="mt-1.5 text-xs leading-5 text-muted-foreground">
            Data comes from your RepoMind API. Service health is shown on the dashboard.
          </p>
        </div>
      </div>
    </div>
  );
}

export { Sidebar };
export type { SidebarProps };
