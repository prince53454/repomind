"use client";

import { useState } from "react";
import Link from "next/link";
import { Bell, Check, CheckCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import {
  PREVIEW_NOTIFICATIONS,
  type PreviewNotification,
  type PreviewNotificationTone,
} from "@/data/preview/notifications";
import { cn } from "@/lib/utils";

const TONE_DOT: Record<PreviewNotificationTone, string> = {
  success: "bg-success",
  info: "bg-info",
  warning: "bg-warning",
  danger: "bg-danger",
};

function NotificationsMenu() {
  // Preview data only. Read state is local to this tab and never sent to a backend.
  const [items, setItems] = useState<PreviewNotification[]>(() => PREVIEW_NOTIFICATIONS);
  const [open, setOpen] = useState(false);
  const unreadCount = items.filter((item) => !item.read).length;

  const markRead = (id: string) => {
    setItems((current) => current.map((item) => (item.id === id ? { ...item, read: true } : item)));
  };

  const markAllRead = () => {
    setItems((current) => current.map((item) => ({ ...item, read: true })));
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          size="icon-sm"
          className="relative"
          aria-label={unreadCount > 0 ? `Notifications, ${unreadCount} unread` : "Notifications"}
        >
          <Bell aria-hidden="true" className="size-4" />
          {unreadCount > 0 ? (
            <span
              aria-hidden="true"
              className="absolute top-0.5 right-0.5 flex size-4 items-center justify-center rounded-full bg-brand text-[9px] font-semibold leading-none text-brand-foreground"
            >
              {unreadCount}
            </span>
          ) : null}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-[22rem] max-w-[calc(100vw-2rem)] gap-0 p-0">
        <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-3">
          <div className="flex items-center gap-2">
            <p className="text-sm font-semibold tracking-tight">Notifications</p>
            <Badge variant="outline" className="text-[10px]">
              Preview
            </Badge>
          </div>
          <Button
            variant="ghost"
            size="sm"
            className="h-7 px-2 text-xs"
            disabled={unreadCount === 0}
            onClick={markAllRead}
          >
            <CheckCheck aria-hidden="true" className="size-3.5" />
            Mark all read
          </Button>
        </div>
        <ul className="max-h-80 overflow-y-auto">
          {items.map((item) => (
            <li
              key={item.id}
              className="flex items-start gap-3 border-b border-border px-4 py-3 last:border-b-0"
            >
              <span
                aria-hidden="true"
                className={cn(
                  "mt-1.5 size-2 shrink-0 rounded-full",
                  TONE_DOT[item.tone],
                  item.read && "opacity-40",
                )}
              />
              <div className="min-w-0 flex-1">
                <div className="flex items-start justify-between gap-2">
                  <Link
                    href={item.href}
                    onClick={() => {
                      markRead(item.id);
                      setOpen(false);
                    }}
                    className={cn(
                      "text-sm leading-5 hover:text-brand focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-popover",
                      item.read
                        ? "font-normal text-muted-foreground"
                        : "font-medium text-foreground",
                    )}
                  >
                    {item.title}
                  </Link>
                  {!item.read ? (
                    <span className="mt-1 shrink-0 rounded-full bg-brand/15 px-1.5 py-0.5 text-[10px] font-medium text-brand">
                      New
                    </span>
                  ) : null}
                </div>
                <p className="mt-0.5 text-xs leading-5 text-muted-foreground">{item.description}</p>
                <div className="mt-1.5 flex items-center justify-between gap-2">
                  <span className="text-[11px] text-muted-foreground">{item.time}</span>
                  {!item.read ? (
                    <button
                      type="button"
                      onClick={() => {
                        markRead(item.id);
                      }}
                      className="inline-flex items-center gap-1 rounded text-[11px] font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-popover"
                    >
                      <Check aria-hidden="true" className="size-3" />
                      Mark read
                    </button>
                  ) : null}
                </div>
              </div>
            </li>
          ))}
        </ul>
        <div className="border-t border-border px-4 py-2.5 text-[11px] leading-4 text-muted-foreground">
          Sample notifications for design preview. Read state is local to this tab.
        </div>
      </PopoverContent>
    </Popover>
  );
}

export { NotificationsMenu };
