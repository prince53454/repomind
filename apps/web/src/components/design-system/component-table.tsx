"use client";

import { useState } from "react";
import { Blocks, Copy, Eye, MoreHorizontal, Search, SearchX } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { StatusIndicator } from "@/components/ui/status-indicator";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useToast } from "@/components/ui/toast";

interface ComponentRow {
  name: string;
  group: string;
  status: string;
  description: string;
}

const COMPONENT_ROWS: ComponentRow[] = [
  {
    name: "Button",
    group: "Actions",
    status: "Stable",
    description: "Actions in several variants and sizes, with loading and disabled states.",
  },
  {
    name: "Input",
    group: "Forms",
    status: "Stable",
    description: "Text fields, textareas, selects, labels and checkboxes with validation styles.",
  },
  {
    name: "Dropdown menu",
    group: "Overlays",
    status: "Stable",
    description: "Keyboard navigable menus with checkbox, radio and destructive items.",
  },
  {
    name: "Dialog",
    group: "Overlays",
    status: "Stable",
    description: "Modal dialogs with focus trapping, Escape close and focus return.",
  },
  {
    name: "Tabs",
    group: "Navigation",
    status: "Stable",
    description: "Accessible tab lists with arrow-key navigation and responsive overflow.",
  },
  {
    name: "Tooltip",
    group: "Overlays",
    status: "Stable",
    description: "Short hints shown on hover and keyboard focus.",
  },
  {
    name: "Toast",
    group: "Feedback",
    status: "Stable",
    description: "Stacked notifications with variants, an action slot and dismiss controls.",
  },
  {
    name: "Table",
    group: "Data",
    status: "Stable",
    description: "Responsive tables with horizontal scroll, row actions and empty states.",
  },
];

function ComponentTable() {
  const { toast } = useToast();
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<ComponentRow | null>(null);
  const [detailsOpen, setDetailsOpen] = useState(false);

  const normalized = query.trim().toLowerCase();
  const filtered =
    normalized.length === 0
      ? COMPONENT_ROWS
      : COMPONENT_ROWS.filter(
          (row) =>
            row.name.toLowerCase().includes(normalized) ||
            row.group.toLowerCase().includes(normalized),
        );

  async function copyName(name: string) {
    try {
      await navigator.clipboard.writeText(name);
      toast({
        variant: "success",
        title: "Copied component name",
        description: `${name} is on your clipboard.`,
      });
    } catch {
      toast({
        variant: "error",
        title: "Copy failed",
        description: "Clipboard access is not available in this browser context.",
      });
    }
  }

  function openDetails(row: ComponentRow) {
    setSelected(row);
    setDetailsOpen(true);
  }

  return (
    <>
      <Card className="gap-4 overflow-hidden py-5">
        <CardHeader className="flex flex-col gap-4 px-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <CardTitle className="text-base">Component inventory</CardTitle>
            <CardDescription>
              Filter rows, open a row menu or inspect details in a dialog.
            </CardDescription>
          </div>
          <div className="relative w-full sm:w-64">
            <Search
              aria-hidden="true"
              className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
            />
            <Input
              aria-label="Filter components"
              placeholder="Filter components..."
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              className="h-8 pl-8 text-xs"
            />
          </div>
        </CardHeader>

        <CardContent className="px-0">
          {filtered.length === 0 ? (
            <EmptyState
              compact
              icon={SearchX}
              title="No components match"
              description={`Nothing matches “${query.trim()}”. Try a component name or group.`}
              action={
                <Button variant="outline" size="sm" onClick={() => setQuery("")}>
                  Clear filter
                </Button>
              }
              className="mx-5"
            />
          ) : (
            <Table aria-label="Design system components">
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead>Component</TableHead>
                  <TableHead className="hidden sm:table-cell">Group</TableHead>
                  <TableHead className="hidden md:table-cell">Theme</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="w-12 text-right">
                    <span className="sr-only">Actions</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filtered.map((row) => (
                  <TableRow key={row.name}>
                    <TableCell>
                      <div className="flex items-center gap-2.5">
                        <span className="flex size-7 shrink-0 items-center justify-center rounded-md border border-border bg-muted/40 text-muted-foreground">
                          <Blocks aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
                        </span>
                        <span className="font-medium whitespace-nowrap text-foreground">
                          {row.name}
                        </span>
                      </div>
                    </TableCell>
                    <TableCell className="hidden text-muted-foreground sm:table-cell">
                      {row.group}
                    </TableCell>
                    <TableCell className="hidden text-muted-foreground md:table-cell">
                      Dark + light
                    </TableCell>
                    <TableCell>
                      <StatusIndicator variant="success" label={row.status} />
                    </TableCell>
                    <TableCell className="text-right">
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon-sm"
                            aria-label={`Actions for ${row.name}`}
                          >
                            <MoreHorizontal aria-hidden="true" className="size-4" />
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end" className="w-44">
                          <DropdownMenuItem onSelect={() => openDetails(row)}>
                            <Eye aria-hidden="true" />
                            View details
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            onSelect={() => {
                              void copyName(row.name);
                            }}
                          >
                            <Copy aria-hidden="true" />
                            Copy name
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Dialog open={detailsOpen} onOpenChange={setDetailsOpen}>
        <DialogContent size="sm">
          {selected && (
            <>
              <DialogHeader>
                <DialogTitle>{selected.name}</DialogTitle>
                <DialogDescription>{selected.description}</DialogDescription>
              </DialogHeader>
              <dl className="grid gap-2.5 rounded-lg border border-border bg-muted/20 p-3 text-sm">
                <div className="flex items-center justify-between gap-4">
                  <dt className="text-muted-foreground">Group</dt>
                  <dd className="font-medium text-foreground">{selected.group}</dd>
                </div>
                <div className="flex items-center justify-between gap-4">
                  <dt className="text-muted-foreground">Status</dt>
                  <dd>
                    <StatusIndicator variant="success" label={selected.status} />
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-4">
                  <dt className="text-muted-foreground">Theme</dt>
                  <dd className="font-medium text-foreground">Dark + light</dd>
                </div>
              </dl>
              <DialogFooter>
                <DialogClose asChild>
                  <Button variant="outline" size="sm">
                    Close
                  </Button>
                </DialogClose>
              </DialogFooter>
            </>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}

export { ComponentTable };
