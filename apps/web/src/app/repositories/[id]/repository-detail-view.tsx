"use client";

import { useState } from "react";
import Link from "next/link";
import { Code2, RefreshCw } from "lucide-react";

import { Page, PageHeader } from "@/components/layout/page";
import { MetricCard } from "@/components/shared/metric-card";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  api,
  type FileSummary,
  type JobSummary,
  type Paged,
  type RepositoryOverview,
} from "@/lib/api-client";
import { ActivityFeed, type ActivityStep } from "@/components/shared/activity-feed";
import { NarrationPanel } from "@/components/shared/narration-panel";
import { ArchitectureExplorer } from "@/components/shared/architecture-explorer";
import { formatBytes, formatDateTime } from "@/lib/format";
import { useAsync } from "@/lib/use-api";

const FILE_PAGE_SIZE = 50;

function JobsTable({ jobs }: { jobs: JobSummary[] }) {
  return (
    <Table>
      <TableHeader>
        <TableRow className="hover:bg-transparent">
          <TableHead>Status</TableHead>
          <TableHead>Branch</TableHead>
          <TableHead className="text-right">Files</TableHead>
          <TableHead>Commit</TableHead>
          <TableHead>Started</TableHead>
          <TableHead>Finished</TableHead>
          <TableHead>Error</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {jobs.map((job) => (
          <TableRow key={job.id}>
            <TableCell>
              <StatusBadge status={job.status} />
            </TableCell>
            <TableCell className="font-mono text-xs">{job.branch}</TableCell>
            <TableCell className="text-right tabular-nums">{job.file_count}</TableCell>
            <TableCell className="font-mono text-xs">
              {job.commit_sha ? job.commit_sha.slice(0, 12) : "—"}
            </TableCell>
            <TableCell className="whitespace-nowrap text-xs text-muted-foreground">
              {formatDateTime(job.started_at)}
            </TableCell>
            <TableCell className="whitespace-nowrap text-xs text-muted-foreground">
              {formatDateTime(job.finished_at)}
            </TableCell>
            <TableCell className="max-w-xs truncate text-xs text-destructive">
              {job.error_message ?? "—"}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export function RepositoryDetailView({ repositoryId }: { repositoryId: string }) {
  const [tab, setTab] = useState("overview");
  const [refreshKey, setRefreshKey] = useState(0);
  const [fileQuery, setFileQuery] = useState("");
  const [filePage, setFilePage] = useState(1);
  const [reindexing, setReindexing] = useState(false);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [isRunningAll, setIsRunningAll] = useState(false);
  const [analysisSteps, setAnalysisSteps] = useState<ActivityStep[]>([]);

  const overview = useAsync<RepositoryOverview>(
    () => api.repoOverview(repositoryId),
    [repositoryId, refreshKey],
  );
  const files = useAsync<Paged<FileSummary>>(
    () =>
      api.repoFiles(repositoryId, {
        query: fileQuery.trim() || undefined,
        page: filePage,
        page_size: FILE_PAGE_SIZE,
      }),
    [repositoryId, fileQuery, filePage, refreshKey],
  );

  const data = overview.status === "success" ? overview.data : null;

  async function handleReindex() {
    if (!data?.clone_url) return;
    setReindexing(true);
    setActionError(null);
    setActionMessage(null);
    try {
      let job = await api.startIngestion(repositoryId, {
        clone_url: data.clone_url,
        branch: data.default_branch,
        background: true,
      });
      setActionMessage(`Ingestion ${job.status}…`);
      const startedAt = Date.now();
      while (job.status === "queued" || job.status === "running") {
        if (Date.now() - startedAt > 20 * 60 * 1000) {
          throw new Error("Ingestion is still running. Check again in a few minutes.");
        }
        await new Promise((resolve) => setTimeout(resolve, 2000));
        job = await api.ingestionJob(job.id);
        setActionMessage(
          `Ingestion ${job.status} (${Math.round((Date.now() - startedAt) / 1000)}s)…`,
        );
      }
      if (job.status !== "succeeded") {
        throw new Error(job.error_message ?? "Ingestion failed.");
      }
      setActionMessage(`Re-indexed ${job.file_count} files.`);
      setRefreshKey((key) => key + 1);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Unable to re-index repository.");
    } finally {
      setReindexing(false);
    }
  }

  async function handleRunAll() {
    if (!data) return;
    setIsRunningAll(true);
    setActionError(null);
    setActionMessage(null);
    setAnalysisSteps([]);
    const summary: string[] = [];
    try {
      setAnalysisSteps([{ id: "security", label: "Security scan", status: "running" }]);
      const scan = await api.runSecurityScan(repositoryId);
      summary.push(`Security: ${scan.scanned_chunks} chunks, ${scan.findings_created} findings`);
      setAnalysisSteps((prev) =>
        prev.map((s) =>
          s.id === "security"
            ? { ...s, status: "done", detail: `${scan.findings_created} findings` }
            : s,
        ),
      );

      setAnalysisSteps((prev) => [
        ...prev,
        { id: "tests", label: "Test lab (static)", status: "running" },
      ]);
      const testRun = await api.startTestRun(repositoryId);
      summary.push(
        `Tests: ${testRun.counts.passed} passed, ${testRun.counts.failed} failed, ${testRun.counts.not_executed} not executed`,
      );
      setAnalysisSteps((prev) =>
        prev.map((s) =>
          s.id === "tests"
            ? {
                ...s,
                status: "done",
                detail: `${testRun.counts.passed}/${testRun.counts.total} passed`,
              }
            : s,
        ),
      );

      if (data.organization_id) {
        setAnalysisSteps((prev) => [
          ...prev,
          { id: "agent", label: "Retrieval analyst agent", status: "running" },
        ]);
        const agent = await api.createAgentRun(data.organization_id, {
          agent_name: "retrieval-analyst",
          repository_id: repositoryId,
          query: "Summarize the repository structure and key risks.",
        });
        summary.push(`Agent: ${agent.status}`);
        setAnalysisSteps((prev) =>
          prev.map((s) => (s.id === "agent" ? { ...s, status: "done", detail: agent.status } : s)),
        );

        setAnalysisSteps((prev) => [
          ...prev,
          { id: "analytics", label: "Refresh analytics", status: "running" },
        ]);
        const analytics = await api.analytics(data.organization_id);
        summary.push(
          `Analytics: ${analytics.repositories} repos, ${analytics.files} files, ${analytics.chunks} chunks`,
        );
        setAnalysisSteps((prev) =>
          prev.map((s) =>
            s.id === "analytics"
              ? { ...s, status: "done", detail: `${analytics.files} files indexed` }
              : s,
          ),
        );
      }
      setActionMessage(summary.join(" · "));
      setRefreshKey((key) => key + 1);
    } catch (err) {
      setAnalysisSteps((prev) => [
        ...prev,
        {
          id: "error",
          label: "Failed",
          status: "error",
          detail: err instanceof Error ? err.message : "unknown",
        },
      ]);
      setActionError(err instanceof Error ? err.message : "Unable to run full analysis.");
      if (summary.length > 0) setActionMessage(summary.join(" · "));
    } finally {
      setIsRunningAll(false);
    }
  }

  return (
    <Page>
      <PageHeader
        eyebrow="Repository"
        title={data?.name ?? "Repository"}
        description={
          data
            ? `${data.organization_name} / ${data.workspace_name} · default branch ${data.default_branch}`
            : "Repository details from the backend."
        }
        actions={
          <>
            <Button variant="outline" size="sm" asChild>
              <Link href="/repositories">All repositories</Link>
            </Button>
            <Button variant="outline" size="sm" asChild>
              <Link href={`/workspace?repo=${repositoryId}`}>
                <Code2 aria-hidden="true" className="size-3.5" />
                Open in workspace
              </Link>
            </Button>
            {data?.clone_url && (
              <Button size="sm" loading={reindexing} onClick={handleReindex}>
                <RefreshCw aria-hidden="true" className="size-3.5" />
                Re-index
              </Button>
            )}
          </>
        }
      />

      {overview.status === "loading" && <p>Loading repository…</p>}
      {overview.status === "error" && (
        <p className="text-destructive">Failed to load repository: {overview.error}</p>
      )}
      {overview.status === "empty" && (
        <EmptyState title="Repository not found" description="Check the repository link." />
      )}

      {actionMessage && <p className="text-sm text-muted-foreground">{actionMessage}</p>}
      {actionError && <p className="text-sm text-destructive">{actionError}</p>}
      <ActivityFeed title="Full analysis" steps={analysisSteps} />
      <NarrationPanel missionId={repositoryId} />

      <div className="flex flex-wrap gap-2">
        <Button size="sm" loading={isRunningAll} onClick={handleRunAll} disabled={!data}>
          Run full analysis
        </Button>
        <Button variant="outline" size="sm" asChild>
          <Link href={`/workspace?repo=${repositoryId}`}>Workspace</Link>
        </Button>
        <Button variant="outline" size="sm" asChild>
          <Link href={`/debugging?repo=${repositoryId}`}>Debugging</Link>
        </Button>
        <Button variant="outline" size="sm" asChild>
          <Link href={`/repairs?repo=${repositoryId}`}>Repairs</Link>
        </Button>
        <Button variant="outline" size="sm" asChild>
          <Link href={`/test-lab?repo=${repositoryId}`}>Test lab</Link>
        </Button>
        <Button variant="outline" size="sm" asChild>
          <Link href={`/agents?repo=${repositoryId}`}>Agents</Link>
        </Button>
        <Button variant="outline" size="sm" asChild>
          <Link href={`/security?repo=${repositoryId}`}>Security</Link>
        </Button>
      </div>

      {data && (
        <>
          <section
            aria-label="Repository metrics"
            className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
          >
            <MetricCard
              label="Indexed files"
              value={data.files.toLocaleString("en-US")}
              hint={`${data.commits.toLocaleString("en-US")} commits indexed`}
            />
            <MetricCard
              label="Symbols"
              value={data.symbols.toLocaleString("en-US")}
              hint={`${data.dependencies.toLocaleString("en-US")} dependency edges`}
            />
            <MetricCard
              label="Retrieval chunks"
              value={data.chunks.toLocaleString("en-US")}
              hint="hybrid search index"
            />
            <MetricCard
              label="Latest ingestion"
              value={data.latest_job ? data.latest_job.status : "Never"}
              hint={
                data.latest_job
                  ? `${data.latest_job.file_count} files · ${formatDateTime(data.latest_job.created_at)}`
                  : "No ingestion job yet"
              }
            />
          </section>

          <Tabs value={tab} onValueChange={setTab}>
            <TabsList aria-label="Repository sections">
              <TabsTrigger value="overview">Overview</TabsTrigger>
              <TabsTrigger value="files">Files</TabsTrigger>
              <TabsTrigger value="jobs">Ingestion jobs ({data.jobs.length})</TabsTrigger>
              <TabsTrigger value="architecture">Architecture</TabsTrigger>
            </TabsList>

            <TabsContent value="overview" className="mt-4">
              <div className="grid items-start gap-4 lg:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Repository details</CardTitle>
                    <CardDescription>Stored metadata for this repository.</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <dl className="grid gap-2">
                      {[
                        ["Organization", data.organization_name],
                        ["Workspace", data.workspace_name],
                        ["Default branch", data.default_branch],
                        ["Clone URL", data.clone_url ?? "Not recorded"],
                        ["Latest commit", data.latest_job?.commit_sha?.slice(0, 12) ?? "—"],
                        ["Last ingested", formatDateTime(data.latest_job?.finished_at ?? null)],
                        ["Created", formatDateTime(data.created_at)],
                      ].map(([label, value]) => (
                        <div
                          key={label}
                          className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 rounded-lg border border-border bg-muted/20 px-3 py-2.5"
                        >
                          <dt className="text-xs font-medium tracking-wide text-muted-foreground">
                            {label}
                          </dt>
                          <dd className="max-w-[70%] truncate font-mono text-xs text-foreground">
                            {value}
                          </dd>
                        </div>
                      ))}
                    </dl>
                  </CardContent>
                </Card>

                <div className="flex flex-col gap-4">
                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">Languages</CardTitle>
                      <CardDescription>Tracked files by language.</CardDescription>
                    </CardHeader>
                    <CardContent>
                      {Object.keys(data.languages).length === 0 ? (
                        <p className="text-sm text-muted-foreground">No files indexed yet.</p>
                      ) : (
                        <div className="flex flex-wrap gap-1.5">
                          {Object.entries(data.languages).map(([language, count]) => (
                            <Badge key={language} variant="outline">
                              {language}: {count}
                            </Badge>
                          ))}
                        </div>
                      )}
                    </CardContent>
                  </Card>
                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">Symbol kinds</CardTitle>
                      <CardDescription>Extracted code symbols by kind.</CardDescription>
                    </CardHeader>
                    <CardContent>
                      {Object.keys(data.symbol_kinds).length === 0 ? (
                        <p className="text-sm text-muted-foreground">No symbols indexed yet.</p>
                      ) : (
                        <div className="flex flex-wrap gap-1.5">
                          {Object.entries(data.symbol_kinds).map(([kind, count]) => (
                            <Badge key={kind} variant="outline">
                              {kind}: {count}
                            </Badge>
                          ))}
                        </div>
                      )}
                    </CardContent>
                  </Card>
                </div>
              </div>

              <div className="mt-4 grid items-start gap-4 lg:grid-cols-2">
                <Card className="gap-0 overflow-hidden py-0">
                  <CardHeader className="border-b border-border py-5">
                    <CardTitle className="text-base">Most connected files</CardTitle>
                    <CardDescription>Files with the most extracted symbols.</CardDescription>
                  </CardHeader>
                  <CardContent className="px-0">
                    {data.top_files.length === 0 ? (
                      <div className="p-5">
                        <EmptyState
                          title="No files indexed"
                          description="Re-index the repository."
                          compact
                        />
                      </div>
                    ) : (
                      <Table>
                        <TableHeader>
                          <TableRow className="hover:bg-transparent">
                            <TableHead>Path</TableHead>
                            <TableHead>Language</TableHead>
                            <TableHead className="text-right">Symbols</TableHead>
                            <TableHead className="text-right">Size</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {data.top_files.map((file) => (
                            <TableRow key={file.id}>
                              <TableCell className="max-w-[24rem] truncate font-mono text-xs">
                                {file.path}
                              </TableCell>
                              <TableCell className="text-muted-foreground">
                                {file.language ?? "—"}
                              </TableCell>
                              <TableCell className="text-right tabular-nums">
                                {file.symbol_count}
                              </TableCell>
                              <TableCell className="text-right tabular-nums text-muted-foreground">
                                {formatBytes(file.size_bytes)}
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    )}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Recent commits</CardTitle>
                    <CardDescription>Latest indexed commit history.</CardDescription>
                  </CardHeader>
                  <CardContent>
                    {data.recent_commits.length === 0 ? (
                      <p className="text-sm text-muted-foreground">No commits indexed yet.</p>
                    ) : (
                      <ul className="space-y-2">
                        {data.recent_commits.map((commit) => (
                          <li
                            key={commit.sha}
                            className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-muted/20 px-3 py-2"
                          >
                            <span className="min-w-0 flex-1 truncate text-sm">
                              {commit.message?.split("\n")[0] ?? "—"}
                            </span>
                            <span className="font-mono text-xs text-muted-foreground">
                              {commit.sha.slice(0, 10)}
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </CardContent>
                </Card>
              </div>
            </TabsContent>

            <TabsContent value="files" className="mt-4">
              <Card className="gap-0 overflow-hidden py-0">
                <CardHeader className="flex flex-col gap-3 border-b border-border py-5 sm:flex-row sm:items-end sm:justify-between">
                  <div className="space-y-1">
                    <CardTitle className="text-base">Tracked files</CardTitle>
                    <CardDescription>
                      Filter by path and page through indexed files.
                    </CardDescription>
                  </div>
                  <div className="w-full sm:w-72">
                    <Input
                      aria-label="Filter files by path"
                      placeholder="Filter paths, for example routing"
                      value={fileQuery}
                      onChange={(event) => {
                        setFileQuery(event.target.value);
                        setFilePage(1);
                      }}
                    />
                  </div>
                </CardHeader>
                <CardContent className="px-0">
                  {files.status === "loading" && <p className="p-5 text-sm">Loading files…</p>}
                  {files.status === "error" && (
                    <p className="p-5 text-sm text-destructive">
                      Failed to load files: {files.error}
                    </p>
                  )}
                  {files.status === "success" && files.data.items.length === 0 && (
                    <div className="p-5">
                      <EmptyState
                        title={fileQuery ? "No matching files" : "No files"}
                        description={fileQuery ? "Try another filter." : "Re-index the repository."}
                        compact
                      />
                    </div>
                  )}
                  {files.status === "success" && files.data.items.length > 0 && (
                    <>
                      <Table>
                        <TableHeader>
                          <TableRow className="hover:bg-transparent">
                            <TableHead>Path</TableHead>
                            <TableHead>Language</TableHead>
                            <TableHead className="text-right">Symbols</TableHead>
                            <TableHead className="text-right">Size</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {files.data.items.map((file) => (
                            <TableRow key={file.id}>
                              <TableCell className="max-w-xl truncate font-mono text-xs">
                                {file.path}
                              </TableCell>
                              <TableCell className="text-muted-foreground">
                                {file.language ?? "—"}
                              </TableCell>
                              <TableCell className="text-right tabular-nums">
                                {file.symbol_count}
                              </TableCell>
                              <TableCell className="text-right tabular-nums text-muted-foreground">
                                {formatBytes(file.size_bytes)}
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                      <div className="flex items-center justify-between border-t border-border px-4 py-3">
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={filePage <= 1}
                          onClick={() => setFilePage((page) => Math.max(1, page - 1))}
                        >
                          Previous
                        </Button>
                        <span className="text-xs text-muted-foreground">
                          Page {files.data.page} of {Math.max(1, files.data.pages)} ·{" "}
                          {files.data.total.toLocaleString("en-US")} files
                        </span>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={filePage >= Math.max(1, files.data.pages)}
                          onClick={() => setFilePage((page) => page + 1)}
                        >
                          Next
                        </Button>
                      </div>
                    </>
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="jobs" className="mt-4">
              <Card className="gap-0 overflow-hidden py-0">
                <CardHeader className="border-b border-border py-5">
                  <CardTitle className="text-base">Ingestion jobs</CardTitle>
                  <CardDescription>Latest ingestion attempts for this repository.</CardDescription>
                </CardHeader>
                <CardContent className="px-0">
                  {data.jobs.length === 0 ? (
                    <div className="p-5">
                      <EmptyState
                        title="No ingestion jobs"
                        description="Start an ingestion from the Repositories page."
                        compact
                      />
                    </div>
                  ) : (
                    <JobsTable jobs={data.jobs} />
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="architecture" className="mt-4">
              <ArchitectureExplorer repositoryId={repositoryId} />
            </TabsContent>
          </Tabs>
        </>
      )}
    </Page>
  );
}
