"use client";

import { useEffect, useState } from "react";

import { Page, PageHeader } from "@/components/layout/page";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { useAsync } from "@/lib/use-api";
import {
  api,
  type Organization,
  type Paged,
  type Repository,
  type SymbolSummary,
  type Workspace,
} from "@/lib/api-client";

type RepoOption = { id: string; name: string; organization: string; workspace: string };

const PAGE_SIZE = 100;

async function loadRepoOptions(): Promise<RepoOption[]> {
  const orgs: Organization[] = await api.organizations();
  const options: RepoOption[] = [];
  for (const org of orgs) {
    const workspaces: Workspace[] = await api.workspaces(org.id);
    for (const ws of workspaces) {
      const repos: Repository[] = await api.repositories(org.id, ws.id);
      for (const repo of repos) {
        options.push({
          id: repo.id,
          name: repo.name,
          organization: org.name,
          workspace: ws.name,
        });
      }
    }
  }
  return options;
}

export function WorkspaceView({ initialRepoId }: { initialRepoId?: string }) {
  const repoOptions = useAsync<RepoOption[]>(loadRepoOptions, []);
  const [selectedRepoId, setSelectedRepoId] = useState(initialRepoId ?? "");
  const [query, setQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [page, setPage] = useState(1);

  const options = repoOptions.status === "success" ? repoOptions.data : [];
  const effectiveRepoId = selectedRepoId || initialRepoId || options[0]?.id || "";

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedQuery(query.trim()), 250);
    return () => clearTimeout(timer);
  }, [query]);

  const symbols = useAsync<Paged<SymbolSummary> | null>(
    () =>
      effectiveRepoId
        ? api.symbolsPage(effectiveRepoId, {
            query: debouncedQuery || undefined,
            page,
            page_size: PAGE_SIZE,
          })
        : Promise.resolve(null),
    [effectiveRepoId, debouncedQuery, page],
  );

  const data = symbols.status === "success" ? symbols.data : null;
  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.max(1, data?.pages ?? 1);
  const safePage = Math.min(page, totalPages);
  const startIndex = (safePage - 1) * PAGE_SIZE;

  return (
    <Page>
      <PageHeader
        eyebrow="Workspace"
        title="Code workspace"
        description="Repository symbols from the backend."
      />
      {repoOptions.status === "loading" && <p>Loading repositories…</p>}
      {repoOptions.status === "error" && (
        <p className="text-destructive">Failed to load repositories: {repoOptions.error}</p>
      )}
      {options.length > 0 && (
        <div className="mb-4 flex flex-col gap-2 sm:flex-row">
          <Select
            aria-label="Repository"
            value={effectiveRepoId}
            onChange={(event) => {
              setSelectedRepoId(event.target.value);
              setQuery("");
              setDebouncedQuery("");
              setPage(1);
            }}
          >
            {options.map((option) => (
              <option key={option.id} value={option.id}>
                {option.organization} / {option.workspace} / {option.name}
              </option>
            ))}
          </Select>
          <Input
            aria-label="Filter symbols"
            placeholder="Filter symbols by name…"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setPage(1);
            }}
          />
        </div>
      )}
      {symbols.status === "loading" && <p>Loading symbols…</p>}
      {symbols.status === "error" && <p className="text-destructive">{symbols.error}</p>}
      {!effectiveRepoId && (
        <EmptyState title="No repository" description="Ingest a repository first." />
      )}
      {symbols.status === "success" && total === 0 && (
        <EmptyState
          title={debouncedQuery ? "No matching symbols" : "No symbols"}
          description={debouncedQuery ? "Try a different filter." : "Ingest a repository first."}
        />
      )}
      {symbols.status === "success" && total > 0 && items.length === 0 && (
        <div className="flex flex-col items-start gap-2">
          <p className="text-sm text-muted-foreground">No symbols on this page.</p>
          <Button type="button" variant="outline" size="sm" onClick={() => setPage(1)}>
            Go to first page
          </Button>
        </div>
      )}
      {symbols.status === "success" && items.length > 0 && (
        <>
          <p className="mb-2 text-xs text-muted-foreground">
            Showing {startIndex + 1}–{Math.min(startIndex + PAGE_SIZE, total)} of {total} symbols
          </p>
          <ul className="space-y-1">
            {items.map((symbol) => (
              <li
                key={symbol.id}
                className="flex items-center justify-between gap-3 rounded border p-2 font-mono text-sm"
              >
                <span>{symbol.name || "(anonymous)"}</span>
                <span className="text-xs text-muted-foreground">
                  {symbol.kind || "symbol"}
                  {symbol.start_line ? ` · L${symbol.start_line}` : ""}
                </span>
              </li>
            ))}
          </ul>
          {totalPages > 1 && (
            <div className="mt-4 flex items-center justify-between">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={safePage <= 1}
                onClick={() => setPage(safePage - 1)}
              >
                Previous
              </Button>
              <span className="text-sm text-muted-foreground">
                Page {safePage} of {totalPages}
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={safePage >= totalPages}
                onClick={() => setPage(safePage + 1)}
              >
                Next
              </Button>
            </div>
          )}
        </>
      )}
    </Page>
  );
}
