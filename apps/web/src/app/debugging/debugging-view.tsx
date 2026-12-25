"use client";

import { useState } from "react";

import { Page, PageHeader } from "@/components/layout/page";
import { RepositorySelect } from "@/components/shared/repository-select";
import { StatusBadge } from "@/components/shared/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api, type Investigation } from "@/lib/api-client";
import { formatDateTime } from "@/lib/format";
import { useAsync } from "@/lib/use-api";
import { useRepositoryOptions } from "@/lib/use-repositories";

export function DebuggingView() {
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
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [isCreating, setIsCreating] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const investigations = useAsync<Investigation[]>(
    () => (orgId ? api.investigations(orgId, effectiveRepoId) : Promise.resolve([])),
    [orgId, effectiveRepoId, refreshKey],
  );

  async function handleCreate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    if (!orgId) {
      setError("Choose a repository first.");
      return;
    }
    setIsCreating(true);
    try {
      await api.createInvestigation(orgId, {
        repository_id: effectiveRepoId,
        title: title.trim(),
        summary: summary.trim() || undefined,
      });
      setTitle("");
      setSummary("");
      setMessage("Investigation created.");
      setRefreshKey((key) => key + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to create investigation.");
    } finally {
      setIsCreating(false);
    }
  }

  async function handleAnalyze(id: string) {
    setBusyId(id);
    setError(null);
    setMessage(null);
    try {
      const result = await api.analyzeInvestigation(id);
      setMessage(`Collected ${result.evidence.length} cited evidence item(s).`);
      setRefreshKey((key) => key + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to analyze investigation.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <Page>
      <PageHeader
        eyebrow="Debugging"
        title="Debugging studio"
        description="Create investigations and collect evidence cited by file path and line."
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
                setMessage(null);
                setError(null);
              }}
            />
          </div>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">New investigation</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleCreate} className="space-y-3">
                <div className="space-y-1.5">
                  <Label htmlFor="investigation-title">Problem title</Label>
                  <Input
                    id="investigation-title"
                    value={title}
                    onChange={(event) => setTitle(event.target.value)}
                    placeholder="Login fails after refresh"
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="investigation-summary">Description, errors, or stack trace</Label>
                  <Textarea
                    id="investigation-summary"
                    value={summary}
                    onChange={(event) => setSummary(event.target.value)}
                    placeholder="What happens, what you expected, and any error text."
                  />
                </div>
                <Button type="submit" size="sm" loading={isCreating} disabled={!orgId}>
                  Create investigation
                </Button>
              </form>
              {message && <p className="mt-3 text-sm text-muted-foreground">{message}</p>}
              {error && <p className="mt-3 text-sm text-destructive">{error}</p>}
            </CardContent>
          </Card>

          {investigations.status === "loading" && <p>Loading investigations…</p>}
          {investigations.status === "error" && (
            <p className="text-destructive">
              Failed to load investigations: {investigations.error}
            </p>
          )}
          {investigations.status === "empty" && (
            <EmptyState
              title="No investigations yet"
              description="Create an investigation above to collect evidence."
            />
          )}
          {investigations.status === "success" && (
            <ul className="space-y-3">
              {investigations.data.map((item) => (
                <li key={item.id}>
                  <Card>
                    <CardHeader className="flex flex-row items-start justify-between gap-3">
                      <div className="space-y-1">
                        <CardTitle className="text-base">{item.title}</CardTitle>
                        <p className="text-xs text-muted-foreground">
                          Created {formatDateTime(item.created_at)}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <StatusBadge status={item.status} />
                        <Button
                          size="sm"
                          variant="outline"
                          loading={busyId === item.id}
                          onClick={() => handleAnalyze(item.id)}
                        >
                          Analyze evidence
                        </Button>
                      </div>
                    </CardHeader>
                    {item.summary && (
                      <CardContent>
                        <div className="max-h-80 overflow-auto rounded-md border border-border bg-muted/20 p-3 text-xs leading-5 whitespace-pre-wrap">
                          {item.summary}
                        </div>
                      </CardContent>
                    )}
                  </Card>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </Page>
  );
}
