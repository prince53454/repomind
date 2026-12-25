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
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { api, type BugReport, type CodePatch } from "@/lib/api-client";
import { formatDateTime } from "@/lib/format";
import { useAsync } from "@/lib/use-api";
import { useRepositoryOptions } from "@/lib/use-repositories";

export function RepairsView() {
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
  const [description, setDescription] = useState("");
  const [severity, setSeverity] = useState("medium");
  const [isCreating, setIsCreating] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const bugReports = useAsync<BugReport[]>(
    () => (orgId ? api.bugReports(orgId) : Promise.resolve([])),
    [orgId, refreshKey],
  );
  const patches = useAsync<CodePatch[]>(
    () => (orgId ? api.patches(orgId) : Promise.resolve([])),
    [orgId, refreshKey],
  );

  async function handleCreateBug(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    if (!orgId) {
      setError("Choose a repository first.");
      return;
    }
    setIsCreating(true);
    try {
      await api.createBugReport(orgId, {
        repository_id: effectiveRepoId,
        title: title.trim(),
        description: description.trim() || undefined,
        severity,
      });
      setTitle("");
      setDescription("");
      setMessage("Bug report created.");
      setRefreshKey((key) => key + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to create bug report.");
    } finally {
      setIsCreating(false);
    }
  }

  async function transitionPatch(id: string, action: "approve" | "reject") {
    setBusyId(id);
    setError(null);
    setMessage(null);
    try {
      await (action === "approve" ? api.approvePatch(id) : api.rejectPatch(id));
      setMessage(`Patch ${action === "approve" ? "approved" : "rejected"}.`);
      setRefreshKey((key) => key + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update patch.");
    } finally {
      setBusyId(null);
    }
  }

  async function resolveBug(id: string) {
    setBusyId(id);
    setError(null);
    setMessage(null);
    try {
      await api.updateBugReport(id, { status: "resolved" });
      setMessage("Bug report marked resolved.");
      setRefreshKey((key) => key + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update bug report.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <Page>
      <PageHeader
        eyebrow="Repairs"
        title="Repair studio"
        description="Track bug reports and review proposed patches. Patches never change the repository without approval."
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

          {message && <p className="text-sm text-muted-foreground">{message}</p>}
          {error && <p className="text-sm text-destructive">{error}</p>}

          <Card>
            <CardHeader>
              <CardTitle className="text-base">New bug report</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleCreateBug} className="space-y-3">
                <div className="grid gap-3 sm:grid-cols-3">
                  <div className="space-y-1.5 sm:col-span-2">
                    <Label htmlFor="bug-title">Title</Label>
                    <Input
                      id="bug-title"
                      value={title}
                      onChange={(event) => setTitle(event.target.value)}
                      placeholder="Null token in refresh handler"
                      required
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="bug-severity">Severity</Label>
                    <Select
                      id="bug-severity"
                      value={severity}
                      onChange={(event) => setSeverity(event.target.value)}
                    >
                      <option value="low">Low</option>
                      <option value="medium">Medium</option>
                      <option value="high">High</option>
                      <option value="critical">Critical</option>
                    </Select>
                  </div>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="bug-description">Description</Label>
                  <Textarea
                    id="bug-description"
                    value={description}
                    onChange={(event) => setDescription(event.target.value)}
                    placeholder="Steps to reproduce and observed behavior."
                  />
                </div>
                <Button type="submit" size="sm" loading={isCreating} disabled={!orgId}>
                  Create bug report
                </Button>
              </form>
            </CardContent>
          </Card>

          <section className="space-y-3">
            <h2 className="text-base font-semibold">Bug reports</h2>
            {bugReports.status === "loading" && <p>Loading bug reports…</p>}
            {bugReports.status === "error" && (
              <p className="text-destructive">Failed to load bug reports: {bugReports.error}</p>
            )}
            {bugReports.status === "empty" && (
              <EmptyState title="No bug reports yet" description="Create one above." compact />
            )}
            {bugReports.status === "success" && (
              <ul className="space-y-2">
                {bugReports.data.map((bug) => (
                  <li
                    key={bug.id}
                    className="flex flex-col gap-2 rounded-lg border border-border p-3 sm:flex-row sm:items-start sm:justify-between"
                  >
                    <div className="space-y-1">
                      <p className="text-sm font-medium">{bug.title}</p>
                      {bug.description && (
                        <p className="text-sm whitespace-pre-wrap text-muted-foreground">
                          {bug.description}
                        </p>
                      )}
                      <p className="text-xs text-muted-foreground">
                        {formatDateTime(bug.created_at)}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge status={bug.severity} />
                      <StatusBadge status={bug.status} />
                      {bug.status !== "resolved" && bug.status !== "closed" && (
                        <Button
                          size="sm"
                          variant="outline"
                          loading={busyId === bug.id}
                          onClick={() => resolveBug(bug.id)}
                        >
                          Mark resolved
                        </Button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="space-y-3">
            <h2 className="text-base font-semibold">Proposed patches</h2>
            {patches.status === "loading" && <p>Loading patches…</p>}
            {patches.status === "error" && (
              <p className="text-destructive">Failed to load patches: {patches.error}</p>
            )}
            {patches.status === "empty" && (
              <EmptyState
                title="No proposed patches yet"
                description="Proposed patches created for this organization will appear here for review."
                compact
              />
            )}
            {patches.status === "success" && (
              <ul className="space-y-3">
                {patches.data.map((patch) => (
                  <li key={patch.id}>
                    <Card>
                      <CardHeader className="flex flex-row items-start justify-between gap-3">
                        <div className="space-y-1">
                          <CardTitle className="text-sm font-medium">
                            {patch.repository_name ?? patch.repository_id}
                          </CardTitle>
                          <p className="text-xs text-muted-foreground">
                            {formatDateTime(patch.created_at)}
                          </p>
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                          <StatusBadge status={patch.status} />
                          {patch.status === "proposed" && (
                            <>
                              <Button
                                size="sm"
                                loading={busyId === patch.id}
                                onClick={() => transitionPatch(patch.id, "approve")}
                              >
                                Approve
                              </Button>
                              <Button
                                size="sm"
                                variant="outline"
                                loading={busyId === patch.id}
                                onClick={() => transitionPatch(patch.id, "reject")}
                              >
                                Reject
                              </Button>
                            </>
                          )}
                        </div>
                      </CardHeader>
                      <CardContent>
                        <pre className="max-h-64 overflow-auto rounded-md border border-border bg-muted/20 p-3 font-mono text-xs whitespace-pre">
                          {patch.diff}
                        </pre>
                      </CardContent>
                    </Card>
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
