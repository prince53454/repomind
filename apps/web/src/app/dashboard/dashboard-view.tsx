"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ArrowRight, Play, Pause, RotateCcw, X, Check, Ban } from "lucide-react";

import { Page, PageHeader, Section, SectionHeader } from "@/components/layout/page";
import { HealthStatus } from "@/components/health-status";
import { MetricCard } from "@/components/shared/metric-card";
import { AiCore, type AiCoreStatus } from "@/components/shared/ai-core";
import { ActivityFeed, type ActivityStep } from "@/components/shared/activity-feed";
import { NarrationPanel } from "@/components/shared/narration-panel";
import { VoiceControls } from "@/components/shared/voice-controls";
import { NotificationPanel } from "@/components/shared/notification-panel";
import { useEventStream } from "@/lib/use-events";
import { useNarration } from "@/lib/narration";
import { useAsync } from "@/lib/use-api";
import {
  api,
  type Organization,
  type Workspace,
  type Repository,
  type CodePatch,
} from "@/lib/api-client";

type OpState = {
  activeMission: string | null;
  stage: string;
  activeAgent: string | null;
  completed: string[];
  upcoming: string[];
  files: number;
  tools: number;
  findings: number;
  errors: number;
  warnings: number;
};

function severityRank(s: string) {
  return { info: 0, warning: 1, error: 2, critical: 3 }[s] ?? 0;
}

function notificationFromEvent(event: { type: string; message: string; status?: string | null }) {
  const t = event.type.toLowerCase();
  if (t.includes("security") && (event.status === "failed" || t.includes("vulner"))) {
    return {
      severity: "warning",
      title: "Security finding",
      message: event.message,
      action: "Review the security report.",
    };
  }
  if (t.includes("test") && (event.status === "failed" || t.includes("fail"))) {
    return {
      severity: "warning",
      title: "Test failure",
      message: event.message,
      action: "Inspect the failing test.",
    };
  }
  if (t.includes("mission") && (event.status === "failed" || t.includes("fail"))) {
    return {
      severity: "error",
      title: "Mission failed",
      message: event.message,
      action: "Review mission logs and retry.",
    };
  }
  if (t.includes("approval") && t.includes("required")) {
    return {
      severity: "warning",
      title: "Approval required",
      message: event.message,
      action: "Review and approve or deny the request.",
    };
  }
  if (t.includes("scan") && (event.status === "completed" || t.includes("completed"))) {
    return {
      severity: "info",
      title: "Scan completed",
      message: event.message,
      action: "Review the results.",
    };
  }
  return null;
}

export function DashboardView() {
  const orgs = useAsync<Organization[]>(() => api.organizations(), []);
  const [orgId, setOrgId] = useState<string | null>(null);
  const selectedOrgId =
    orgId ??
    (orgs.status === "success" && orgs.data.length > 0 ? (orgs.data[0]?.id ?? null) : null);

  const workspaces = useAsync<Workspace[]>(
    () => (selectedOrgId ? api.workspaces(selectedOrgId) : Promise.resolve([])),
    [selectedOrgId],
  );
  const [workspaceId, setWorkspaceId] = useState<string | null>(null);
  const selectedWorkspaceId =
    workspaceId ??
    (workspaces.status === "success" && workspaces.data.length > 0
      ? (workspaces.data[0]?.id ?? null)
      : null);

  const repos = useAsync<Repository[]>(
    () =>
      selectedOrgId && selectedWorkspaceId
        ? api.repositories(selectedOrgId, selectedWorkspaceId)
        : Promise.resolve([]),
    [selectedOrgId, selectedWorkspaceId],
  );
  const [repoId, setRepoId] = useState<string | null>(null);
  const selectedRepoId =
    repoId ??
    (repos.status === "success" && repos.data.length > 0 ? (repos.data[0]?.id ?? null) : null);

  const [aiState, setAiState] = useState<AiCoreStatus>("idle");
  const [steps, setSteps] = useState<ActivityStep[]>([]);
  const [missionId, setMissionId] = useState<string | null>(null);
  const [dbMissionId, setDbMissionId] = useState<string | null>(null);
  const eventStream = useEventStream(selectedRepoId);
  const events = eventStream.events;
  const processedEvents = useRef<Set<string>>(new Set());
  useEffect(() => {
    const last = events[events.length - 1];
    if (!last || processedEvents.current.has(last.event_id)) return;
    processedEvents.current.add(last.event_id);
    if (!selectedOrgId) return;
    const mapping = notificationFromEvent({
      type: last.event_type,
      message: last.summary,
      status: last.status,
    });
    if (!mapping) return;
    api
      .createNotification(selectedOrgId, {
        repository_id: selectedRepoId,
        mission_id: dbMissionId,
        event_type: last.event_type,
        severity: mapping.severity,
        title: mapping.title,
        message: mapping.message,
        source_event: last.event_type,
        suggested_action: mapping.action,
      })
      .catch(() => undefined);
    const voiceOn = localStorage.getItem("repomind-notify-voice") === "true";
    const min = localStorage.getItem("repomind-notify-min") ?? "warning";
    if (voiceOn && severityRank(mapping.severity) >= severityRank(min)) {
      const utterance = new SpeechSynthesisUtterance(`${mapping.title}. ${mapping.message}`);
      window.speechSynthesis?.speak(utterance);
    }
  }, [events, selectedOrgId, selectedRepoId, dbMissionId]);
  const [lastCommand, setLastCommand] = useState<string>("");
  const [commandText, setCommandText] = useState("");
  const [commandStatus, setCommandStatus] = useState<string | null>(null);
  const [commandError, setCommandError] = useState<string | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [patchKey, setPatchKey] = useState(0);
  const [op, setOp] = useState<OpState>({
    activeMission: null,
    stage: "Idle",
    activeAgent: null,
    completed: [],
    upcoming: [],
    files: 0,
    tools: 0,
    findings: 0,
    errors: 0,
    warnings: 0,
  });

  const patches = useAsync<CodePatch[]>(
    () =>
      selectedOrgId ? api.patches(selectedOrgId, selectedRepoId ?? undefined) : Promise.resolve([]),
    [selectedOrgId, selectedRepoId, patchKey],
  );

  const narrationMessages = useNarration(missionId ?? selectedRepoId, "normal");

  const pendingPatches = (patches.status === "success" ? patches.data : []).filter(
    (p) => p.status === "proposed",
  );

  function updateOp(patch: Partial<OpState>) {
    setOp((prev) => ({ ...prev, ...patch }));
  }

  function pushStep(step: ActivityStep) {
    setSteps((prev) => {
      const existing = prev.find((s) => s.id === step.id);
      if (existing) {
        return prev.map((s) => (s.id === step.id ? { ...s, ...step } : s));
      }
      return [...prev, step];
    });
  }

  async function runCommand(raw: string) {
    if (!selectedRepoId || !selectedOrgId) {
      setCommandError("Select a repository first.");
      return;
    }
    const text = raw.trim();
    if (!text) return;
    setLastCommand(text);
    setCommandText("");
    setCommandError(null);
    setCommandStatus(null);
    setIsRunning(true);
    setSteps([]);
    if (selectedOrgId) {
      try {
        const m = await api.createMission(selectedOrgId, {
          title: text,
          repository_id: selectedRepoId ?? undefined,
        });
        setDbMissionId(m.id);
        await api.resumeMission?.(m.id).catch(() => undefined);
      } catch {
        // ignore mission tracking errors
      }
    }
    setAiState("processing");
    updateOp({
      activeMission: selectedRepoId,
      stage: "Starting",
      completed: [],
      upcoming: [],
      files: 0,
      tools: 0,
      findings: 0,
      errors: 0,
      warnings: 0,
    });

    const lower = text.toLowerCase();
    let hadError = false;
    try {
      if (lower.includes("reindex") || lower.includes("index")) {
        setAiState("executing");
        updateOp({ stage: "Ingesting repository", upcoming: ["Ingestion"] });
        const job = await api.startIngestion(selectedRepoId, {
          clone_url: (await api.repoOverview(selectedRepoId)).clone_url ?? "",
          branch: (await api.repoOverview(selectedRepoId)).default_branch,
          background: true,
        });
        setMissionId(job.id);
        updateOp({ activeMission: job.id });
        // poll
        let j = job;
        const startedAt = Date.now();
        while (j.status === "queued" || j.status === "running") {
          if (Date.now() - startedAt > 20 * 60 * 1000) throw new Error("Ingestion timed out.");
          await new Promise((r) => setTimeout(r, 2000));
          j = await api.ingestionJob(j.id);
        }
        if (j.status !== "succeeded") throw new Error(j.error_message ?? "Ingestion failed.");
        pushStep({
          id: "ingest",
          label: "Repository indexed",
          status: "done",
          detail: `${j.file_count} files`,
        });
        updateOp({ stage: "Completed", completed: ["Ingestion"], files: j.file_count });
        setCommandStatus(`Indexed ${j.file_count} files.`);
        setAiState("completed");
      } else if (lower.includes("security") || lower.includes("risk")) {
        setAiState("analyzing");
        updateOp({ stage: "Security scan", upcoming: ["Security scan"] });
        pushStep({ id: "security", label: "Security scan", status: "running" });
        const scan = await api.runSecurityScan(selectedRepoId);
        pushStep({
          id: "security",
          label: "Security scan",
          status: "done",
          detail: `${scan.findings_created} findings`,
        });
        updateOp({
          stage: "Completed",
          completed: ["Security scan"],
          findings: scan.findings_created,
          files: scan.scanned_chunks,
        });
        setCommandStatus(
          `Scanned ${scan.scanned_chunks} chunks, ${scan.findings_created} findings.`,
        );
        setMissionId(selectedRepoId);
        setAiState("completed");
      } else if (lower.includes("test")) {
        setAiState("testing");
        updateOp({ stage: "Test lab", upcoming: ["Static tests"] });
        pushStep({ id: "tests", label: "Test lab", status: "running" });
        const tr = await api.startTestRun(selectedRepoId);
        pushStep({
          id: "tests",
          label: "Test lab",
          status: tr.counts.failed > 0 ? "error" : "done",
          detail: `${tr.counts.passed}/${tr.counts.total} passed`,
        });
        updateOp({ stage: "Completed", completed: ["Test lab"], findings: tr.counts.failed });
        setCommandStatus(`Tests: ${tr.counts.passed} passed, ${tr.counts.failed} failed.`);
        setMissionId(selectedRepoId);
        setAiState(tr.counts.failed > 0 ? "failed" : "completed");
      } else if (
        lower.includes("full analysis") ||
        lower.includes("analyze repository") ||
        lower.includes("run all")
      ) {
        setAiState("processing");
        updateOp({ stage: "Full analysis", upcoming: ["Security", "Tests", "Agent", "Analytics"] });
        // security
        pushStep({ id: "security", label: "Security scan", status: "running" });
        const scan = await api.runSecurityScan(selectedRepoId);
        pushStep({
          id: "security",
          label: "Security scan",
          status: "done",
          detail: `${scan.findings_created} findings`,
        });
        // tests
        pushStep({ id: "tests", label: "Test lab", status: "running" });
        const tr = await api.startTestRun(selectedRepoId);
        pushStep({
          id: "tests",
          label: "Test lab",
          status: tr.counts.failed > 0 ? "error" : "done",
          detail: `${tr.counts.passed}/${tr.counts.total}`,
        });
        // agent
        pushStep({ id: "agent", label: "Retrieval analyst", status: "running" });
        const agent = await api.createAgentRun(selectedOrgId, {
          agent_name: "retrieval-analyst",
          repository_id: selectedRepoId,
          query: text,
        });
        pushStep({ id: "agent", label: "Retrieval analyst", status: "done", detail: agent.status });
        // analytics
        pushStep({ id: "analytics", label: "Analytics", status: "running" });
        const analytics = await api.analytics(selectedOrgId);
        pushStep({
          id: "analytics",
          label: "Analytics",
          status: "done",
          detail: `${analytics.files} files`,
        });
        updateOp({
          stage: "Completed",
          completed: ["Security", "Tests", "Agent", "Analytics"],
          findings: scan.findings_created,
          files: analytics.files,
        });
        setCommandStatus(
          `Full analysis done: ${scan.findings_created} findings, ${tr.counts.passed} tests passed.`,
        );
        setMissionId(selectedRepoId);
        setAiState("completed");
      } else {
        // default: investigation + agent analysis
        setAiState("planning");
        updateOp({ stage: "Planning", upcoming: ["Investigation", "Agent"] });
        const inv = await api.createInvestigation(selectedOrgId, {
          repository_id: selectedRepoId,
          title: text.slice(0, 120),
          summary: text,
        });
        pushStep({
          id: "investigation",
          label: "Investigation created",
          status: "done",
          detail: inv.title,
        });
        if (lower.includes("investigate") || lower.includes("why") || lower.includes("bug")) {
          const analyzed = await api.analyzeInvestigation(inv.id);
          pushStep({
            id: "analyze",
            label: "Evidence collected",
            status: "done",
            detail: `${analyzed.evidence.length} hits`,
          });
        }
        setAiState("executing");
        pushStep({ id: "agent", label: "Retrieval analyst", status: "running" });
        const agent = await api.createAgentRun(selectedOrgId, {
          agent_name: "retrieval-analyst",
          repository_id: selectedRepoId,
          query: text,
        });
        pushStep({ id: "agent", label: "Retrieval analyst", status: "done", detail: agent.status });
        updateOp({ stage: "Completed", completed: ["Investigation", "Agent"] });
        setCommandStatus(`Investigation and agent run complete.`);
        setMissionId(selectedRepoId);
        setAiState("completed");
      }
    } catch (err) {
      hadError = true;
      const msg = err instanceof Error ? err.message : "Command failed.";
      setCommandError(msg);
      setAiState("failed");
      updateOp({ stage: "Failed", errors: op.errors + 1 });
      pushStep({ id: "error", label: "Failed", status: "error", detail: msg });
    } finally {
      if (dbMissionId) {
        try {
          if (hadError) await api.failMission(dbMissionId);
          else await api.completeMission(dbMissionId);
        } catch {
          // ignore
        }
      }
      setIsRunning(false);
    }
  }

  const repoName =
    repos.status === "success" ? (repos.data.find((r) => r.id === selectedRepoId)?.name ?? "") : "";

  return (
    <Page>
      <PageHeader
        eyebrow="Command Centre"
        title="RepoMind Command Centre"
        description="Live intelligence, agents and repository state."
      />

      <div className="mb-4 flex flex-wrap items-center gap-2 text-sm">
        <select
          className="rounded border border-border bg-card px-2 py-1"
          value={selectedOrgId ?? ""}
          onChange={(e) => setOrgId(e.target.value)}
        >
          {orgs.status === "success" &&
            orgs.data.map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
        </select>
        <select
          className="rounded border border-border bg-card px-2 py-1"
          value={selectedWorkspaceId ?? ""}
          onChange={(e) => setWorkspaceId(e.target.value)}
        >
          {workspaces.status === "success" &&
            workspaces.data.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name}
              </option>
            ))}
        </select>
        <select
          className="rounded border border-border bg-card px-2 py-1"
          value={selectedRepoId ?? ""}
          onChange={(e) => setRepoId(e.target.value)}
        >
          {repos.status === "success" &&
            repos.data.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
        </select>
        {selectedRepoId && (
          <Link href={`/repositories/${selectedRepoId}`} className="text-primary hover:underline">
            Repository details
          </Link>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="space-y-6">
          <section className="flex flex-col items-center justify-center rounded-2xl border border-border bg-card/60 p-8 shadow-card">
            <AiCore status={aiState} />
            <p className="mt-4 text-sm text-muted-foreground">
              {selectedRepoId ? `Active repository: ${repoName}` : "Select a repository to begin."}
            </p>
          </section>

          <Section aria-labelledby="health-title">
            <SectionHeader title="Service health" description="Real backend health." />
            <HealthStatus />
          </Section>

          <section aria-label="Operations" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard label="Files inspected" value={String(op.files)} />
            <MetricCard label="Tools invoked" value={String(op.tools)} />
            <MetricCard label="Findings" value={String(op.findings)} />
            <MetricCard label="Errors" value={String(op.errors)} />
          </section>

          <ActivityFeed title="Live operations" steps={steps} />

          <VoiceControls onCommand={runCommand} messages={narrationMessages} />
          <NarrationPanel missionId={missionId ?? selectedRepoId} title="Live narration" />
        </div>

        <aside className="space-y-4">
          <NotificationPanel orgId={selectedOrgId} />
          <div className="rounded-2xl border border-border bg-card/60 p-4">
            <h3 className="text-sm font-semibold">Mission control</h3>
            <p className="mt-1 text-xs text-muted-foreground">Stage: {op.stage}</p>
            <p className="text-xs text-muted-foreground">
              Active agent: {op.activeAgent ?? "none"}
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <button
                className="rounded border border-border px-2 py-1 text-xs disabled:opacity-50"
                disabled={!dbMissionId || isRunning}
                onClick={() =>
                  dbMissionId && api.pauseMission(dbMissionId).then(() => setAiState("waiting"))
                }
              >
                <Pause className="inline size-3" /> Pause
              </button>
              <button
                className="rounded border border-border px-2 py-1 text-xs disabled:opacity-50"
                disabled={!dbMissionId || isRunning}
                onClick={() =>
                  dbMissionId && api.resumeMission(dbMissionId).then(() => setAiState("processing"))
                }
              >
                <Play className="inline size-3" /> Resume
              </button>
              <button
                className="rounded border border-border px-2 py-1 text-xs disabled:opacity-50"
                disabled={!dbMissionId || isRunning}
                onClick={() =>
                  dbMissionId && api.cancelMission(dbMissionId).then(() => setAiState("failed"))
                }
              >
                <X className="inline size-3" /> Cancel
              </button>
              <button
                className="rounded border border-border px-2 py-1 text-xs"
                onClick={() => selectedRepoId && setMissionId(selectedRepoId)}
              >
                <RotateCcw className="inline size-3" /> Inspect
              </button>
              <button
                className="rounded border border-border px-2 py-1 text-xs"
                onClick={() => lastCommand && runCommand(lastCommand)}
                disabled={!lastCommand || isRunning}
              >
                Retry
              </button>
            </div>
          </div>

          <div className="rounded-2xl border border-border bg-card/60 p-4">
            <h3 className="text-sm font-semibold">Agent activity</h3>
            <ul className="mt-3 space-y-2 text-sm">
              <li className="rounded border border-border p-2">
                <div className="flex items-center justify-between">
                  <span className="font-medium">Retrieval Agent</span>
                  <span className="text-xs text-muted-foreground">
                    {op.activeAgent === "retrieval-analyst" ? "running" : "idle"}
                  </span>
                </div>
              </li>
            </ul>
            <p className="mt-2 text-xs text-muted-foreground">
              Only agents that actually exist and are participating are shown.
            </p>
          </div>

          <div className="rounded-2xl border border-border bg-card/60 p-4">
            <h3 className="text-sm font-semibold">Pending approvals</h3>
            {pendingPatches.length === 0 ? (
              <p className="mt-2 text-xs text-muted-foreground">No pending patches.</p>
            ) : (
              <ul className="mt-2 space-y-2">
                {pendingPatches.map((p) => (
                  <li key={p.id} className="rounded border border-border p-2 text-xs">
                    <p className="font-medium">Patch {p.id.slice(0, 8)}</p>
                    <div className="mt-1 flex gap-2">
                      <button
                        className="rounded bg-primary px-2 py-0.5 text-primary-foreground"
                        onClick={async () => {
                          await api.approvePatch(p.id);
                          setPatchKey((k) => k + 1);
                        }}
                      >
                        <Check className="inline size-3" /> Approve
                      </button>
                      <button
                        className="rounded border border-border px-2 py-0.5"
                        onClick={async () => {
                          await api.rejectPatch(p.id);
                          setPatchKey((k) => k + 1);
                        }}
                      >
                        <Ban className="inline size-3" /> Reject
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-2xl border border-border bg-card/60 p-4">
            <h3 className="text-sm font-semibold">Quick actions</h3>
            <ul className="mt-3 space-y-2 text-sm">
              <li>
                <Link href="/repositories" className="text-primary hover:underline">
                  Add a repository <ArrowRight className="inline size-3" />
                </Link>
              </li>
              <li>
                <Link href="/debugging" className="text-primary hover:underline">
                  Start an investigation <ArrowRight className="inline size-3" />
                </Link>
              </li>
              <li>
                <Link href="/analytics" className="text-primary hover:underline">
                  View analytics <ArrowRight className="inline size-3" />
                </Link>
              </li>
            </ul>
          </div>
        </aside>
      </div>

      {commandStatus && <p className="mt-4 text-sm text-muted-foreground">{commandStatus}</p>}
      {commandError && <p className="mt-4 text-sm text-destructive">{commandError}</p>}

      <div className="fixed bottom-4 left-1/2 z-50 w-full max-w-2xl -translate-x-1/2 px-4">
        <div className="flex gap-2 rounded-xl border border-border bg-card/90 p-2 shadow-card backdrop-blur">
          <input
            className="flex-1 rounded-md border border-border bg-background px-3 py-2 text-sm"
            placeholder='Try: "Investigate why login fails", "Analyze security risks", "Run full analysis"'
            value={commandText}
            onChange={(e) => setCommandText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") runCommand(commandText);
            }}
            disabled={isRunning}
          />
          <button
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
            onClick={() => runCommand(commandText)}
            disabled={isRunning || !commandText.trim()}
          >
            {isRunning ? "Running…" : "Send"}
          </button>
        </div>
      </div>
    </Page>
  );
}
