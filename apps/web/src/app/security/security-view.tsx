"use client";

import { useMemo, useState } from "react";

import { Page, PageHeader } from "@/components/layout/page";
import { RepositorySelect } from "@/components/shared/repository-select";
import { StatusBadge } from "@/components/shared/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Select } from "@/components/ui/select";
import { api, type SecurityFinding } from "@/lib/api-client";
import { formatDateTime } from "@/lib/format";
import { useAsync } from "@/lib/use-api";
import { useRepositoryOptions } from "@/lib/use-repositories";

export function SecurityView() {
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
  const [isScanning, setIsScanning] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState("all");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const findings = useAsync<SecurityFinding[]>(
    () => (orgId ? api.securityFindings(orgId, effectiveRepoId) : Promise.resolve([])),
    [orgId, effectiveRepoId, refreshKey],
  );

  const visibleFindings = useMemo(() => {
    if (findings.status !== "success") return [];
    if (statusFilter === "all") return findings.data;
    return findings.data.filter((finding) => finding.status === statusFilter);
  }, [findings, statusFilter]);

  const severityCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    if (findings.status === "success") {
      for (const finding of findings.data) {
        if (finding.status === "open") {
          counts[finding.severity] = (counts[finding.severity] ?? 0) + 1;
        }
      }
    }
    return counts;
  }, [findings]);

  async function handleScan() {
    setError(null);
    setMessage(null);
    if (!effectiveRepoId) {
      setError("Choose a repository first.");
      return;
    }
    setIsScanning(true);
    try {
      const result = await api.runSecurityScan(effectiveRepoId);
      const breakdown = Object.entries(result.by_severity)
        .map(([severity, count]) => `${count} ${severity}`)
        .join(", ");
      setMessage(
        `Scanned ${result.scanned_chunks} chunks and created ${result.findings_created} findings${breakdown ? ` (${breakdown})` : ""}.`,
      );
      setRefreshKey((key) => key + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to run security scan.");
    } finally {
      setIsScanning(false);
    }
  }

  async function updateStatus(id: string, status: string) {
    setBusyId(id);
    setError(null);
    setMessage(null);
    try {
      await api.updateSecurityFinding(id, status);
      setMessage(`Finding marked ${status}.`);
      setRefreshKey((key) => key + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update finding.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <Page>
      <PageHeader
        eyebrow="Security"
        title="Security center"
        description="Scan indexed code for common patterns and review each finding. Findings are signals for review, not confirmed exploits."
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
                  setMessage(null);
                  setError(null);
                }}
              />
            </div>
            <div className="w-full sm:w-44">
              <Select
                aria-label="Finding status"
                value={statusFilter}
                onChange={(event) => setStatusFilter(event.target.value)}
              >
                <option value="all">All statuses</option>
                <option value="open">Open</option>
                <option value="resolved">Resolved</option>
                <option value="dismissed">Dismissed</option>
              </Select>
            </div>
            <Button size="sm" loading={isScanning} onClick={handleScan}>
              Run security scan
            </Button>
          </div>

          {findings.status === "success" && (
            <div className="flex flex-wrap gap-2 text-sm">
              {["critical", "high", "medium", "low"].map((severity) => (
                <span
                  key={severity}
                  className="rounded-md border border-border bg-muted/20 px-2.5 py-1 text-xs text-muted-foreground"
                >
                  Open {severity}: {severityCounts[severity] ?? 0}
                </span>
              ))}
            </div>
          )}

          {message && <p className="text-sm text-muted-foreground">{message}</p>}
          {error && <p className="text-sm text-destructive">{error}</p>}

          {findings.status === "loading" && <p>Loading findings…</p>}
          {findings.status === "error" && (
            <p className="text-destructive">Failed to load findings: {findings.error}</p>
          )}
          {(findings.status === "empty" ||
            (findings.status === "success" && visibleFindings.length === 0)) && (
            <EmptyState
              title={findings.status === "success" ? "No matching findings" : "No findings yet"}
              description={
                findings.status === "success"
                  ? "Try another status filter."
                  : "Run a security scan to analyze the indexed code."
              }
            />
          )}
          {findings.status === "success" && visibleFindings.length > 0 && (
            <ul className="space-y-3">
              {visibleFindings.map((finding) => (
                <li key={finding.id}>
                  <Card>
                    <CardHeader className="flex flex-row items-start justify-between gap-3">
                      <div className="space-y-1">
                        <CardTitle className="text-base">{finding.title}</CardTitle>
                        <p className="font-mono text-xs text-muted-foreground">
                          {finding.file_path ?? "unknown file"} ·{" "}
                          {formatDateTime(finding.detected_at)}
                        </p>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusBadge status={finding.severity} />
                        <StatusBadge status={finding.status} />
                      </div>
                    </CardHeader>
                    <CardContent className="space-y-3">
                      {finding.description && (
                        <p className="text-sm whitespace-pre-wrap text-foreground">
                          {finding.description}
                        </p>
                      )}
                      {finding.recommendation && (
                        <p className="text-sm text-muted-foreground">
                          <span className="font-medium text-foreground">Remediation:</span>{" "}
                          {finding.recommendation}
                        </p>
                      )}
                      {finding.status === "open" && (
                        <div className="flex gap-2">
                          <Button
                            size="sm"
                            variant="outline"
                            loading={busyId === finding.id}
                            onClick={() => updateStatus(finding.id, "resolved")}
                          >
                            Mark resolved
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            loading={busyId === finding.id}
                            onClick={() => updateStatus(finding.id, "dismissed")}
                          >
                            Dismiss
                          </Button>
                        </div>
                      )}
                    </CardContent>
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
