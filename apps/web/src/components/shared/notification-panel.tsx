"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api-client";

type Notification = {
  id: string;
  severity: string;
  title: string;
  message: string;
  source_event?: string | null;
  suggested_action?: string | null;
  repository_id?: string | null;
  mission_id?: string | null;
  is_read: boolean;
  created_at: string;
};

const SEVERITIES = ["all", "info", "warning", "error", "critical"] as const;

export function NotificationPanel({ orgId }: { orgId: string | null }) {
  const [items, setItems] = useState<Notification[]>([]);
  const [severity, setSeverity] = useState<string>("all");
  const [voiceEnabled, setVoiceEnabled] = useState<boolean>(() => {
    if (typeof window === "undefined") return false;
    return localStorage.getItem("repomind-notify-voice") === "true";
  });
  const [minSeverity, setMinSeverity] = useState<string>(() => {
    if (typeof window === "undefined") return "warning";
    return localStorage.getItem("repomind-notify-min") ?? "warning";
  });

  async function load() {
    if (!orgId) return;
    const data = await api.notifications(orgId, severity === "all" ? undefined : severity);
    setItems(Array.isArray(data) ? (data as Notification[]) : []);
  }

  useEffect(() => {
    const handle = setTimeout(load, 0);
    const timer = setInterval(load, 15000);
    return () => {
      clearTimeout(handle);
      clearInterval(timer);
    };
  }, [orgId, severity]);

  function severityRank(s: string) {
    return { info: 0, warning: 1, error: 2, critical: 3 }[s] ?? 0;
  }

  async function markRead(id: string) {
    await api.markNotificationRead(id);
    setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
  }

  async function markAll() {
    if (!orgId) return;
    await api.markAllNotificationsRead(orgId);
    setItems((prev) => prev.map((n) => ({ ...n, is_read: true })));
  }

  function toggleVoice() {
    const next = !voiceEnabled;
    setVoiceEnabled(next);
    localStorage.setItem("repomind-notify-voice", String(next));
  }

  function changeMin(next: string) {
    setMinSeverity(next);
    localStorage.setItem("repomind-notify-min", next);
  }

  const unread = items.filter((n) => !n.is_read).length;

  return (
    <div className="rounded-xl border border-border bg-card p-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold">Notifications {unread > 0 ? `(${unread})` : ""}</h3>
        <div className="flex gap-2">
          <button className="text-xs text-muted-foreground" onClick={markAll}>
            Mark all read
          </button>
        </div>
      </div>
      <div className="mt-2 flex flex-wrap gap-2 text-xs">
        {SEVERITIES.map((s) => (
          <button
            key={s}
            className={`rounded border px-2 py-0.5 ${severity === s ? "border-primary text-primary" : "border-border"}`}
            onClick={() => setSeverity(s)}
          >
            {s}
          </button>
        ))}
      </div>
      <div className="mt-3 max-h-64 space-y-2 overflow-auto">
        {items.length === 0 && <p className="text-xs text-muted-foreground">No notifications.</p>}
        {items.map((n) => (
          <div
            key={n.id}
            className={`rounded border p-2 text-xs ${n.is_read ? "border-border opacity-70" : "border-primary/40"}`}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-medium">{n.title}</span>
              <span className="text-[10px] uppercase text-muted-foreground">{n.severity}</span>
            </div>
            <p className="mt-1">{n.message}</p>
            {n.suggested_action && (
              <p className="mt-1 text-muted-foreground">Next: {n.suggested_action}</p>
            )}
            <div className="mt-1 flex items-center justify-between">
              <span className="text-[10px] text-muted-foreground">
                {new Date(n.created_at).toLocaleString()}
                {n.source_event ? ` · ${n.source_event}` : ""}
              </span>
              {!n.is_read && (
                <button className="text-[10px] text-primary" onClick={() => markRead(n.id)}>
                  Mark read
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
      <div className="mt-3 border-t border-border pt-2 text-xs">
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={voiceEnabled} onChange={toggleVoice} />
          Spoken announcements
        </label>
        <label className="mt-1 flex items-center gap-2">
          Minimum severity
          <select
            className="rounded border border-border bg-background px-1"
            value={minSeverity}
            onChange={(e) => changeMin(e.target.value)}
          >
            {["info", "warning", "error", "critical"].map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
      </div>
    </div>
  );
}
