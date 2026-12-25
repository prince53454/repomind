"use client";

import { useState } from "react";

import { Page, PageHeader } from "@/components/layout/page";
import { RepositorySelect } from "@/components/shared/repository-select";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api, type AgentRun, type AgentRunDetail } from "@/lib/api-client";
import { formatDateTime } from "@/lib/format";
import { useAsync } from "@/lib/use-api";
import { useRepositoryOptions } from "@/lib/use-repositories";

export function AgentsView() {
  const repoOptions = useRepositoryOptions();
  const options = repoOptions.status === "success" ? repoOptions.data : [];
  const [selectedRepoId, setSelectedRepoId] = useState(() =>
    typeof window === "undefined"
      ? ""
      : (new URLSearchParams(window.location.search).get("repo") ?? ""),
  );
  const effectiveRepoId = selectedRepoId || options[0]?.id || "";
  const selected = options.find((option) => option.id === effectiveRepoId);
  const orgId = selected?.organizationId ?? "";

  const [refreshKey, setRefreshKey] = useState(0);
  const [query, setQuery] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const [detail, setDetail] = useState<AgentRunDetail | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const runs = useAsync<AgentRun[]>(
    () => (orgId ? api.agentRuns(orgId, effectiveRepoId) : Promise.resolve([])),
    [orgId, effectiveRepoId, refreshKey],
  );

  async function handleRun(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (!orgId) {
      setError("Choose a repository first.");
      return;
    }
    setIsRunning(true);
    try {
      const result = await api.createAgentRun(orgId, {
        agent_name: "retrieval-analyst",
        repository_id: effectiveRepoId,
        query: query.trim(),
      });
      setDetail(result);
      setRefreshKey((key) => key + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to run agent.");
    } finally {
      setIsRunning(false);
    }
  }

  async function openRun(id: string) {
    setBusyId(id);
    setError(null);
    try {
      setDetail(await api.agentRun(id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load agent run.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <Page>
      <PageHeader
        eyebrow="Agents"
        title="Agent center"
        description="Run the retrieval analyst agent. It answers with code citations from the indexed repository and never modifies code."
      />

      {repoOptions.status === "loading" && <p>Loading repositories…</p>}
      {repoOptions.status === "error" && (
        <p className="text-destructive">Failed to load repositories: {repoOptions.error}</p>
      )}
      {repoOptions.status === "empty" && (
        <EmptyState
          title="No repositories"
          description="Ingest a repository on the Repositories page first."
        />
      )}

      {options.length > 0 && (
        <>
          <div className="max-w-xl">
            <RepositorySelect
              options={options}
              value={effectiveRepoId}
              onChange={(value) => {
                setSelectedRepoId(value);
                setDetail(null);
                setError(null);
              }}
            />
          </div>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Run retrieval analyst</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleRun} className="space-y-3">
                <div className="space-y-1.5">
                  <Label htmlFor="agent-query">Question about the code</Label>
                  <Textarea
                    id="agent-query"
                    value={query}
                    onChange={(event) => setQuery(event.target.value)}
                    placeholder="Where is authentication handled?"
                    required
                  />
                </div>
                <Button type="submit" size="sm" loading={isRunning} disabled={!orgId}>
                  Run agent
                </Button>
              </form>
              {error && <p className="mt-3 text-sm text-destructive">{error}</p>}
            </CardContent>
          </Card>

          {detail && (
            <Card>
              <CardHeader className="flex flex-row items-start justify-between gap-3">
                <div className="space-y-1">
                  <CardTitle className="text-base">
                    {detail.agent_name} · {detail.status}
                  </CardTitle>
                  <p className="text-xs text-muted-foreground">
                    Started {formatDateTime(detail.started_at)} · Finished{" "}
                    {formatDateTime(detail.finished_at)}
                  </p>
                </div>
                <StatusBadge status={detail.status} />
              </CardHeader>
              <CardContent className="space-y-3">
                {detail.tasks.length > 0 && (
                  <ul className="space-y-1 text-sm">
                    {detail.tasks.map((task) => (
                      <li key={task.id} className="flex items-center gap-2">
                        <StatusBadge status={task.status} />
                        <span>{task.title}</span>
                      </li>
                    ))}
                  </ul>
                )}
                <div className="space-y-2">
                  {detail.messages.map((message) => (
                    <div
                      key={message.id}
                      className="rounded-md border border-border bg-muted/20 p-3"
                    >
                      <div className="mb-1 flex items-center gap-2">
                        <Badge variant={message.role === "user" ? "default" : "brand"}>
                          {message.role}
                        </Badge>
                        <span className="text-xs text-muted-foreground">
                          {formatDateTime(message.created_at)}
                        </span>
                      </div>
                      <div className="font-mono text-xs leading-5 whitespace-pre-wrap">
                        {message.content}
                      </div>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}

          <section className="space-y-3">
            <h2 className="text-base font-semibold">Recent runs</h2>
            {runs.status === "loading" && <p>Loading agent runs…</p>}
            {runs.status === "error" && (
              <p className="text-destructive">Failed to load agent runs: {runs.error}</p>
            )}
            {runs.status === "empty" && (
              <EmptyState
                title="No agent runs yet"
                description="Ask a question above to start a run."
                compact
              />
            )}
            {runs.status === "success" && (
              <ul className="space-y-2">
                {runs.data.map((run) => (
                  <li
                    key={run.id}
                    className="flex flex-col gap-2 rounded-lg border border-border p-3 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="space-y-1">
                      <p className="text-sm font-medium">
                        {run.agent_name}
                        {run.input_summary ? ` · ${run.input_summary}` : ""}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {formatDateTime(run.created_at)}
                        {run.output_summary ? ` · ${run.output_summary}` : ""}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={run.status} />
                      <Button
                        size="sm"
                        variant="outline"
                        loading={busyId === run.id}
                        onClick={() => openRun(run.id)}
                      >
                        View
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </Page>
  );
}
