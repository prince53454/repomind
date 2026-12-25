"use client";

import { useState } from "react";
import type { ReactNode } from "react";
import { usePathname } from "next/navigation";

import { Sidebar } from "@/components/layout/sidebar";
import { Topbar } from "@/components/layout/topbar";
import type { BreadcrumbItem } from "@/components/layout/breadcrumbs";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { getPreviewRepository } from "@/data/preview/repositories";
import { getNavItemForPath } from "@/lib/navigation";

function breadcrumbsFor(pathname: string): BreadcrumbItem[] {
  const home: BreadcrumbItem = { label: "Workspace", href: "/dashboard" };

  if (pathname === "/design-system") {
    return [{ label: "Workspace", href: "/dashboard" }, { label: "Design system" }];
  }

  if (pathname === "/repositories") {
    return [home, { label: "Repositories" }];
  }

  if (pathname.startsWith("/repositories/")) {
    const id = decodeURIComponent(pathname.split("/")[2] ?? "");
    const repository = getPreviewRepository(id);
    return [
      home,
      { label: "Repositories", href: "/repositories" },
      { label: repository?.name ?? "Repository" },
    ];
  }

  if (pathname === "/settings/models") {
    return [home, { label: "Settings", href: "/settings" }, { label: "Models" }];
  }

  if (pathname === "/settings/integrations") {
    return [home, { label: "Settings", href: "/settings" }, { label: "Integrations" }];
  }

  const item = getNavItemForPath(pathname);
  if (item?.href === "/dashboard") {
    return [{ label: "Workspace" }, { label: "Dashboard" }];
  }
  if (item) {
    return [home, { label: item.label }];
  }

  return [home, { label: "Page" }];
}

function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  return (
    <div className="min-h-svh bg-background text-foreground lg:grid lg:grid-cols-[var(--sidebar-width)_minmax(0,1fr)]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[100] focus:rounded-md focus:bg-primary focus:px-3 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground focus:shadow-popover"
      >
        Skip to main content
      </a>

      <aside className="hidden h-svh border-r border-border bg-sidebar/70 backdrop-blur-xl lg:sticky lg:top-0 lg:block">
        <Sidebar />
      </aside>

      <div className="flex min-w-0 flex-col">
        <Topbar
          breadcrumbs={breadcrumbsFor(pathname)}
          onOpenSidebar={() => setMobileNavOpen(true)}
        />

        <main
          id="main-content"
          tabIndex={-1}
          className="flex-1 px-4 py-6 outline-none sm:px-6 lg:px-8 lg:py-8"
        >
          <div className="mx-auto w-full max-w-[90rem]">{children}</div>
        </main>

        <footer className="border-t border-border px-4 py-4 text-xs text-muted-foreground sm:px-6 lg:px-8">
          <div className="mx-auto flex max-w-[90rem] flex-wrap items-center justify-between gap-2">
            <span>RepoMind · v0.1.0</span>
            <span className="text-muted-foreground/70">
              Repository data is loaded from your RepoMind API.
            </span>
          </div>
        </footer>
      </div>

      <Sheet open={mobileNavOpen} onOpenChange={setMobileNavOpen}>
        <SheetContent side="left" className="p-0">
          <SheetTitle className="sr-only">Navigation</SheetTitle>
          <SheetDescription className="sr-only">Primary navigation for RepoMind.</SheetDescription>
          <Sidebar onNavigate={() => setMobileNavOpen(false)} />
        </SheetContent>
      </Sheet>
    </div>
  );
}

export { AppShell };
