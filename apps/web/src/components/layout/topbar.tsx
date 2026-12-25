"use client";

import { Menu, Search } from "lucide-react";

import { Breadcrumbs, type BreadcrumbItem } from "@/components/layout/breadcrumbs";
import { useCommandPalette } from "@/components/layout/command-palette-provider";
import { NotificationsMenu } from "@/components/layout/notifications-menu";
import { UserMenu } from "@/components/layout/user-menu";
import { ThemeSwitcher } from "@/components/theme-switcher";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

interface TopbarProps {
  breadcrumbs: BreadcrumbItem[];
  onOpenSidebar: () => void;
}

function Topbar({ breadcrumbs, onOpenSidebar }: TopbarProps) {
  const { openPalette } = useCommandPalette();

  return (
    <header className="sticky top-0 z-40 flex h-[var(--topbar-height)] shrink-0 items-center border-b border-border bg-background/80 px-4 backdrop-blur-xl sm:px-6 lg:px-8">
      <div className="mx-auto flex w-full max-w-[90rem] items-center gap-2 sm:gap-3">
        <Tooltip>
          <TooltipTrigger asChild>
            <Button
              variant="ghost"
              size="icon-sm"
              className="lg:hidden"
              aria-label="Open navigation menu"
              onClick={onOpenSidebar}
            >
              <Menu aria-hidden="true" className="size-4" />
            </Button>
          </TooltipTrigger>
          <TooltipContent side="bottom">Open navigation</TooltipContent>
        </Tooltip>

        <Breadcrumbs items={breadcrumbs} className="hidden min-w-0 flex-1 sm:block" />

        <div className="flex min-w-0 flex-1 items-center justify-end gap-1 md:ml-auto md:flex-none sm:gap-1.5">
          <button
            type="button"
            onClick={openPalette}
            aria-label="Open global search and command palette"
            className="hidden h-8 w-44 items-center gap-2 rounded-md border border-input bg-field px-2.5 text-xs text-muted-foreground shadow-xs transition-colors hover:border-border-strong hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring md:flex lg:w-56 xl:w-64"
          >
            <Search aria-hidden="true" className="size-3.5 shrink-0" />
            <span className="flex-1 truncate text-left">Search or jump to...</span>
            <kbd className="shrink-0 rounded border border-border bg-muted/60 px-1.5 py-0.5 font-mono text-[10px] leading-4">
              Ctrl K
            </kbd>
          </button>

          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="ghost"
                size="icon-sm"
                className="md:hidden"
                aria-label="Open global search"
                onClick={openPalette}
              >
                <Search aria-hidden="true" className="size-4" />
              </Button>
            </TooltipTrigger>
            <TooltipContent side="bottom">Search (Ctrl K)</TooltipContent>
          </Tooltip>

          <NotificationsMenu />
          <ThemeSwitcher />
          <UserMenu />
        </div>
      </div>
    </header>
  );
}

export { Topbar };
