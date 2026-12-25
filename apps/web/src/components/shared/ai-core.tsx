"use client";

import { useEffect, useState } from "react";

export type AiCoreStatus =
  | "idle"
  | "listening"
  | "processing"
  | "planning"
  | "executing"
  | "analyzing"
  | "waiting"
  | "testing"
  | "completed"
  | "failed";

const LABELS: Record<AiCoreStatus, string> = {
  idle: "Ready",
  listening: "Listening",
  processing: "Processing",
  planning: "Planning",
  executing: "Executing",
  analyzing: "Analyzing",
  waiting: "Awaiting approval",
  testing: "Testing",
  completed: "Complete",
  failed: "Failed",
};

export function AiCore({ status = "idle" }: { status?: AiCoreStatus }) {
  const [pulse, setPulse] = useState(0);
  const active = status !== "idle" && status !== "completed" && status !== "failed";

  useEffect(() => {
    if (!active) return;
    const id = window.setInterval(() => setPulse((p) => (p + 1) % 100), 80);
    return () => window.clearInterval(id);
  }, [active]);

  const color =
    status === "failed"
      ? "var(--danger)"
      : status === "completed"
        ? "var(--success)"
        : status === "waiting"
          ? "var(--warning)"
          : "var(--brand)";

  return (
    <div className="relative mx-auto flex size-64 items-center justify-center">
      <div
        className="absolute inset-0 rounded-full opacity-30 blur-3xl"
        style={{ background: `radial-gradient(circle, ${color} 0%, transparent 70%)` }}
      />
      <svg
        viewBox="0 0 200 200"
        className={`relative size-56 ${active ? "animate-[spin_12s_linear_infinite]" : ""}`}
      >
        <circle
          cx="100"
          cy="100"
          r="88"
          fill="none"
          stroke={color}
          strokeWidth="1"
          opacity="0.25"
        />
        <circle
          cx="100"
          cy="100"
          r="70"
          fill="none"
          stroke={color}
          strokeWidth="2"
          strokeDasharray="8 6"
          opacity="0.6"
          style={{
            transformOrigin: "center",
            transform: active ? `rotate(${pulse * 3.6}deg)` : undefined,
          }}
        />
        <circle
          cx="100"
          cy="100"
          r="52"
          fill="none"
          stroke={color}
          strokeWidth="1.5"
          strokeDasharray="4 8"
          opacity="0.8"
          style={{
            transformOrigin: "center",
            transform: active ? `rotate(${-pulse * 2.4}deg)` : undefined,
          }}
        />
        <circle cx="100" cy="100" r="28" fill={color} opacity="0.15" />
        <circle cx="100" cy="100" r="12" fill={color} opacity="0.9" />
      </svg>
      <div className="absolute text-center">
        <p className="text-xs uppercase tracking-[0.2em] text-muted-foreground">RepoMind</p>
        <p className="text-sm font-semibold text-foreground">{LABELS[status]}</p>
      </div>
    </div>
  );
}
