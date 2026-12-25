"use client";

import { useState } from "react";

import { Page, PageHeader, Section, SectionHeader } from "@/components/layout/page";
import { RepositorySelect } from "@/components/shared/repository-select";
import { MetricCard } from "@/components/shared/metric-card";
import { Badge } from "@/components/ui/badge";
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
import { api, type RepositoryOverview } from "@/lib/api-client";
import { formatBytes, formatDateTime } from "@/lib/format";
import { useAsync } from "@/lib/use-api";
import { useRepositoryOptions } from "@/lib/use-repositories";

function Breakdown({ title, values }: { title: string; values: Record<string, number> }) {
  const entries = Object.entries(values);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{title}</CardTitle>
      </CardHeader>
      <CardContent>
        {entries.length === 0 ? (
          <p className="text-sm text-muted-foreground">No data.</p>
        ) : (
          <ul className="space-y-1.5">
            {entries.map(([key, count]) => (
              <li key={key} className="flex items-center justify-between gap-3 text-sm">
                <span className="truncate text-muted-foreground">{key}</span>
                <span className="font-medium tabular-nums">{count.toLocaleString("en-US")}</span>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

export function KnowledgeView() {
  const repoOptions = useRepositoryOptions();
  const options = repoOptions.status === "success" ? repoOptions.data : [];
  const [selectedRepoId, setSelectedRepoId] = useState("");
  const effectiveRepoId = selectedRepoId || options[0]?.id || "";

  const overview = useAsync<RepositoryOverview>(
    () => (effectiveRepoId ? api.repoOverview(effectiveRepoId) : Promise.resolve(null as never)),
    [effectiveRepoId],
  );

  return (
    <Page>
      <PageHeader
        eyebrow="Knowledge"
        title="Knowledge center"
        description="Repository knowledge built from indexed files, symbols, dependencies, and commits."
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
              onChange={setSelectedRepoId}
            />
          </div>

          {overview.status === "loading" && <p>Loading knowledge…</p>}
          {overview.status === "error" && (
            <p className="text-destructive">Failed to load knowledge: {overview.error}</p>
          )}
          {overview.status === "empty" && (
            <EmptyState title="No knowledge yet" description="Select an ingested repository." />
          )}
          {overview.status === "success" && (
            <>
              <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
                <MetricCard label="Files" value={overview.data.files.toLocaleString("en-US")} />
                <MetricCard label="Symbols" value={overview.data.symbols.toLocaleString("en-US")} />
                <MetricCard
                  label="Retrieval chunks"
                  value={overview.data.chunks.toLocaleString("en-US")}
                />
                <MetricCard
                  label="Dependencies"
                  value={overview.data.dependencies.toLocaleString("en-US")}
                />
                <MetricCard label="Commits" value={overview.data.commits.toLocaleString("en-US")} />
              </section>

              <Section>
                <SectionHeader
                  title="Coverage breakdown"
                  description={`${overview.data.organization_name} / ${overview.data.workspace_name} · branch ${overview.data.default_branch}`}
                />
                <div className="grid gap-4 lg:grid-cols-3">
                  <Breakdown title="Languages" values={overview.data.languages} />
                  <Breakdown title="Symbol kinds" values={overview.data.symbol_kinds} />
                  <Breakdown title="Dependency types" values={overview.data.dependency_types} />
                </div>
              </Section>

              <Section>
                <SectionHeader
                  title="Most connected files"
                  description="Files with the most symbols."
                />
                {overview.data.top_files.length === 0 ? (
                  <EmptyState
                    title="No files indexed"
                    description="Re-ingest the repository."
                    compact
                  />
                ) : (
                  <Card className="gap-0 overflow-hidden py-0">
                    <CardContent className="px-0">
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
                          {overview.data.top_files.map((file) => (
                            <TableRow key={file.id}>
                              <TableCell className="font-mono text-xs">{file.path}</TableCell>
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
                    </CardContent>
                  </Card>
                )}
              </Section>

              <Section>
                <SectionHeader title="Recent commits" />
                {overview.data.recent_commits.length === 0 ? (
                  <EmptyState
                    title="No commits indexed"
                    description="Re-ingest the repository."
                    compact
                  />
                ) : (
                  <ul className="space-y-2">
                    {overview.data.recent_commits.map((commit) => (
                      <li
                        key={commit.sha}
                        className="flex flex-col gap-1 rounded-lg border border-border p-3 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div className="space-y-1">
                          <Badge variant="outline" className="font-mono">
                            {commit.sha.slice(0, 10)}
                          </Badge>
                          <p className="text-sm">{commit.message ?? "—"}</p>
                        </div>
                        <p className="text-xs text-muted-foreground">
                          {commit.author_name ?? "Unknown"} · {formatDateTime(commit.committed_at)}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}
              </Section>
            </>
          )}
        </>
      )}
    </Page>
  );
}
