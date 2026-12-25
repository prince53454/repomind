"use client";

import { Search } from "lucide-react";

import { useCommandPalette } from "@/components/layout/command-palette-provider";
import { Button, type ButtonProps } from "@/components/ui/button";

interface CommandPaletteTriggerProps {
  label?: string;
  variant?: ButtonProps["variant"];
  size?: ButtonProps["size"];
  className?: string;
}

function CommandPaletteTrigger({
  label = "Search workspace",
  variant = "outline",
  size = "sm",
  className,
}: CommandPaletteTriggerProps) {
  const { openPalette } = useCommandPalette();

  return (
    <Button type="button" variant={variant} size={size} className={className} onClick={openPalette}>
      <Search aria-hidden="true" className="size-3.5" />
      {label}
      <kbd className="ml-1 hidden rounded border border-border bg-muted/60 px-1.5 py-0.5 font-mono text-[10px] leading-4 text-muted-foreground sm:inline">
        Ctrl K
      </kbd>
    </Button>
  );
}

export { CommandPaletteTrigger };
export type { CommandPaletteTriggerProps };
