"use client";

import { useState } from "react";

import { useAuth } from "@/components/providers/auth-provider";

import { ActivityFeed, type ActivityStep } from "@/components/shared/activity-feed";
import Link from "next/link";
import { ArrowRight, FolderGit2, Plus } from "lucide-react";

import { Page, PageHeader } from "@/components/layout/page";
import { EmptyState } from "@/components/ui/empty-state";
import { Select } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAsync } from "@/lib/use-api";
import {
  api,
  type IngestionJob,
  type Organization,
  type Repository,
  type Workspace,
} from "@/lib/api-client";

const INGESTION_TIMEOUT_MS = 20 * 60 * 1000;

async function waitForIngestion(
  jobId: string,
  onProgress: (job: IngestionJob, elapsedSeconds: number) => void,
): Promise<IngestionJob> {
  const startedAt = Date.now();
  let job = await api.ingestionJob(jobId);
  onProgress(job, 0);
  while (job.status === "queued" || job.status === "running") {
    if (Date.now() - startedAt > INGESTION_TIMEOUT_MS) {
      throw new Error("Ingestion is still running. Open the repository page to check progress.");
    }
    await new Promise((resolve) => setTimeout(resolve, 2000));
    job = await api.ingestionJob(jobId);
    onProgress(job, Math.round((Date.now() - startedAt) / 1000));
  }
  return job;
}

export function RepositoriesView() {
  const { isLoading: authLoading, isAuthenticated, user } = useAuth();
  const orgsState = useAsync<Organization[]>(
    () => {
      if (authLoading) return Promise.resolve([]);
      if (!isAuthenticated) {
        return Promise.reject(new Error("Sign in to load organizations."));
      }
      return api.organizations();
    },
    [authLoading, isAuthenticated, user?.id],
  );
  const [orgId, setOrgId] = useState("");
  const [workspaceId, setWorkspaceId] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [name, setName] = useState("");
  const [cloneUrl, setCloneUrl] = useState("");
  const [archive, setArchive] = useState<File | null>(null);
  const [branch, setBranch] = useState("main");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastRepoId, setLastRepoId] = useState<string | null>(null);
  const [steps, setSteps] = useState<ActivityStep[]>([]);

  const selectedOrg =
    orgId || (orgsState.status === "success" ? (orgsState.data[0]?.id ?? "") : "");
  const workspacesState = useAsync<Workspace[]>(
    () => (selectedOrg ? api.workspaces(selectedOrg) : Promise.resolve([])),
    [selectedOrg],
  );
  const selectedWorkspace =
    workspaceId ||
    (workspacesState.status === "success" ? (workspacesState.data[0]?.id ?? "") : "");
  const reposState = useAsync<Repository[]>(
    () =>
      selectedOrg && selectedWorkspace
        ? api.repositories(selectedOrg, selectedWorkspace)
        : Promise.resolve([]),
    [selectedOrg, selectedWorkspace, refreshKey],
  );

  const repos = reposState.status === "success" ? reposState.data : [];

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    if (!selectedOrg || !selectedWorkspace) {
      setError("Choose an organization and workspace first.");
      return;
    }
    if (!archive && !cloneUrl.trim()) {
      setError("Enter a public repository URL or choose a ZIP file.");
      return;
    }
    setIsSubmitting(true);
    setSteps([]);
    try {
      if (archive) {
        setSteps([
          { id: "upload", label: "Upload and safely extract ZIP", status: "running" },
        ]);
        const imported = await api.uploadRepositoryZip(selectedOrg, selectedWorkspace, {
          name: name.trim(),
          branch: branch.trim() || "main",
          archive,
        });
        setLastRepoId(imported.repository_id);
        setSteps([
          {
            id: "upload",
            label: "Upload and index repository",
            status: imported.status === "succeeded" ? "done" : "error",
            detail: imported.error_message ?? `${imported.file_count} files indexed`,
          },
        ]);
        if (imported.status !== "succeeded") {
          throw new Error(imported.error_message ?? "ZIP import failed.");
        }
        setMessage(`Imported "${name.trim()}": ${imported.file_count} files indexed.`);
        setName("");
        setCloneUrl("");
        setArchive(null);
        setRefreshKey((key) => key + 1);
        return;
      }
      setSteps([{ id: "create", label: "Create repository record", status: "running" }]);
      const repo = await api.createRepository(selectedOrg, selectedWorkspace, {
        name: name.trim(),
        default_branch: branch.trim() || "main",
      });
      setSteps((prev) =>
        prev.map((s) => (s.id === "create" ? { ...s, status: "done", detail: repo.name } : s)),
      );
      setSteps((prev) => [
        ...prev,
        { id: "queue", label: "Queue ingestion job", status: "running" },
      ]);
      const queued = await api.startIngestion(repo.id, {
        clone_url: cloneUrl.trim(),
        branch: branch.trim() || "main",
        background: true,
      });
      setSteps((prev) =>
        prev.map((s) =>
          s.id === "queue" ? { ...s, status: "done", detail: queued.id.slice(0, 8) } : s,
        ),
      );
      setSteps((prev) => [
        ...prev,
        { id: "clone", label: "Clone and index repository", status: "running" },
      ]);
      setRefreshKey((key) => key + 1);
      const job = await waitForIngestion(queued.id, (current, elapsed) => {
        setSteps((prev) =>
          prev.map((s) =>
            s.id === "clone"
              ? {
                  ...s,
                  detail: `${current.status} · ${elapsed}s · ${current.file_count} files`,
                }
              : s,
          ),
        );
      });
      if (job.status === "failed") {
        setSteps((prev) =>
          prev.map((s) =>
            s.id === "clone" ? { ...s, status: "error", detail: job.error_message ?? "failed" } : s,
          ),
        );
        setError(`Ingestion failed: ${job.error_message ?? "unknown error"}`);
      } else {
        setSteps((prev) =>
          prev.map((s) =>
            s.id === "clone"
              ? { ...s, status: "done", detail: `${job.file_count} files indexed` }
              : s,
          ),
        );
        setMessage(`Ingested "${repo.name}": ${job.file_count} files indexed.`);
        setLastRepoId(repo.id);
        setName("");
        setCloneUrl("");
      }
      setRefreshKey((key) => key + 1);
    } catch (err) {
      setSteps((prev) => [
        ...prev,
        {
          id: "error",
          label: "Failed",
          status: "error",
          detail: err instanceof Error ? err.message : "unknown",
        },
      ]);
      setError(err instanceof Error ? err.message : "Unable to create repository.");
      setRefreshKey((key) => key + 1);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <Page>
      <PageHeader
        eyebrow="Workspace"
        title="Repositories"
        description="Import a public repository by URL or upload a ZIP, then analyse its code."
      />
      {orgsState.status === "loading" && <p>Loading organizations…</p>}
      {orgsState.status === "error" && (
        <p className="text-destructive">Failed to load organizations: {orgsState.error}</p>
      )}
      {orgsState.status === "empty" && (
        <EmptyState
          title="No organizations"
          description="Create an organization before adding repositories."
        />
      )}
      {orgsState.status === "success" && (
        <div className="mb-4 flex flex-col gap-2 sm:flex-row">
          <Select
            aria-label="Organization"
            value={selectedOrg}
            onChange={(event) => {
              setOrgId(event.target.value);
              setWorkspaceId("");
            }}
          >
            {orgsState.data.map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
          </Select>
          {workspacesState.status === "success" && (
            <Select
              aria-label="Workspace"
              value={selectedWorkspace}
              onChange={(event) => setWorkspaceId(event.target.value)}
            >
              {workspacesState.data.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </Select>
          )}
        </div>
      )}

      {selectedOrg && selectedWorkspace && (
        <form onSubmit={handleSubmit} className="mb-6 space-y-3 rounded-lg border p-4">
          <h2 className="text-sm font-semibold">Import a repository</h2>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="repo-name">Name</Label>
              <Input
                id="repo-name"
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder="my-repo"
                required
              />
            </div>
            <div className="space-y-1.5 sm:col-span-1">
              <Label htmlFor="repo-branch">Branch</Label>
              <Input
                id="repo-branch"
                value={branch}
                onChange={(event) => setBranch(event.target.value)}
                placeholder="main"
                required
              />
            </div>
            <div className="space-y-1.5 sm:col-span-3">
              <Label htmlFor="repo-clone-url">Public repository URL</Label>
              <Input
                id="repo-clone-url"
                type="url"
                value={cloneUrl}
                onChange={(event) => setCloneUrl(event.target.value)}
                placeholder="https://github.com/owner/repo"
                disabled={!!archive}
              />
            </div>
          </div>
          <div className="space-y-1.5 sm:col-span-3">
            <Label htmlFor="repo-archive">Or upload repository ZIP (max 100 MB)</Label>
            <Input
              id="repo-archive"
              type="file"
              accept=".zip,application/zip"
              disabled={!!cloneUrl.trim() || isSubmitting}
              onChange={(event) => setArchive(event.target.files?.[0] ?? null)}
            />
            {archive && <p className="text-xs text-muted-foreground">Selected: {archive.name}</p>}
          </div>
          <Button type="submit" size="sm" loading={isSubmitting}>
            <Plus aria-hidden="true" className="size-3.5" />
            {isSubmitting ? "Importing and indexing…" : "Import repository"}
          </Button>
          <p className="text-xs text-muted-foreground">
            Choose one source: a public Git URL or a ZIP archive. Repository scripts are not
            executed during import.
          </p>
          {message && (
            <p role="status" className="text-sm text-muted-foreground">
              {message}
              {lastRepoId && (
                <>
                  {" "}
                  <Link href={`/repositories/${lastRepoId}`} className="text-primary">
                    Open details and run full analysis <ArrowRight className="inline size-3" />
                  </Link>
                </>
              )}
            </p>
          )}
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
        </form>
      )}

      <div className="mt-4">
        <ActivityFeed steps={steps} />
      </div>

      {reposState.status === "loading" && <p>Loading repositories…</p>}
      {reposState.status === "error" && (
        <p className="text-destructive">Failed to load repositories: {reposState.error}</p>
      )}
      {reposState.status === "empty" && (
        <EmptyState title="No repositories" description="Add a repository above to get started." />
      )}
      {reposState.status === "success" && repos.length > 0 && (
        <ul className="space-y-2">
          {repos.map((r) => (
            <li
              key={r.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded border p-3"
            >
              <span className="flex items-center gap-2">
                <FolderGit2 className="size-4" /> {r.name}
                <span className="text-xs text-muted-foreground">branch {r.default_branch}</span>
              </span>
              <span className="flex items-center gap-3 text-sm">
                <Link
                  href={`/workspace?repo=${r.id}`}
                  className="text-muted-foreground hover:text-foreground"
                >
                  Workspace
                </Link>
                <Link href={`/repositories/${r.id}`} className="text-primary">
                  Details <ArrowRight className="inline size-3" />
                </Link>
              </span>
            </li>
          ))}
        </ul>
      )}
    </Page>
  );
}
