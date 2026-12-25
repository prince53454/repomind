"use client";

import { useEffect, useState } from "react";

import { apiUrl } from "./api";

export type RepoEvent = {
  event_id: string;
  mission_id: string;
  timestamp: string;
  event_type: string;
  agent_id: string | null;
  status: string;
  summary: string;
  payload: Record<string, unknown>;
  correlation_id: string;
};

export type ConnectionStatus = "connecting" | "connected" | "disconnected";

export function useEventStream(missionId: string | null) {
  const [events, setEvents] = useState<RepoEvent[]>([]);
  const [status, setStatus] = useState<ConnectionStatus>("disconnected");

  useEffect(() => {
    if (!missionId) return;
    let source: EventSource | null = null;
    let reconnectTimer: number | null = null;
    let cancelled = false;

    const connect = () => {
      if (cancelled) return;
      setStatus("connecting");
      const url = apiUrl(`/api/v1/events/stream?mission_id=${encodeURIComponent(missionId)}`);
      source = new EventSource(url, { withCredentials: true });
      source.onopen = () => setStatus("connected");
      source.onmessage = (msg) => {
        try {
          const data = JSON.parse(msg.data) as RepoEvent;
          setEvents((prev) => {
            if (prev.some((e) => e.event_id === data.event_id)) return prev;
            return [...prev, data];
          });
        } catch {
          // ignore malformed
        }
      };
      source.onerror = () => {
        setStatus("disconnected");
        source?.close();
        if (!cancelled) {
          reconnectTimer = window.setTimeout(connect, 2000);
        }
      };
    };

    connect();
    return () => {
      cancelled = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      source?.close();
      setStatus("disconnected");
    };
  }, [missionId]);

  return { events, status };
}
