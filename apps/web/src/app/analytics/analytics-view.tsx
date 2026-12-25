"use client";

import { useState } from "react";

import { Page, PageHeader, Section, SectionHeader } from "@/components/layout/page";
import { MetricCard } from "@/components/shared/metric-card";
import { StatusBadge } from "@/components/shared/status-badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Select } from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api, type Analytics, type Organization } from "@/lib/api-client";
import { useAsync } from "@/lib/use-api";

function StatusBreakdown({ title, values }: { title: string; values: Record<string, number> }) {
  const entries = Object.entries(values);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{title}</CardTitle>
      </CardHeader>
      <CardContent>
        {entries.length === 0 ? (
          <p className="text-sm text-muted-foreground">No runs yet.</p>
        ) : (
          <ul className="space-y-2">
            {entries.map(([status, count]) => (
              <li key={status} className="flex items-center justify-between gap-3">
                <StatusBadge status={status} />
                <span className="text-sm font-medium tabular-nums">{count}</span>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

export function AnalyticsView() {
  const orgs = useAsync<Organization[]>(() => api.organizations(), []);
  const [selectedOrgId, setSelectedOrgId] = useState("");
  const orgList = orgs.status === "success" ? orgs.data : [];
  const effectiveOrgId = selectedOrgId || orgList[0]?.id || "";

  const analytics = useAsync<Analytics>(
    () => (effectiveOrgId ? api.analytics(effectiveOrgId) : Promise.resolve(null as never)),
    [effectiveOrgId],
  );

  return (
    <Page>
      <PageHeader
        eyebrow="Analytics"
        title="Analytics"
        description="Aggregate counts for repositories, retrieval, runs, and usage stored by the backend."
      />

      {orgs.status === "loading" && <p>Loading organizations…</p>}
      {orgs.status === "error" && (
        <p className="text-destructive">Failed to load organizations: {orgs.error}</p>
      )}
      {orgs.status === "empty" && (
        <EmptyState
          title="No organizations"
          description="Create an organization to see analytics."
        />
      )}

      {orgList.length > 0 && (
        <>
          <div className="max-w-sm">
            <Select
              aria-label="Organization"
              value={effectiveOrgId}
              onChange={(event) => setSelectedOrgId(event.target.value)}
            >
              {orgList.map((org) => (
                <option key={org.id} value={org.id}>
                  {org.name}
                </option>
              ))}
            </Select>
          </div>

          {analytics.status === "loading" && <p>Loading analytics…</p>}
          {analytics.status === "error" && (
            <p className="text-destructive">Failed to load analytics: {analytics.error}</p>
          )}
          {analytics.status === "success" && (
            <>
              <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <MetricCard
                  label="Repositories"
                  value={analytics.data.repositories.toLocaleString("en-US")}
                  hint={`${analytics.data.workspaces} workspaces · ${analytics.data.members} members`}
                />
                <MetricCard
                  label="Indexed files"
                  value={analytics.data.files.toLocaleString("en-US")}
                  hint={`${analytics.data.symbols.toLocaleString("en-US")} symbols`}
                />
                <MetricCard
                  label="Retrieval chunks"
                  value={analytics.data.chunks.toLocaleString("en-US")}
                  hint={`${analytics.data.dependencies.toLocaleString("en-US")} dependencies`}
                />
                <MetricCard
                  label="Agent runs"
                  value={analytics.data.agent_runs.toLocaleString("en-US")}
                  hint={`${analytics.data.investigations} investigations`}
                />
                <MetricCard
                  label="Bug reports"
                  value={analytics.data.bug_reports.toLocaleString("en-US")}
                  hint={`${analytics.data.code_patches} patches`}
                />
              </section>

              <Section>
                <SectionHeader title="Outcomes" />
                <div className="grid gap-4 lg:grid-cols-3">
                  <StatusBreakdown title="Ingestion jobs" values={analytics.data.ingestion_jobs} />
                  <StatusBreakdown
                    title="Security findings"
                    values={analytics.data.security_findings}
                  />
                  <StatusBreakdown title="Test runs" values={analytics.data.test_runs} />
                </div>
              </Section>

              <Section>
                <SectionHeader
                  title="Usage"
                  description="Recorded resource usage for this organization."
                />
                {analytics.data.usage.length === 0 ? (
                  <EmptyState
                    title="No usage recorded"
                    description="Usage is recorded when ingestion jobs finish."
                    compact
                  />
                ) : (
                  <Card className="gap-0 overflow-hidden py-0">
                    <CardContent className="px-0">
                      <Table>
                        <TableHeader>
                          <TableRow className="hover:bg-transparent">
                            <TableHead>Resource</TableHead>
                            <TableHead>Unit</TableHead>
                            <TableHead className="text-right">Total</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {analytics.data.usage.map((entry) => (
                            <TableRow key={`${entry.resource_type}-${entry.unit}`}>
                              <TableCell>{entry.resource_type}</TableCell>
                              <TableCell className="text-muted-foreground">{entry.unit}</TableCell>
                              <TableCell className="text-right tabular-nums">
                                {entry.total.toLocaleString("en-US")}
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    </CardContent>
                  </Card>
                )}
              </Section>
            </>
          )}
        </>
      )}
    </Page>
  );
}
