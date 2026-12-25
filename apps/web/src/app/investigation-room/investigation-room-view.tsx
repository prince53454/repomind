"use client";

import { useState } from "react";

import { Page, PageHeader } from "@/components/layout/page";
import { RepositorySelect } from "@/components/shared/repository-select";
import { StatusBadge } from "@/components/shared/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  api,
  type Investigation,
  type BugReport,
  type CodePatch,
  type TestRun,
  type SecurityFinding,
  type AgentRunDetail,
} from "@/lib/api-client";
import { formatDateTime } from "@/lib/format";
import { useAsync } from "@/lib/use-api";
import { useRepositoryOptions } from "@/lib/use-repositories";

const EVIDENCE_MARKER = "\n\n[Retrieval evidence]";

function splitEvidence(summary: string | null): { base: string; evidence: string } {
  if (!summary) return { base: "", evidence: "" };
  const idx = summary.indexOf(EVIDENCE_MARKER);
  if (idx === -1) return { base: summary, evidence: "" };
  return { base: summary.slice(0, idx), evidence: summary.slice(idx + EVIDENCE_MARKER.length) };
}

export function InvestigationRoomView() {
  const repoOptions = useRepositoryOptions();
  const options = repoOptions.status === "success" ? repoOptions.data : [];
  const [selectedRepoId, setSelectedRepoId] = useState(() =>
    typeof window === "undefined"
      ? ""
      : (new URLSearchParams(window.location.search).get("repo") ?? ""),
  );
  const effectiveRepoId = selectedRepoId || options[0]?.id || "";
  const selected = options.find((o) => o.id === effectiveRepoId);
  const orgId = selected?.organizationId ?? "";

  const [refreshKey, setRefreshKey] = useState(0);
  const [selectedInvId, setSelectedInvId] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<string | null>(null);
  const [isAsking, setIsAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const investigations = useAsync<Investigation[]>(
    () => (orgId ? api.investigations(orgId, effectiveRepoId) : Promise.resolve([])),
    [orgId, effectiveRepoId, refreshKey],
  );

  const invList = investigations.status === "success" ? investigations.data : [];
  const effectiveInvId = selectedInvId ?? (invList.length > 0 ? (invList[0]?.id ?? null) : null);
  const selectedInv = invList.find((i) => i.id === effectiveInvId) ?? null;

  const bugReports = useAsync<BugReport[]>(
    () => (orgId ? api.bugReports(orgId, effectiveRepoId) : Promise.resolve([])),
    [orgId, effectiveRepoId, refreshKey],
  );
  const patches = useAsync<CodePatch[]>(
    () => (orgId ? api.patches(orgId, effectiveRepoId) : Promise.resolve([])),
    [orgId, effectiveRepoId, refreshKey],
  );
  const testRuns = useAsync<TestRun[]>(
    () => (orgId ? api.testRuns(orgId, effectiveRepoId) : Promise.resolve([])),
    [orgId, effectiveRepoId, refreshKey],
  );
  const securityFindings = useAsync<SecurityFinding[]>(
    () => (orgId ? api.securityFindings(orgId, effectiveRepoId) : Promise.resolve([])),
    [orgId, effectiveRepoId, refreshKey],
  );

  const linkedBugs = (bugReports.status === "success" ? bugReports.data : []).filter(
    (b) =>
      selectedInv && b.title.toLowerCase().includes(selectedInv.title.toLowerCase().slice(0, 20)),
  );
  const linkedPatches = (patches.status === "success" ? patches.data : []).filter(
    (p) => p.investigation_id === selectedInv?.id,
  );
  const latestTests = testRuns.status === "success" ? testRuns.data.slice(0, 5) : [];
  const latestFindings =
    securityFindings.status === "success" ? securityFindings.data.slice(0, 5) : [];

  const { base, evidence } = splitEvidence(selectedInv?.summary ?? null);

  const hasApprovedPatch = linkedPatches.some((p) => p.status === "approved");
  const testsPassed = latestTests.some(
    (t) => t.status === "succeeded" || (t.counts?.failed ?? 0) === 0,
  );
  const hypothesisStatus = !selectedInv
    ? "suspected"
    : selectedInv.status === "investigated" && evidence
      ? "evidence-backed"
      : selectedInv.status === "open" || selectedInv.status === "investigating"
        ? "suspected"
        : selectedInv.status === "resolved"
          ? "reproduced"
          : "suspected";

  async function handleAsk(q: string) {
    if (!orgId || !effectiveRepoId || !q.trim()) return;
    setIsAsking(true);
    setError(null);
    setAnswer(null);
    try {
      const run = await api.createAgentRun(orgId, {
        agent_name: "retrieval-analyst",
        repository_id: effectiveRepoId,
        query: q.trim(),
      });
      const detail: AgentRunDetail = await api.agentRun(run.id);
      const assistantMsg = detail.messages.find((m) => m.role === "assistant");
      setAnswer(assistantMsg?.content ?? "No answer returned.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to answer.");
    } finally {
      setIsAsking(false);
    }
  }

  return (
    <Page>
      <PageHeader
        eyebrow="Investigation Room"
        title="Investigation Room"
        description="See how RepoMind investigates real software problems, with evidence and uncertainty."
      />

      {repoOptions.status === "loading" && <p>Loading repositories…</p>}
      {repoOptions.status === "error" && <p className="text-destructive">{repoOptions.error}</p>}

      {options.length > 0 && (
        <>
          <div className="max-w-xl">
            <RepositorySelect
              options={options}
              value={effectiveRepoId}
              onChange={(value) => {
                setSelectedRepoId(value);
                setSelectedInvId(null);
              }}
            />
          </div>

          {investigations.status === "loading" && <p>Loading investigations…</p>}
          {investigations.status === "error" && (
            <p className="text-destructive">{investigations.error}</p>
          )}
          {investigations.status === "empty" && (
            <EmptyState
              title="No investigations"
              description="Create an investigation from the Debugging page."
            />
          )}

          {invList.length > 0 && (
            <div className="grid gap-4 lg:grid-cols-[18rem_1fr]">
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Investigations</CardTitle>
                </CardHeader>
                <CardContent>
                  <ul className="space-y-2">
                    {invList.map((inv) => (
                      <li key={inv.id}>
                        <button
                          className={`w-full rounded border border-border p-2 text-left text-sm ${effectiveInvId === inv.id ? "bg-muted" : ""}`}
                          onClick={() => setSelectedInvId(inv.id)}
                        >
                          <p className="font-medium">{inv.title}</p>
                          <p className="text-xs text-muted-foreground">
                            {formatDateTime(inv.created_at)}
                          </p>
                          <StatusBadge status={inv.status} />
                        </button>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>

              {selectedInv && (
                <div className="space-y-4">
                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">{selectedInv.title}</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-2 text-sm">
                      <p>
                        <span className="font-medium">Status: </span>
                        <StatusBadge status={selectedInv.status} />
                      </p>
                      <p>
                        <span className="font-medium">Hypothesis state: </span>
                        {hypothesisStatus}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        The issue is not marked fixed unless a patch is applied and tests pass.
                      </p>
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">1. Problem description</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <p className="text-sm whitespace-pre-wrap">
                        {base || selectedInv.summary || "No description."}
                      </p>
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">2. AI investigation plan</CardTitle>
                    </CardHeader>
                    <CardContent className="text-sm">
                      <p>
                        I will collect repository evidence, inspect relevant symbols and
                        dependencies, and report findings with uncertainty.
                      </p>
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">
                        3. Relevant repository modules and files inspected
                      </CardTitle>
                    </CardHeader>
                    <CardContent>
                      {evidence ? (
                        <pre className="max-h-64 overflow-auto whitespace-pre-wrap text-xs">
                          {evidence}
                        </pre>
                      ) : (
                        <p className="text-sm text-muted-foreground">
                          No evidence collected yet. Run “Analyze evidence”.
                        </p>
                      )}
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">4. Suspected root causes</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-2 text-sm">
                      {linkedBugs.length === 0 ? (
                        <p className="text-muted-foreground">No linked bug reports.</p>
                      ) : (
                        <ul className="space-y-2">
                          {linkedBugs.map((b) => (
                            <li key={b.id}>
                              <StatusBadge status={b.status} /> {b.title} ({b.severity})
                            </li>
                          ))}
                        </ul>
                      )}
                      <p className="text-xs text-muted-foreground">
                        These are suspected until reproduced and verified.
                      </p>
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">5. Evidence and confidence</CardTitle>
                    </CardHeader>
                    <CardContent className="text-sm">
                      <p>
                        Confidence is limited to the retrieved evidence. If evidence is missing, I
                        say so.
                      </p>
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">
                        6. Proposed solution and patch diff
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-2">
                      {linkedPatches.length === 0 ? (
                        <p className="text-sm text-muted-foreground">
                          No patches linked to this investigation.
                        </p>
                      ) : (
                        linkedPatches.map((p) => (
                          <div key={p.id} className="space-y-1">
                            <p className="text-sm">
                              Patch {p.id.slice(0, 8)} — status {p.status}
                            </p>
                            <pre className="max-h-64 overflow-auto rounded bg-muted p-2 text-xs">
                              {p.diff}
                            </pre>
                          </div>
                        ))
                      )}
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">
                        7. Regression tests and verification
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-2 text-sm">
                      {latestTests.length === 0 ? (
                        <p className="text-muted-foreground">No test runs for this repository.</p>
                      ) : (
                        <ul className="space-y-1">
                          {latestTests.map((t) => (
                            <li key={t.id}>
                              <StatusBadge status={t.status} /> {formatDateTime(t.created_at)} —{" "}
                              {t.counts.passed} passed, {t.counts.failed} failed
                            </li>
                          ))}
                        </ul>
                      )}
                      <p className="text-xs text-muted-foreground">
                        A fix is verified only after tests pass.{" "}
                        {hasApprovedPatch ? "A patch is approved but not yet verified." : ""}
                      </p>
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">8. Remaining risks</CardTitle>
                    </CardHeader>
                    <CardContent className="text-sm">
                      <ul className="list-disc pl-5">
                        <li>Evidence may be incomplete if the repository is not fully indexed.</li>
                        <li>Proposed patches are not applied automatically.</li>
                        <li>Tests are static checks only unless extended.</li>
                      </ul>
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">Ask about this investigation</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-3">
                      <div className="flex gap-2">
                        <Input
                          value={question}
                          onChange={(e) => setQuestion(e.target.value)}
                          placeholder="Why do you suspect this function?"
                        />
                        <Button
                          size="sm"
                          loading={isAsking}
                          onClick={() => handleAsk(question)}
                          disabled={!question.trim()}
                        >
                          Ask
                        </Button>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {[
                          "Why do you suspect this function?",
                          "Show the evidence.",
                          "Which files depend on it?",
                          "What happens if this is changed?",
                          "Explain this code in simple language.",
                          "What tests should be added?",
                        ].map((q) => (
                          <Button key={q} size="sm" variant="outline" onClick={() => handleAsk(q)}>
                            {q}
                          </Button>
                        ))}
                      </div>
                      {error && <p className="text-sm text-destructive">{error}</p>}
                      {answer && (
                        <div className="rounded border border-border bg-muted/30 p-3 text-sm whitespace-pre-wrap">
                          {answer}
                        </div>
                      )}
                    </CardContent>
                  </Card>

                  {latestFindings.length > 0 && (
                    <Card>
                      <CardHeader>
                        <CardTitle className="text-base">Related security findings</CardTitle>
                      </CardHeader>
                      <CardContent>
                        <ul className="space-y-1 text-sm">
                          {latestFindings.map((f) => (
                            <li key={f.id}>
                              <StatusBadge status={f.status} /> {f.title} ({f.severity})
                            </li>
                          ))}
                        </ul>
                      </CardContent>
                    </Card>
                  )}
                </div>
              )}
            </div>
          )}
        </>
      )}
    </Page>
  );
}
