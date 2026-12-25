"use client";

import { useState } from "react";

import { Page, PageHeader } from "@/components/layout/page";
import { RepositorySelect } from "@/components/shared/repository-select";
import { StatusBadge } from "@/components/shared/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api, type TestRun, type TestRunDetail } from "@/lib/api-client";
import { formatDateTime } from "@/lib/format";
import { useAsync } from "@/lib/use-api";
import { useRepositoryOptions } from "@/lib/use-repositories";

export function TestLabView() {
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
  const [isStarting, setIsStarting] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [detail, setDetail] = useState<TestRunDetail | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const runs = useAsync<TestRun[]>(
    () => (orgId ? api.testRuns(orgId, effectiveRepoId) : Promise.resolve([])),
    [orgId, effectiveRepoId, refreshKey],
  );

  async function handleStart() {
    setError(null);
    setMessage(null);
    if (!effectiveRepoId) {
      setError("Choose a repository first.");
      return;
    }
    setIsStarting(true);
    try {
      const result = await api.startTestRun(effectiveRepoId);
      setDetail(result);
      setMessage(
        `Static verification finished: ${result.counts.passed} passed, ${result.counts.failed} failed, ${result.counts.not_executed} not executed.`,
      );
      setRefreshKey((key) => key + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to run static verification.");
    } finally {
      setIsStarting(false);
    }
  }

  async function openRun(id: string) {
    setBusyId(id);
    setError(null);
    try {
      setDetail(await api.testRun(id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load test run.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <Page>
      <PageHeader
        eyebrow="Test lab"
        title="Test lab"
        description="Run safe static verification on an ingested repository. The checker parses Python files and never executes repository code."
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
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <div className="max-w-xl flex-1">
              <RepositorySelect
                options={options}
                value={effectiveRepoId}
                onChange={(value) => {
                  setSelectedRepoId(value);
                  setDetail(null);
                  setMessage(null);
                  setError(null);
                }}
              />
            </div>
            <Button size="sm" loading={isStarting} onClick={handleStart}>
              Run static verification
            </Button>
          </div>

          <div className="rounded-lg border border-info-border bg-info-subtle p-3 text-sm text-muted-foreground">
            Only static syntax checks run here. Discovered test files are listed as
            <span className="font-medium text-foreground"> not executed</span>, because running
            repository tests needs a separate sandboxed runner.
          </div>

          {message && <p className="text-sm text-muted-foreground">{message}</p>}
          {error && <p className="text-sm text-destructive">{error}</p>}

          {detail && (
            <Card>
              <CardHeader className="flex flex-row items-start justify-between gap-3">
                <div className="space-y-1">
                  <CardTitle className="text-base">
                    {detail.repository_name ?? detail.repository_id}
                  </CardTitle>
                  <p className="text-xs text-muted-foreground">
                    {formatDateTime(detail.created_at)} · commit{" "}
                    <span className="font-mono">{detail.commit_sha?.slice(0, 12) ?? "—"}</span>
                  </p>
                </div>
                <StatusBadge status={detail.status} />
              </CardHeader>
              <CardContent className="space-y-3">
                <p className="text-sm text-muted-foreground">
                  Total {detail.counts.total} · Passed {detail.counts.passed} · Failed{" "}
                  {detail.counts.failed} · Not executed {detail.counts.not_executed}
                </p>
                <Table>
                  <TableHeader>
                    <TableRow className="hover:bg-transparent">
                      <TableHead>Check</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Details</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {detail.results.slice(0, 100).map((result) => (
                      <TableRow key={result.id}>
                        <TableCell className="font-mono text-xs">{result.name}</TableCell>
                        <TableCell>
                          <StatusBadge status={result.status} />
                        </TableCell>
                        <TableCell className="text-xs text-muted-foreground">
                          {result.error_message ?? "—"}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                {detail.results.length > 100 && (
                  <p className="text-xs text-muted-foreground">
                    Showing the first 100 of {detail.results.length} results.
                  </p>
                )}
              </CardContent>
            </Card>
          )}

          <section className="space-y-3">
            <h2 className="text-base font-semibold">Test runs</h2>
            {runs.status === "loading" && <p>Loading test runs…</p>}
            {runs.status === "error" && (
              <p className="text-destructive">Failed to load test runs: {runs.error}</p>
            )}
            {runs.status === "empty" && (
              <EmptyState
                title="No test runs yet"
                description="Run static verification above to create a run."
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
                        {run.repository_name ?? run.repository_id}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {formatDateTime(run.created_at)} · passed {run.counts.passed} · failed{" "}
                        {run.counts.failed} · not executed {run.counts.not_executed}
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
                        View results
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
