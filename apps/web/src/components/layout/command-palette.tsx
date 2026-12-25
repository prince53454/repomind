"use client";

import { useRouter } from "next/navigation";
import { Command } from "cmdk";
import {
  ArrowRight,
  ClipboardCopy,
  ExternalLink,
  FolderGit2,
  Monitor,
  Moon,
  Palette,
  Search,
  Sun,
} from "lucide-react";

import { useTheme } from "@/components/providers/theme-provider";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { useToast } from "@/components/ui/toast";
import { PREVIEW_REPOSITORIES } from "@/data/preview/repositories";
import { apiUrl } from "@/lib/api";
import { NAV_GROUPS } from "@/lib/navigation";
import { cn } from "@/lib/utils";

interface CommandPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

const groupClass =
  "[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-[11px] [&_[cmdk-group-heading]]:font-medium [&_[cmdk-group-heading]]:tracking-wide [&_[cmdk-group-heading]]:text-muted-foreground [&_[cmdk-group-heading]]:uppercase";

const itemClass =
  "flex cursor-default select-none items-center gap-2.5 rounded-md px-2 py-2 text-sm text-foreground outline-none data-[selected=true]:bg-accent data-[selected=true]:text-accent-foreground [&_svg]:size-4 [&_svg]:shrink-0 [&_svg]:text-muted-foreground";

function CommandPalette({ open, onOpenChange }: CommandPaletteProps) {
  const router = useRouter();
  const { setTheme } = useTheme();
  const { toast } = useToast();

  const run = (action: () => void) => {
    onOpenChange(false);
    action();
  };

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      toast({ title: "Page link copied", description: "The current URL is on your clipboard." });
    } catch {
      toast({
        variant: "error",
        title: "Copy failed",
        description: "Your browser blocked clipboard access. Copy the link from the address bar.",
      });
    }
  };

  const openApiReference = () => {
    window.open(apiUrl("/api/v1/docs"), "_blank", "noopener,noreferrer");
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        showCloseButton={false}
        className="top-[12vh] max-h-[76vh] translate-y-0 gap-0 overflow-hidden p-0 sm:max-w-xl"
      >
        <DialogTitle className="sr-only">Global search and command palette</DialogTitle>
        <DialogDescription className="sr-only">
          Search routes, preview repositories and workspace actions. Use arrow keys to move and
          Enter to run a command.
        </DialogDescription>
        <Command label="Global search and command palette" loop className="flex flex-col">
          <div className="flex items-center gap-2.5 border-b border-border px-4">
            <Search aria-hidden="true" className="size-4 shrink-0 text-muted-foreground" />
            <Command.Input
              autoFocus
              placeholder="Search pages, repositories and actions..."
              className="h-12 w-full bg-transparent text-sm text-foreground outline-none placeholder:text-muted-foreground"
            />
            <kbd className="hidden shrink-0 rounded border border-border bg-muted/60 px-1.5 py-0.5 font-mono text-[10px] leading-4 text-muted-foreground sm:inline">
              Esc
            </kbd>
          </div>
          <Command.List className="max-h-[52vh] overflow-y-auto overscroll-contain p-2">
            <Command.Empty className="px-2 py-8 text-center text-sm text-muted-foreground">
              No results. Try a page name, a repository or an action.
            </Command.Empty>

            {NAV_GROUPS.map((group) => (
              <Command.Group key={group.label} heading={group.label} className={groupClass}>
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Command.Item
                      key={item.href}
                      value={`${item.label} ${item.description} ${(item.keywords ?? []).join(" ")}`}
                      onSelect={() => {
                        run(() => router.push(item.href));
                      }}
                      className={itemClass}
                    >
                      <Icon aria-hidden="true" />
                      <span className="flex min-w-0 flex-1 flex-col">
                        <span className="truncate font-medium">{item.label}</span>
                        <span className="truncate text-xs text-muted-foreground">
                          {item.description}
                        </span>
                      </span>
                      <span className="hidden font-mono text-[11px] text-muted-foreground sm:inline">
                        {item.href}
                      </span>
                    </Command.Item>
                  );
                })}
              </Command.Group>
            ))}

            <Command.Group
              heading="Preview repositories"
              className={cn("border-t border-border pt-1", groupClass)}
            >
              {PREVIEW_REPOSITORIES.map((repository) => (
                <Command.Item
                  key={repository.id}
                  value={`${repository.owner}/${repository.name} ${repository.language} ${repository.framework} ${repository.description}`}
                  onSelect={() => {
                    run(() => router.push(`/repositories/${repository.id}`));
                  }}
                  className={itemClass}
                >
                  <FolderGit2 aria-hidden="true" />
                  <span className="flex min-w-0 flex-1 items-center gap-2">
                    <span className="truncate">
                      {repository.owner}/{repository.name}
                    </span>
                    <Badge variant="outline" className="shrink-0 text-[10px]">
                      Preview
                    </Badge>
                  </span>
                  <span className="hidden text-xs text-muted-foreground sm:inline">
                    {repository.language}
                  </span>
                </Command.Item>
              ))}
            </Command.Group>

            <Command.Group
              heading="Actions"
              className={cn("border-t border-border pt-1", groupClass)}
            >
              <Command.Item
                value="open design system components tokens"
                onSelect={() => {
                  run(() => router.push("/design-system"));
                }}
                className={itemClass}
              >
                <Palette aria-hidden="true" />
                <span className="flex-1">Open design system</span>
                <ArrowRight aria-hidden="true" className="size-3.5 text-muted-foreground" />
              </Command.Item>
              <Command.Item
                value="open api reference docs swagger"
                onSelect={() => {
                  run(openApiReference);
                }}
                className={itemClass}
              >
                <ExternalLink aria-hidden="true" />
                <span className="flex-1">Open API reference</span>
                <span className="text-[11px] text-muted-foreground">New tab</span>
              </Command.Item>
              <Command.Item
                value="copy current page link url clipboard"
                onSelect={() => {
                  run(() => {
                    void copyLink();
                  });
                }}
                className={itemClass}
              >
                <ClipboardCopy aria-hidden="true" />
                <span className="flex-1">Copy current page link</span>
              </Command.Item>
              <Command.Item
                value="switch theme light appearance"
                onSelect={() => {
                  run(() => setTheme("light"));
                }}
                className={itemClass}
              >
                <Sun aria-hidden="true" />
                <span className="flex-1">Switch to light theme</span>
              </Command.Item>
              <Command.Item
                value="switch theme dark appearance"
                onSelect={() => {
                  run(() => setTheme("dark"));
                }}
                className={itemClass}
              >
                <Moon aria-hidden="true" />
                <span className="flex-1">Switch to dark theme</span>
              </Command.Item>
              <Command.Item
                value="switch theme system device appearance"
                onSelect={() => {
                  run(() => setTheme("system"));
                }}
                className={itemClass}
              >
                <Monitor aria-hidden="true" />
                <span className="flex-1">Follow device theme</span>
              </Command.Item>
            </Command.Group>
          </Command.List>
          <div className="flex items-center justify-between gap-3 border-t border-border px-4 py-2.5 text-[11px] text-muted-foreground">
            <span className="hidden sm:inline">Routes and actions, plus preview repositories</span>
            <span className="sm:hidden">Search or jump to...</span>
            <span className="flex shrink-0 items-center gap-1.5">
              <kbd className="rounded border border-border bg-muted/60 px-1.5 py-0.5 font-mono text-[10px] leading-4">
                ↑↓
              </kbd>
              move
              <kbd className="ml-1 rounded border border-border bg-muted/60 px-1.5 py-0.5 font-mono text-[10px] leading-4">
                Enter
              </kbd>
              open
            </span>
          </div>
        </Command>
      </DialogContent>
    </Dialog>
  );
}

export { CommandPalette };
export type { CommandPaletteProps };
