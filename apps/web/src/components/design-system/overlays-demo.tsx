"use client";

import { useState } from "react";
import { Check, Copy, Eye, Info, MoreHorizontal, Sparkles, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useToast } from "@/components/ui/toast";

function OverlaysDemo() {
  const { toast } = useToast();
  const [hintsVisible, setHintsVisible] = useState(true);

  async function copyLabel() {
    try {
      await navigator.clipboard.writeText("RepoMind");
      toast({
        variant: "success",
        title: "Copied label",
        description: "“RepoMind” is on your clipboard.",
      });
    } catch {
      toast({
        variant: "error",
        title: "Copy failed",
        description: "Clipboard access is not available in this browser context.",
      });
    }
  }

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card className="py-5">
        <CardContent className="flex h-full flex-col gap-4 px-5">
          <div className="space-y-1">
            <h3 className="text-sm font-semibold tracking-tight text-foreground">
              Dropdown and tooltip
            </h3>
            <p className="text-sm leading-6 text-muted-foreground">
              Menus open with a click or keyboard, move with arrow keys and close on Escape.
              Tooltips appear on hover and keyboard focus.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="outline" size="sm">
                  <MoreHorizontal aria-hidden="true" className="size-4" />
                  Open menu
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="start" className="w-52">
                <DropdownMenuLabel>Preview actions</DropdownMenuLabel>
                <DropdownMenuItem
                  onSelect={() => {
                    void copyLabel();
                  }}
                >
                  <Copy aria-hidden="true" />
                  Copy label
                </DropdownMenuItem>
                <DropdownMenuCheckboxItem
                  checked={hintsVisible}
                  onCheckedChange={(checked) => setHintsVisible(checked === true)}
                >
                  <Eye aria-hidden="true" />
                  Show visual hints
                </DropdownMenuCheckboxItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem
                  variant="destructive"
                  onSelect={() => {
                    toast({
                      variant: "error",
                      title: "Destructive item selected",
                      description: "The menu closed. No data was changed.",
                    });
                  }}
                >
                  <Trash2 aria-hidden="true" />
                  Destructive item
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>

            <Tooltip>
              <TooltipTrigger asChild>
                <Button variant="ghost" size="sm">
                  Hover or focus
                </Button>
              </TooltipTrigger>
              <TooltipContent side="top">
                Tooltips are available to pointer and keyboard users.
              </TooltipContent>
            </Tooltip>

            <Tooltip>
              <TooltipTrigger asChild>
                <Button variant="ghost" size="icon-sm" aria-label="About tooltips">
                  <Info aria-hidden="true" className="size-4" />
                </Button>
              </TooltipTrigger>
              <TooltipContent side="top">Icon buttons keep a text label.</TooltipContent>
            </Tooltip>
          </div>

          <p className="mt-auto font-mono text-[11px] text-muted-foreground">
            visual hints: {hintsVisible ? "on" : "off"} · local preview state
          </p>
        </CardContent>
      </Card>

      <Card className="py-5">
        <CardContent className="flex h-full flex-col gap-4 px-5">
          <div className="space-y-1">
            <h3 className="text-sm font-semibold tracking-tight text-foreground">Modal dialog</h3>
            <p className="text-sm leading-6 text-muted-foreground">
              Dialogs trap focus, close on Escape or overlay click, and return focus to the trigger
              when closed.
            </p>
          </div>

          <div>
            <Dialog>
              <DialogTrigger asChild>
                <Button variant="outline" size="sm">
                  <Sparkles aria-hidden="true" className="size-4" />
                  Open dialog
                </Button>
              </DialogTrigger>
              <DialogContent size="sm">
                <DialogHeader>
                  <div className="mb-1 flex size-9 items-center justify-center rounded-lg border border-info-border bg-info-subtle text-info">
                    <Sparkles aria-hidden="true" className="size-4" strokeWidth={1.75} />
                  </div>
                  <DialogTitle>Dialog preview</DialogTitle>
                  <DialogDescription>
                    Focus stays inside this dialog. Press Escape or use the close button to dismiss
                    it. No data is changed.
                  </DialogDescription>
                </DialogHeader>
                <DialogFooter>
                  <DialogClose asChild>
                    <Button variant="outline" size="sm">
                      Cancel
                    </Button>
                  </DialogClose>
                  <DialogClose asChild>
                    <Button
                      size="sm"
                      onClick={() =>
                        toast({
                          variant: "success",
                          title: "Dialog confirmed",
                          description: "Focus returned to the trigger button.",
                        })
                      }
                    >
                      Confirm preview
                    </Button>
                  </DialogClose>
                </DialogFooter>
              </DialogContent>
            </Dialog>
          </div>

          <ul className="mt-auto space-y-1.5 text-xs leading-5 text-muted-foreground">
            <li className="flex items-start gap-2">
              <Check aria-hidden="true" className="mt-0.5 size-3.5 shrink-0 text-success" />
              Title and description are linked for screen readers.
            </li>
            <li className="flex items-start gap-2">
              <Check aria-hidden="true" className="mt-0.5 size-3.5 shrink-0 text-success" />
              Overlay click and Escape close the dialog.
            </li>
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}

export { OverlaysDemo };
